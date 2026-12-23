import os
import discord
import asyncio
import urllib.request
import json
from discord.ext import commands, tasks
import database

class FiveMCacheCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.cache_players_task.start()

    def cog_unload(self):
        self.cache_players_task.cancel()

    @tasks.loop(seconds=60)
    async def cache_players_task(self):
        await self.bot.wait_until_ready()
        
        endpoints = []
        
        env_endpoint = os.getenv("FIVEM_SERVER_ENDPOINT", "")
        if env_endpoint:
            ep = env_endpoint.strip().rstrip("/")
            if not ep.startswith("http"):
                ep = f"http://{ep}"
            endpoints.append(ep)

        cfx_code = os.getenv("FIVEM_CFX_CODE", "")
        if cfx_code:
            try:
                def resolve_cfx(code):
                    cfx_url = f"https://servers-frontend.fivem.net/api/servers/single/{code.strip()}"
                    req = urllib.request.Request(cfx_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
                    with urllib.request.urlopen(req, timeout=5) as res:
                        data = json.loads(res.read().decode())
                        return data.get("Data", {}).get("connectEndPoints", [])
                
                connect_eps = await asyncio.to_thread(resolve_cfx, cfx_code)
                for ep in connect_eps:
                    ep_url = f"http://{ep}" if not ep.startswith("http") else ep
                    endpoints.append(ep_url.rstrip("/"))
            except Exception as ex:
                pass

        if not endpoints:
            return

        for base_url in endpoints:
            try:
                def fetch_players():
                    players_url = f"{base_url}/players.json"
                    req = urllib.request.Request(players_url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=5) as res:
                        return json.loads(res.read().decode())
                
                players = await asyncio.to_thread(fetch_players)
                if not isinstance(players, list):
                    continue

                saved_count = 0
                for p in players:
                    identifiers = p.get("identifiers", [])
                    
                    discord_id = next((i.replace("discord:", "") for i in identifiers if i.startswith("discord:")), None)
                    if not discord_id:
                        continue
                        
                    steam_hex = next((i for i in identifiers if i.startswith("steam:")), None)
                    license_id = next((i for i in identifiers if i.startswith("license:")), None)
                    license2_id = next((i for i in identifiers if i.startswith("license2:")), None)
                    xbl_id = next((i for i in identifiers if i.startswith("xbl:")), None)
                    live_id = next((i for i in identifiers if i.startswith("live:")), None)
                    ip_raw = next((i for i in identifiers if i.startswith("ip:")), None)

                    steamid64 = None
                    if steam_hex:
                        try:
                            steamid64 = str(int(steam_hex.split(":")[1], 16))
                        except Exception:
                            pass

                    await database.save_fivem_player(
                        discord_id=discord_id,
                        name=p.get("name", "Inconnu"),
                        steam_hex=steam_hex,
                        steamid64=steamid64,
                        license=license_id,
                        license2=license2_id,
                        xbl=xbl_id,
                        live=live_id,
                        ip=ip_raw
                    )
                    saved_count += 1
                
                if saved_count > 0:
                    print(f"[FiveM Cache] Caching réussi : {saved_count} joueurs mis en cache depuis {base_url}.")
                    
            except Exception as e:
                pass

async def setup(bot):
    await bot.add_cog(FiveMCacheCog(bot))
