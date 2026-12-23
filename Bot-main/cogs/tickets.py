import discord
from discord.ext import commands
from discord import app_commands
import io
import asyncio
import database
import re

async def close_ticket_helper(interaction: discord.Interaction, bot):
    channel = interaction.channel
    is_valid_ticket = (
        "ticket-" in channel.name
        or channel.name.startswith("ticket")
        or channel.name.startswith("achat-")
        or channel.name.startswith("support-")
        or channel.name.startswith("🛡️・")
        or channel.name.startswith("🛡")
        or channel.name.startswith("rc-")
    )
    if not is_valid_ticket:
        if interaction.response.is_done():
            await interaction.followup.send("Cette commande ne peut être utilisée que dans un salon de ticket.", ephemeral=True)
        else:
            await interaction.response.send_message("Cette commande ne peut être utilisée que dans un salon de ticket.", ephemeral=True)
        return
        
    if interaction.response.is_done():
        await interaction.followup.send("⌛ Fermeture du ticket en cours, génération du transcript...")
    else:
        await interaction.response.send_message("⌛ Fermeture du ticket en cours, génération du transcript...")
        
    config = await database.get_guild_config(interaction.guild.id) or {}
    log_channel_id = config.get("log_ticket_channel_id") or config.get("ticket_log_channel_id") or config.get("log_channel_id")
    
    transcript_content = f"=== TRANSCRIPT DU TICKET : {channel.name} ===\n"
    transcript_content += f"Fermé par : {interaction.user.name} (ID: {interaction.user.id})\n"
    transcript_content += f"Date de fermeture : {discord.utils.utcnow().strftime('%d/%m/%Y %H:%M:%S')} UTC\n\n"
    
    async for msg in channel.history(limit=500, oldest_first=True):
        timestamp = msg.created_at.strftime('%d/%m/%Y %H:%M:%S')
        author = f"{msg.author.name}#{msg.author.discriminator}" if msg.author.discriminator and msg.author.discriminator != '0' else msg.author.name
        content = msg.content if msg.content else "[Fichier / Embed]"
        transcript_content += f"[{timestamp}] {author}: {content}\n"
        if msg.attachments:
            for att in msg.attachments:
                transcript_content += f" -> Pièce jointe: {att.url}\n"
                
    if log_channel_id:
        try:
            log_channel = interaction.guild.get_channel(int(log_channel_id))
            if log_channel:
                file_data = io.BytesIO(transcript_content.encode('utf-8'))
                file = discord.File(fp=file_data, filename=f"transcript-{channel.name}.txt")
                embed = discord.Embed(
                    title="🎫 Ticket Archivé",
                    description=f"Le ticket **{channel.name}** a été fermé par {interaction.user.mention}.",
                    color=discord.Color.red()
                )
                embed.add_field(name="Nom du Salon", value=channel.name, inline=True)
                embed.add_field(name="Fermé par", value=interaction.user.mention, inline=True)
                await log_channel.send(embed=embed, file=file)
        except Exception as e:
            print(f"[Tickets Transcript] Erreur lors de l'archivage: {e}")
            
    await asyncio.sleep(4)
    try:
        await channel.delete(reason=f"Ticket fermé par {interaction.user.name}")
    except Exception as e:
        print(f"[Tickets] Failed to delete channel: {e}")


class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Fermer le ticket", style=discord.ButtonStyle.danger, custom_id="ticket_close_btn", emoji="🔒")
    async def callback_close(self, interaction: discord.Interaction, button: discord.ui.Button):
        await close_ticket_helper(interaction, interaction.client)


