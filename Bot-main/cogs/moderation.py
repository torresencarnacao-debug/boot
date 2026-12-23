import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite
import asyncio
import re
import time
import datetime

import database

class ModerationCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Regex pour les liens
        self.url_regex = re.compile(r"(https?://\S+)|(www\.\S+)", re.IGNORECASE)
        # Tracker de spam : (user_id, guild_id) -> [timestamps]
        self.spam_tracker = {}
        # Verrou par utilisateur pour éviter les warns en double
        self._warn_locks: dict[tuple, asyncio.Lock] = {}

    async def log_moderation_action(self, guild: discord.Guild, action_type: str, target: discord.User, moderator: discord.Member, reason: str, color=discord.Color.orange()):
        config = await database.get_guild_config(guild.id) or {}
        log_channel_id = config.get("log_admin_channel_id") or config.get("log_channel_id")
        log_enabled = config.get("log_mod_warn_timeout", 1)
        
        if log_channel_id and log_enabled == 1:
            try:
                log_channel = guild.get_channel(int(log_channel_id))
                if log_channel:
                    embed = discord.Embed(
                        title=f"🛡️ Action de Modération : {action_type}",
                        color=color,
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(name="Membre ciblé", value=f"{target.mention} (`{target.id}`)", inline=True)
                    embed.add_field(name="Modérateur", value=f"{moderator.mention}", inline=True)
                    embed.add_field(name="Raison", value=reason, inline=False)
                    await log_channel.send(embed=embed)
            except Exception as e:
                print(f"[Mod Logs] Erreur d'envoi du log: {e}")

    def _get_warn_lock(self, user_id: int, guild_id: int) -> asyncio.Lock:
        """Renvoie (ou crée) le verrou pour cet utilisateur/serveur."""
        key = (user_id, guild_id)
        if key not in self._warn_locks:
            self._warn_locks[key] = asyncio.Lock()
        return self._warn_locks[key]

    async def _add_warn(self, user_id: int, guild_id: int, moderator_id: int, reason: str) -> int:
        """
        Insère un warn et retourne le nouveau total.
        Utilise un verrou pour éviter les doublons en cas d'appels simultanés.
        Si le total atteint 3, réinitialise les warns et renvoie 3.
        """
        lock = self._get_warn_lock(user_id, guild_id)
        async with lock:
            async with aiosqlite.connect(database.DB_PATH) as db:
                await db.execute(
                    "INSERT INTO warnings (user_id, guild_id, moderator_id, reason) VALUES (?, ?, ?, ?)",
                    (user_id, guild_id, moderator_id, reason)
                )
                await db.commit()
                async with db.execute(
                    "SELECT COUNT(*) FROM warnings WHERE user_id = ? AND guild_id = ?",
                    (user_id, guild_id)
                ) as cursor:
                    count = (await cursor.fetchone())[0]

                if count >= 3:
                    # Reset immédiat pour que le prochain warn reparte de 0
                    await db.execute(
                        "DELETE FROM warnings WHERE user_id = ? AND guild_id = ?",
                        (user_id, guild_id)
                    )
                    await db.commit()
                    return 3  # On signale que c'était le 3ème

                return count

    async def apply_automod_action(self, message: discord.Message, config: dict, reason: str):
        # 1. Supprimer le message
        try:
            await message.delete()
        except discord.NotFound:
            pass
        except Exception as e:
            print(f"[Auto-Mod] Impossible de supprimer le message: {e}")
            
        action = config.get("automod_action", "delete")
        author = message.author
        guild = message.guild
        
        if action == "warn_delete":
            count = await self._add_warn(author.id, guild.id, guild.me.id, f"Auto-Mod : {reason}")

            # MP au membre
            try:
                dm_embed = discord.Embed(
                    title="⚠️ Avertissement Automatique (Warn)",
                    description=f"Vous avez reçu un avertissement automatique sur le serveur **{guild.name}**.",
                    color=discord.Color.orange(),
                    timestamp=discord.utils.utcnow()
                )
                dm_embed.add_field(name="Raison", value=f"Filtre de sécurité - {reason}", inline=False)
                dm_embed.add_field(name="Avertissements", value=f"**{count}/3**", inline=True)
                if count >= 3:
                    dm_embed.add_field(name="Sanction", value="Limite de 3 avertissements atteinte → timeout 1h. Compteur réinitialisé.", inline=False)
                dm_embed.set_footer(text=f"Bot : {self.bot.user.name}")
                await author.send(embed=dm_embed)
            except Exception as dm_err:
                print(f"[Auto-Mod Warn] Impossible d'envoyer un MP à {author.name}: {dm_err}")

            await message.channel.send(
                f"🚫 {author.mention} a été **averti** par le filtre de sécurité. (Raison: {reason}) [Warn {count}/3]",
                delete_after=6
            )
            await self.log_moderation_action(guild, "Avertissement (Auto-Mod)", author, guild.me, f"{reason} [Warn {count}/3]", color=discord.Color.yellow())

            if count >= 3:
                try:
                    duration = datetime.timedelta(hours=1)
                    await author.timeout(duration, reason="Cumul de 3 avertissements (Auto-Mod)")
                    await message.channel.send(f"🚨 {author.mention} a été temporairement exclu (timeout 1h) pour cumul de 3 avertissements. Compteur réinitialisé.")
                    await self.log_moderation_action(guild, "Exclusion Automatique (3 Warns)", author, guild.me, "Exclusion 1h suite à 3 avertissements Auto-Mod", color=discord.Color.red())
                except Exception:
                    pass

        elif action == "mute_delete":
            try:
                # Mute pendant 10 minutes
                duration = datetime.timedelta(minutes=10)
                await author.timeout(duration, reason=f"Auto-Mod: {reason}")
                await message.channel.send(
                    f"🔇 {author.mention} a été **rendu muet** (Timeout 10m) par la sécurité. (Raison: {reason})", 
                    delete_after=6
                )
                await self.log_moderation_action(guild, "Mute 10m (Auto-Mod)", author, guild.me, reason, color=discord.Color.red())
            except Exception as e:
                await message.channel.send(f"🚫 {author.mention}, le spam/langage est interdit ici !", delete_after=6)
        else:
            # Simple delete
            await message.channel.send(f"🚫 {author.mention}, votre message a été supprimé ({reason}).", delete_after=5)

    # --- COMMANDES ESSENTIELLES DE MODÉRATION ---

    @app_commands.command(name="clear", description="Supprime un nombre défini de messages dans le salon")
    @app_commands.describe(nombre="Nombre de messages à supprimer (max 100)", membre="Filtrer par membre spécifique (optionnel)", mot_cle="Filtrer par mot-clé (optionnel)")
    @app_commands.default_permissions(manage_messages=True)
    async def clear(self, interaction: discord.Interaction, nombre: int, membre: discord.Member = None, mot_cle: str = None):
        if nombre < 1 or nombre > 100:
            return await interaction.response.send_message("❌ Le nombre doit être compris entre 1 et 100.", ephemeral=True)
            
        await interaction.response.defer(ephemeral=True)
        channel = interaction.channel
        
        # Filtre de suppression
        def check(m):
            if membre and m.author.id != membre.id:
                return False
            if mot_cle and mot_cle.lower() not in m.content.lower():
                return False
            return True
            
        try:
            deleted = await channel.purge(limit=nombre, check=check)
            count = len(deleted)
            
            filter_desc = ""
            if membre:
                filter_desc += f" de {membre.mention}"
            if mot_cle:
                filter_desc += f" contenant '{mot_cle}'"
                
            await interaction.followup.send(f"✅ **{count}** message(s){filter_desc} ont été supprimés avec succès.", ephemeral=True)
            
            # Envoyer aux logs
            config = await database.get_guild_config(interaction.guild.id) or {}
            log_channel_id = config.get("log_admin_channel_id") or config.get("log_channel_id")
            log_enabled = config.get("log_msg_delete", 1)
            
            if log_channel_id and log_enabled == 1:
                log_channel = interaction.guild.get_channel(int(log_channel_id))
                if log_channel:
                    embed = discord.Embed(
                        title="🧹 Nettoyage de Salon (Clear)",
                        color=discord.Color.brand_green(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(name="Modérateur", value=interaction.user.mention, inline=True)
                    embed.add_field(name="Salon", value=channel.mention, inline=True)
                    embed.add_field(name="Messages supprimés", value=str(count), inline=True)
                    if membre or mot_cle:
                        embed.add_field(name="Filtres appliqués", value=f"Membre: {membre.mention if membre else 'Aucun'}\nMot-clé: {mot_cle or 'Aucun'}", inline=False)
                    await log_channel.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"❌ Erreur lors de la suppression: {e}", ephemeral=True)

    @app_commands.command(name="kick", description="Expulse un membre du serveur")
    @app_commands.describe(membre="Le membre à expulser", raison="La raison de l'expulsion")
    @app_commands.default_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, membre: discord.Member, raison: str = "Aucune raison fournie"):
        if membre.id == interaction.user.id:
            return await interaction.response.send_message("❌ Vous ne pouvez pas vous expulser vous-même.", ephemeral=True)
        if membre.top_role >= interaction.user.top_role:
            return await interaction.response.send_message("❌ Vous ne pouvez pas expulser un membre ayant un rôle supérieur ou égal au vôtre.", ephemeral=True)
            
        try:
            try:
                embed_mp = discord.Embed(
                    title=f"Expulsion de {interaction.guild.name}",
                    description=f"Vous avez été expulsé du serveur **{interaction.guild.name}**.\n**Raison** : {raison}",
                    color=discord.Color.red()
                )
                await membre.send(embed=embed_mp)
            except Exception:
                pass
                
            await membre.kick(reason=f"Expulsé par {interaction.user.name}: {raison}")
            
            embed = discord.Embed(
                title="👢 Expulsion",
                description=f"{membre.mention} a été expulsé avec succès du serveur.\n**Raison** : {raison}",
                color=discord.Color.orange()
            )
            await interaction.response.send_message(embed=embed)
            await self.log_moderation_action(interaction.guild, "Expulsion", membre, interaction.user, raison, color=discord.Color.red())
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible d'expulser ce membre : {e}", ephemeral=True)

    @app_commands.command(name="ban", description="Bannit un membre du serveur")
    @app_commands.describe(membre="Le membre à bannir", raison="La raison du bannissement")
    @app_commands.default_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, membre: discord.Member, raison: str = "Aucune raison fournie"):
        if membre.id == interaction.user.id:
            return await interaction.response.send_message("❌ Vous ne pouvez pas vous bannir vous-même.", ephemeral=True)
        if membre.top_role >= interaction.user.top_role:
            return await interaction.response.send_message("❌ Vous ne pouvez pas bannir un membre ayant un rôle supérieur ou égal au vôtre.", ephemeral=True)
            
        try:
            try:
                embed_mp = discord.Embed(
                    title=f"Bannissement de {interaction.guild.name}",
                    description=f"Vous avez été banni du serveur **{interaction.guild.name}**.\n**Raison** : {raison}",
                    color=discord.Color.red()
                )
                await membre.send(embed=embed_mp)
            except Exception:
                pass
                
            await membre.ban(reason=f"Banni par {interaction.user.name}: {raison}")
            
            embed = discord.Embed(
                title="🔨 Bannissement",
                description=f"{membre.mention} a été banni définitivement du serveur.\n**Raison** : {raison}",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed)
            await self.log_moderation_action(interaction.guild, "Bannissement", membre, interaction.user, raison, color=discord.Color.dark_red())
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible de bannir ce membre : {e}", ephemeral=True)

    @app_commands.command(name="unban", description="Révoque le bannissement d'un membre")
    @app_commands.describe(membre_id="L'identifiant Discord (ID) du membre à débannir", raison="La raison du débannissement")
    @app_commands.default_permissions(ban_members=True)
    async def unban(self, interaction: discord.Interaction, membre_id: str, raison: str = "Aucune raison fournie"):
        try:
            user_id = int(membre_id)
        except ValueError:
            return await interaction.response.send_message("❌ Identifiant (ID) invalide. Il doit s'agir d'une suite de chiffres.", ephemeral=True)
            
        try:
            user = await self.bot.fetch_user(user_id)
            await interaction.guild.unban(user, reason=f"Débanni par {interaction.user.name}: {raison}")
            
            embed = discord.Embed(
                title="🔓 Débannissement",
                description=f"{user.mention} (`{user.id}`) a été débanni du serveur.\n**Raison** : {raison}",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
            await self.log_moderation_action(interaction.guild, "Débannissement", user, interaction.user, raison, color=discord.Color.green())
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible de révoquer le bannissement pour cet ID : {e}", ephemeral=True)

    @app_commands.command(name="timeout", description="Rend un membre muet temporairement (Timeout)")
    @app_commands.describe(membre="Le membre à muter", minutes="Durée en minutes", raison="La raison de la sanction")
    @app_commands.default_permissions(moderate_members=True)
    async def timeout(self, interaction: discord.Interaction, membre: discord.Member, minutes: int, raison: str = "Aucune raison fournie"):
        if membre.id == interaction.user.id:
            return await interaction.response.send_message("❌ Vous ne pouvez pas vous muter vous-même.", ephemeral=True)
        if membre.top_role >= interaction.user.top_role:
            return await interaction.response.send_message("❌ Vous ne pouvez pas muter un membre ayant un rôle supérieur ou égal au vôtre.", ephemeral=True)
        if minutes < 1 or minutes > 40320:
            return await interaction.response.send_message("❌ La durée doit être comprise entre 1 et 40320 minutes (28 jours).", ephemeral=True)
            
        try:
            duration = datetime.timedelta(minutes=minutes)
            await membre.timeout(duration, reason=f"Timeout par {interaction.user.name}: {raison}")
            
            embed = discord.Embed(
                title="🔇 Timeout (Mute)",
                description=f"{membre.mention} a été rendu muet pour **{minutes} minutes**.\n**Raison** : {raison}",
                color=discord.Color.orange()
            )
            await interaction.response.send_message(embed=embed)
            await self.log_moderation_action(interaction.guild, f"Timeout ({minutes}m)", membre, interaction.user, raison, color=discord.Color.orange())
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible de muter ce membre : {e}", ephemeral=True)

    @app_commands.command(name="untimeout", description="Retire le timeout d'un membre")
    @app_commands.describe(membre="Le membre à unmute")
    @app_commands.default_permissions(moderate_members=True)
    async def untimeout(self, interaction: discord.Interaction, membre: discord.Member):
        try:
            await membre.timeout(None, reason=f"Timeout retiré par {interaction.user.name}")
            
            embed = discord.Embed(
                title="🔊 Unmute",
                description=f"Le timeout de {membre.mention} a été révoqué. Le membre peut de nouveau parler.",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
            await self.log_moderation_action(interaction.guild, "Fin de Timeout", membre, interaction.user, "Timeout retiré manuellement", color=discord.Color.green())
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible de retirer le timeout : {e}", ephemeral=True)

    @app_commands.command(name="warn", description="Avertir un membre du serveur")
    @app_commands.describe(membre="Le membre à avertir", raison="La raison de l'avertissement")
    @app_commands.default_permissions(moderate_members=True)
    async def warn(self, interaction: discord.Interaction, membre: discord.Member, raison: str):
        if membre.bot:
            return await interaction.response.send_message("Vous ne pouvez pas avertir un bot.", ephemeral=True)

        await interaction.response.defer()

        count = await self._add_warn(membre.id, interaction.guild.id, interaction.user.id, raison)

        # MP au membre
        try:
            dm_embed = discord.Embed(
                title="⚠️ Avertissement Reçu (Warn)",
                description=f"Vous avez reçu un avertissement sur le serveur **{interaction.guild.name}**.",
                color=discord.Color.orange(),
                timestamp=discord.utils.utcnow()
            )
            dm_embed.add_field(name="Raison", value=raison, inline=False)
            dm_embed.add_field(name="Avertisseur", value=interaction.user.name, inline=True)
            dm_embed.add_field(name="Avertissements", value=f"**{count}/3**", inline=True)
            if count >= 3:
                dm_embed.add_field(name="Sanction", value="Limite de 3 avertissements atteinte → timeout 1h. Compteur réinitialisé.", inline=False)
            dm_embed.set_footer(text=f"Bot : {self.bot.user.name}")
            await membre.send(embed=dm_embed)
        except Exception as dm_err:
            print(f"[Warn Command] Impossible d'envoyer un MP à {membre.name}: {dm_err}")

        embed = discord.Embed(
            title="⚠️ Avertissement",
            description=f"{membre.mention} a été averti par {interaction.user.mention}.\n**Raison** : {raison}\n*C'est son avertissement **{count}/3**.*",
            color=discord.Color.orange()
        )
        await interaction.followup.send(embed=embed)
        await self.log_moderation_action(interaction.guild, "Avertissement Manuel", membre, interaction.user, raison)

        if count >= 3:
            try:
                duration = datetime.timedelta(hours=1)
                await membre.timeout(duration, reason="Cumul de 3 avertissements")
                await interaction.followup.send(f"🚨 {membre.mention} a été temporairement exclu (timeout 1h) pour cumul de 3 avertissements. Compteur réinitialisé.")
                await self.log_moderation_action(interaction.guild, "Exclusion Automatique (3 Warns)", membre, interaction.guild.me, "Exclusion 1h suite à 3 avertissements", color=discord.Color.red())
            except Exception:
                pass


    @app_commands.command(name="warnings", description="Affiche la liste des avertissements d'un membre")
    @app_commands.describe(membre="Le membre concerné")
    @app_commands.default_permissions(moderate_members=True)
    async def warnings(self, interaction: discord.Interaction, membre: discord.Member):
        async with aiosqlite.connect(database.DB_PATH) as db:
            async with db.execute("SELECT id, reason, timestamp, moderator_id FROM warnings WHERE user_id = ? AND guild_id = ? ORDER BY timestamp DESC", (membre.id, interaction.guild.id)) as cursor:
                rows = await cursor.fetchall()
                
        if not rows:
            return await interaction.response.send_message(f"✅ {membre.mention} n'a aucun avertissement enregistré.", ephemeral=True)
            
        embed = discord.Embed(
            title=f"⚠️ Avertissements de {membre.name}",
            description=f"Total : **{len(rows)} avertissement(s)**.",
            color=discord.Color.orange()
        )
        embed.set_thumbnail(url=membre.display_avatar.url if membre.avatar else membre.default_avatar.url)
        
        for index, row in enumerate(rows, 1):
            warn_id, reason, timestamp, mod_id = row
            moderator = interaction.guild.get_member(mod_id)
            mod_mention = moderator.mention if moderator else f"ID: {mod_id}"
            
            embed.add_field(
                name=f"#{index} - Warn ID: {warn_id}",
                value=f"📅 **Date** : {timestamp}\n🛡️ **Par** : {mod_mention}\n💬 **Raison** : {reason}",
                inline=False
            )
            
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="clear_warns", description="Supprime tous les avertissements d'un membre")
    @app_commands.describe(membre="Le membre concerné")
    @app_commands.default_permissions(moderate_members=True)
    async def clear_warns(self, interaction: discord.Interaction, membre: discord.Member):
        async with aiosqlite.connect(database.DB_PATH) as db:
            async with db.execute("SELECT COUNT(*) FROM warnings WHERE user_id = ? AND guild_id = ?", (membre.id, interaction.guild.id)) as cursor:
                count = (await cursor.fetchone())[0]
                
            if count == 0:
                return await interaction.response.send_message(f"❌ {membre.mention} n'a aucun avertissement à supprimer.", ephemeral=True)
                
            await db.execute("DELETE FROM warnings WHERE user_id = ? AND guild_id = ?", (membre.id, interaction.guild.id))
            await db.commit()
            
        embed = discord.Embed(
            title="🧹 Avertissements effacés",
            description=f"Tous les avertissements (**{count}**) de {membre.mention} ont été supprimés de la base de données.",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)
        await self.log_moderation_action(interaction.guild, "Warns Effacés", membre, interaction.user, f"Effacement complet des {count} avertissements", color=discord.Color.green())

    # --- AUTOMOD & LISTENERS ---

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(message.guild.id):
                return
            
        config = await database.get_guild_config(message.guild.id) or {}
        
        # 0. SALON PIÈGE ANTI-TOKEN / ANTI-ALL
        if config.get("security_trap_enabled") == 1:
            trap_channel_id = config.get("security_trap_channel_id")
            if trap_channel_id and message.channel.id == int(trap_channel_id):
                from cogs.museliere import _has_secu_role
                secu_authorized = _has_secu_role(message.author, config)
                
                whitelist_raw = config.get("security_whitelist", "")
                whitelist_ids = [w.strip() for w in whitelist_raw.replace("\n", ",").split(",") if w.strip()]
                if str(message.author.id) in whitelist_ids:
                    secu_authorized = True
                    
                if not secu_authorized:
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    
                    try:
                        dm_embed = discord.Embed(
                            title="🚨 Expulsion du serveur",
                            description=f"Vous avez été **expulsé** du serveur **{message.guild.name}** pour avoir écrit dans le salon piège de sécurité.",
                            color=discord.Color.dark_red(),
                            timestamp=discord.utils.utcnow()
                        )
                        await message.author.send(embed=dm_embed)
                    except Exception:
                        pass

                    try:
                        await message.author.kick(reason="Sécurité Anti-Token / Anti-All : Message envoyé dans le salon piège")
                        print(f"[Trap Channel] {message.author} a été expulsé du serveur {message.guild.name}")
                    except Exception as k_err:
                        print(f"[Trap Channel] Impossible d'expulser {message.author}: {k_err}")
                        
                    await self.log_moderation_action(
                        message.guild,
                        "Kick Automatique (Salon Piège)",
                        message.author,
                        message.guild.me,
                        "Message envoyé dans le salon piège de sécurité anti-token",
                        color=discord.Color.dark_red()
                    )
                    return

        # Ne pas filtrer les administrateurs et modérateurs pour l'auto-mod classique
        if message.author.guild_permissions.manage_messages:
            return

        now = time.time()
        
        # 1. PROTECTION ANTI-SPAM
        if config.get("automod_spam_enabled") == 1:
            limit = config.get("automod_spam_limit", 5)
            seconds = config.get("automod_spam_seconds", 3)
            
            key = (message.author.id, message.guild.id)
            if key not in self.spam_tracker:
                self.spam_tracker[key] = []
            self.spam_tracker[key].append(now)
            self.spam_tracker[key] = [t for t in self.spam_tracker[key] if now - t <= seconds]
            
            if len(self.spam_tracker[key]) >= limit:
                self.spam_tracker[key] = []
                return await self.apply_automod_action(message, config, "Spam / Envoi de messages trop rapides")

        # 2. PROTECTION ANTI-LIENS
        if config.get("automod_anti_link") == 1:
            if self.url_regex.search(message.content):
                whitelist_raw = config.get("automod_anti_link_whitelist", "")
                whitelist = [w.strip().lower() for w in whitelist_raw.split(",") if w.strip()]
                is_whitelisted = str(message.channel.id) in whitelist or message.channel.name.lower() in whitelist
                
                if not is_whitelisted:
                    return await self.apply_automod_action(message, config, "Envoi de liens non autorisés")

        # 3. FILTRE DE MOTS INTERDITS
        if config.get("automod_bad_words_enabled") == 1:
            bad_words_raw = config.get("automod_bad_words", "")
            bad_words = [w.strip().lower() for w in bad_words_raw.split(",") if w.strip()]
            
            content_lower = message.content.lower()
            for word in bad_words:
                if word in content_lower:
                    return await self.apply_automod_action(message, config, "Utilisation de propos interdits")

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(message.guild.id):
                return
            
        config = await database.get_guild_config(message.guild.id) or {}
        log_channel_id = config.get("log_commu_channel_id") or config.get("log_channel_id")
        log_enabled = config.get("log_msg_delete", 1)
        
        if log_channel_id and log_enabled == 1:
            try:
                log_channel = message.guild.get_channel(int(log_channel_id))
                if log_channel:
                    embed = discord.Embed(
                        title="🗑️ Message Supprimé",
                        color=discord.Color.red(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(name="Auteur", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
                    embed.add_field(name="Salon", value=message.channel.mention, inline=True)
                    
                    content = message.content if message.content else "[Fichier ou Embed uniquement]"
                    embed.add_field(name="Contenu", value=content[:1024], inline=False)
                    await log_channel.send(embed=embed)
            except Exception:
                pass

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot or not before.guild:
            return

        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(before.guild.id):
                return
            
        if before.content == after.content:
            return
            
        config = await database.get_guild_config(before.guild.id) or {}
        log_channel_id = config.get("log_commu_channel_id") or config.get("log_channel_id")
        log_enabled = config.get("log_msg_edit", 1)
        
        if log_channel_id and log_enabled == 1:
            try:
                log_channel = before.guild.get_channel(int(log_channel_id))
                if log_channel:
                    embed = discord.Embed(
                        title="✏️ Message Modifié",
                        color=discord.Color.blue(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(name="Auteur", value=f"{before.author.mention}", inline=True)
                    embed.add_field(name="Salon", value=before.channel.mention, inline=True)
                    
                    before_content = before.content if before.content else "[Vide]"
                    after_content = after.content if after.content else "[Vide]"
                    
                    embed.add_field(name="Avant", value=before_content[:1024], inline=False)
                    embed.add_field(name="Après", value=after_content[:1024], inline=False)
                    await log_channel.send(embed=embed)
            except Exception:
                pass

async def setup(bot):
    await bot.add_cog(ModerationCog(bot))
