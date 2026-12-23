import os
import discord
import asyncio
import sys
from discord.ext import commands
from dotenv import load_dotenv

class LoggerWriter:
    def __init__(self, stream, filepath):
        self.stream = stream
        self.filepath = filepath

    def write(self, data):
        self.stream.write(data)
        self.stream.flush()
        if data.strip():
            try:
                with open(self.filepath, "a", encoding="utf-8") as f:
                    f.write(data)
            except Exception:
                pass

    def flush(self):
        self.stream.flush()

sys.stdout = LoggerWriter(sys.stdout, "bot.log")
sys.stderr = LoggerWriter(sys.stderr, "bot.log")


# Import de la base de données et de l'application Web
import database
from web_app import app as quart_app

load_dotenv()

class CommuBot(commands.Bot):
    def __init__(self, is_custom=False, target_guild_id=None):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True # Très important pour le système de bienvenue et auto-rôle
        
        self.is_custom = is_custom
        self.target_guild_id = target_guild_id
        
        super().__init__(
            command_prefix="!",
            intents=intents,
            help_command=None
        )

    async def setup_hook(self):
        # Initialiser la base de données
        await database.init_db()
        print(f"Base de données initialisée ({'Custom Bot' if self.is_custom else 'Main Bot'}).")
        
        # Charger tous les cogs (modules)
        for filename in os.listdir('./cogs'):
            if filename.endswith('.py') and not filename.startswith('__'):
                await self.load_extension(f'cogs.{filename[:-3]}')
                print(f"[{'Custom' if self.is_custom else 'Main'}] Chargé le module : {filename}")
        
        # Synchroniser globalement
        await self.tree.sync()
        print(f"[{'Custom' if self.is_custom else 'Main'}] Slash commands globales synchronisées.")
        
        # Enregistrer la vue persistante du panel interactif
        try:
            from cogs.custom_panel import CustomPanelView
            self.add_view(CustomPanelView())
        except Exception as e:
            print(f"Note vue persistante panel: {e}")
        
        # Le bot principal lance le serveur web et le lie
        if not self.is_custom:
            quart_app.bot = self
            port = int(os.getenv("PORT", 5002))
            self.loop.create_task(quart_app.run_task(host='0.0.0.0', port=port))
            print(f"Dashboard Web lancé sur http://localhost:{port}")

    async def on_message(self, message):
        if message.author.bot:
            return
            
        # Si c'est le bot principal et qu'un bot perso est actif sur ce serveur, on ignore
        if not self.is_custom and message.guild:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(message.guild.id):
                return
                
        await self.process_commands(message)

    async def on_ready(self):
        print(f"Connecté en tant que {self.user} (ID: {self.user.id}) [Custom: {self.is_custom}]")
        print("------")
        
        # Définir l'activité (supprimé à la demande de l'utilisateur)
        pass
        
        # Renommer le bot principal en "srt" par défaut si possible
        if not self.is_custom and self.user.name != "srt":
            try:
                await self.user.edit(username="srt")
                print("Bot de base renommé en 'srt' avec succès.")
            except Exception as e:
                print(f"Note: Impossible de renommer le bot de base en 'srt' (limite de taux Discord): {e}")

        # Synchronisation instantanée sur les serveurs
        for guild in self.guilds:
            if self.is_custom and guild.id != self.target_guild_id:
                continue
            try:
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                print(f"[{'Custom' if self.is_custom else 'Main'}] Commandes slash synchronisées instantanément pour : {guild.name}")
            except Exception as e:
                print(f"Erreur sync pour {guild.name}: {e}")

        # Si c'est le bot principal, initialiser les bots personnalisés configurés
        if not self.is_custom:
            import custom_bot_manager
            await custom_bot_manager.init_custom_bots(self)

if __name__ == '__main__':
    bot = CommuBot()
    token = os.getenv('DISCORD_TOKEN')
    if not token or token == "votre_token_ici":
        print("ERREUR: Veuillez configurer un vrai DISCORD_TOKEN dans le fichier .env")
    else:
        bot.run(token)
