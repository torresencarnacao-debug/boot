import discord
from discord.ext import commands
from discord import app_commands

class RPCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Gestionnaire d'erreurs pour les commandes RP."""
        if isinstance(error, app_commands.MissingPermissions):
            embed = discord.Embed(
                title="❌ Permissions insuffisantes",
                description="Vous n'avez pas les permissions requises (`Gérer les messages`) pour utiliser cette commande.",
                color=discord.Color.red()
            )
        else:
            embed = discord.Embed(
                title="❌ Erreur",
                description=f"```{str(error)}```",
                color=discord.Color.red()
            )
        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="rp_presence", description="Annonce une présence à une opération RP")
    @app_commands.describe(
        operation="Nom/titre de l'opération",
        heure="Heure de début (ex: 20h30)",
        lieu="Lieu RP (optionnel)",
        salon="Salon où envoyer (optionnel, défaut: salon actuel)"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def rp_presence(
        self,
        interaction: discord.Interaction,
        operation: str,
        heure: str,
        lieu: str = "Non précisé",
        salon: discord.TextChannel = None
    ):
        target_channel = salon or interaction.channel
        member = interaction.user

        embed = discord.Embed(
            title="🟢 PRÉSENCE CONFIRMÉE",
            color=discord.Color.from_str("#2ecc71")
        )
        embed.set_author(
            name=member.display_name,
            icon_url=member.display_avatar.url if member.display_avatar else None
        )
        embed.add_field(name="📋 Opération", value=operation, inline=False)
        embed.add_field(name="🕐 Heure de début", value=heure, inline=True)
        embed.add_field(name="📍 Lieu", value=lieu, inline=True)
        embed.set_footer(
            text=f"Annoncé par {member.display_name} • {interaction.guild.name}",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )
        embed.timestamp = discord.utils.utcnow()

        await target_channel.send(embed=embed)
        await interaction.response.send_message(
            f"✅ Présence annoncée dans {target_channel.mention} !", ephemeral=True
        )

    @app_commands.command(name="rp_absence", description="Annonce une absence à une opération RP")
    @app_commands.describe(
        operation="Nom/titre de l'opération",
        raison="Raison de l'absence (optionnel)",
        salon="Salon où envoyer (optionnel, défaut: salon actuel)"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def rp_absence(
        self,
        interaction: discord.Interaction,
        operation: str,
        raison: str = "Non précisée",
        salon: discord.TextChannel = None
    ):
        target_channel = salon or interaction.channel
        member = interaction.user

        embed = discord.Embed(
            title="🔴 ABSENCE ANNONCÉE",
            color=discord.Color.from_str("#e74c3c")
        )
        embed.set_author(
            name=member.display_name,
            icon_url=member.display_avatar.url if member.display_avatar else None
        )
        embed.add_field(name="📋 Opération", value=operation, inline=False)
        embed.add_field(name="❗ Raison", value=raison, inline=False)
        embed.set_footer(
            text=f"Annoncé par {member.display_name} • {interaction.guild.name}",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )
        embed.timestamp = discord.utils.utcnow()

        await target_channel.send(embed=embed)
        await interaction.response.send_message(
            f"✅ Absence annoncée dans {target_channel.mention} !", ephemeral=True
        )

    @app_commands.command(name="rp_message", description="Envoie un message via le bot (avec ou sans embed)")
    @app_commands.describe(
        contenu="Contenu du message",
        titre="Titre de l'embed (optionnel — si vide, envoie un message simple)",
        couleur="Couleur hex de l'embed (optionnel, ex: #5865f2)",
        mention="Mention à inclure (@role, @everyone, @here, optionnel)",
        salon="Salon cible (optionnel, défaut: salon actuel)"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def rp_message(
        self,
        interaction: discord.Interaction,
        contenu: str,
        titre: str = None,
        couleur: str = "#5865f2",
        mention: str = None,
        salon: discord.TextChannel = None
    ):
        target_channel = salon or interaction.channel
        prefix = f"{mention} " if mention else ""

        if titre:
            try:
                color_obj = discord.Color.from_str(couleur if couleur.startswith("#") else f"#{couleur}")
            except Exception:
                color_obj = discord.Color.from_str("#5865f2")
            embed = discord.Embed(title=titre, description=contenu, color=color_obj)
            embed.set_footer(
                text=interaction.guild.name,
                icon_url=interaction.guild.icon.url if interaction.guild.icon else None
            )
            embed.timestamp = discord.utils.utcnow()
            await target_channel.send(content=prefix if prefix else None, embed=embed)
        else:
            await target_channel.send(content=f"{prefix}{contenu}")

        await interaction.response.send_message(
            f"✅ Message envoyé dans {target_channel.mention} !", ephemeral=True
        )

    @app_commands.command(name="rp_annonce", description="Crée une annonce officielle d'opération RP")
    @app_commands.describe(
        operation="Nom de l'opération",
        date="Date et heure (ex: Samedi 26 Oct à 21h00)",
        description="Description de l'opération",
        mention="Mention à notifier (@everyone, @here, ou @role)",
        salon="Salon cible (optionnel, défaut: salon actuel)"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def rp_annonce(
        self,
        interaction: discord.Interaction,
        operation: str,
        date: str,
        description: str,
        mention: str = None,
        salon: discord.TextChannel = None
    ):
        target_channel = salon or interaction.channel

        embed = discord.Embed(
            title=f"📢 OPÉRATION RP — {operation.upper()}",
            description=description,
            color=discord.Color.from_str("#f39c12")
        )
        embed.add_field(name="📅 Date & Heure", value=date, inline=False)
        if interaction.guild.icon:
            embed.set_thumbnail(url=interaction.guild.icon.url)
        embed.set_footer(
            text=f"Annonce officielle • {interaction.guild.name}",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )
        embed.timestamp = discord.utils.utcnow()

        content = mention if mention else None
        await target_channel.send(content=content, embed=embed)
        await interaction.response.send_message(
            f"✅ Annonce envoyée dans {target_channel.mention} !", ephemeral=True
        )


async def setup(bot):
    await bot.add_cog(RPCog(bot))
