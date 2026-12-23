import discord
from discord.ext import commands
from discord import app_commands
import platform
import time

class UtilityCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.start_time = time.time()

    @app_commands.command(name="ping", description="Affiche la latence du Bot")
    async def ping(self, interaction: discord.Interaction):
        latency = round(self.bot.latency * 1000)
        embed = discord.Embed(
            title="🏓 Pong !",
            description=f"Ma latence est de **{latency}ms**.",
            color=discord.Color.brand_green()
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="invite", description="🤖 Affiche le lien d'invitation pour ajouter CommuBot à votre serveur")
    async def invite(self, interaction: discord.Interaction):
        client_id = self.bot.user.id
        invite_url = f"https://discord.com/api/oauth2/authorize?client_id={client_id}&permissions=8&scope=bot%20applications.commands"
        
        embed = discord.Embed(
            title="🤖 Inviter CommuBot sur votre serveur !",
            description=(
                "Vous souhaitez utiliser **CommuBot** sur votre propre serveur Discord ?\n\n"
                "Cliquez sur le bouton ci-dessous pour m'ajouter avec les permissions nécessaires !"
            ),
            color=discord.Color.brand_green(),
            timestamp=discord.utils.utcnow()
        )
        embed.set_thumbnail(url=self.bot.user.display_avatar.url)
        embed.set_footer(text=f"{interaction.guild.name} • CommuBot", icon_url=interaction.guild.icon.url if interaction.guild.icon else None)

        view = discord.ui.View()
        view.add_item(discord.ui.Button(
            label="➕ Ajouter CommuBot à un serveur",
            url=invite_url,
            style=discord.ButtonStyle.link
        ))

        await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="bot_info", description="Affiche des informations détaillées sur CommuBot")
    async def cmd_bot_info(self, interaction: discord.Interaction):
        uptime_seconds = int(time.time() - self.start_time)
        heures = uptime_seconds // 3600
        minutes = (uptime_seconds % 3600) // 60
        secondes = uptime_seconds % 60
        
        embed = discord.Embed(
            title="🤖 Fiche Technique de CommuBot",
            color=discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )
        embed.set_thumbnail(url=self.bot.user.display_avatar.url)
        
        embed.add_field(name="🌐 Serveurs connectés", value=f"**{len(self.bot.guilds)}** serveurs", inline=True)
        embed.add_field(name="👥 Membres surveillés", value=f"**{sum(g.member_count for g in self.bot.guilds)}** membres", inline=True)
        embed.add_field(name="⏳ Uptime / En Ligne", value=f"**{heures}h {minutes}m {secondes}s**", inline=True)
        
        embed.add_field(name="🐍 Version Python", value=f"`{platform.python_version()}`", inline=True)
        embed.add_field(name="📦 Version Discord.py", value=f"`{discord.__version__}`", inline=True)
        embed.add_field(name="💻 Système d'exploitation", value=f"`{platform.system()}`", inline=True)
        
        embed.set_footer(text="CommuBot - Panel de Contrôle Premium")
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="server_info", description="Affiche les statistiques complètes de ce serveur Discord")
    async def cmd_server_info(self, interaction: discord.Interaction):
        guild = interaction.guild
        
        # Compter les types de salons
        text_channels = len(guild.text_channels)
        voice_channels = len(guild.voice_channels)
        categories = len(guild.categories)
        
        # Compter les humains vs bots
        bots = sum(1 for m in guild.members if m.bot)
        humans = guild.member_count - bots
        
        embed = discord.Embed(
            title=f"🏰 Statistiques de {guild.name}",
            color=discord.Color.purple(),
            timestamp=discord.utils.utcnow()
        )
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
            
        embed.add_field(name="👑 Propriétaire", value=f"{guild.owner.mention} (`{guild.owner.id}`)", inline=False)
        embed.add_field(name="🆔 Identifiant (ID)", value=f"`{guild.id}`", inline=True)
        embed.add_field(name="📅 Date de création", value=guild.created_at.strftime('%d/%m/%Y à %H:%M'), inline=True)
        
        embed.add_field(name="👥 Membres", value=f"Total: **{guild.member_count}**\nHumains: **{humans}**\nRobots: **{bots}**", inline=True)
        embed.add_field(name="💬 Salons", value=f"Textuels: **{text_channels}**\nVocaux: **{voice_channels}**\nCatégories: **{categories}**", inline=True)
        embed.add_field(name="🛡️ Sécurité", value=f"Niveau verif: **{str(guild.verification_level).upper()}**\nBoosts: **{guild.premium_subscription_count}** (Niveau {guild.premium_tier})", inline=True)
        
        # Lister les rôles (max 15 pour l'affichage)
        roles = [r.mention for r in guild.roles if not r.is_default()]
        roles_count = len(roles)
        roles_list = ", ".join(roles[:15]) + (f" et {roles_count - 15} autres..." if roles_count > 15 else "")
        embed.add_field(name=f"🎭 Rôles ({roles_count})", value=roles_list if roles else "Aucun rôle", inline=False)
        
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="user_info", description="Affiche les détails de profil d'un membre")
    @app_commands.describe(membre="Le membre concerné (vide pour vous)")
    async def user_info(self, interaction: discord.Interaction, membre: discord.Member = None):
        target = membre or interaction.user
        
        roles = [r.mention for r in target.roles if not r.is_default()]
        roles_str = ", ".join(roles) if roles else "Aucun"
        
        embed = discord.Embed(
            title=f"👤 Profil de {target.name}",
            color=target.color if target.color.value != 0 else discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        
        embed.add_field(name="Pseudo", value=target.mention, inline=True)
        embed.add_field(name="Identifiant (ID)", value=f"`{target.id}`", inline=True)
        embed.add_field(name="Surnom", value=target.nick or "Aucun", inline=True)
        
        embed.add_field(name="📅 Compte créé le", value=target.created_at.strftime('%d/%m/%Y à %H:%M'), inline=True)
        embed.add_field(name="📥 Rejoint le serveur", value=target.joined_at.strftime('%d/%m/%Y à %H:%M') if target.joined_at else "Inconnu", inline=True)
        embed.add_field(name="🤖 Type", value="Robot" if target.bot else "Humain", inline=True)
        
        embed.add_field(name=f"🎭 Rôles ({len(roles)})", value=roles_str, inline=False)
        
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(UtilityCog(bot))
