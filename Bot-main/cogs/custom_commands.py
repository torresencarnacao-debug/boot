import discord
from discord.ext import commands
import database

async def send_message_chunked(target, text: str):
    """Envoie un message en plusieurs morceaux si > 1900 caractères pour respecter la limite Discord."""
    if len(text) <= 1900:
        return await target.send(text)

    lines = text.split("\n")
    current_chunk = ""
    for line in lines:
        if len(current_chunk) + len(line) + 1 > 1900:
            if current_chunk:
                await target.send(current_chunk.rstrip())
                current_chunk = ""
        current_chunk += line + "\n"

    if current_chunk.strip():
        await target.send(current_chunk.rstrip())

class CustomCommandsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _execute_custom_cmd(self, slot_num: int, message: discord.Message, config: dict) -> bool:
        trigger = (config.get(f"custom_cmd_trigger_{slot_num}") or "").strip()
        response = (config.get(f"custom_cmd_response_{slot_num}") or "").strip()
        
        if not trigger or not response:
            return False

        msg_clean = message.content.strip().lower()
        trig_clean = trigger.lower()
        trig_with_prefix = trig_clean if trig_clean.startswith("!") else f"!{trig_clean}"
        trig_without_prefix = trig_clean[1:] if trig_clean.startswith("!") else trig_clean

        # Correspondance flexible : "!dynapistol", "dynapistol", "!dynapistol test", etc.
        is_match = (
            msg_clean == trig_clean or
            msg_clean == trig_with_prefix or
            msg_clean == trig_without_prefix or
            msg_clean.startswith(f"{trig_clean} ") or
            msg_clean.startswith(f"{trig_with_prefix} ") or
            msg_clean.startswith(f"{trig_without_prefix} ")
        )
        if not is_match:
            return False

        # Remplacement de variables dynamiques
        formatted_response = (
            response.replace("{user}", message.author.name)
            .replace("{mention}", message.author.mention)
            .replace("{server}", message.guild.name)
            .replace("{count}", str(message.guild.member_count))
        )

        # Vérification du rôle requis
        req_role_id = config.get(f"custom_cmd_role_{slot_num}")
        if req_role_id and str(req_role_id).strip() and str(req_role_id).strip() not in ["0", "None", ""]:
            try:
                role_id_int = int(str(req_role_id).strip())
                has_role = any(r.id == role_id_int for r in message.author.roles) or message.author.guild_permissions.administrator
                if not has_role:
                    return True
            except ValueError:
                pass

        # Envoi en MP si l'option est cochée, sinon dans le salon
        send_dm = int(config.get(f"custom_cmd_dm_{slot_num}") or 0) == 1
        if send_dm:
            dm_sent = False
            try:
                await send_message_chunked(message.author, formatted_response)
                dm_sent = True
                try:
                    await message.add_reaction("📬")
                except Exception:
                    pass
            except Exception:
                dm_sent = False

            if not dm_sent:
                # Fallback dans le salon si les MP sont fermés
                await message.channel.send(f"✉️ {message.author.mention}, je n'ai pas pu vous envoyer de MP (vos messages privés sont fermés). Voici votre réponse :")
                await send_message_chunked(message.channel, formatted_response)
        else:
            await send_message_chunked(message.channel, formatted_response)

        return True

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        if not self.bot.is_custom:
            import custom_bot_manager
            if custom_bot_manager.is_custom_bot_running(message.guild.id):
                return
        elif self.bot.is_custom and getattr(self.bot, "target_guild_id", None):
            if message.guild.id != self.bot.target_guild_id:
                return

        config = await database.get_guild_config(message.guild.id) or {}

        for slot in range(1, 4):
            executed = await self._execute_custom_cmd(slot, message, config)
            if executed:
                break

async def setup(bot):
    await bot.add_cog(CustomCommandsCog(bot))
