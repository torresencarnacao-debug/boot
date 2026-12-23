import discord
from discord.ext import commands
from discord import app_commands
import random
import time

import database

class EconomyCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Stockage dynamique des cooldowns en mémoire
        self.work_cooldowns = {}
        self.daily_cooldowns = {}

    @app_commands.command(name="balance", description="Affiche votre solde ou celui d'un autre membre")
    async def balance(self, interaction: discord.Interaction, membre: discord.Member = None):
        config = await database.get_guild_config(interaction.guild.id) or {}
        if config.get("economy_enabled", 1) == 0:
            return await interaction.response.send_message("❌ Le système d'économie est désactivé sur ce serveur.", ephemeral=True)
            
        target = membre or interaction.user
        solde = await database.get_balance(target.id)
        
        # Récupérer le symbole et nom de la monnaie
        config = await database.get_guild_config(interaction.guild.id) or {}
        sym = config.get("economy_currency_symbol", "🪙")
        name = config.get("economy_currency_name", "pièces")
        
        embed = discord.Embed(
            title="💰 Banque",
            description=f"Le solde de {target.mention} est de **{solde} {sym} {name}**.",
            color=discord.Color.gold()
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="work", description="Travaillez pour gagner de l'argent de façon régulière")
    async def work(self, interaction: discord.Interaction):
        config = await database.get_guild_config(interaction.guild.id) or {}
        if config.get("economy_enabled", 1) == 0:
            return await interaction.response.send_message("❌ Le système d'économie est désactivé sur ce serveur.", ephemeral=True)
            
        user_id = interaction.user.id
        now = time.time()
        
        config = await database.get_guild_config(interaction.guild.id) or {}
        cooldown = config.get("economy_work_cooldown", 60)
        
        # Vérifier le cooldown de travail
        if user_id in self.work_cooldowns:
            last_used = self.work_cooldowns[user_id]
            elapsed = now - last_used
            if elapsed < cooldown:
                restant = int(cooldown - elapsed)
                return await interaction.response.send_message(
                    f"⏳ Vous êtes fatigué. Réessayez dans **{restant} secondes**.", 
                    ephemeral=True
                )
        
        # Gains configurables
        gains_min = config.get("economy_work_min", 10)
        gains_max = config.get("economy_work_max", 50)
        gains = random.randint(gains_min, gains_max)
        
        sym = config.get("economy_currency_symbol", "🪙")
        name = config.get("economy_currency_name", "pièces")
        
        jobs = ["Développeur", "Livreur de pizzas", "Streamer", "Trader", "Pompier", "Boulanger", "Astronaute", "Designer"]
        job = random.choice(jobs)
        
        # Enregistrer en BDD et mettre à jour le cooldown
        await database.add_money(user_id, gains)
        self.work_cooldowns[user_id] = now
        
        embed = discord.Embed(
            title="💼 Travail Terminé !",
            description=f"Vous avez travaillé en tant que **{job}** et gagné **{gains} {sym} {name}** !",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="daily", description="Récupérez votre récompense quotidienne")
    async def daily(self, interaction: discord.Interaction):
        config = await database.get_guild_config(interaction.guild.id) or {}
        if config.get("economy_enabled", 1) == 0:
            return await interaction.response.send_message("❌ Le système d'économie est désactivé sur ce serveur.", ephemeral=True)
            
        user_id = interaction.user.id
        now = time.time()
        
        # Vérifier le cooldown de 24h (86400 secondes)
        if user_id in self.daily_cooldowns:
            last_used = self.daily_cooldowns[user_id]
            elapsed = now - last_used
            if elapsed < 86400:
                restant = int(86400 - elapsed)
                heures = restant // 3600
                minutes = (restant % 3600) // 60
                return await interaction.response.send_message(
                    f"⏳ Vous avez déjà récupéré votre récompense. Revenez dans **{heures}h et {minutes}m**.", 
                    ephemeral=True
                )
                
        config = await database.get_guild_config(interaction.guild.id) or {}
        gains = config.get("economy_daily_amount", 100)
        sym = config.get("economy_currency_symbol", "🪙")
        name = config.get("economy_currency_name", "pièces")
        
        # Enregistrer et mettre à jour
        await database.add_money(user_id, gains)
        self.daily_cooldowns[user_id] = now
        
        embed = discord.Embed(
            title="🎁 Récompense Quotidienne",
            description=f"Vous avez reçu vos **{gains} {sym} {name}** journalières ! Revenez demain.",
            color=discord.Color.blue()
        )
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(EconomyCog(bot))
