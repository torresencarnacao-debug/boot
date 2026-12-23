import discord
from discord.ext import commands
from discord import app_commands

class ChannelsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Gestionnaire d'erreurs global pour les slash commands de ce cog."""
        if isinstance(error, app_commands.MissingPermissions):
            missing = ", ".join(f"`{p}`" for p in error.missing_permissions)
            embed = discord.Embed(
                title="❌ Permissions insuffisantes",
                description=f"Vous n'avez pas les permissions requises pour utiliser cette commande.\n**Permissions manquantes :** {missing}",
                color=discord.Color.red()
            )
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
        elif isinstance(error, app_commands.BotMissingPermissions):
            missing = ", ".join(f"`{p}`" for p in error.missing_permissions)
            embed = discord.Embed(
                title="❌ Permissions du bot insuffisantes",
                description=f"Le bot n'a pas les permissions nécessaires pour exécuter cette action.\n**Permissions manquantes :** {missing}",
                color=discord.Color.orange()
            )
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
        else:
            embed = discord.Embed(
                title="❌ Une erreur est survenue",
                description=f"```{str(error)}```",
                color=discord.Color.red()
            )
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="lock", description="Verrouille un salon pour empêcher les membres d'y écrire")
    @app_commands.describe(salon="Le salon à verrouiller (Laisse vide pour le salon actuel)")
    @app_commands.default_permissions(manage_channels=True)
    async def lock_channel(self, interaction: discord.Interaction, salon: discord.TextChannel = None):
        target_channel = salon or interaction.channel
        everyone_role = interaction.guild.default_role
        try:
            await target_channel.set_permissions(everyone_role, send_messages=False, reason=f"Verrouillé par {interaction.user.name}")
        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ Permissions insuffisantes",
                description="Le bot n'a pas la permission `Gérer les salons` pour verrouiller ce salon.",
                color=discord.Color.orange()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        except Exception as e:
            embed = discord.Embed(
                title="❌ Erreur",
                description=f"Une erreur est survenue : `{e}`",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        embed = discord.Embed(
            title="🔒 Salon Verrouillé",
            description=f"Le salon {target_channel.mention} a été verrouillé. Les membres ne peuvent plus y écrire.",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="unlock", description="Déverrouille un salon pour permettre aux membres d'y écrire")
    @app_commands.describe(salon="Le salon à déverrouiller (Laisse vide pour le salon actuel)")
    @app_commands.default_permissions(manage_channels=True)
    async def unlock_channel(self, interaction: discord.Interaction, salon: discord.TextChannel = None):
        target_channel = salon or interaction.channel
        everyone_role = interaction.guild.default_role
        try:
            await target_channel.set_permissions(everyone_role, send_messages=None, reason=f"Déverrouillé par {interaction.user.name}")
        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ Permissions insuffisantes",
                description="Le bot n'a pas la permission `Gérer les salons` pour déverrouiller ce salon.",
                color=discord.Color.orange()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        except Exception as e:
            embed = discord.Embed(
                title="❌ Erreur",
                description=f"Une erreur est survenue : `{e}`",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        embed = discord.Embed(
            title="🔓 Salon Déverrouillé",
            description=f"Le salon {target_channel.mention} a été déverrouillé. Les membres peuvent de nouveau y écrire.",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(ChannelsCog(bot))
