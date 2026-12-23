import discord
from discord.ext import commands, tasks
from discord import app_commands
import aiohttp
import database
import traceback

class FreeGamesView(discord.ui.View):
    def __init__(self, claim_url: str):
        super().__init__(timeout=None)
        self.add_item(discord.ui.Button(
            label="Obtenir le Jeu Gratuit 🚀",
            url=claim_url,
            style=discord.ButtonStyle.link,
            emoji="🎮"
        ))

class FreeGamesCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.free_games_loop.start()

    def cog_unload(self):
        self.free_games_loop.cancel()

    async def fetch_active_giveaways(self) -> list:
        """Fetch all active game giveaways from GamerPower API."""
        url = "https://www.gamerpower.com/api/giveaways?type=game"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as resp:
                    if resp.status == 200:
                        return await resp.json()
        except Exception as e:
            print(f"[Free Games] Error fetching from GamerPower API: {e}")
        return []

    def create_giveaway_embed(self, gw: dict) -> discord.Embed:
        """Create a beautiful embed for a giveaway."""
        title = gw.get("title", "Jeu Gratuit")
        description = gw.get("description", "Aucune description fournie.")
        platforms = gw.get("platforms", "N/A")
        worth = gw.get("worth", "N/A")
        end_date = gw.get("end_date", "N/A")
        image_url = gw.get("image") or gw.get("thumbnail")
        
        embed = discord.Embed(
            title=f"🎁 JEU GRATUIT : {title}",
            description=description,
            color=discord.Color.from_str("#2ecc71") # Emerald Green
        )
        
        if image_url:
            embed.set_image(url=image_url)
            
        embed.add_field(name="🎮 Plateforme(s)", value=f"`{platforms}`", inline=True)
        embed.add_field(name="💰 Valeur d'origine", value=f"~~{worth}~~ **Gratuit**", inline=True)
        embed.add_field(name="⏳ Expiration / Fin", value=f"`{end_date}`", inline=True)
        
        # Add instructions if available
        instructions = gw.get("instructions")
        if instructions:
            # Clean up raw markdown instructions
            instructions_cleaned = instructions.replace("\r\n", "\n")
            if len(instructions_cleaned) > 1024:
                instructions_cleaned = instructions_cleaned[:1020] + "..."
            embed.add_field(name="📝 Instructions pour l'obtenir", value=instructions_cleaned, inline=False)
            
        embed.set_footer(text="Offre relayée par GamerPower.com • Système d'alertes SRT", icon_url="https://www.gamerpower.com/favicon.ico")
        embed.timestamp = discord.utils.utcnow()
        return embed

    @tasks.loop(minutes=60)
    async def free_games_loop(self):
        """Periodic background task that checks for new free games."""
        # Wait until the bot is ready
        await self.bot.wait_until_ready()
        
        print("[Free Games] Running periodic checks for free giveaways...")
        giveaways = await self.fetch_active_giveaways()
        if not giveaways:
            return
            
        # GamerPower API returns giveaways sorted by date/popularity.
        # We process them to notify new ones.
        for gw in reversed(giveaways): # Process oldest first
            gw_id = gw.get("id")
            if not gw_id:
                continue
                
            # Check if already processed
            already_sent = await database.is_giveaway_sent(gw_id)
            if already_sent:
                continue
                
            # Mark as sent immediately to avoid duplicates in case of errors
            await database.mark_giveaway_sent(gw_id)
            
            # Fetch all guilds that configured a free games channel
            configured_guilds = await database.get_all_guilds_with_free_games()
            if not configured_guilds:
                continue
                
            embed = self.create_giveaway_embed(gw)
            view = FreeGamesView(gw.get("open_giveaway_url", "https://www.gamerpower.com"))
            
            for guild_info in configured_guilds:
                guild_id = guild_info["guild_id"]
                channel_id = guild_info["free_games_channel_id"]
                
                # If custom bot check: Main bot ignores if custom bot is running
                if not self.bot.is_custom:
                    import custom_bot_manager
                    if custom_bot_manager.is_custom_bot_running(guild_id):
                        continue
                else:
                    # Custom bot only handles its own target guild
                    if guild_id != self.bot.target_guild_id:
                        continue
                        
                # Send the notification
                try:
                    guild = self.bot.get_guild(guild_id)
                    if guild:
                        channel = guild.get_channel(int(channel_id))
                        if channel:
                            await channel.send(embed=embed, view=view)
                            print(f"[Free Games] Sent giveaway {gw_id} to guild {guild_id} in #{channel.name}")
                except Exception as ex:
                    print(f"[Free Games] Error sending giveaway {gw_id} to guild {guild_id}: {ex}")

    @free_games_loop.before_loop
    async def before_free_games_loop(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="test_free_games", description="Force une vérification et envoie un exemple de jeu gratuit dans le salon configuré")
    @app_commands.default_permissions(administrator=True)
    async def test_free_games(self, interaction: discord.Interaction):
        # Différer la réponse pour éviter le timeout
        await interaction.response.defer(ephemeral=True)
        
        guild_id = interaction.guild.id
        config = await database.get_guild_config(guild_id) or {}
        channel_id = config.get("free_games_channel_id")
        
        if not channel_id:
            return await interaction.followup.send("❌ **Salon d'alertes non configuré.** Veuillez d'abord choisir un salon d'alertes dans l'onglet *Jeux Gratuits* sur le Dashboard.", ephemeral=True)
            
        channel = interaction.guild.get_channel(int(channel_id))
        if not channel:
            return await interaction.followup.send("❌ **Salon introuvable.** Le salon configuré est introuvable ou le bot n'a pas la permission d'y accéder.", ephemeral=True)
            
        await interaction.followup.send("⏳ Récupération de la dernière offre en cours...", ephemeral=True)
        
        giveaways = await self.fetch_active_giveaways()
        if not giveaways:
            return await interaction.followup.send("❌ **Erreur.** Impossible de joindre l'API GamerPower ou aucune offre active trouvée.", ephemeral=True)
            
        # Get the latest one
        latest_gw = giveaways[0]
        embed = self.create_giveaway_embed(latest_gw)
        view = FreeGamesView(latest_gw.get("open_giveaway_url", "https://www.gamerpower.com"))
        
        try:
            await channel.send(content="🔔 **[TEST ALERTE JEU GRATUIT]** Une nouvelle offre de jeu gratuit a été détectée !", embed=embed, view=view)
            await interaction.followup.send(f"✅ **Succès !** L'alerte test a bien été envoyée dans {channel.mention}.", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ **Erreur d'envoi :** {e}", ephemeral=True)

async def setup(bot):
    await bot.add_cog(FreeGamesCog(bot))