class AchatTicketModal(discord.ui.Modal, title="Ouverture Ticket - Achat"):
    id_boutique = discord.ui.TextInput(label="ID Boutique", placeholder="Ex: GHOST-DLFB", required=True, max_length=50)
    raison = discord.ui.TextInput(label="Raison de la demande / Problème", style=discord.TextStyle.paragraph, placeholder="Décrivez votre problème...", required=True, max_length=1000)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        boutique_id = self.id_boutique.value.strip().upper()
        if not boutique_id.startswith("GHOST-"):
            return await interaction.followup.send("❌ **ID Boutique incorrect.** Le format doit impérativement commencer par `GHOST-` (Ex : `GHOST-DLFB`).", ephemeral=True)
            
        guild = interaction.guild
        user = interaction.user
        config = await database.get_guild_config(guild.id) or {}
        channel_name = f"achat-{user.name.lower()}"
        existing_channel = discord.utils.get(guild.channels, name=channel_name)
        if existing_channel:
            return await interaction.followup.send(f"Vous avez déjà un ticket ouvert : {existing_channel.mention}", ephemeral=True)
            
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, read_message_history=True)
        }
        
        category = None
        category_id = config.get("ticket_category_id")
        if category_id:
            try:
                category = guild.get_channel(int(category_id))
            except Exception:
                pass
                
        ticket_channel = await guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            category=category,
            reason=f"Ticket Achat ouvert par {user.name}"
        )
        
        embed = discord.Embed(
            title=f"🛒 Ticket Achat - {user.name}",
            color=discord.Color.from_str("#f1c40f")
        )
        embed.set_thumbnail(url=user.display_avatar.url if user.display_avatar else None)
        embed.add_field(name="👤 Client", value=user.mention, inline=True)
        embed.add_field(name="🛍️ ID Boutique", value=boutique_id, inline=True)
        embed.add_field(name="📝 Raison de la demande", value=self.raison.value, inline=False)
        embed.set_footer(text=f"Système de Support • {guild.name}", icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()
        
        view = TicketControlView()
        await ticket_channel.send(content=f"{user.mention} | @here", embed=embed, view=view)
        await interaction.followup.send(f"Votre ticket achat a été créé : {ticket_channel.mention}", ephemeral=True)


class SupportTicketModal(discord.ui.Modal, title="Ouverture Ticket - Support"):
    raison = discord.ui.TextInput(label="Raison de votre demande", style=discord.TextStyle.paragraph, placeholder="Décrivez votre problème...", required=True, max_length=1000)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        user = interaction.user
        config = await database.get_guild_config(guild.id) or {}
        channel_name = f"support-{user.name.lower()}"
        existing_channel = discord.utils.get(guild.channels, name=channel_name)
        if existing_channel:
            return await interaction.followup.send(f"Vous avez déjà un ticket ouvert : {existing_channel.mention}", ephemeral=True)
            
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, read_message_history=True)
        }
        
        category = None
        category_id = config.get("ticket_category_id")
        if category_id:
            try:
                category = guild.get_channel(int(category_id))
            except Exception:
                pass
                
        ticket_channel = await guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            category=category,
            reason=f"Ticket Support ouvert par {user.name}"
        )
        
        embed = discord.Embed(
            title=f"🎫 Ticket Support - {user.name}",
            color=discord.Color.from_str("#3498db")
        )
        embed.set_thumbnail(url=user.display_avatar.url if user.display_avatar else None)
        embed.add_field(name="👤 Utilisateur", value=user.mention, inline=True)
        embed.add_field(name="📝 Raison de la demande", value=self.raison.value, inline=False)
        embed.set_footer(text=f"Système de Support • {guild.name}", icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()
        
        view = TicketControlView()
        await ticket_channel.send(content=f"{user.mention} | @here", embed=embed, view=view)
        await interaction.followup.send(f"Votre ticket support a été créé : {ticket_channel.mention}", ephemeral=True)


# --- Système de tickets dynamiques ---

class DynamicTicketModal(discord.ui.Modal):
    """Modal générique pour les tickets personnalisés."""

    def __init__(self, ticket_type: dict, config: dict):
        super().__init__(title=ticket_type.get("modal_title") or f"Ticket - {ticket_type['label']}")
        self.ticket_type = ticket_type
        self.config = config

        # Champ 1 (toujours présent)
        self.field1 = discord.ui.TextInput(
            label=(ticket_type.get("field1_label") or "Raison de la demande")[:45],
            placeholder=ticket_type.get("field1_placeholder") or "Décrivez votre demande...",
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1000
        )
        self.add_item(self.field1)

        # Champ 2 (optionnel)
        self.field2 = None
        if ticket_type.get("field2_label"):
            self.field2 = discord.ui.TextInput(
                label=ticket_type["field2_label"][:45],
                placeholder=ticket_type.get("field2_placeholder") or "",
                style=discord.TextStyle.short,
                required=False,
                max_length=500
            )
            self.add_item(self.field2)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        user = interaction.user
        config = self.config
        ticket_type = self.ticket_type

        prefix = (ticket_type.get("channel_prefix") or "ticket").lower()
        channel_name = f"{prefix}-{user.name.lower()}"
        existing_channel = discord.utils.get(guild.channels, name=channel_name)
        if existing_channel:
            return await interaction.followup.send(
                f"Vous avez déjà un ticket ouvert : {existing_channel.mention}", ephemeral=True
            )

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, read_message_history=True)
        }

        # Ajouter le rôle staff si configuré
        staff_role_id = ticket_type.get("staff_role_id") or config.get("security_role_id")
        if staff_role_id:
            staff_role = guild.get_role(int(staff_role_id))
            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(
                    read_messages=True, send_messages=True, attach_files=True, read_message_history=True
                )

        category = None
        category_id = config.get("ticket_category_id")
        if category_id:
            try:
                category = guild.get_channel(int(category_id))
            except Exception:
                pass

        ticket_channel = await guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            category=category,
            reason=f"Ticket {ticket_type['label']} ouvert par {user.name}"
        )

        # Construction de l'embed
        color_map = {
            "primary": "#5865f2",
            "success": "#2ecc71",
            "danger": "#e74c3c",
            "secondary": "#99aab5",
        }
        color_str = color_map.get(ticket_type.get("color", "primary"), "#5865f2")
        try:
            embed_color = discord.Color.from_str(color_str)
        except Exception:
            embed_color = discord.Color.blurple()

        embed = discord.Embed(
            title=f"{ticket_type.get('emoji', '🎫')} {ticket_type['label']} — {user.name}",
            color=embed_color
        )
        embed.set_thumbnail(url=user.display_avatar.url if user.display_avatar else None)
        embed.add_field(name="👤 Membre", value=user.mention, inline=True)
        embed.add_field(
            name=ticket_type.get("field1_label") or "Raison de la demande",
            value=self.field1.value,
            inline=False
        )
        if self.field2 and self.field2.value:
            embed.add_field(
                name=ticket_type.get("field2_label") or "Informations complémentaires",
                value=self.field2.value,
                inline=False
            )
        embed.set_footer(text=f"Système de Support • {guild.name}", icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()

        view = TicketControlView()

        # Message d'accueil configuré
        ticket_message = config.get("ticket_message", "")
        if ticket_message:
            ticket_message = ticket_message.replace("{user}", user.mention)

        welcome_content = f"{user.mention} | @here"
        if ticket_message:
            welcome_content += f"\n{ticket_message}"

        await ticket_channel.send(content=welcome_content, embed=embed, view=view)
        await interaction.followup.send(
            f"Votre ticket a été créé : {ticket_channel.mention}", ephemeral=True
        )


class DynamicTicketSelectView(discord.ui.View):
    """Vue persistante avec un Select Menu pour choisir le type de ticket."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.select(
        placeholder="Choisissez le type de ticket...",
        min_values=1,
        max_values=1,
        custom_id="ticket_type_select_menu",
        options=[discord.SelectOption(label="Chargement...", value="loading")]
    )
    async def select_ticket_type(self, interaction: discord.Interaction, select: discord.ui.Select):
        type_id_str = select.values[0]
        if type_id_str == "loading":
            await interaction.response.send_message(
                "⏳ Le panel n'est pas encore prêt. Réessayez dans quelques secondes.", ephemeral=True
            )
            return

        try:
            type_id = int(type_id_str)
        except ValueError:
            await interaction.response.send_message("❌ Type de ticket invalide.", ephemeral=True)
            return

        ticket_types = await database.get_ticket_types(interaction.guild.id)
        ticket_type = next((t for t in ticket_types if t["id"] == type_id), None)
        if not ticket_type:
            await interaction.response.send_message("❌ Ce type de ticket n'existe plus.", ephemeral=True)
            return

        config = await database.get_guild_config(interaction.guild.id) or {}
        modal = DynamicTicketModal(ticket_type=ticket_type, config=config)
        await interaction.response.send_modal(modal)


class PersistentTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Achat Boutique", style=discord.ButtonStyle.success, custom_id="ticket_open_achat", emoji="🛒")
    async def callback_achat(self, interaction: discord.Interaction, button: discord.ui.Button):
        print(f"[Tickets] Button 'Achat Boutique' clicked by {interaction.user} (ID: {interaction.user.id})")
        try:
            await interaction.response.send_modal(AchatTicketModal())
            print("[Tickets] Modal 'AchatTicketModal' sent successfully!")
        except Exception as e:
            import traceback
            print(f"[Tickets] Error sending Achat modal: {e}")
            traceback.print_exc()

    @discord.ui.button(label="Support Technique", style=discord.ButtonStyle.primary, custom_id="ticket_open_support", emoji="🎫")
    async def callback_support(self, interaction: discord.Interaction, button: discord.ui.Button):
        print(f"[Tickets] Button 'Support Technique' clicked by {interaction.user} (ID: {interaction.user.id})")
        try:
            await interaction.response.send_modal(SupportTicketModal())
            print("[Tickets] Modal 'SupportTicketModal' sent successfully!")
        except Exception as e:
            import traceback
            print(f"[Tickets] Error sending Support modal: {e}")
            traceback.print_exc()


class TicketsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="ticket_panel", description="Affiche le panel pour créer des tickets")
    @app_commands.default_permissions(administrator=True)
    async def ticket_panel(self, interaction: discord.Interaction):
        config = await database.get_guild_config(interaction.guild.id) or {}
        guild = interaction.guild

        title = config.get("ticket_title", "🎫 Centre de Support")
        desc = config.get("ticket_desc", "Cliquez sur l'un des boutons ci-dessous pour ouvrir un ticket.")
        btn_color = config.get("ticket_btn_color", "green")

        embed_color = discord.Color.from_str("#10b981")
        if btn_color == "blue":
            embed_color = discord.Color.from_str("#5865f2")
        elif btn_color == "gray":
            embed_color = discord.Color.from_str("#4f545c")
        elif btn_color == "red":
            embed_color = discord.Color.from_str("#f04747")

        embed = discord.Embed(title=title, description=desc, color=embed_color)

        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        image_url = config.get("ticket_image_url", "").strip()
        if image_url:
            embed.set_image(url=image_url)

        embed.set_footer(text=f"{guild.name} • Système de Support", icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()

        # Vérifie si des types personnalisés existent
        ticket_types = await database.get_ticket_types(guild.id)

        if ticket_types:
            # Crée une vue avec Select Menu dynamique
            view = DynamicTicketSelectView()
            # Met à jour les options du select
            options = []
            for tt in ticket_types[:25]:  # Discord limite à 25 options
                style_label = tt.get("label", "Ticket")
                emoji_str = tt.get("emoji", "🎫")
                try:
                    opt = discord.SelectOption(
                        label=style_label[:100],
                        value=str(tt["id"]),
                        emoji=emoji_str
                    )
                except Exception:
                    opt = discord.SelectOption(
                        label=style_label[:100],
                        value=str(tt["id"])
                    )
                options.append(opt)

            # Remplace les options placeholder par les vraies options
            view.children[0].options = options
            await interaction.response.send_message(embed=embed, view=view)
        else:
            # Utilise les boutons par défaut
            view = PersistentTicketView()
            await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="ticket_close", description="Ferme et archive le ticket actuel")
    async def ticket_close(self, interaction: discord.Interaction):
        await close_ticket_helper(interaction, self.bot)

    async def create_rc_ticket_channel(self, guild: discord.Guild, author: discord.Member, target_member: discord.Member, source_channel=None):
        config = await database.get_guild_config(guild.id) or {}
        if not config.get("rc_command_enabled"):
            if source_channel:
                await source_channel.send("⚠️ La commande rapide de ticket privé (+rc) n'est pas activée sur ce serveur.", delete_after=8)
            return None, "La fonctionnalité n'est pas activée dans le dashboard."

        clean_name = target_member.name.lower().replace(" ", "-")
        channel_name = f"🛡️・{clean_name}"[:95]

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False, send_messages=False),
            target_member: discord.PermissionOverwrite(
                read_messages=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
                embed_links=True
            ),
            guild.me: discord.PermissionOverwrite(
                read_messages=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
                manage_channels=True,
                manage_messages=True,
                embed_links=True
            )
        }

        if author and author.id != target_member.id:
            overwrites[author] = discord.PermissionOverwrite(
                read_messages=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
                embed_links=True
            )

        for role in guild.roles:
            if role.permissions.administrator:
                overwrites[role] = discord.PermissionOverwrite(
                    read_messages=True,
                    send_messages=True,
                    attach_files=True,
                    read_message_history=True,
                    embed_links=True
                )

        category = None
        category_id = config.get("ticket_category_id")
        if category_id:
            try:
                category = guild.get_channel(int(category_id))
            except Exception:
                pass
        if not category and source_channel and hasattr(source_channel, "category"):
            category = source_channel.category

        try:
            new_channel = await guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
                reason=f"Salon privé créé via RC par {author.name} pour {target_member.name}"
            )
        except Exception as e:
            return None, f"Erreur lors de la création du salon : {e}"

        desc_text = (
            f"Bienvenue {target_member.mention} !\n\n"
            f"Ce salon confidentiel a été ouvert par {author.mention}.\n"
            f"🔒 **Accès restreint :** Seuls les administrateurs (**all perms**) et {target_member.mention} peuvent voir et écrire dans ce salon.\n\n"
            f"Cliquez sur le bouton ci-dessous pour fermer et archiver le salon quand vous avez terminé."
        )

        embed = discord.Embed(
            title=f"🛡️ Salon Privé — {target_member.display_name}",
            description=desc_text,
            color=discord.Color.from_str("#5865f2")
        )
        if target_member.display_avatar:
            embed.set_thumbnail(url=target_member.display_avatar.url)
        embed.set_footer(text=f"{guild.name} • Salon Privé Sécurisé", icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()

        await new_channel.send(
            content=f"{target_member.mention} {author.mention}",
            embed=embed,
            view=TicketControlView()
        )

        return new_channel, None

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        content = message.content.strip()
        if not content.startswith("+rc"):
            return

        author = message.author
        if not (author.guild_permissions.administrator or author.id == message.guild.owner_id):
            return

        config = await database.get_guild_config(message.guild.id) or {}
        if not config.get("rc_command_enabled"):
            return

        parts = content.split()
        if len(parts) < 2:
            await message.channel.send(
                "❌ Syntaxe : `+rc <ID discord ou @Membre>`",
                delete_after=6
            )
            return

        target_arg = parts[1]
        user_id_match = re.search(r'\d+', target_arg)
        if not user_id_match:
            await message.channel.send("❌ Identifiant Discord invalide.", delete_after=6)
            return

        target_id = int(user_id_match.group())
        target_member = message.guild.get_member(target_id)
        if not target_member:
            try:
                target_member = await message.guild.fetch_member(target_id)
            except Exception:
                target_member = None

        if not target_member:
            await message.channel.send(f"❌ Membre introuvable sur le serveur (ID : `{target_id}`).", delete_after=6)
            return

        new_channel, err = await self.create_rc_ticket_channel(
            guild=message.guild,
            author=author,
            target_member=target_member,
            source_channel=message.channel
        )

        if err:
            await message.channel.send(f"❌ {err}", delete_after=8)
            return

        try:
            await message.delete()
        except Exception:
            pass

        await message.channel.send(
            f"✅ Salon privé créé avec succès : {new_channel.mention}",
            delete_after=8
        )

    @app_commands.command(name="rc", description="Créer un salon privé avec un membre (All perms uniquement)")
    @app_commands.describe(membre="Le membre pour qui créer le salon privé")
    @app_commands.default_permissions(administrator=True)
    async def slash_rc(self, interaction: discord.Interaction, membre: discord.Member):
        config = await database.get_guild_config(interaction.guild.id) or {}
        if not config.get("rc_command_enabled"):
            return await interaction.response.send_message(
                "❌ La commande rapide de ticket privé (+rc & /rc) est désactivée sur ce serveur.\nActivez-la dans le dashboard (Onglet Tickets > Sécurité).",
                ephemeral=True
            )

        if not (interaction.user.guild_permissions.administrator or interaction.user.id == interaction.guild.owner_id):
            return await interaction.response.send_message("❌ Cette commande est réservée aux administrateurs (All perms).", ephemeral=True)

        await interaction.response.defer(ephemeral=True)

        new_channel, err = await self.create_rc_ticket_channel(
            guild=interaction.guild,
            author=interaction.user,
            target_member=membre,
            source_channel=interaction.channel
        )

        if err:
            return await interaction.followup.send(f"❌ {err}", ephemeral=True)

        await interaction.followup.send(f"✅ Salon privé créé avec succès : {new_channel.mention}", ephemeral=True)



async def setup(bot):
    cog = TicketsCog(bot)
    await bot.add_cog(cog)
    bot.add_view(PersistentTicketView())
    bot.add_view(TicketControlView())
    bot.add_view(DynamicTicketSelectView())
