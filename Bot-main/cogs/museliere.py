import discord
from discord.ext import commands, tasks
from discord import app_commands
import database
import datetime


MUZZLE_NICK = "Musolé"


def _has_secu_role(member: discord.Member, guild_config: dict) -> bool:
    """Vérifie que le membre a le rôle sécurité configuré."""
    secu_id = guild_config.get("security_role_id")
    if secu_id:
        return any(r.id == int(secu_id) for r in member.roles)
    # Fallback : cherche un rôle dont le nom contient 'secu'
    return any("secu" in r.name.lower() for r in member.roles)


class MuseliereCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.verifier_muselieres.start()

    def cog_unload(self):
        self.verifier_muselieres.cancel()

    # ------------------------------------------------------------------ #
    #  BACKGROUND TASK : expiration (1h max) + re-mute micro             #
    # ------------------------------------------------------------------ #
    @tasks.loop(minutes=1)
    async def verifier_muselieres(self):
        """Vérifie les muselières : retire automatiquement celles de plus d'une heure."""
        for guild in self.bot.guilds:
            muselieres = await database.get_all_muselieres(guild.id)
            now_utc = datetime.datetime.now(datetime.timezone.utc)
            for entry in muselieres:
                ts_str = entry.get("timestamp")
                is_expired = False
                if ts_str:
                    try:
                        ts_date = datetime.datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
                        if (now_utc - ts_date).total_seconds() >= 3600:
                            is_expired = True
                    except Exception:
                        pass
                
                user_id = entry["user_id"]
                member = guild.get_member(user_id)
                
                if is_expired:
                    # Expiration automatique après 1 heure
                    await database.remove_museliere(user_id, guild.id)
                    if member:
                        if member.voice and member.voice.channel:
                            try:
                                await member.edit(mute=False, reason="Muselière expirée (limite 1 heure)")
                            except Exception:
                                pass
                        original_nick = entry.get("original_nick")
                        try:
                            await member.edit(nick=original_nick, reason="Muselière expirée (limite 1 heure)")
                        except Exception:
                            pass
                        try:
                            dm_embed = discord.Embed(
                                title="🔊 Muselière expirée",
                                description=f"Votre muselière sur le serveur **{guild.name}** a expiré après 1 heure.",
                                color=discord.Color.green(),
                                timestamp=discord.utils.utcnow()
                            )
                            await member.send(embed=dm_embed)
                        except Exception:
                            pass
                        guild_config = await database.get_guild_config(guild.id) or {}
                        await _log_museliere(guild, guild_config, "Muselière expirée (1h)", member, guild.me, "Expiration automatique (durée max : 1 heure)", color=discord.Color.green())
                else:
                    if member and member.voice:  # Si toujours muselé et en vocal
                        try:
                            await member.edit(mute=True, reason="Renouvellement muselière micro")
                        except Exception as e:
                            print(f"[Muselière] Impossible de re-mute micro {member}: {e}")

    @verifier_muselieres.before_loop
    async def before_verifier(self):
        await self.bot.wait_until_ready()

    # ------------------------------------------------------------------ #
    #  LISTENER : mute micro dès qu'il rejoint un vocal                   #
    # ------------------------------------------------------------------ #
    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(member.guild.id):
                return
        """Dès qu'un membre muselé rejoint un salon vocal, on mute son micro."""
        # Il vient de rejoindre un salon vocal
        if after.channel and not before.channel:
            entry = await database.get_museliere(member.id, member.guild.id)
            if entry:
                try:
                    await member.edit(mute=True, reason="Muselière active – mute micro automatique")
                except Exception as e:
                    print(f"[Muselière] Impossible de mute micro à l'entrée vocale : {e}")

        # Il change de salon vocal
        elif after.channel and before.channel and after.channel != before.channel:
            entry = await database.get_museliere(member.id, member.guild.id)
            if entry:
                try:
                    await member.edit(mute=True, reason="Muselière active – mute micro automatique")
                except Exception as e:
                    print(f"[Muselière] Impossible de mute micro au changement vocal : {e}")

        # Quelqu'un essaie de démute un membre muselé
        if before.channel and after.channel:
            if before.mute and not after.mute:
                entry = await database.get_museliere(member.id, member.guild.id)
                if entry:
                    try:
                        await member.edit(mute=True, reason="Muselière active – remise en place du mute micro")
                    except Exception as e:
                        print(f"[Muselière] Impossible de remettre le mute micro : {e}")

    # ------------------------------------------------------------------ #
    #  LISTENER : re-applique le surnom si quelqu'un le change            #
    # ------------------------------------------------------------------ #
    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(after.guild.id):
                return
        """Remet le surnom Musolé si quelqu'un le change pendant une muselière."""
        if before.display_name != after.display_name and after.display_name != MUZZLE_NICK:
            entry = await database.get_museliere(after.id, after.guild.id)
            if entry:
                try:
                    await after.edit(nick=MUZZLE_NICK, reason="Muselière active – surnom forcé")
                except Exception:
                    pass

    # ------------------------------------------------------------------ #
    #  COMMANDE /museliere                                                #
    # ------------------------------------------------------------------ #
    @app_commands.command(name="museliere", description="🔇 Pose une muselière à un membre (mute micro + renommage)")
    @app_commands.describe(membre="Le membre à muselé", raison="Raison de la muselière (optionnel)")
    async def museliere(self, interaction: discord.Interaction, membre: discord.Member, raison: str = "Aucune raison fournie"):
        guild_config = await database.get_guild_config(interaction.guild.id) or {}

        # Vérification rôle secu
        if not _has_secu_role(interaction.user, guild_config):
            return await interaction.response.send_message(
                "❌ Seuls les membres ayant le **rôle Sécurité** peuvent poser une muselière.",
                ephemeral=True
            )

        if membre.id == interaction.user.id:
            return await interaction.response.send_message("❌ Vous ne pouvez pas vous muselé vous-même.", ephemeral=True)

        if membre.bot:
            return await interaction.response.send_message("❌ Impossible de muselé un bot.", ephemeral=True)

        existing = await database.get_museliere(membre.id, interaction.guild.id)
        if existing:
            return await interaction.response.send_message(
                f"⚠️ {membre.mention} est **déjà muselé**. Utilisez `/demuseliere` pour retirer la muselière.",
                ephemeral=True
            )

        await interaction.response.defer()

        original_nick = membre.nick
        await database.set_museliere(membre.id, interaction.guild.id, original_nick, interaction.user.id)

        # 1. Mute micro si dans un vocal
        if membre.voice and membre.voice.channel:
            try:
                await membre.edit(mute=True, reason=f"Muselière par {interaction.user.name}: {raison}")
            except discord.Forbidden:
                pass  # Pas dans un vocal ou pas la permission — le listener s'en chargera

        # 2. Renommer le membre
        try:
            await membre.edit(nick=MUZZLE_NICK, reason=f"Muselière par {interaction.user.name}")
        except discord.Forbidden:
            pass  # Proprio du serveur ou rôle trop haut — pas critique

        # 3. MP au membre
        try:
            dm_embed = discord.Embed(
                title="🔇 Muselière appliquée",
                description=f"Une muselière vous a été posée sur le serveur **{interaction.guild.name}**.",
                color=discord.Color.dark_red(),
                timestamp=discord.utils.utcnow()
            )
            dm_embed.add_field(name="Raison", value=raison, inline=False)
            dm_embed.add_field(name="Appliqué par", value=interaction.user.name, inline=True)
            dm_embed.add_field(name="Effet", value="Micro coupé dès que vous rejoignez un vocal + surnom modifié", inline=False)
            dm_embed.set_footer(text="Seul un membre de la sécurité peut retirer votre muselière.")
            await membre.send(embed=dm_embed)
        except Exception:
            pass

        # 4. Réponse publique
        status_vocal = "🔇 Micro coupé immédiatement" if (membre.voice and membre.voice.channel) else "⏳ Micro sera coupé dès qu'il rejoindra un vocal"
        embed = discord.Embed(
            title="🔇 Muselière posée",
            description=f"{membre.mention} a reçu une **muselière**. Son micro sera coupé à chaque entrée vocale.",
            color=discord.Color.dark_red(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="Raison", value=raison, inline=False)
        embed.add_field(name="Appliqué par", value=interaction.user.mention, inline=True)
        embed.add_field(name="Statut vocal", value=status_vocal, inline=True)
        embed.set_footer(text="Utilisez /demuseliere pour retirer la muselière.")
        await interaction.followup.send(embed=embed)

        await _log_museliere(interaction.guild, guild_config, "Muselière posée", membre, interaction.user, raison)

    # ------------------------------------------------------------------ #
    #  COMMANDE /demuseliere                                              #
    # ------------------------------------------------------------------ #
    @app_commands.command(name="demuseliere", description="🔊 Retire la muselière d'un membre")
    @app_commands.describe(membre="Le membre à libérer")
    async def demuseliere(self, interaction: discord.Interaction, membre: discord.Member):
        guild_config = await database.get_guild_config(interaction.guild.id) or {}

        if not _has_secu_role(interaction.user, guild_config):
            return await interaction.response.send_message(
                "❌ Seuls les membres ayant le **rôle Sécurité** peuvent retirer une muselière.",
                ephemeral=True
            )

        entry = await database.get_museliere(membre.id, interaction.guild.id)
        if not entry:
            return await interaction.response.send_message(
                f"❌ {membre.mention} n'a pas de muselière active.",
                ephemeral=True
            )

        await interaction.response.defer()

        # Supprimer de la BDD EN PREMIER pour que le listener ne re-mute pas
        await database.remove_museliere(membre.id, interaction.guild.id)

        # 1. Démute micro si dans un vocal
        if membre.voice and membre.voice.channel:
            try:
                await membre.edit(mute=False, reason=f"Muselière retirée par {interaction.user.name}")
            except Exception:
                pass

        # 2. Remettre l'ancien surnom
        original_nick = entry.get("original_nick")
        try:
            await membre.edit(nick=original_nick, reason=f"Muselière retirée par {interaction.user.name}")
        except discord.Forbidden:
            pass

        # 3. MP au membre
        try:
            dm_embed = discord.Embed(
                title="🔊 Muselière retirée",
                description=f"Votre muselière sur le serveur **{interaction.guild.name}** a été retirée. Votre micro est de nouveau libre.",
                color=discord.Color.green(),
                timestamp=discord.utils.utcnow()
            )
            dm_embed.add_field(name="Retiré par", value=interaction.user.name, inline=True)
            await membre.send(embed=dm_embed)
        except Exception:
            pass

        # 4. Réponse publique
        embed = discord.Embed(
            title="🔊 Muselière retirée",
            description=f"La muselière de {membre.mention} a été **retirée**. Son micro est de nouveau libre.",
            color=discord.Color.green(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="Retiré par", value=interaction.user.mention, inline=True)
        if original_nick:
            embed.add_field(name="Surnom restauré", value=original_nick, inline=True)
        await interaction.followup.send(embed=embed)

        await _log_museliere(interaction.guild, guild_config, "Muselière retirée", membre, interaction.user, "Retrait manuel", color=discord.Color.green())


# ------------------------------------------------------------------ #
#  HELPER LOG                                                         #
# ------------------------------------------------------------------ #
async def _log_museliere(guild: discord.Guild, config: dict, action: str, target: discord.Member,
                          moderator: discord.Member, reason: str, color=discord.Color.dark_red()):
    log_channel_id = config.get("log_admin_channel_id") or config.get("log_channel_id")
    if not log_channel_id or config.get("log_mod_warn_timeout", 1) != 1:
        return
    try:
        log_channel = guild.get_channel(int(log_channel_id))
        if log_channel:
            embed = discord.Embed(
                title=f"🔇 {action}",
                color=color,
                timestamp=discord.utils.utcnow()
            )
            embed.add_field(name="Membre ciblé", value=f"{target.mention} (`{target.id}`)", inline=True)
            embed.add_field(name="Modérateur", value=moderator.mention, inline=True)
            embed.add_field(name="Raison", value=reason, inline=False)
            await log_channel.send(embed=embed)
    except Exception as e:
        print(f"[Muselière Log] Erreur: {e}")


async def setup(bot: commands.Bot):
    await bot.add_cog(MuseliereCog(bot))
