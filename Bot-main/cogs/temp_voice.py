import discord
from discord.ext import commands
import database

def safe_print(msg):
    try:
        print(msg)
    except Exception:
        try:
            print(msg.encode('utf-8', errors='replace').decode('utf-8'))
        except Exception:
            try:
                print(msg.encode('ascii', errors='replace').decode('ascii'))
            except Exception:
                pass

class TempVoiceCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Track temporary channels: {channel_id: creator_id}
        self.temp_channels = {}

    @commands.Cog.listener()
    async def on_ready(self):
        # Scan and delete orphan channels at startup
        await self.cleanup_orphan_channels()

    async def cleanup_orphan_channels(self):
        safe_print("[Temp Voice] Scanning for orphan empty temporary channels...")
        for guild in self.bot.guilds:
            config = await database.get_guild_config(guild.id)
            if not config:
                continue
            enabled = config.get("temp_voice_enabled")
            category_id = config.get("temp_voice_category_id")
            trigger_id = config.get("temp_voice_channel_id")
            
            if not enabled or not category_id:
                continue
                
            category = guild.get_channel(int(category_id))
            if not category or not isinstance(category, discord.CategoryChannel):
                continue
                
            for channel in category.voice_channels:
                # Don't delete the trigger channel itself
                if trigger_id and channel.id == int(trigger_id):
                    continue
                # If channel name starts with Voc de and is empty, delete it
                if channel.name.startswith("Voc de ") and len(channel.members) == 0:
                    try:
                        await channel.delete(reason="Nettoyage des salons temporaires orphelins au démarrage")
                        safe_print(f"[Temp Voice] Deleted orphan empty channel: {channel.name} ({channel.id})")
                    except Exception as e:
                        safe_print(f"[Temp Voice] Failed to delete orphan channel {channel.name}: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(member.guild.id):
                return
        guild = member.guild
        config = await database.get_guild_config(guild.id)
        if not config:
            return
            
        enabled = config.get("temp_voice_enabled")
        trigger_channel_id = config.get("temp_voice_channel_id")
        category_id = config.get("temp_voice_category_id")
        
        if not enabled or not trigger_channel_id or not category_id:
            return
            
        # 1. Joins the "Join to Create" voice channel
        if after.channel and after.channel.id == int(trigger_channel_id):
            # Limit 1 temporary channel per person in self.temp_channels
            user_has_channel = False
            existing_channel_id = None
            for ch_id, creator_id in list(self.temp_channels.items()):
                if creator_id == member.id:
                    # Verify if the channel still exists
                    existing_channel = guild.get_channel(ch_id)
                    if existing_channel:
                        user_has_channel = True
                        existing_channel_id = ch_id
                        break
                    else:
                        # Stale entry, remove it
                        self.temp_channels.pop(ch_id, None)
                        
            if user_has_channel:
                # Move to their existing channel instead of creating a new one
                existing_channel = guild.get_channel(existing_channel_id)
                try:
                    await member.move_to(existing_channel)
                except Exception:
                    pass
                return
                
            # Create a new temporary channel
            category = guild.get_channel(int(category_id))
            if not category:
                return
                
            try:
                overwrites = {
                    guild.default_role: discord.PermissionOverwrite(connect=True),
                    member: discord.PermissionOverwrite(
                        manage_channels=True,
                        move_members=True,
                        mute_members=True,
                        deafen_members=True
                    )
                }
                
                channel = await guild.create_voice_channel(
                    name=f"Voc de {member.display_name}",
                    category=category,
                    overwrites=overwrites,
                    reason="Salon vocal temporaire personnel"
                )
                
                # Move user to the channel
                await member.move_to(channel)
                
                # Track in memory
                self.temp_channels[channel.id] = member.id
                safe_print(f"[Temp Voice] Created temporary channel {channel.name} for {member.display_name}")
                
                # Send DM to creator with instructions
                try:
                    embed = discord.Embed(
                        title="🔊 Votre Salon Vocal Temporaire est prêt !",
                        description=f"Vous venez de créer le salon vocal personnel **{channel.name}** sur **{guild.name}**.\n\n"
                                    f"Voici les commandes à votre disposition pour le gérer :\n"
                                    f"• `/voc_lock` : Verrouille le salon (seuls vos invités pourront rejoindre)\n"
                                    f"• `/voc_unlock` : Déverrouille le salon pour tout le monde\n"
                                    f"• `/voc_permit [membre]` : Autorise spécifiquement un membre à rejoindre\n"
                                    f"• `/voc_reject [membre]` : Expulse un membre et lui interdit l'accès",
                        color=discord.Color.purple()
                    )
                    await member.send(embed=embed)
                except Exception:
                    # Ignore if user has DMs closed
                    pass
            except Exception as e:
                safe_print(f"[Temp Voice] Error creating temporary channel: {e}")
                
        # 2. Leaves a voice channel
        if before.channel:
            # Check if this was a temporary channel (starts with Voc de or tracked)
            is_temp = False
            if before.channel.id in self.temp_channels:
                is_temp = True
            elif category_id and before.channel.category_id == int(category_id) and before.channel.name.startswith("Voc de "):
                is_temp = True
                
            if is_temp:
                # If empty, delete it
                if len(before.channel.members) == 0:
                    try:
                        await before.channel.delete(reason="Salon vocal temporaire vide")
                        self.temp_channels.pop(before.channel.id, None)
                        safe_print(f"[Temp Voice] Deleted empty temporary channel {before.channel.name}")
                    except Exception as e:
                        safe_print(f"[Temp Voice] Error deleting temporary channel: {e}")

    # --- CONTROLE DU SALON VOCAL TEMPORAIRE PAR LE PROPRIETAIRE ---

    async def get_owned_temp_channel(self, interaction: discord.Interaction) -> discord.VoiceChannel | None:
        member = interaction.user
        if not member.voice or not member.voice.channel:
            await interaction.response.send_message("❌ Vous devez être connecté dans votre salon vocal temporaire pour utiliser cette commande.", ephemeral=True)
            return None
            
        channel = member.voice.channel
        guild = interaction.guild
        config = await database.get_guild_config(guild.id)
        if not config:
            await interaction.response.send_message("❌ Configuration du serveur introuvable.", ephemeral=True)
            return None
            
        category_id = config.get("temp_voice_category_id")
        if not category_id or channel.category_id != int(category_id):
            await interaction.response.send_message("❌ Cette commande ne fonctionne que dans un salon vocal temporaire.", ephemeral=True)
            return None
            
        # Check ownership: either tracked in memory, or user has manage_channels overwrite
        is_owner = False
        if channel.id in self.temp_channels and self.temp_channels[channel.id] == member.id:
            is_owner = True
        else:
            overwrites = channel.overwrites_for(member)
            if overwrites.manage_channels is True:
                is_owner = True
                
        if not is_owner:
            await interaction.response.send_message("❌ Seul le propriétaire de ce salon vocal temporaire peut utiliser cette commande.", ephemeral=True)
            return None
            
        return channel

    @discord.app_commands.command(name="voc_lock", description="Verrouille votre salon vocal temporaire (seuls vos invités autorisés pourront rejoindre)")
    async def voc_lock(self, interaction: discord.Interaction):
        channel = await self.get_owned_temp_channel(interaction)
        if not channel:
            return
            
        try:
            # Deny connect permission to @everyone
            await channel.set_permissions(interaction.guild.default_role, connect=False)
            
            embed = discord.Embed(
                title="🔒 Salon Vocal Verrouillé",
                description=f"Votre salon {channel.mention} a été **verrouillé**.\nLes autres membres ne peuvent plus le rejoindre sans votre permission.\n\n*Utilisez `/voc_permit` pour inviter des membres ou `/voc_unlock` pour réouvrir.*",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible de verrouiller le salon : {e}", ephemeral=True)

    @discord.app_commands.command(name="voc_unlock", description="Déverrouille votre salon vocal temporaire (tout le monde peut rejoindre)")
    async def voc_unlock(self, interaction: discord.Interaction):
        channel = await self.get_owned_temp_channel(interaction)
        if not channel:
            return
            
        try:
            # Clear connect overwrite or set to True for @everyone
            await channel.set_permissions(interaction.guild.default_role, connect=True)
            
            embed = discord.Embed(
                title="🔓 Salon Vocal Déverrouillé",
                description=f"Votre salon {channel.mention} a été **déverrouillé**.\nTout le monde peut désormais le rejoindre.",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible de déverrouiller le salon : {e}", ephemeral=True)

    @discord.app_commands.command(name="voc_permit", description="Autorise un membre à rejoindre votre salon vocal verrouillé")
    @discord.app_commands.describe(membre="Le membre à autoriser")
    async def voc_permit(self, interaction: discord.Interaction, membre: discord.Member):
        channel = await self.get_owned_temp_channel(interaction)
        if not channel:
            return
            
        if membre.id == interaction.user.id:
            await interaction.response.send_message("❌ Vous êtes déjà propriétaire de ce salon.", ephemeral=True)
            return
            
        try:
            # Grant connect permission to the target member
            await channel.set_permissions(membre, connect=True)
            
            await interaction.response.send_message(f"✅ {membre.mention} a été autorisé à rejoindre votre salon {channel.mention}.", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible d'autoriser le membre : {e}", ephemeral=True)

    @discord.app_commands.command(name="voc_reject", description="Exclut un membre de votre salon vocal temporaire et lui interdit de revenir")
    @discord.app_commands.describe(membre="Le membre à exclure/bloquer")
    async def voc_reject(self, interaction: discord.Interaction, membre: discord.Member):
        channel = await self.get_owned_temp_channel(interaction)
        if not channel:
            return
            
        if membre.id == interaction.user.id:
            await interaction.response.send_message("❌ Vous ne pouvez pas vous exclure vous-même.", ephemeral=True)
            return
            
        try:
            # Deny connect permission to the target member
            await channel.set_permissions(membre, connect=False)
            
            # Kick the member from the voice channel if they are inside
            kicked = False
            if membre.voice and membre.voice.channel == channel:
                await membre.move_to(None, reason="Exclu par le propriétaire du salon temporaire")
                kicked = True
                
            msg = f"🚫 {membre.mention} a été banni de votre salon et ne pourra plus le rejoindre."
            if kicked:
                msg += " Il a également été expulsé du salon vocal."
                
            await interaction.response.send_message(msg, ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Impossible d'exclure le membre : {e}", ephemeral=True)

async def setup(bot):
    await bot.add_cog(TempVoiceCog(bot))
