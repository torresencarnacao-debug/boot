import os
import discord
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont, ImageSequence
import io
import aiohttp

class WelcomeCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        
        # Thèmes de cartes d'accueil PIL (blobs colorés en arrière-plan)
        self.THEMES = {
            "neon_purple": {
                "bg": (10, 10, 18),
                "glow": (114, 137, 218),
                "glow_secondary": (139, 92, 246)
            },
            "deep_blue": {
                "bg": (5, 9, 20),
                "glow": (0, 180, 216),
                "glow_secondary": (0, 119, 182)
            },
            "emerald_sunset": {
                "bg": (3, 12, 8),
                "glow": (46, 204, 113),
                "glow_secondary": (39, 174, 96)
            },
            "classic_dark": {
                "bg": (26, 26, 26),
                "glow": (114, 137, 218),
                "glow_secondary": (153, 170, 181)
            }
        }

    def parse_hex_color(self, hex_str, default=(255, 255, 255)):
        try:
            hex_str = hex_str.lstrip('#')
            return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))
        except Exception:
            return default

    def draw_card_elements(self, draw, image, member, config, is_leave, tagline, username, count_text, neon_color, avatar_rounded, fonts):
        # 1. Dessiner un cadre néon autour du canvas entier
        draw.rectangle([0, 0, 900, 350], outline=neon_color + (50,), width=8)
        draw.rectangle([3, 3, 897, 347], outline=neon_color + (255,), width=2)
        
        # 2. Dessiner les textes
        font_tagline, font_username, font_count = fonts
        draw.text((330, 95), tagline, font=font_tagline, fill=neon_color + (255,))
        draw.text((330, 135), username, font=font_username, fill=(255, 255, 255, 255))
        draw.text((330, 215), count_text, font=font_count, fill=(170, 175, 185, 255))
        
        # 3. Dessiner le halo de l'avatar et coller l'avatar
        if avatar_rounded:
            draw.ellipse([54, 69, 266, 281], fill=None, outline=neon_color + (30,), width=8) # Halo externe
            draw.ellipse([58, 73, 262, 277], fill=None, outline=neon_color + (100,), width=4) # Halo moyen
            draw.ellipse([60, 75, 260, 275], fill=None, outline=neon_color + (255,), width=2) # Contour précis
            image.paste(avatar_rounded, (60, 75), avatar_rounded)

    async def generate_welcome_image(self, member: discord.Member, config: dict, is_leave: bool = False) -> io.BytesIO:
        width, height = 900, 350
        
        # Récupérer la config du thème ou du custom
        welcome_image_mode = config.get("goodbye_image_mode" if is_leave else "welcome_image_mode", "generated")
        welcome_image_url = config.get("goodbye_image_url" if is_leave else "welcome_image_url", "")
        
        theme_name = config.get("welcome_image_bg", "neon_purple")
        theme = self.THEMES.get(theme_name, self.THEMES["neon_purple"])
        
        # Parse la couleur néon choisie
        neon_color_hex = config.get("welcome_image_color", "#ffffff")
        neon_color = self.parse_hex_color(neon_color_hex, theme["glow"])
        
        # Charger les polices (Arial par défaut sous Windows, sinon police brute)
        try:
            font_path_bold = "arialbd.ttf"
            font_path_regular = "arial.ttf"
            
            font_tagline = ImageFont.truetype(font_path_bold, 20)
            font_username = ImageFont.truetype(font_path_bold, 50)
            font_count = ImageFont.truetype(font_path_regular, 24)
        except IOError:
            font_tagline = ImageFont.load_default()
            font_username = ImageFont.load_default()
            font_count = ImageFont.load_default()
            
        # Préparer les textes à droite de l'avatar (x=330)
        tagline = "AUREVOIR DE LA PART DU STAFF" if is_leave else "BIENVENUE SUR LE SERVEUR"
        username = f"{member.name}#{member.discriminator}" if member.discriminator and member.discriminator != "0" else member.name
        
        count_val = member.guild.member_count
        if is_leave:
            count_text = f"Nous ne sommes plus que {count_val} membres."
        else:
            count_text = f"Tu es le #{count_val}ème membre du serveur !"
            
        # Rendre le pseudo avec redimensionnement dynamique
        max_width = width - 330 - 40 # 530px maximum
        username_font_size = 50
        try:
            font_username_scaled = ImageFont.truetype("arialbd.ttf", username_font_size)
            while font_username_scaled.getbbox(username)[2] > max_width and username_font_size > 20:
                username_font_size -= 2
                font_username_scaled = ImageFont.truetype("arialbd.ttf", username_font_size)
        except IOError:
            font_username_scaled = font_username
            
        fonts = (font_tagline, font_username_scaled, font_count)
        
        # Récupérer l'avatar de l'utilisateur
        avatar_url = member.avatar.url if member.avatar else member.default_avatar.url
        avatar_bytes = None
        avatar_rounded = None
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(str(avatar_url)) as resp:
                    if resp.status == 200:
                        avatar_bytes = await resp.read()
                        avatar_image = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
                        avatar_size = 200
                        avatar_image = avatar_image.resize((avatar_size, avatar_size))
                        mask = Image.new('L', (avatar_size, avatar_size), 0)
                        mask_draw = ImageDraw.Draw(mask)
                        mask_draw.ellipse((0, 0, avatar_size, avatar_size), fill=255)
                        avatar_rounded = Image.new('RGBA', (avatar_size, avatar_size), (0,0,0,0))
                        avatar_rounded.paste(avatar_image, (0, 0), mask)
        except Exception as e:
            print(f"[Welcome Image] Impossible de charger l'avatar: {e}")

        # Si le mode est custom et qu'il y a une URL valide, on l'utilise en arrière-plan
        custom_bg = None
        if welcome_image_mode == "custom" and welcome_image_url:
            try:
                async with aiohttp.ClientSession(headers=headers) as session:
                    async with session.get(welcome_image_url) as resp:
                        # Giphy returns 404 for direct link downloads but still serves the image data
                        if resp.status in (200, 404):
                            custom_bg_bytes = await resp.read()
                            custom_bg = Image.open(io.BytesIO(custom_bg_bytes))
                        else:
                            print(f"[Welcome Image] Custom URL returned status: {resp.status}")
            except Exception as e:
                print(f"[Welcome Image] Impossible de charger le fond personnalisé, repli sur le thème par défaut: {e}")

        # Cas 1 : Fond personnalisé (GIF ou Image Statique)
        if custom_bg:
            try:
                is_animated = getattr(custom_bg, "is_animated", False)
                
                # Récupérer l'utilisateur complet pour sa bannière
                user = None
                banner_rounded = None
                avatar_square = None
                try:
                    user = await self.bot.fetch_user(member.id)
                except Exception as e:
                    print(f"[Welcome Image] Impossible de fetch l'utilisateur pour sa bannière: {e}")
                    
                if user and user.banner:
                    try:
                        async with aiohttp.ClientSession(headers=headers) as session:
                            async with session.get(str(user.banner.url)) as resp:
                                if resp.status == 200:
                                    banner_bytes = await resp.read()
                                    banner_img = Image.open(io.BytesIO(banner_bytes)).convert("RGBA")
                                    b_width, b_height = 500, 200
                                    banner_img = banner_img.resize((b_width, b_height), Image.Resampling.LANCZOS)
                                    mask = Image.new('L', (b_width, b_height), 0)
                                    mask_draw = ImageDraw.Draw(mask)
                                    mask_draw.rounded_rectangle([0, 0, b_width, b_height], radius=20, fill=255)
                                    banner_rounded = Image.new('RGBA', (b_width, b_height), (0,0,0,0))
                                    banner_rounded.paste(banner_img, (0, 0), mask)
                    except Exception as e:
                        print(f"[Welcome Image] Impossible de charger la bannière de profil: {e}")

                # Si pas de bannière, on utilise l'avatar sous format carré avec bords arrondis
                if not banner_rounded and avatar_bytes:
                    try:
                        avatar_img = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
                        av_size = 180
                        avatar_img = avatar_img.resize((av_size, av_size), Image.Resampling.LANCZOS)
                        mask = Image.new('L', (av_size, av_size), 0)
                        mask_draw = ImageDraw.Draw(mask)
                        mask_draw.rounded_rectangle([0, 0, av_size, av_size], radius=24, fill=255)
                        avatar_square = Image.new('RGBA', (av_size, av_size), (0,0,0,0))
                        avatar_square.paste(avatar_img, (0, 0), mask)
                    except Exception as e:
                        print(f"[Welcome Image] Impossible de formater l'avatar square: {e}")

                # Helper de dessin pour le mode épuré custom (sans textes, sans cercles ronds)
                def process_custom_frame(frame_rgba):
                    draw = ImageDraw.Draw(frame_rgba)
                    # 1. Cadre extérieur néon
                    draw.rectangle([0, 0, 900, 350], outline=neon_color + (50,), width=8)
                    draw.rectangle([3, 3, 897, 347], outline=neon_color + (255,), width=2)
                    
                    # 2. Centrer l'élément (Bannière ou Avatar)
                    if banner_rounded:
                        bx = (900 - 500) // 2
                        by = (350 - 200) // 2
                        # Bordure néon lueur pour la bannière
                        draw.rounded_rectangle([bx - 2, by - 2, bx + 500 + 2, by + 200 + 2], radius=22, outline=neon_color + (255,), width=2)
                        draw.rounded_rectangle([bx - 6, by - 6, bx + 500 + 6, by + 200 + 6], radius=24, outline=neon_color + (50,), width=4)
                        frame_rgba.paste(banner_rounded, (bx, by), banner_rounded)
                    elif avatar_square:
                        ax = (900 - 180) // 2
                        ay = (350 - 180) // 2
                        # Bordure néon lueur pour l'avatar square
                        draw.rounded_rectangle([ax - 2, ay - 2, ax + 180 + 2, ay + 180 + 2], radius=26, outline=neon_color + (255,), width=2)
                        draw.rounded_rectangle([ax - 6, ay - 6, ax + 180 + 6, ay + 180 + 6], radius=28, outline=neon_color + (50,), width=4)
                        frame_rgba.paste(avatar_square, (ax, ay), avatar_square)

                if is_animated:
                    frames = []
                    durations = []
                    frame_count = 0
                    
                    for frame in ImageSequence.Iterator(custom_bg):
                        frame_count += 1
                        if frame_count > 45:
                            break
                        
                        frame_rgba = frame.copy().convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
                        process_custom_frame(frame_rgba)
                        
                        frames.append(frame_rgba.convert("P", palette=Image.Palette.ADAPTIVE))
                        durations.append(frame.info.get("duration", 100))
                    
                    if frames:
                        buffer = io.BytesIO()
                        frames[0].save(
                            buffer,
                            format="GIF",
                            save_all=True,
                            append_images=frames[1:],
                            duration=durations,
                            loop=0,
                            optimize=True
                        )
                        buffer.seek(0)
                        return buffer
                else:
                    frame_rgba = custom_bg.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
                    process_custom_frame(frame_rgba)
                    
                    final_image = frame_rgba.convert("RGB")
                    buffer = io.BytesIO()
                    final_image.save(buffer, format="PNG")
                    buffer.seek(0)
                    return buffer
            except Exception as e:
                print(f"[Welcome Image] Erreur lors du traitement du fond personnalisé, repli: {e}")


        # Cas 2 : Thème généré par défaut (PIL)
        background = Image.new('RGBA', (width, height), color=theme["bg"] + (255,))
        draw = ImageDraw.Draw(background)
        
        # Dessiner les blobs du thème
        draw.ellipse([-150, -150, 300, 300], fill=theme["glow"] + (18,))
        draw.ellipse([650, 150, 1050, 550], fill=theme["glow_secondary"] + (18,))
        
        # Dessiner le reste
        self.draw_card_elements(draw, background, member, config, is_leave, tagline, username, count_text, neon_color, avatar_rounded, fonts)
        
        final_image = background.convert("RGB")
        buffer = io.BytesIO()
        final_image.save(buffer, format="PNG")
        buffer.seek(0)
        return buffer

    def parse_variables(self, text: str, member: discord.Member) -> str:
        if not text:
            return ""
        return text.replace("{user}", member.name)\
                   .replace("{mention}", member.mention)\
                   .replace("{server}", member.guild.name)\
                   .replace("{count}", str(member.guild.member_count))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(member.guild.id):
                return

        import database
        config = await database.get_guild_config(member.guild.id)
        if not config:
            return

        # 1. Système d'Auto-Rôle (Humains vs Bots)
        if member.bot:
            autorole_bot_id = config.get("autorole_bot_id")
            if autorole_bot_id:
                try:
                    role = member.guild.get_role(int(autorole_bot_id))
                    if role:
                        await member.add_roles(role, reason="Auto-role spécifique Bot")
                except Exception as e:
                    print(f"[Auto-Role Bot] Erreur: {e}")
        else:
            autorole_id = config.get("autorole_id")
            if autorole_id:
                try:
                    role = member.guild.get_role(int(autorole_id))
                    if role:
                        await member.add_roles(role, reason="Auto-role Humain à l'arrivée")
                except Exception as e:
                    print(f"[Auto-Role Humain] Erreur: {e}")

        # 2. Envoyer aux logs d'arrivée (si coché)
        log_channel_id = config.get("log_commu_channel_id") or config.get("log_channel_id")
        log_enabled = config.get("log_member_join", 1)
        if log_channel_id and log_enabled == 1:
            try:
                log_channel = member.guild.get_channel(int(log_channel_id))
                if log_channel:
                    creation_time = member.created_at.strftime('%d/%m/%Y %H:%M')
                    embed = discord.Embed(
                        title="📥 Nouveau Membre",
                        color=discord.Color.green(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.set_thumbnail(url=member.display_avatar.url if member.avatar else member.default_avatar.url)
                    embed.add_field(name="Membre", value=f"{member.mention} ({member.name})", inline=True)
                    embed.add_field(name="Création Compte", value=creation_time, inline=True)
                    embed.add_field(name="Total membres", value=str(member.guild.member_count), inline=True)
                    await log_channel.send(embed=embed)
            except Exception as ex:
                print(f"[Log Member Join] Erreur: {ex}")

        # 3. Message de Bienvenue
        channel_id = config.get("welcome_channel_id")
        if not channel_id:
            return

        channel = member.guild.get_channel(int(channel_id))
        if not channel:
            return

        welcome_text = self.parse_variables(config.get("welcome_text"), member)
        welcome_image_mode = config.get("welcome_image_mode", "generated")
        welcome_image_url = config.get("welcome_image_url", "")

        # Si l'image de bienvenue est activée
        file = None
        if config.get("welcome_image_enabled") == 1:
            try:
                image_buffer = await self.generate_welcome_image(member, config, is_leave=False)
                is_gif = (welcome_image_mode == "custom" and welcome_image_url and ".gif" in welcome_image_url.lower())
                filename = "welcome.gif" if is_gif else "welcome.png"
                file = discord.File(fp=image_buffer, filename=filename)
            except Exception as e:
                print(f"[Welcome Image] Erreur lors de la génération: {e}")

        # Envoi en format Embed ou Texte Brut
        if config.get("welcome_embed") == 1:
            embed_title = self.parse_variables(config.get("welcome_title"), member)
            embed_footer = self.parse_variables(config.get("welcome_footer"), member)
            embed_color_hex = config.get("welcome_image_color", "#7289da")
            
            try:
                embed_color = int(embed_color_hex.lstrip('#'), 16)
            except ValueError:
                embed_color = discord.Color.blurple().value

            embed = discord.Embed(
                title=embed_title,
                description=welcome_text,
                color=embed_color
            )
            
            if file:
                embed.set_image(url=f"attachment://{filename}")
                
            if embed_footer:
                embed.set_footer(text=embed_footer)

            await channel.send(content=member.mention, embed=embed, file=file)
        else:
            if file:
                await channel.send(content=f"{member.mention}\n{welcome_text}", file=file)
            else:
                await channel.send(content=f"{member.mention}\n{welcome_text}")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(member.guild.id):
                return

        import database
        config = await database.get_guild_config(member.guild.id)
        if not config:
            return

        # 1. Envoyer aux logs de départ (si coché)
        log_channel_id = config.get("log_commu_channel_id") or config.get("log_channel_id")
        log_enabled = config.get("log_member_leave", 1)
        if log_channel_id and log_enabled == 1:
            try:
                log_channel = member.guild.get_channel(int(log_channel_id))
                if log_channel:
                    roles = [r.mention for r in member.roles if not r.is_default()]
                    roles_str = ", ".join(roles) if roles else "Aucun"
                    embed = discord.Embed(
                        title="📤 Départ d'un Membre",
                        color=discord.Color.red(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.set_thumbnail(url=member.display_avatar.url if member.avatar else member.default_avatar.url)
                    embed.add_field(name="Membre", value=f"{member.name} ({member.mention})", inline=True)
                    embed.add_field(name="Rôles possédés", value=roles_str, inline=False)
                    await log_channel.send(embed=embed)
            except Exception as ex:
                print(f"[Log Member Leave] Erreur: {ex}")

        # Si les messages de départ sont désactivés
        if config.get("goodbye_enabled", 1) == 0:
            return

        # 2. Sélectionner le salon pour le départ (goodbye_channel_id ou par défaut welcome_channel_id)
        channel_id = config.get("goodbye_channel_id")
        if not channel_id:
            channel_id = config.get("welcome_channel_id")

        if not channel_id:
            return

        channel = member.guild.get_channel(int(channel_id))
        if not channel:
            return

        goodbye_text = self.parse_variables(config.get("goodbye_text"), member)
        goodbye_image_mode = config.get("goodbye_image_mode", "generated")
        goodbye_image_url = config.get("goodbye_image_url", "")

        # Si l'image de départ est activée
        file = None
        if config.get("goodbye_image_enabled") == 1:
            try:
                image_buffer = await self.generate_welcome_image(member, config, is_leave=True)
                is_gif = (goodbye_image_mode == "custom" and goodbye_image_url and ".gif" in goodbye_image_url.lower())
                filename = "goodbye.gif" if is_gif else "goodbye.png"
                file = discord.File(fp=image_buffer, filename=filename)
            except Exception as e:
                print(f"[Goodbye Image] Erreur lors de la génération: {e}")

        # Envoi en format Embed ou Texte Brut
        if config.get("goodbye_embed") == 1:
            embed_title = self.parse_variables(config.get("goodbye_title"), member)
            embed_footer = self.parse_variables(config.get("goodbye_footer"), member)
            
            embed_color_hex = config.get("welcome_image_color", "#ff4757")
            try:
                embed_color = int(embed_color_hex.lstrip('#'), 16)
            except ValueError:
                embed_color = discord.Color.red().value

            embed = discord.Embed(
                title=embed_title,
                description=goodbye_text,
                color=embed_color
            )
            
            if file:
                embed.set_image(url=f"attachment://{filename}")
                
            if embed_footer:
                embed.set_footer(text=embed_footer)

            await channel.send(embed=embed, file=file)
        else:
            if file:
                await channel.send(content=goodbye_text, file=file)
            else:
                await channel.send(content=goodbye_text)

async def setup(bot):
    await bot.add_cog(WelcomeCog(bot))
