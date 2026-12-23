import discord
from discord.ext import commands
from discord import app_commands
import database
import re

class VouchCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="vouch", description="⭐ Laisser un avis / vouch Ghost")
    @app_commands.describe(
        vendeur="Le vendeur (ex: @Membre, @boutique, +boutique, Site...)",
        produit="L'offre / produit Ghost acheté",
        note="La note sur 5 étoiles",
        preuve_fichier="Fichier d'image / capture de preuve (optionnel)",
        preuve_url="Lien d'image / preuve (optionnel)"
    )
    @app_commands.choices(produit=[
        app_commands.Choice(name="👑 Ghost Lifetime + VIP", value="Ghost Lifetime + VIP"),
        app_commands.Choice(name="💎 Ghost Lifetime", value="Ghost Lifetime"),
        app_commands.Choice(name="📅 Ghost 1 Month", value="Ghost 1 Month"),
        app_commands.Choice(name="⏳ Ghost 1 Week", value="Ghost 1 Week"),
    ])
    @app_commands.choices(note=[
        app_commands.Choice(name="⭐⭐⭐⭐⭐ 5/5 - Excellent", value=5),
        app_commands.Choice(name="⭐⭐⭐⭐☆ 4/5 - Très bien", value=4),
        app_commands.Choice(name="⭐⭐⭐☆☆ 3/5 - Moyen", value=3),
        app_commands.Choice(name="⭐⭐☆☆☆ 2/5 - Passable", value=2),
        app_commands.Choice(name="⭐☆☆☆☆ 1/5 - Mauvais", value=1),
    ])
    async def vouch(
        self,
        interaction: discord.Interaction,
        vendeur: str,
        produit: app_commands.Choice[str],
        note: app_commands.Choice[int],
        preuve_fichier: discord.Attachment = None,
        preuve_url: str = None
    ):
        vendeur_raw = vendeur.strip()
        rating_val = note.value
        product_name = produit.value

        # 0. Vérification obligatoire du rôle Customer / Client
        config = await database.get_guild_config(interaction.guild.id) or {}
        req_role_id = config.get("vouch_required_role_id")

        has_customer_role = False
        if interaction.user.guild_permissions.administrator:
            has_customer_role = True
        elif req_role_id and str(req_role_id).strip() not in ["0", "None", ""]:
            try:
                r_id = int(str(req_role_id).strip())
                has_customer_role = any(r.id == r_id for r in interaction.user.roles)
            except Exception:
                pass
        else:
            # Détection automatique d'un rôle "customer", "client", "buyer", "acheteur" ou "vip"
            user_roles = [r.name.lower() for r in interaction.user.roles]
            has_customer_role = any(any(kw in r_name for kw in ["customer", "client", "buyer", "acheteur", "vip"]) for r_name in user_roles)

        if not has_customer_role:
            return await interaction.response.send_message(
                "❌ **Accès refusé** : Vous devez obligatoirement posséder le rôle **Customer** (Client) pour pouvoir utiliser la commande `/vouch`.",
                ephemeral=True
            )

        target_member = None
        target_id_str = vendeur_raw
        vendeur_display = vendeur_raw

        # 1. Vérifier si c'est @boutique, +boutique, site, etc.
        v_clean = vendeur_raw.lower().replace("+", "").replace("@", "").strip()
        if v_clean in ["boutique", "shop", "store"]:
            vendeur_display = "🛒 Boutique (Ghost)"
            target_id_str = "boutique"
        elif v_clean in ["site", "siteweb", "site web", "ghost"]:
            vendeur_display = "🌐 Site Web (Ghost)"
            target_id_str = "site"
        else:
            # 2. Vérifier si c'est une mention de membre Discord ou un ID
            id_match = re.search(r'\d{17,20}', vendeur_raw)
            if id_match:
                try:
                    m_id = int(id_match.group(0))
                    target_member = interaction.guild.get_member(m_id)
                    if target_member:
                        target_id_str = str(target_member.id)
                        vendeur_display = target_member.mention
                except Exception:
                    pass

        # Éviter l'auto-vouch si mention de soi-même
        if target_member and target_member.id == interaction.user.id:
            return await interaction.response.send_message("❌ Vous ne pouvez pas vous laisser un avis à vous-même.", ephemeral=True)

        proof_final = None
        if preuve_fichier:
            proof_final = preuve_fichier.url
        elif preuve_url and preuve_url.strip():
            proof_final = preuve_url.strip()

        # Enregistrer en base de données
        await database.add_vouch(
            interaction.guild.id,
            target_id_str,
            interaction.user.id,
            rating_val,
            f"Achat vérifié : {product_name}",
            proof_final,
            product_name
        )

        # Récupérer les statistiques
        stats = await database.get_user_vouch_stats(interaction.guild.id, target_id_str)

        # Étoiles visuelles
        stars_str = "⭐" * rating_val + "☆" * (5 - rating_val)

        embed = discord.Embed(
            title="⭐ NOUVEL AVIS / VOUCH GHOST ENREGISTRÉ",
            color=discord.Color.gold(),
            timestamp=discord.utils.utcnow()
        )
        if target_member:
            embed.set_thumbnail(url=target_member.display_avatar.url)
        elif interaction.guild.icon:
            embed.set_thumbnail(url=interaction.guild.icon.url)

        embed.add_field(name="👤 Vendeur", value=vendeur_display, inline=True)
        embed.add_field(name="✍️ Client", value=f"{interaction.user.mention}", inline=True)
        embed.add_field(name="📦 Produit Acheté", value=f"**{product_name}**", inline=False)
        embed.add_field(name="⭐ Note", value=f"**{stars_str}** ({rating_val}/5)", inline=True)
        
        display_name_stats = target_member.display_name if target_member else vendeur_display
        embed.add_field(
            name=f"📊 Réputation ({display_name_stats})",
            value=f"**Total :** `{stats['count']}` avis validé(s) • **Moyenne :** `{stats['avg_rating']}/5.0 ⭐`",
            inline=False
        )

        if proof_final:
            embed.set_image(url=proof_final)

        embed.set_footer(
            text=f"{interaction.guild.name} • Système de Vouch Ghost",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )

        # Réponse dans le salon actuel
        await interaction.response.send_message(embed=embed)

        # Envoyer également dans le salon Vouch configuré s'il existe et est différent
        config = await database.get_guild_config(interaction.guild.id) or {}
        vouch_channel_id = config.get("vouch_channel_id")
        if vouch_channel_id and int(vouch_channel_id) != interaction.channel_id:
            try:
                vouch_channel = interaction.guild.get_channel(int(vouch_channel_id))
                if vouch_channel:
                    await vouch_channel.send(embed=embed)
            except Exception as e:
                print(f"[Vouch Log Channel] Erreur d'envoi: {e}")

    @app_commands.command(name="vouches", description="📊 Consulter la réputation et les avis")
    @app_commands.describe(vendeur="Le vendeur (ex: @Membre, @boutique, +boutique, Site...)")
    async def vouches(self, interaction: discord.Interaction, vendeur: str = None):
        target_raw = (vendeur or "").strip()
        target_id_str = str(interaction.user.id)
        target_display = interaction.user.display_name
        avatar_url = interaction.user.display_avatar.url

        if target_raw:
            v_clean = target_raw.lower().replace("+", "").replace("@", "").strip()
            if v_clean in ["boutique", "shop", "store"]:
                target_id_str = "boutique"
                target_display = "Boutique (Ghost)"
                avatar_url = interaction.guild.icon.url if interaction.guild.icon else None
            elif v_clean in ["site", "siteweb", "site web", "ghost"]:
                target_id_str = "site"
                target_display = "Site Web (Ghost)"
                avatar_url = interaction.guild.icon.url if interaction.guild.icon else None
            else:
                id_match = re.search(r'\d{17,20}', target_raw)
                if id_match:
                    try:
                        m = interaction.guild.get_member(int(id_match.group(0)))
                        if m:
                            target_id_str = str(m.id)
                            target_display = m.display_name
                            avatar_url = m.display_avatar.url
                    except Exception:
                        pass
                else:
                    target_id_str = target_raw
                    target_display = target_raw

        stats = await database.get_user_vouch_stats(interaction.guild.id, target_id_str)
        recent_vouches = await database.get_user_vouches(interaction.guild.id, target_id_str, limit=5)

        embed = discord.Embed(
            title=f"📊 Profil de Vouch - {target_display}",
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        if avatar_url:
            embed.set_thumbnail(url=avatar_url)
        embed.add_field(name="🔢 Nombre Total d'Avis", value=f"`{stats['count']}` avis validé(s)", inline=True)
        embed.add_field(name="⭐ Note Moyenne", value=f"`{stats['avg_rating']}/5.0 ⭐`", inline=True)

        if not recent_vouches:
            embed.add_field(name="📜 Derniers Avis", value="*Aucun avis enregistré pour le moment.*", inline=False)
        else:
            vouches_text = ""
            for v in recent_vouches:
                author_m = interaction.guild.get_member(v["author_id"])
                author_name = author_m.mention if author_m else f"<@{v['author_id']}>"
                prod_label = f"**{v.get('product', 'Ghost')}**"
                stars = "⭐" * int(v.get('rating', 5))
                date_str = v.get("timestamp", "").split(".")[0]
                proof_str = f" [📷 Preuve]({v['proof']})" if v.get("proof") else ""
                vouches_text += f"• {stars} • {prod_label} — par {author_name} ({date_str}){proof_str}\n"
            
            embed.add_field(name="📜 Derniers Avis Reçus", value=vouches_text[:1024], inline=False)

        embed.set_footer(
            text=f"{interaction.guild.name} • Système de Vouch Ghost",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )

        await interaction.response.send_message(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(VouchCog(bot))
