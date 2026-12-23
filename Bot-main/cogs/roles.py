import discord
from discord.ext import commands
from discord import app_commands

# Vue pour le système de rôles par boutons
class RoleButtonsView(discord.ui.View):
    def __init__(self, roles: list[discord.Role]):
        super().__init__(timeout=None) # Timeout à None pour que les boutons restent actifs pour toujours
        for role in roles[:25]: # Limite de 25 boutons par message
            self.add_item(RoleButton(role))

class RoleButton(discord.ui.Button):
    def __init__(self, role: discord.Role):
        super().__init__(label=role.name, style=discord.ButtonStyle.primary, custom_id=f"role_btn_{role.id}")
        self.role = role

    async def callback(self, interaction: discord.Interaction):
        # Quand un membre clique sur le bouton
        user = interaction.user
        if self.role in user.roles:
            await user.remove_roles(self.role)
            await interaction.response.send_message(f"Le rôle {self.role.name} vous a été retiré.", ephemeral=True)
        else:
            await user.add_roles(self.role)
            await interaction.response.send_message(f"Le rôle {self.role.name} vous a été ajouté.", ephemeral=True)


class RolesCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.processed_audit_logs = set()
        self.processing_members = set()

    @app_commands.command(name="role_create", description="Créer un nouveau rôle facilement")
    @app_commands.describe(nom="Nom du rôle", couleur="Couleur en format Hex (ex: #FF0000 pour rouge)")
    @app_commands.default_permissions(manage_roles=True)
    async def role_create(self, interaction: discord.Interaction, nom: str, couleur: str = "#99aab5"):
        try:
            # Convertir le hex en objet Color de Discord
            couleur = couleur.replace("#", "")
            color_int = int(couleur, 16)
            discord_color = discord.Color(color_int)

            new_role = await interaction.guild.create_role(name=nom, color=discord_color, reason=f"Créé par {interaction.user.name}")
            
            embed = discord.Embed(
                title="Rôle Créé",
                description=f"Le rôle {new_role.mention} a été créé avec succès !",
                color=discord_color
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            await interaction.response.send_message(f"Erreur lors de la création du rôle : {e}", ephemeral=True)

    @app_commands.command(name="setup_react_roles", description="Met en place un menu de boutons pour que les membres choisissent leurs rôles")
    @app_commands.describe(role1="Premier rôle", role2="Deuxième rôle (Optionnel)", role3="Troisième rôle (Optionnel)")
    @app_commands.default_permissions(administrator=True)
    async def setup_react_roles(self, interaction: discord.Interaction, role1: discord.Role, role2: discord.Role = None, role3: discord.Role = None):
        # Rassembler les rôles valides
        roles = [r for r in [role1, role2, role3] if r is not None]
        
        embed = discord.Embed(
            title="Choix des Rôles",
            description="Cliquez sur les boutons ci-dessous pour obtenir ou retirer un rôle.",
            color=discord.Color.blurple()
        )

        view = RoleButtonsView(roles)
        await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="setup_security_role", description="Configure le rôle de sécurité requis pour modifier les rôles.")
    @app_commands.describe(
        activer="Activer ou désactiver la sécurité des rôles",
        role="Rôle autorisé à modifier les rôles (laisse vide pour créer un rôle Secu-Role-Manager automatiquement)"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_security_role(self, interaction: discord.Interaction, activer: bool, role: discord.Role = None):
        import database
        guild = interaction.guild
        
        if activer and not role:
            # Create a security role automatically if none provided
            try:
                role = await guild.create_role(
                    name="Secu-Role-Manager",
                    color=discord.Color.dark_red(),
                    reason="Rôle créé automatiquement par le système de sécurité"
                )
            except Exception as e:
                await interaction.response.send_message(f"Impossible de créer le rôle de sécurité : {e}", ephemeral=True)
                return

        # Save configuration
        await database.set_guild_config(guild.id, "security_role_enabled", 1 if activer else 0)
        if role:
            await database.set_guild_config(guild.id, "security_role_id", role.id)
            
        status_text = "activée" if activer else "désactivée"
        role_mention = role.mention if role else "aucun"
        
        embed = discord.Embed(
            title="🛡️ Sécurité des Rôles Configurée",
            description=f"La sécurité anti-modification non autorisée a été **{status_text}**.",
            color=discord.Color.brand_green() if activer else discord.Color.red()
        )
        if activer and role:
            embed.add_field(name="Rôle Requis", value=role_mention, inline=False)
            embed.add_field(name="Instructions", value="Les modérateurs sans ce rôle se verront annuler leurs modifications de rôles.", inline=False)
            
        await interaction.response.send_message(embed=embed)

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        import database
        import aiosqlite
        import asyncio

        # Only trigger if roles changed
        if before.roles == after.roles:
            return

        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(after.guild.id):
                return

        # Target-level lock/deduplication
        if after.id in self.processing_members:
            return
        self.processing_members.add(after.id)

        try:
            guild = after.guild
            config = await database.get_guild_config(guild.id)
            if not config:
                return

            enabled = config.get("security_role_enabled")
            if not enabled:
                return

            security_mode = config.get("security_mode", "role")
            security_role_id = config.get("security_role_id")
            security_whitelist = config.get("security_whitelist", "")

            # Fetch audit log to see who performed the role update
            try:
                # Look up recent audit log entries for member role update
                async for entry in guild.audit_logs(limit=5, action=discord.AuditLogAction.member_role_update):
                    # Ensure the entry is about the target member
                    if entry.target and entry.target.id == after.id:
                        # Ensure the entry is recent (within 15 seconds)
                        import datetime
                        now = discord.utils.utcnow()
                        if (now - entry.created_at).total_seconds() > 15:
                            continue

                        # Check if already processed to prevent duplicates/infinite loop
                        if entry.id in self.processed_audit_logs:
                            continue
                        self.processed_audit_logs.add(entry.id)
                        if len(self.processed_audit_logs) > 100:
                            # Keep it bounded
                            self.processed_audit_logs.remove(next(iter(self.processed_audit_logs)))

                        moderator = entry.user
                        if not moderator:
                            continue

                        # If the bot made the change, bypass
                        if moderator.id == self.bot.user.id or moderator.bot:
                            return

                        # If the guild owner made the change, bypass
                        if moderator.id == guild.owner_id:
                            return

                        # Check bypass permission (either by role or by whitelist)
                        is_authorized = False
                        if security_mode == "whitelist":
                            try:
                                whitelisted_ids = [int(x.strip()) for x in security_whitelist.split(",") if x.strip().isdigit()]
                                is_authorized = moderator.id in whitelisted_ids
                            except Exception:
                                is_authorized = False
                        else:
                            if security_role_id:
                                is_authorized = any(r.id == int(security_role_id) for r in moderator.roles)

                        if not is_authorized:
                            # 1. Revert the change!
                            await after.edit(roles=before.roles, reason="Sécurité Rôles : Modérateur non autorisé (Rôle de sécurité manquant)")

                            # 2. Add warning to SQLite database
                            async with aiosqlite.connect(database.DB_PATH) as db:
                                await db.execute(
                                    "INSERT INTO warnings (user_id, guild_id, moderator_id, reason) VALUES (?, ?, ?, ?)",
                                    (moderator.id, guild.id, self.bot.user.id, "Tentative de modification de rôles non autorisée")
                                )
                                await db.commit()

                                # Get warnings count
                                async with db.execute("SELECT COUNT(*) FROM warnings WHERE user_id = ? AND guild_id = ?", (moderator.id, guild.id)) as cursor:
                                    row = await cursor.fetchone()
                                    warns_count = row[0] if row else 0

                            # Envoi d'un MP d'avertissement automatique au modérateur
                            try:
                                dm_embed = discord.Embed(
                                    title="⚠️ Avertissement Automatique (Warn)",
                                    description=f"Vous avez reçu un avertissement automatique sur le serveur **{guild.name}**.",
                                    color=discord.Color.orange(),
                                    timestamp=discord.utils.utcnow()
                                )
                                dm_embed.add_field(name="Raison", value="Tentative de modification de rôles non autorisée (Rôle de sécurité manquant)", inline=False)
                                dm_embed.add_field(name="Avertissements actuels", value=f"Total : **{warns_count}** / 3", inline=True)
                                if warns_count >= 3:
                                    dm_embed.add_field(name="Sanction", value="Limite de 3 avertissements atteinte. Vos rôles possédant des privilèges Administrateur ont été retirés.", inline=False)
                                dm_embed.set_footer(text=f"Bot : {self.bot.user.name}")
                                await moderator.send(embed=dm_embed)
                            except Exception as dm_err:
                                print(f"[Secu Roles] Impossible d'envoyer un MP à {moderator.name}: {dm_err}")

                            # 3. Check if we need to remove administrative roles (only at 3 warnings)
                            roles_removed = []
                            if warns_count >= 3:
                                for r in moderator.roles:
                                    if r.is_default() or r.managed or r >= guild.me.top_role:
                                        continue
                                    perms = r.permissions
                                    # ONLY remove the roles that have the Administrator permission ("all perm")
                                    if perms.administrator:
                                        roles_removed.append(r)
                                
                                if roles_removed:
                                    try:
                                        await moderator.remove_roles(*roles_removed, reason="Sécurité Rôles : Limite de 3 avertissements atteinte (Retrait des rôles all perm)")
                                    except discord.Forbidden:
                                        print(f"[Secu Roles] Impossible de retirer les rôles all perm de {moderator.name}")

                                # Réinitialiser les avertissements à 0
                                async with aiosqlite.connect(database.DB_PATH) as db:
                                    await db.execute("DELETE FROM warnings WHERE user_id = ? AND guild_id = ?", (moderator.id, guild.id))
                                    await db.commit()

                            # 4. Send alert notification to the logs channel
                            log_channel_id = config.get("log_admin_channel_id") or config.get("log_channel_id")
                            if log_channel_id:
                                log_channel = guild.get_channel(int(log_channel_id))
                                if log_channel:
                                    embed = discord.Embed(
                                        title="🚨 Tentative de Modification de Rôles Bloquée !",
                                        description=f"Une modification non autorisée des rôles de {after.mention} a été bloquée et annulée.",
                                        color=discord.Color.red()
                                    )
                                    embed.add_field(name="Cible", value=f"{after.mention} ({after.id})", inline=True)
                                    embed.add_field(name="Modérateur", value=f"{moderator.mention} ({moderator.id})", inline=True)
                                    embed.add_field(name="Avertissement", value=f"Warn attribué automatiquement (Total : {warns_count}/3)", inline=False)
                                    
                                    if warns_count >= 3:
                                        if roles_removed:
                                            roles_str = ", ".join(r.mention for r in roles_removed)
                                            embed.add_field(name="⚖️ Punition (3ème avertissement)", value=f"Rôles all perm retirés : {roles_str}", inline=False)
                                        else:
                                            embed.add_field(name="⚖️ Punition (3ème avertissement)", value="Aucun rôle all perm retirable possédé.", inline=False)
                                    
                                    embed.set_footer(text="Système de Sécurité Automatique")
                                    embed.timestamp = discord.utils.utcnow()
                                    await log_channel.send(embed=embed)
                            break
            except discord.Forbidden:
                print(f"[Secu Roles] Permission de voir l'Audit Log manquante sur {guild.name}")
            except Exception as e:
                print(f"[Secu Roles] Erreur in on_member_update: {e}")
        finally:
            # We keep the lock active for 1 second to make sure Discord API updates and event loops propagate.
            await asyncio.sleep(1)
            self.processing_members.discard(after.id)


async def setup(bot):
    await bot.add_cog(RolesCog(bot))
