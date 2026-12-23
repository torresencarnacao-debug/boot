import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import os
import io
import shutil
import aiohttp
import uuid
try:
    from gtts import gTTS
except ImportError:
    gTTS = None

# S'assurer que la bibliothèque Opus est initialisée si disponible
if not discord.opus.is_loaded():
    try:
        discord.opus._load_default()
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS_DIR = os.path.join(BASE_DIR, "sounds")

TROLL_SOUNDS = {
    "discord_ping": {
        "name": "🔔 Ping Notification Discord",
        "description": "Fait croire à tout le monde qu'ils ont reçu un MP !",
        "file": "discord_ping.mp3"
    },
    "discord_call": {
        "name": "📞 Sonnerie d'Appel Discord",
        "description": "Fait sonner l'appel Discord dans le salon vocal",
        "file": "discord_call.mp3"
    },
    "door_knock": {
        "name": "🚪 Toquement à la porte (Ultra Réaliste)",
        "description": "Fait croire que quelqu'un frappe à la porte de la chambre !",
        "file": "door_knock.mp3"
    },
    "screamer": {
        "name": "😱 Screamer / Jumpscare Loud",
        "description": "Cri strident soudain pour surprendre la voc",
        "file": "screamer.mp3"
    },
    "metal_pipe": {
        "name": "💥 Tuyau en métal qui tombe",
        "description": "Le son légendaire du metal pipe falling",
        "file": "metal_pipe.mp3"
    },
    "fart": {
        "name": "💨 Prout Reverb HQ",
        "description": "Prout avec effet d'écho cathédrale",
        "file": "fart.mp3"
    },
    "bruh": {
        "name": "🗿 Bruh Sound Effect",
        "description": "Le classique Bruh #2",
        "file": "bruh.mp3"
    },
    "police": {
        "name": "🚨 Sirène de Police",
        "description": "Fait croire à une descente de police chez un membre",
        "file": "police.mp3"
    },
    "rickroll": {
        "name": "🎵 Rickroll (Never Gonna Give You Up)",
        "description": "Rick Astley en direct dans la voc",
        "file": "rickroll.mp3"
    },
    "earrape_bass": {
        "name": "🔊 Earrape Bass Boosted",
        "description": "Basse saturée explosive",
        "file": "earrape_bass.mp3"
    },
    "baby_cry": {
        "name": "👶 Pleurs de Bébé",
        "description": "Cris et pleurs de bébé dans le micro",
        "file": "baby_cry.mp3"
    },
    "windows_error": {
        "name": "💻 Windows XP Error Critical",
        "description": "Le son d'erreur critique de Windows",
        "file": "windows_error.mp3"
    }
}

def get_ffmpeg_executable() -> str:
    """Trouve l'exécutable FFmpeg (imageio-ffmpeg ou système)."""
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    return shutil.which("ffmpeg") or "ffmpeg"

