import discord
from discord.ext import commands
from discord import app_commands
import aiohttp
import asyncio
import re

SITES_DATABASE = [
    {"name": "GitHub", "url": "https://github.com/{u}", "check": "github.com"},
    {"name": "Twitter / X", "url": "https://twitter.com/{u}", "check": "twitter.com"},
    {"name": "Instagram", "url": "https://instagram.com/{u}", "check": "instagram.com"},
    {"name": "Reddit", "url": "https://www.reddit.com/user/{u}", "check": "reddit.com"},
    {"name": "TikTok", "url": "https://www.tiktok.com/@{u}", "check": "tiktok.com"},
    {"name": "YouTube", "url": "https://www.youtube.com/@{u}", "check": "youtube.com"},
    {"name": "Twitch", "url": "https://www.twitch.tv/{u}", "check": "twitch.tv"},
    {"name": "Telegram", "url": "https://t.me/{u}", "check": "t.me"},
    {"name": "Snapchat", "url": "https://www.snapchat.com/add/{u}", "check": "snapchat.com"},
    {"name": "Pinterest", "url": "https://www.pinterest.com/{u}", "check": "pinterest.com"},
    {"name": "Spotify", "url": "https://open.spotify.com/user/{u}", "check": "spotify.com"},
    {"name": "SoundCloud", "url": "https://soundcloud.com/{u}", "check": "soundcloud.com"},
    {"name": "Linktree", "url": "https://linktr.ee/{u}", "check": "linktr.ee"},
    {"name": "Roblox", "url": "https://www.roblox.com/user.aspx?username={u}", "check": "roblox.com"},
    {"name": "Steam ID", "url": "https://steamcommunity.com/id/{u}", "check": "steamcommunity.com"},
    {"name": "Chess.com", "url": "https://www.chess.com/member/{u}", "check": "chess.com"},
    {"name": "Replit", "url": "https://replit.com/@{u}", "check": "replit.com"},
    {"name": "Behance", "url": "https://www.behance.net/{u}", "check": "behance.net"},
    {"name": "Dribbble", "url": "https://dribbble.com/{u}", "check": "dribbble.com"},
    {"name": "DeviantArt", "url": "https://www.deviantart.com/{u}", "check": "deviantart.com"},
    {"name": "ProductHunt", "url": "https://www.producthunt.com/@{u}", "check": "producthunt.com"},
    {"name": "HackTheBox", "url": "https://forum.hackthebox.eu/profile/{u}", "check": "hackthebox"},
    {"name": "Codewars", "url": "https://www.codewars.com/users/{u}", "check": "codewars.com"}
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

async def check_site(session: aiohttp.ClientSession, site: dict, username: str):
    url = site["url"].format(u=username)
    try:
        async with session.get(url, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=6), allow_redirects=True) as resp:
            if resp.status == 200:
                text = await resp.text(errors="ignore")
                # Vérification de pertinence du nom d'utilisateur dans le HTML
                if username.lower() in text.lower() or site["name"].lower() in ["github", "telegram", "linktree"]:
                    return {"name": site["name"], "url": url}
    except Exception:
        pass
    return None


