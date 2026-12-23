import discord
from discord.ext import commands
from discord import app_commands
import io
import asyncio
import database
import re
from datetime import datetime

class VerifSession:
    def __init__(self, verifier: discord.Member, target_member: discord.Member = None, uuid: str = None):
        self.verifier = verifier
        self.start_time = discord.utils.utcnow()
        self.target_id = target_member.id if target_member else None
        self.target_name = target_member.name if target_member else None
        self.target_display_name = target_member.display_name if target_member else None
        self.target_mention = target_member.mention if target_member else None
        self.target_avatar_url = target_member.display_avatar.url if (target_member and target_member.display_avatar) else None
        self.uuid = uuid.strip() if uuid else None
        self.cheat_found = None       # None = Non renseigné, "Aucun (Clean)", ou nom du cheat
        self.is_cheat = False
        self.clean_pc = None          # None = Pas répondu, "Non (PC Intact)", "Oui (Fichiers supprimés)"
        self.reset_pc = None          # None = Pas répondu, "Non", "Oui (PC Réinitialisé)"
        self.proof = None             # None = Non renseigné, ou URL / texte
        self.uploaded_images = []     # Liste de tuples: (filename: str, raw_bytes: bytes)
        self.verdict = "🟢 RIEN TROUVÉ"

    def calculate_progress(self):
        has_proof = (len(self.uploaded_images) > 0) or (self.proof is not None and len(self.proof) > 0)
        fields = [
            self.cheat_found is not None,
            self.target_id is not None,
            self.uuid is not None and len(self.uuid) > 0,
            self.clean_pc is not None,
            self.reset_pc is not None,
            has_proof
        ]
        return sum(1 for f in fields if f)

    def get_files(self):
        files = []
        for idx, (original_name, raw_bytes) in enumerate(self.uploaded_images):
            ext = ".png"
            if "." in original_name:
                ext = "." + original_name.rsplit(".", 1)[1].lower()
            fn = f"verif_proof_{idx}{ext}"
            files.append(discord.File(fp=io.BytesIO(raw_bytes), filename=fn))
        return files

    def build_panel_embed(self) -> discord.Embed:
        score = self.calculate_progress()
        prog_bar = "🟩" * score + "⬜" * (6 - score)

        embed = discord.Embed(
            title="🔍 Panel de vérification",
            description=(
                "Clique sur les options du **menu déroulant** ou sur le bouton **📸 Image (Ctrl+V)** "
                "pour remplir chaque catégorie, puis clique sur **Envoyer**.\n\n"
                f"**Progression :** `{score}/6` {prog_bar}\n"
                "*(L'ID Discord est obligatoire pour envoyer)*"
            ),
            color=discord.Color.from_str("#5865f2")
        )

        # 🎯 Cheat trouvé
        if self.is_cheat and self.cheat_found:
            cheat_str = f"🚨 **{self.cheat_found}**"
        elif self.cheat_found:
            cheat_str = f"✅ {self.cheat_found}"
        else:
            cheat_str = "*Non renseigné*"

        # 🆔 ID Discord
        if self.target_id:
            discord_str = f"<@{self.target_id}>\n`{self.target_id}`"
        else:
            discord_str = "*Non renseigné*"

        # 🔑 UUID
        uuid_str = f"`{self.uuid}`" if self.uuid else "*Non renseigné*"

        # 🧹 Clean PC
        if self.clean_pc is None:
            clean_str = "❓ *Pas répondu*"
        elif "Oui" in self.clean_pc:
            clean_str = f"⚠️ {self.clean_pc}"
        else:
            clean_str = f"✅ {self.clean_pc}"

        # 🔄 Reset PC
        if self.reset_pc is None:
            reset_str = "❓ *Pas répondu*"
        elif "Oui" in self.reset_pc:
            reset_str = f"⚠️ {self.reset_pc}"
        else:
            reset_str = f"✅ {self.reset_pc}"

        # 📎 Preuve & Captures Ctrl+V
        proof_parts = []
        if self.uploaded_images:
            proof_parts.append(f"📸 `{len(self.uploaded_images)}` capture(s) Ctrl+V")
        if self.proof:
            proof_lines = [l for l in self.proof.splitlines() if l.strip()]
            proof_parts.append(f"🔗 `{len(proof_lines)}` lien(s)")

        proof_str = "\n".join(proof_parts) if proof_parts else "*Non renseigné*"

        embed.add_field(name="🎯 Cheat trouvé", value=cheat_str, inline=True)
        embed.add_field(name="🆔 ID Discord", value=discord_str, inline=True)
        embed.add_field(name="🔑 UUID", value=uuid_str, inline=True)
        embed.add_field(name="🧹 Clean PC", value=clean_str, inline=True)
        embed.add_field(name="🔄 Reset PC", value=reset_str, inline=True)
        embed.add_field(name="📎 Preuve", value=proof_str, inline=True)

        embed.add_field(
            name="⚖️ Verdict sélectionné",
            value=f"**{self.verdict}**",
            inline=False
        )

        if self.target_avatar_url:
            embed.set_thumbnail(url=self.target_avatar_url)

        embed.set_footer(
            text=f"{self.verifier.guild.name} • Pôle Vérification PC Check",
            icon_url=self.verifier.guild.icon.url if self.verifier.guild.icon else None
        )
        return embed

    def build_final_report(self, guild: discord.Guild):
        # Calcul de la durée
        elapsed = discord.utils.utcnow() - self.start_time
        total_seconds = max(1, int(elapsed.total_seconds()))
        mins, secs = divmod(total_seconds, 60)
        duration_str = f"{mins:02d}:{secs:02d}"

        # Couleur dynamique selon le verdict
        if self.is_cheat or "CHEAT" in self.verdict.upper():
            color = discord.Color.from_str("#e74c3c")  # Rouge
        elif "REFUS" in self.verdict.upper():
            color = discord.Color.from_str("#e67e22")  # Orange
        elif "CLEAN" in self.verdict.upper() or "FICHIERS" in self.verdict.upper() or "RESET" in self.verdict.upper():
            color = discord.Color.from_str("#f1c40f")  # Jaune / Ambre
        else:
            color = discord.Color.from_str("#2ecc71")  # Vert émeraude (Clean)

        player_name = self.target_name or "Joueur"
        embed = discord.Embed(
            title=f"Vérification — {player_name}",
            color=color
        )

        # En-tête : Vérificateur
        embed.set_author(
            name=f"{self.verifier.display_name}",
            icon_url=self.verifier.display_avatar.url if self.verifier.display_avatar else None
        )

        # Miniature : Avatar du joueur
        if self.target_avatar_url:
            embed.set_thumbnail(url=self.target_avatar_url)

        # Description : Informations d'identification du joueur
        now_utc = discord.utils.utcnow()
        date_str = now_utc.strftime("%d/%m/%Y %H:%M")
        desc = (
            f"> **Joueur :** {player_name} | **Discord :** <@{self.target_id}>\n"
            f"> **UUID :** {self.uuid or 'Non renseigné'}\n"
            f"> **Vérificateur :** {self.verifier.mention}\n"
            f"> **Date :** {date_str} | **Durée :** {duration_str}\n\n"
            f"**Étapes**\n"
            f"🆗 01. Win + R -> f\n"
            f"🆗 02. Win + R -> recent\n"
            f"🆗 03. Le Bureau\n"
            f"🆗 04. La Corbeille\n"
            f"🆗 05. Téléchargements\n"
            f"🆗 06. Reset après le ban\n"
            f"🆗 07. Antivirus\n"
            f"🆗 08. Consommation de données\n"
            f"🆗 09. Historique de DL\n"
            f"🆗 10. Historique de recherche\n"
            f"🆗 11. Discord du joueur\n\n"
            f"**PC reset après le ban :** {self.reset_pc or 'Non'}\n"
            f"**Fichiers supprimés / PC clean :** {self.clean_pc or 'Non'}\n"
        )

        if self.is_cheat and self.cheat_found:
            desc += f"**Logiciel / Cheat détecté :** 🚨 `{self.cheat_found}`\n"

        if self.uploaded_images:
            desc += f"\n**Captures d'écran :** 📸 `{len(self.uploaded_images)}` image(s) jointe(s) au rapport\n"

        if self.proof:
            desc += f"\n**Preuves & Liens :**\n{self.proof}\n"

        # Verdict en évidence
        desc += f"\n**Verdict : {self.verdict.upper()}**"

        embed.description = desc

        # Attachement de la première image directement dans l'embed
        if self.uploaded_images:
            ext = ".png"
            first_name = self.uploaded_images[0][0]
            if "." in first_name:
                ext = "." + first_name.rsplit(".", 1)[1].lower()
            embed.set_image(url=f"attachment://verif_proof_0{ext}")
        elif self.proof:
            img_match = re.search(r'(https?://\S+\.(?:png|jpg|jpeg|gif|webp)(?:\?\S*)?)', self.proof, re.IGNORECASE)
            if img_match:
                embed.set_image(url=img_match.group(1))

        footer_text = f"{guild.name} • Pôle vérification • {self.verdict} • Aujourd'hui à {now_utc.strftime('%H:%M')}"
        embed.set_footer(text=footer_text, icon_url=guild.icon.url if guild.icon else None)

        # Boutons publics attachés au rapport
        public_view = discord.ui.View(timeout=None)
        public_view.add_item(discord.ui.Button(
            label="Profil Discord",
            url=f"https://discord.com/users/{self.target_id}",
            style=discord.ButtonStyle.link,
            emoji="👤"
        ))

        if self.proof:
            link_match = re.search(r'(https?://\S+)', self.proof)
            if link_match:
                public_view.add_item(discord.ui.Button(
                    label="Voir les liens",
                    url=link_match.group(1),
                    style=discord.ButtonStyle.link,
                    emoji="📎"
                ))

        return embed, public_view


