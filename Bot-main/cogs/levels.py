import discord
from discord.ext import commands
from discord import app_commands
import random
import time

import database

class LevelsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Stockage dynamique des cooldowns d'XP en mémoire : (user_id, guild_id) -> timestamp
        self.xp_cooldowns = {}

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(message.guild.id):
                return
            
        user_id = message.author.id
        guild_id = message.guild.id
        now = time.time()
        
        # Charger la config
        config = await database.get_guild_config(guild_id) or {}
        if config.get("leveling_enabled", 1) == 0:
            return
            
        cooldown = config.get("leveling_cooldown", 60)
        
        # Vérifier le cooldown de gain d'XP
        cooldown_key = (user_id, guild_id)
        if cooldown_key in self.xp_cooldowns:
            last_gain = self.xp_cooldowns[cooldown_key]
            if now - last_gain < cooldown:
                return
                
        # Calculer le gain d'XP
        xp_min = config.get("leveling_xp_min", 15)
        xp_max = config.get("leveling_xp_max", 25)
        xp_gain = random.randint(xp_min, xp_max)
        
        # Ajouter l'XP
        leveled_up = await database.add_xp(user_id, guild_id, xp_gain)
        self.xp_cooldowns[cooldown_key] = now
        
        if leveled_up:
            xp, level = await database.get_user_xp(user_id, guild_id)
            
            # Formater le message de niveau supérieur
            level_msg_template = config.get("leveling_msg", "🎉 Bravo {user}, tu viens de passer au **niveau {level}** !")
            notify_message = level_msg_template.replace("{user}", message.author.mention).replace("{level}", str(level))
            
            # 1. Vérifier les rôles récompenses
            reward_info = ""
            for i in range(1, 4):
                lvl_key = f"level_reward_level_{i}"
                role_key = f"level_reward_role_{i}"
                reward_level = config.get(lvl_key)
                reward_role_id = config.get(role_key)
                
                if reward_level == level and reward_role_id:
                    try:
                        role = message.guild.get_role(int(reward_role_id))
                        if role:
                            await message.author.add_roles(role, reason="Récompense de niveau supérieur")
                            reward_info += f"\n🏅 Vous avez débloqué le rôle **{role.name}** !"
                    except Exception as e:
                        print(f"[Level Rewards] Erreur d'attribution du rôle: {e}")
                        
            notify_message += reward_info
            
            # 2. Envoyer la notification selon le routage configuré
            route = config.get("leveling_notify_channel", "current")
            
            if route == "dm":
                try:
                    await message.author.send(content=notify_message)
                except Exception:
                    # Si les DMs sont fermés, on envoie dans le salon actuel
                    await message.channel.send(content=notify_message)
            elif route == "current":
                await message.channel.send(content=notify_message)
            else:
                # C'est un ID de salon spécifique
                try:
                    channel = message.guild.get_channel(int(route))
                    if channel:
                        await channel.send(content=notify_message)
                    else:
                        await message.channel.send(content=notify_message)
                except Exception:
                    await message.channel.send(content=notify_message)

    @app_commands.command(name="rank", description="Affiche votre niveau actuel et votre XP")
    async def rank(self, interaction: discord.Interaction, membre: discord.Member = None):
        config = await database.get_guild_config(interaction.guild.id) or {}
        if config.get("leveling_enabled", 1) == 0:
            return await interaction.response.send_message("❌ Le système de niveaux est désactivé sur ce serveur.", ephemeral=True)
            
        target = membre or interaction.user
        
        # On va chercher son statut
        xp, level = await database.get_user_xp(target.id, interaction.guild.id)
        
        # Calcul XP requis pour le prochain niveau : chaque niveau demande (niveau + 1) * 100
        xp_required = (level + 1) * 100
        
        # Embed Glassmorphic
        embed = discord.Embed(
            title="📊 Carte de Niveau",
            color=target.color if target.color.value != 0 else discord.Color.blurple()
        )
        embed.set_author(name=target.display_name, icon_url=target.avatar.url if target.avatar else target.default_avatar.url)
        embed.add_field(name="Niveau", value=f"**{level}**", inline=True)
        embed.add_field(name="Expérience", value=f"**{xp}** / {xp_required} XP", inline=True)
        
        # Barre de progression
        progress = int((xp / xp_required) * 10)
        bar = "🟩" * progress + "⬛" * (10 - progress)
        embed.add_field(name="Progression", value=bar, inline=False)
        
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(LevelsCog(bot))