class OsintCog(commands.Cog):
    """Module OSINT & Lookups (Username, IP, Instagram, Discord Profile)."""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- 1. USERNAME LOOKUP ---

    @app_commands.command(name="lookup_username", description="🔍 Vérifier la présence d'un pseudo sur +25 plateformes et réseaux sociaux")
    @app_commands.describe(pseudo="Le nom d'utilisateur / pseudo à rechercher")
    async def lookup_username_slash(self, interaction: discord.Interaction, pseudo: str):
        await interaction.response.defer(thinking=True)
        username = pseudo.strip()

        async with aiohttp.ClientSession() as session:
            tasks = [check_site(session, site, username) for site in SITES_DATABASE]
            results = await asyncio.gather(*tasks)

        valid_sites = [r for r in results if r is not None]

        embed = discord.Embed(
            title=f"🔍 OSINT Recherche Pseudo — `{username}`",
            color=discord.Color.from_rgb(138, 79, 255),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=f"Recherche effectuée sur {len(SITES_DATABASE)} plateformes • CommuBot OSINT")

        if valid_sites:
            found_list = []
            for item in valid_sites:
                found_list.append(f"• **[{item['name']}]({item['url']})** — `{item['url']}`")

            # Répartition en champs si beaucoup de résultats
            chunks = [found_list[i:i + 10] for i in range(0, len(found_list), 10)]
            for idx, chunk in enumerate(chunks):
                embed.add_field(
                    name=f"✅ Profils Détectés ({len(valid_sites)} au total)" if idx == 0 else f"✅ Suite ({idx+1})",
                    value="\n".join(chunk),
                    inline=False
                )
        else:
            embed.description = f"❌ Aucun compte public actif trouvé pour `{username}` sur les 25 plateformes testées."

        await interaction.followup.send(embed=embed)

    @commands.command(name="checku")
    async def checku_prefix(self, ctx: commands.Context, username: str = None):
        if not username:
            return await ctx.reply("❌ Utilisation : `!checku <pseudo>`")
        
        msg = await ctx.reply(f"🔍 Recherche OSINT en cours pour `{username}` sur 25 plateformes...")
        
        async with aiohttp.ClientSession() as session:
            tasks = [check_site(session, site, username.strip()) for site in SITES_DATABASE]
            results = await asyncio.gather(*tasks)

        valid_sites = [r for r in results if r is not None]

        embed = discord.Embed(
            title=f"🔍 OSINT Recherche Pseudo — `{username}`",
            color=discord.Color.from_rgb(138, 79, 255),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text=f"Recherche effectuée sur {len(SITES_DATABASE)} plateformes • CommuBot OSINT")

        if valid_sites:
            found_list = [f"• **[{item['name']}]({item['url']})**" for item in valid_sites]
            embed.add_field(name=f"✅ Profils Trouvés ({len(valid_sites)})", value="\n".join(found_list[:25]), inline=False)
        else:
            embed.description = f"❌ Aucun profil détecté pour `{username}`."

        await msg.edit(content=None, embed=embed)

    # --- 2. IP LOOKUP ---

    @app_commands.command(name="lookup_ip", description="🌐 Géolocaliser et analyser une adresse IP")
    @app_commands.describe(ip="L'adresse IPv4 ou IPv6 à analyser")
    async def lookup_ip_slash(self, interaction: discord.Interaction, ip: str):
        await interaction.response.defer(thinking=True)
        ip_clean = ip.strip()

        try:
            async with aiohttp.ClientSession() as session:
                # 1. Requête principale ipinfo.io
                async with session.get(f"https://ipinfo.io/{ip_clean}/json", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status != 200:
                        raise Exception("IP invalide ou inaccessible.")
                    data = await resp.json()

            ip_addr = data.get("ip", ip_clean)
            hostname = data.get("hostname", "N/A")
            city = data.get("city", "Inconnue")
            region = data.get("region", "Inconnue")
            country = data.get("country", "Inconnu")
            postal = data.get("postal", "N/A")
            loc = data.get("loc", "0,0")
            org = data.get("org", "Inconnu")
            timezone = data.get("timezone", "Inconnu")

            maps_url = f"https://www.google.com/maps/place/{loc}"

            embed = discord.Embed(
                title=f"🌐 Analyse Adresse IP — `{ip_addr}`",
                color=discord.Color.orange(),
                timestamp=discord.utils.utcnow()
            )
            embed.add_field(name="📍 Localisation", value=f"**Ville :** `{city}`\n**Région :** `{region}`\n**Pays :** `{country}` 🌍\n**Code Postal :** `{postal}`", inline=True)
            embed.add_field(name="🏢 Réseau / Fournisseur", value=f"**Organisation :** `{org}`\n**Hôte :** `{hostname}`\n**Fuseau :** `{timezone}`", inline=True)
            embed.add_field(name="🗺️ Coordonnées GPS", value=f"**GPS :** `{loc}`\n👉 **[Ouvrir sur Google Maps]({maps_url})**", inline=False)
            embed.set_footer(text=f"Lookup IP • CommuBot OSINT")

            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"❌ Impossible d'analyser l'adresse IP `{ip_clean}` : {e}")

    @commands.command(name="ip")
    async def ip_prefix(self, ctx: commands.Context, ip_address: str = None):
        if not ip_address:
            return await ctx.reply("❌ Utilisation : `!ip <adresse_ip>`")

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"https://ipinfo.io/{ip_address.strip()}/json", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    data = await resp.json()

            city = data.get("city", "Inconnue")
            region = data.get("region", "Inconnue")
            country = data.get("country", "Inconnu")
            loc = data.get("loc", "")
            org = data.get("org", "Inconnu")
            maps_url = f"https://www.google.com/maps/place/{loc}" if loc else "#"

            embed = discord.Embed(title=f"🌐 Détails IP — `{data.get('ip', ip_address)}`", color=discord.Color.orange())
            embed.add_field(name="📍 Localisation", value=f"`{city}, {region} ({country})`", inline=True)
            embed.add_field(name="🏢 FAI / Fournisseur", value=f"`{org}`", inline=True)
            if loc:
                embed.add_field(name="🗺️ Carte", value=f"[Voir sur Google Maps]({maps_url})", inline=False)

            await ctx.reply(embed=embed)
        except Exception as e:
            await ctx.reply(f"❌ Erreur IP : {e}")

    # --- 3. DISCORD PROFILE LOOKUP ---

    @app_commands.command(name="lookup_discord", description="👤 Afficher les informations détaillées d'un compte Discord par son ID")
    @app_commands.describe(identifiant="L'ID Discord de l'utilisateur (ou mention)")
    async def lookup_discord_slash(self, interaction: discord.Interaction, identifiant: str):
        await interaction.response.defer(thinking=True)
        raw = identifiant.strip()
        id_match = re.search(r'\d{17,20}', raw)
        if not id_match:
            return await interaction.followup.send("❌ Veuillez fournir un identifiant Discord valide (17 à 20 chiffres).")

        user_id = int(id_match.group(0))
        try:
            user = await self.bot.fetch_user(user_id)
        except discord.NotFound:
            return await interaction.followup.send("❌ Aucun utilisateur Discord trouvé avec cet ID.")
        except Exception as e:
            return await interaction.followup.send(f"❌ Erreur lors de la récupération : {e}")

        member = interaction.guild.get_member(user.id) if interaction.guild else None

        embed = discord.Embed(
            title=f"👤 Profil Discord — {user.name}",
            color=discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )
        if user.avatar:
            embed.set_thumbnail(url=user.avatar.url)
        if user.banner:
            embed.set_image(url=user.banner.url)

        created_ts = int(user.created_at.timestamp())
        info_text = (
            f"**Mention :** {user.mention}\n"
            f"**Nom d'utilisateur :** `{user.name}`\n"
            f"**Identifiant (ID) :** `{user.id}`\n"
            f"**Compte Bot :** `{'Oui 🤖' if user.bot else 'Non 👤'}`\n"
            f"**Créé le :** <t:{created_ts}:F> (<t:{created_ts}:R>)\n"
        )
        embed.add_field(name="📋 Informations Globales", value=info_text, inline=False)

        if member:
            joined_ts = int(member.joined_at.timestamp()) if member.joined_at else 0
            roles_list = [r.mention for r in member.roles if r.name != "@everyone"]
            roles_str = ", ".join(roles_list[:15]) if roles_list else "Aucun rôle"
            server_info = (
                f"**Surnom sur le serveur :** `{member.display_name}`\n"
                f"**A rejoint le :** <t:{joined_ts}:F> (<t:{joined_ts}:R>)\n"
                f"**Rôles ({len(roles_list)}) :** {roles_str}\n"
            )
            embed.add_field(name=f"🏠 Sur {interaction.guild.name}", value=server_info, inline=False)

        await interaction.followup.send(embed=embed)

    @commands.command(name="profil")
    async def profil_prefix(self, ctx: commands.Context, user_id_str: str = None):
        target = ctx.author
        if user_id_str:
            id_match = re.search(r'\d{17,20}', user_id_str)
            if id_match:
                try:
                    target = await self.bot.fetch_user(int(id_match.group(0)))
                except Exception:
                    pass

        embed = discord.Embed(title=f"👤 Profil Discord — {target.name}", color=discord.Color.blue())
        if target.avatar:
            embed.set_thumbnail(url=target.avatar.url)
        embed.add_field(name="Informations", value=f"**Nom :** `{target.name}`\n**ID :** `{target.id}`", inline=False)
        await ctx.reply(embed=embed)

    # --- 4. INSTAGRAM LOOKUP ---

    @app_commands.command(name="lookup_instagram", description="📷 Obtenir les informations publiques d'un compte Instagram")
    @app_commands.describe(username="Le nom d'utilisateur Instagram")
    async def lookup_instagram_slash(self, interaction: discord.Interaction, username: str):
        await interaction.response.defer(thinking=True)
        u_clean = username.replace("@", "").strip()
        ig_url = f"https://www.instagram.com/{u_clean}/"

        embed = discord.Embed(
            title=f"📷 Profil Instagram — @{u_clean}",
            description=f"👉 **[Accéder au profil Instagram direct]({ig_url})**",
            color=discord.Color.magenta(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="🔗 Lien direct", value=f"`{ig_url}`", inline=False)
        embed.set_footer(text="Lookup Instagram • CommuBot OSINT")
        await interaction.followup.send(embed=embed)

    # --- 5. HELP OSINT ---

    @app_commands.command(name="help_osint", description="📖 Afficher la liste de tous les outils OSINT & Lookups disponibles")
    async def help_osint_slash(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🔍 Outils & Lookups OSINT Disponibles",
            description="Voici l'ensemble des commandes de recherche et d'investigation intégrées au bot :",
            color=discord.Color.from_rgb(138, 79, 255)
        )
        embed.add_field(
            name="🔎 Recherche Pseudo (+25 plateformes)",
            value="• `/lookup_username <pseudo>` ou `!checku <pseudo>`\n*Vérifie la présence d'un pseudo sur GitHub, X, TikTok, Reddit, Twitch, Telegram, Spotify, etc.*",
            inline=False
        )
        embed.add_field(
            name="🌐 Géolocalisation & Analyse IP",
            value="• `/lookup_ip <adresse_ip>` ou `!ip <adresse_ip>`\n*Fournisseur, ville, pays, région, coordonnées GPS précises et lien Google Maps.*",
            inline=False
        )
        embed.add_field(
            name="👤 Profil Discord Global",
            value="• `/lookup_discord <id_ou_mention>` ou `!profil <id>`\n*Avatar HD, Bannière, date de création exacte, rôles et badges.*",
            inline=False
        )
        embed.add_field(
            name="📷 Profil Instagram",
            value="• `/lookup_instagram <pseudo>` ou `!igu <pseudo>`\n*Lien direct et informations du compte Instagram.*",
            inline=False
        )
        embed.set_footer(text="Système OSINT & Lookup Professionnel • CommuBot")
        await interaction.response.send_message(embed=embed)

    @commands.command(name="help_osint")
    async def help_osint_prefix(self, ctx: commands.Context):
        embed = discord.Embed(
            title="🔍 Outils & Lookups OSINT Disponibles",
            description="Voici la liste des commandes de recherche :",
            color=discord.Color.from_rgb(138, 79, 255)
        )
        embed.add_field(name="🔎 Pseudo", value="`!checku <pseudo>` ou `/lookup_username`", inline=False)
        embed.add_field(name="🌐 Adresse IP", value="`!ip <ip>` ou `/lookup_ip`", inline=False)
        embed.add_field(name="👤 Profil Discord", value="`!profil <id>` ou `/lookup_discord`", inline=False)
        embed.add_field(name="📷 Instagram", value="`!igu <pseudo>` ou `/lookup_instagram`", inline=False)
        await ctx.reply(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(OsintCog(bot))