class VerifPlayerModal(discord.ui.Modal, title="Joueur / Identifiant Discord"):
    def __init__(self, panel_view, session: VerifSession):
        super().__init__()
        self.panel_view = panel_view
        self.session = session
        default_val = str(session.target_id) if session.target_id else ""
        self.player_input = discord.ui.TextInput(
            label="ID Discord ou @Mention du Joueur",
            placeholder="Ex: 586264077978828823 ou @Joueur",
            default=default_val,
            required=True,
            max_length=100
        )
        self.add_item(self.player_input)

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.player_input.value.strip()
        match = re.search(r'\d+', raw)
        if not match:
            return await interaction.response.send_message("❌ Identifiant Discord invalide.", ephemeral=True)

        user_id = int(match.group())
        self.session.target_id = user_id

        member = interaction.guild.get_member(user_id)
        if not member:
            try:
                member = await interaction.guild.fetch_member(user_id)
            except Exception:
                member = None

        if member:
            self.session.target_name = member.name
            self.session.target_display_name = member.display_name
            self.session.target_mention = member.mention
            self.session.target_avatar_url = member.display_avatar.url if member.display_avatar else None
        else:
            self.session.target_name = f"Utilisateur_{user_id}"
            self.session.target_display_name = f"Utilisateur_{user_id}"
            self.session.target_mention = f"<@{user_id}>"
            self.session.target_avatar_url = None

        embed = self.session.build_panel_embed()
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class VerifUuidModal(discord.ui.Modal, title="UUID FiveM / Identifiant en jeu"):
    def __init__(self, panel_view, session: VerifSession):
        super().__init__()
        self.panel_view = panel_view
        self.session = session
        self.uuid_input = discord.ui.TextInput(
            label="UUID FiveM / In-Game",
            placeholder="Ex: vyw085 ou 1042",
            default=session.uuid or "",
            required=True,
            max_length=100
        )
        self.add_item(self.uuid_input)

    async def on_submit(self, interaction: discord.Interaction):
        val = self.uuid_input.value.strip()
        self.session.uuid = val if val else None
        embed = self.session.build_panel_embed()
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class VerifCheatModal(discord.ui.Modal, title="Logiciel ou Cheat Détecté"):
    def __init__(self, panel_view, session: VerifSession):
        super().__init__()
        self.panel_view = panel_view
        self.session = session
        self.cheat_input = discord.ui.TextInput(
            label="Nom du Cheat (ou 'Aucun')",
            placeholder="Ex: RedEngine, Eulen, Skript (ou taper 'Aucun')",
            default=session.cheat_found or "",
            required=True,
            max_length=100
        )
        self.add_item(self.cheat_input)

    async def on_submit(self, interaction: discord.Interaction):
        val = self.cheat_input.value.strip()
        if val.lower() in ["aucun", "rien", "clean", "none", "0", "non", "pas de cheat", ""]:
            self.session.cheat_found = "Aucun (Clean)"
            self.session.is_cheat = False
            self.session.verdict = "🟢 RIEN TROUVÉ"
        else:
            self.session.cheat_found = val
            self.session.is_cheat = True
            self.session.verdict = f"🔴 CHEAT TROUVÉ : {val.upper()}"

        embed = self.session.build_panel_embed()
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class VerifProofModal(discord.ui.Modal, title="Preuves & Liens Externes"):
    def __init__(self, panel_view, session: VerifSession):
        super().__init__()
        self.panel_view = panel_view
        self.session = session
        self.proof_input = discord.ui.TextInput(
            label="Liens Web (Medal, Clips, Logs)",
            style=discord.TextStyle.paragraph,
            placeholder="Ex:\nhttps://medal.tv/clip/...\nhttps://youtube.com/...",
            default=session.proof or "",
            required=False,
            max_length=1500
        )
        self.add_item(self.proof_input)

    async def on_submit(self, interaction: discord.Interaction):
        val = self.proof_input.value.strip()
        self.session.proof = val if val else None
        embed = self.session.build_panel_embed()
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class VerifMenuSelect(discord.ui.Select):
    def __init__(self, session: VerifSession):
        self.session = session
        options = [
            discord.SelectOption(
                label="ID Discord / Joueur",
                value="set_player",
                description="Renseigner ou modifier l'identifiant Discord du joueur",
                emoji="🆔"
            ),
            discord.SelectOption(
                label="UUID FiveM / In-Game",
                value="set_uuid",
                description="Renseigner l'identifiant FiveM / UUID en jeu",
                emoji="🔑"
            ),
            discord.SelectOption(
                label="Ajouter une image (Ctrl+V)",
                value="paste_image",
                description="Coller une capture d'écran directement dans le salon",
                emoji="📸"
            ),
            discord.SelectOption(
                label="Cheat trouvé",
                value="set_cheat",
                description="Indiquer le cheat détecté ou marquer 'Aucun'",
                emoji="🎯"
            ),
            discord.SelectOption(
                label="Clean PC (Fichiers supprimés)",
                value="toggle_clean_pc",
                description="Basculer entre 'Non (Intact)' et 'Oui (Fichiers supprimés)'",
                emoji="🧹"
            ),
            discord.SelectOption(
                label="Reset PC après sanction",
                value="toggle_reset_pc",
                description="Basculer entre 'Non' et 'Oui (PC Réinitialisé)'",
                emoji="🔄"
            ),
            discord.SelectOption(
                label="Liens de Preuves (Medal / Web)",
                value="set_proof",
                description="Ajouter des liens de vidéos Medal ou logs textuels",
                emoji="📎"
            ),
            discord.SelectOption(
                label="Supprimer les images Ctrl+V",
                value="clear_images",
                description="Retirer toutes les captures d'écran ajoutées",
                emoji="🗑️"
            ),
            discord.SelectOption(
                label="Verdict : Rien trouvé (Clean)",
                value="verdict_clean",
                description="Définir le verdict officiel sur : RIEN TROUVÉ",
                emoji="🟢"
            ),
            discord.SelectOption(
                label="Verdict : Cheat / Tricherie",
                value="verdict_cheat",
                description="Définir le verdict officiel sur : CHEAT TROUVÉ",
                emoji="🔴"
            ),
            discord.SelectOption(
                label="Verdict : Refus de vérification",
                value="verdict_refusal",
                description="Définir le verdict officiel sur : REFUS DE VÉRIFICATION",
                emoji="🟠"
            ),
            discord.SelectOption(
                label="Verdict : PC Clean / Fichiers supprimés",
                value="verdict_pc_clean",
                description="Définir le verdict sur : FICHIERS SUPPRIMÉS / RESET",
                emoji="⚠️"
            ),
        ]
        super().__init__(
            placeholder="⚙️ Choisir une catégorie à renseigner...",
            min_values=1,
            max_values=1,
            options=options,
            row=0
        )

    async def callback(self, interaction: discord.Interaction):
        selected = self.values[0]

        if selected == "set_player":
            await interaction.response.send_modal(VerifPlayerModal(self.view, self.session))
        elif selected == "set_uuid":
            await interaction.response.send_modal(VerifUuidModal(self.view, self.session))
        elif selected == "set_cheat":
            await interaction.response.send_modal(VerifCheatModal(self.view, self.session))
        elif selected == "paste_image":
            await self.view.handle_image_paste(interaction)
        elif selected == "clear_images":
            self.session.uploaded_images.clear()
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)
            await interaction.followup.send("🗑️ Toutes les captures d'écran ont été retirées du rapport.", ephemeral=True)
        elif selected == "set_proof":
            await interaction.response.send_modal(VerifProofModal(self.view, self.session))
        elif selected == "toggle_clean_pc":
            if self.session.clean_pc is None or "Non" in self.session.clean_pc:
                self.session.clean_pc = "Oui"
            else:
                self.session.clean_pc = "Non"
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)
        elif selected == "toggle_reset_pc":
            if self.session.reset_pc is None or "Non" in self.session.reset_pc:
                self.session.reset_pc = "Oui"
            else:
                self.session.reset_pc = "Non"
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)
        elif selected == "verdict_clean":
            self.session.verdict = "🟢 RIEN TROUVÉ"
            self.session.is_cheat = False
            if not self.session.cheat_found:
                self.session.cheat_found = "Aucun (Clean)"
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)
        elif selected == "verdict_cheat":
            self.session.is_cheat = True
            if self.session.cheat_found and self.session.cheat_found != "Aucun (Clean)":
                self.session.verdict = f"🔴 CHEAT TROUVÉ : {self.session.cheat_found.upper()}"
            else:
                self.session.verdict = "🔴 CHEAT TROUVÉ"
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)
        elif selected == "verdict_refusal":
            self.session.verdict = "🟠 REFUS DE VÉRIFICATION"
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)
        elif selected == "verdict_pc_clean":
            self.session.verdict = "⚠️ FICHIERS SUPPRIMÉS / RESET"
            embed = self.session.build_panel_embed()
            await interaction.response.edit_message(embed=embed, view=self.view)


