import discord
from discord.ext import commands
import database

class AutoResponderCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        # Ignorer les bots et les messages privés
        if message.author.bot or not message.guild:
            return

        # Ignorer si un bot perso tourne pour cette guilde (évite d'écrire en double)
        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(message.guild.id):
                return

        # Récupérer les réponses automatiques du serveur
        try:
            rules = await database.get_auto_responses(message.guild.id)
            if not rules:
                return

            content_lower = message.content.lower().strip()

            for rule in rules:
                trigger = rule["trigger_text"].lower().strip()
                response = rule["response_text"]
                match_type = rule.get("match_type", "contains")

                is_match = False
                if match_type == "exact":
                    is_match = (content_lower == trigger)
                elif match_type == "starts_with":
                    is_match = content_lower.startswith(trigger)
                else:  # contains
                    is_match = (trigger in content_lower)

                if is_match:
                    # Envoyer la réponse sous forme de réponse au message
                    try:
                        await message.reply(response)
                        break  # Une seule réponse par message
                    except discord.HTTPException as e:
                        print(f"[AutoResponder] Erreur d'envoi: {e}")

        except Exception as e:
            print(f"[AutoResponder] Erreur générale: {e}")

async def setup(bot):
    await bot.add_cog(AutoResponderCog(bot))