async def download_audio_to_temp(url: str) -> str:
    """Télécharge un flux audio avec headers navigateur pour les URLs personnalisées."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "*/*"
    }
    local_path = os.path.join(os.getcwd(), f"temp_troll_{uuid.uuid4().hex[:8]}.mp3")
    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
            if resp.status != 200:
                raise Exception(f"Impossible de télécharger l'audio (HTTP {resp.status})")
            data = await resp.read()
            with open(local_path, "wb") as f:
                f.write(data)
    return local_path

class TrollCog(commands.Cog):
    """Module Troll & Contrôles Vocaux Interactifs."""
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def get_or_join_voice(self, channel: discord.VoiceChannel) -> discord.VoiceClient:
        guild = channel.guild
        vc = guild.voice_client

        if vc and vc.is_connected():
            if vc.channel.id != channel.id:
                await vc.move_to(channel)
            return vc
        else:
            return await channel.connect(timeout=20.0, reconnect=True, self_deaf=False, self_mute=False)

    async def play_sound_in_channel(self, channel: discord.VoiceChannel, sound_file_or_url: str, is_local_file: bool = True, auto_disconnect: bool = True):
        temp_file_to_cleanup = None
        try:
            if is_local_file:
                audio_file = sound_file_or_url
            else:
                temp_file_to_cleanup = await download_audio_to_temp(sound_file_or_url)
                audio_file = temp_file_to_cleanup

            if not os.path.exists(audio_file):
                raise FileNotFoundError(f"Fichier audio introuvable : {audio_file}")

            vc = await self.get_or_join_voice(channel)

            # Laisser la négociation UDP et la clé de chiffrement s'établir
            await asyncio.sleep(0.6)

            if vc.is_playing():
                vc.stop()

            ffmpeg_bin = get_ffmpeg_executable()

            # Encoder directement en Opus via FFmpegOpusAudio pour contourner les dépendances libopus C
            try:
                source = discord.FFmpegOpusAudio(audio_file, executable=ffmpeg_bin)
            except Exception as e:
                print(f"[FFmpegOpusAudio fallback] {e}")
                source = discord.FFmpegPCMAudio(audio_file, executable=ffmpeg_bin, options="-vn")

            play_error = []
            def after_play(err):
                if err:
                    print(f"[Troll Audio Playback Error] {err}")
                    play_error.append(err)

            vc.play(source, after=after_play)

            # Attendre le démarrage effectif de la lecture
            start_wait = asyncio.get_event_loop().time()
            while not vc.is_playing() and (asyncio.get_event_loop().time() - start_wait < 2.5):
                if play_error:
                    break
                await asyncio.sleep(0.05)

            # Attendre la fin complète de la lecture audio
            while vc.is_playing():
                await asyncio.sleep(0.2)

            # Laisser un court délai pour vider le buffer UDP vers les clients Discord
            await asyncio.sleep(1.2)

            if auto_disconnect and vc.is_connected():
                await vc.disconnect(force=True)

        except Exception as e:
            print(f"[Troll Error] {e}")
            raise e
        finally:
            if temp_file_to_cleanup and os.path.exists(temp_file_to_cleanup):
                try:
                    os.remove(temp_file_to_cleanup)
                except Exception:
                    pass

    # --- COMMANDES SLASH ---

    @app_commands.command(name="troll_sound", description="🎭 Jouer un son troll dans un salon vocal")
    @app_commands.describe(
        son="Le son à jouer dans le salon vocal",
        salon="Le salon vocal cible (ou votre salon vocal actuel)",
        membre="Cibler le salon vocal actuel d'un membre",
        url_custom="URL d'un fichier audio MP3 personnalisé (optionnel)"
    )
    @app_commands.choices(son=[
        app_commands.Choice(name="🔔 Ping Notification Discord", value="discord_ping"),
        app_commands.Choice(name="📞 Sonnerie d'Appel Discord", value="discord_call"),
        app_commands.Choice(name="🚪 Toquement à la porte (Ultra Réaliste)", value="door_knock"),
        app_commands.Choice(name="😱 Screamer / Jumpscare Loud", value="screamer"),
        app_commands.Choice(name="💥 Tuyau en métal qui tombe", value="metal_pipe"),
        app_commands.Choice(name="💨 Prout Reverb HQ", value="fart"),
        app_commands.Choice(name="🗿 Bruh Sound Effect", value="bruh"),
        app_commands.Choice(name="🚨 Sirène de Police", value="police"),
        app_commands.Choice(name="🎵 Rickroll (Never Gonna Give You Up)", value="rickroll"),
        app_commands.Choice(name="🔊 Earrape Bass Boosted", value="earrape_bass"),
        app_commands.Choice(name="👶 Pleurs de Bébé", value="baby_cry"),
        app_commands.Choice(name="💻 Windows XP Error Critical", value="windows_error"),
        app_commands.Choice(name="🔗 Son Personnalisé (via URL)", value="custom")
    ])
    async def troll_sound_slash(
        self,
        interaction: discord.Interaction,
        son: app_commands.Choice[str],
        salon: discord.VoiceChannel = None,
        membre: discord.Member = None,
        url_custom: str = None
    ):
        await interaction.response.defer(ephemeral=True)

        target_channel = salon
        if not target_channel and membre and membre.voice:
            target_channel = membre.voice.channel
        if not target_channel and interaction.user.voice:
            target_channel = interaction.user.voice.channel

        if not target_channel:
            return await interaction.followup.send(
                "❌ Aucun salon vocal trouvé ! Vous devez soit être en vocal, soit spécifier un salon vocal ou un membre connecté.",
                ephemeral=True
            )

        sound_name = son.name
        is_local = True

        if son.value == "custom":
            if not url_custom:
                return await interaction.followup.send("❌ Veuillez renseigner l'URL du fichier audio MP3 dans le champ `url_custom`.", ephemeral=True)
            sound_target = url_custom.strip()
            sound_name = "Lien audio personnalisé"
            is_local = False
        else:
            sound_data = TROLL_SOUNDS.get(son.value)
            if not sound_data:
                return await interaction.followup.send("❌ Son introuvable.", ephemeral=True)
            sound_target = os.path.join(SOUNDS_DIR, sound_data["file"])
            sound_name = sound_data["name"]
            is_local = True

        try:
            asyncio.create_task(self.play_sound_in_channel(target_channel, sound_target, is_local_file=is_local, auto_disconnect=True))
            await interaction.followup.send(
                f"🔊 **Troll lancé avec succès !**\n• **Son :** `{sound_name}`\n• **Salon :** {target_channel.mention}",
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(f"❌ Erreur lors de la lecture audio : {e}", ephemeral=True)

    @app_commands.command(name="troll_tts", description="🗣️ Faire dire un texte personnalisé avec une voix robot dans le vocal")
    @app_commands.describe(
        texte="Le message à faire prononcer par le bot",
        salon="Le salon vocal cible (ou votre salon actuel)",
        langue="Langue de la voix (ex: fr, en, es)"
    )
    async def troll_tts_slash(
        self,
        interaction: discord.Interaction,
        texte: str,
        salon: discord.VoiceChannel = None,
        langue: str = "fr"
    ):
        await interaction.response.defer(ephemeral=True)

        target_channel = salon or (interaction.user.voice.channel if interaction.user.voice else None)
        if not target_channel:
            return await interaction.followup.send("❌ Vous devez être dans un salon vocal ou en sélectionner un.", ephemeral=True)

        if not gTTS:
            return await interaction.followup.send("❌ La synthèse vocale TTS n'est pas installée sur le serveur.", ephemeral=True)

        try:
            tts = gTTS(text=texte, lang=langue[:2].lower())
            filename = f"troll_tts_{interaction.id}.mp3"
            tts.save(filename)

            asyncio.create_task(self.play_sound_in_channel(target_channel, filename, is_local_file=True, auto_disconnect=True))
            await interaction.followup.send(f"🗣️ **Message vocal TTS envoyé dans {target_channel.mention} !**\n💬 *« {texte} »*", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Erreur lors de la génération vocale : {e}", ephemeral=True)

    @app_commands.command(name="troll_move", description="🌪️ Déplacer un membre rapidement entre plusieurs salons vocaux")
    @app_commands.describe(membre="Le membre à troller", fois="Nombre de déplacements (1 à 8)")
    async def troll_move_slash(self, interaction: discord.Interaction, membre: discord.Member, fois: int = 4):
        await interaction.response.defer(ephemeral=True)

        if not membre.voice or not membre.voice.channel:
            return await interaction.followup.send(f"❌ {membre.mention} n'est actuellement connecté dans aucun salon vocal.", ephemeral=True)

        guild = interaction.guild
        voice_channels = [ch for ch in guild.voice_channels if ch.permissions_for(guild.me).move_members and ch.id != membre.voice.channel.id]

        if not voice_channels:
            return await interaction.followup.send("❌ Pas assez de salons vocaux disponibles pour déplacer le membre.", ephemeral=True)

        original_channel = membre.voice.channel
        fois = max(1, min(fois, 8))

        await interaction.followup.send(f"🌪️ Déplacement troll de {membre.mention} en cours ({fois} fois)...", ephemeral=True)

        try:
            for _ in range(fois):
                for ch in voice_channels[:2]:
                    if membre.voice:
                        await membre.move_to(ch)
                        await asyncio.sleep(0.6)
            if membre.voice and original_channel:
                await membre.move_to(original_channel)
        except discord.Forbidden:
            await interaction.followup.send("❌ Permission insuffisante pour déplacer ce membre.", ephemeral=True)
        except Exception as e:
            pass

    @app_commands.command(name="troll_leave", description="🛑 Forcer le bot à quitter le salon vocal")
    async def troll_leave_slash(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client
        if vc and vc.is_connected():
            await vc.disconnect(force=True)
            await interaction.response.send_message("👋 Bot déconnecté du vocal.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Le bot n'est actuellement connecté à aucun salon vocal.", ephemeral=True)


    # --- COMMANDES PREFIX (!) ---

    @commands.command(name="troll")
    async def troll_prefix(self, ctx: commands.Context, sound_key: str = "door_knock"):
        if not ctx.author.voice or not ctx.author.voice.channel:
            return await ctx.reply("❌ Vous devez être dans un salon vocal pour lancer cette commande.")

        sound_data = TROLL_SOUNDS.get(sound_key.lower())
        if not sound_data:
            available = ", ".join([f"`{k}`" for k in TROLL_SOUNDS.keys()])
            return await ctx.reply(f"❌ Son inconnu. Sons disponibles : {available}")

        sound_path = os.path.join(SOUNDS_DIR, sound_data["file"])
        try:
            asyncio.create_task(self.play_sound_in_channel(ctx.author.voice.channel, sound_path, is_local_file=True, auto_disconnect=True))
            await ctx.reply(f"🔊 Lecture de **{sound_data['name']}** dans votre salon vocal !")
        except Exception as e:
            await ctx.reply(f"❌ Erreur : {e}")

    @commands.command(name="troll_list")
    async def troll_list_prefix(self, ctx: commands.Context):
        embed = discord.Embed(title="🎭 Liste des Sons Troll Disponibles", color=discord.Color.dark_purple())
        for k, v in TROLL_SOUNDS.items():
            embed.add_field(name=f"`!troll {k}`", value=f"**{v['name']}**\n{v['description']}", inline=False)
        await ctx.reply(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(TrollCog(bot))