class VerifPanelView(discord.ui.View):
    def __init__(self, session: VerifSession, bot: commands.Bot, panel_message=None):
        super().__init__(timeout=1800)  # 30 minutes de timeout
        self.session = session
        self.bot = bot
        self.panel_message = panel_message
        self.menu_select = VerifMenuSelect(session)
        self.add_item(self.menu_select)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.session.verifier.id:
            await interaction.response.send_message("❌ Ce panel de vérification est réservé au membre du staff qui l'a ouvert.", ephemeral=True)
            return False
        return True

    async def handle_image_paste(self, interaction: discord.Interaction):
        """Procédure pour capturer une image collée par Ctrl+V directement dans le salon"""
        await interaction.response.send_message(
            "📸 **Collez votre capture d'écran directement dans ce salon (`Ctrl + V` puis Entrée).**\n"
            "*(Le bot va récupérer l'image, supprimer votre message pour garder le salon propre, et l'ajouter au rapport. Vous avez 90 secondes. Tapez `annuler` pour quitter)*",
            ephemeral=True
        )

        def check(m: discord.Message):
            return m.author.id == interaction.user.id and m.channel.id == interaction.channel.id

        try:
            user_msg = await self.bot.wait_for("message", check=check, timeout=90.0)
        except asyncio.TimeoutError:
            return await interaction.followup.send("⌛ Temps écoulé, aucune image reçue.", ephemeral=True)

        if user_msg.content.strip().lower() in ["annuler", "cancel"]:
            try:
                await user_msg.delete()
            except Exception:
                pass
            return await interaction.followup.send("❌ Ajout d'image annulé.", ephemeral=True)

        if not user_msg.attachments:
            return await interaction.followup.send(
                "⚠️ Aucun fichier ou capture détecté dans votre message. Veuillez refaire `Ctrl+V` avec une image.",
                ephemeral=True
            )

        added = 0
        for att in user_msg.attachments:
            is_img = (att.content_type and att.content_type.startswith("image")) or any(
                att.filename.lower().endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".webp", ".gif"]
            )
            if is_img:
                raw_bytes = await att.read()
                self.session.uploaded_images.append((att.filename, raw_bytes))
                added += 1

        try:
            await user_msg.delete()
        except Exception:
            pass

        if added > 0:
            new_embed = self.session.build_panel_embed()
            if self.panel_message:
                try:
                    await self.panel_message.edit(embed=new_embed, view=self)
                except Exception:
                    pass

            await interaction.followup.send(
                f"✅ **{added} capture(s) d'écran ajoutée(s) avec succès via Ctrl+V !**\nTotal images dans le rapport : `{len(self.session.uploaded_images)}`",
                ephemeral=True
            )
        else:
            await interaction.followup.send("⚠️ Les fichiers envoyés ne semblent pas être des images valides.", ephemeral=True)

    @discord.ui.button(label="Image (Ctrl+V)", style=discord.ButtonStyle.primary, emoji="📸", row=1)
    async def btn_image(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_image_paste(interaction)

    @discord.ui.button(label="Envoyer", style=discord.ButtonStyle.success, emoji="✅", row=1)
    async def btn_send(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.session.target_id:
            return await interaction.response.send_message(
                "❌ **L'ID Discord est obligatoire pour envoyer.**\nUtilisez le menu déroulant ci-dessus pour définir le joueur.",
                ephemeral=True
            )

        await interaction.response.defer(ephemeral=True)

        final_embed, public_view = self.session.build_final_report(interaction.guild)

        # 1. Envoi dans le salon actuel avec les images en pièces jointes
        files_current = self.session.get_files()
        try:
            pub_msg = await interaction.channel.send(embed=final_embed, files=files_current, view=public_view)
        except Exception as e:
            return await interaction.followup.send(f"❌ Erreur lors de la publication dans ce salon : {e}", ephemeral=True)

        # 2. Envoi facultatif dans le salon de logs de vérification s'il est configuré
        config = await database.get_guild_config(interaction.guild.id) or {}
        verif_log_id = config.get("verif_log_channel_id")
        if verif_log_id and int(verif_log_id) != interaction.channel.id:
            try:
                log_chan = interaction.guild.get_channel(int(verif_log_id))
                if log_chan:
                    files_log = self.session.get_files()
                    await log_chan.send(embed=final_embed, files=files_log, view=public_view)
            except Exception:
                pass

        # 3. Confirmation dans le panel éphémère
        await interaction.followup.send(
            f"✅ **Rapport de vérification publié avec succès !**\nSalon : {interaction.channel.mention} • [Accéder au rapport]({pub_msg.jump_url})",
            ephemeral=True
        )

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.danger, emoji="🗑️", row=1)
    async def btn_cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="❌ **Session de vérification annulée.**", embed=None, view=None)


class VerificationCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def is_staff(self, member: discord.Member) -> bool:
        return (
            member.guild_permissions.administrator
            or member.guild_permissions.manage_messages
            or member.guild_permissions.moderate_members
            or member.id == member.guild.owner_id
        )

    @app_commands.command(name="verif", description="Ouvre le panel de vérification joueur / PC Check FiveM")
    @app_commands.describe(
        membre="Le joueur à vérifier (optionnel)",
        uuid="L'UUID FiveM ou identifiant en jeu (optionnel)"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def verif_cmd(self, interaction: discord.Interaction, membre: discord.Member = None, uuid: str = None):
        if not self.is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ Vous n'avez pas les permissions requises (`Gérer les messages` ou `Modérer les membres`) pour utiliser cette commande.",
                ephemeral=True
            )

        session = VerifSession(verifier=interaction.user, target_member=membre, uuid=uuid)
        panel_view = VerifPanelView(session=session, bot=self.bot)
        embed = session.build_panel_embed()

        await interaction.response.send_message(embed=embed, view=panel_view, ephemeral=True)
        try:
            panel_msg = await interaction.original_response()
            panel_view.panel_message = panel_msg
        except Exception:
            pass

    @commands.command(name="verif")
    async def prefix_verif(self, ctx: commands.Context, target: str = None, uuid: str = None):
        """Commande préfixe !verif ou +verif"""
        if not self.is_staff(ctx.author):
            return await ctx.send("❌ Vous n'avez pas la permission d'utiliser cette commande.", delete_after=6)

        target_member = None
        if target:
            match = re.search(r'\d+', target)
            if match:
                uid = int(match.group())
                target_member = ctx.guild.get_member(uid)
                if not target_member:
                    try:
                        target_member = await ctx.guild.fetch_member(uid)
                    except Exception:
                        target_member = None

        session = VerifSession(verifier=ctx.author, target_member=target_member, uuid=uuid)
        panel_view = VerifPanelView(session=session, bot=self.bot)
        embed = session.build_panel_embed()

        try:
            await ctx.message.delete()
        except Exception:
            pass

        panel_msg = await ctx.send(
            content=f"🔍 Panel de vérification pour {ctx.author.mention} :",
            embed=embed,
            view=panel_view
        )
        panel_view.panel_message = panel_msg

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        content = message.content.strip()
        if content.startswith("+verif"):
            if not self.is_staff(message.author):
                return

            parts = content.split()
            target_str = parts[1] if len(parts) > 1 else None
            uuid_str = parts[2] if len(parts) > 2 else None

            target_member = None
            if target_str:
                match = re.search(r'\d+', target_str)
                if match:
                    uid = int(match.group())
                    target_member = message.guild.get_member(uid)
                    if not target_member:
                        try:
                            target_member = await message.guild.fetch_member(uid)
                        except Exception:
                            target_member = None

            session = VerifSession(verifier=message.author, target_member=target_member, uuid=uuid_str)
            panel_view = VerifPanelView(session=session, bot=self.bot)
            embed = session.build_panel_embed()

            try:
                await message.delete()
            except Exception:
                pass

            panel_msg = await message.channel.send(
                content=f"🔍 Panel de vérification pour {message.author.mention} :",
                embed=embed,
                view=panel_view
            )
            panel_view.panel_message = panel_msg


async def setup(bot):
    await bot.add_cog(VerificationCog(bot))
