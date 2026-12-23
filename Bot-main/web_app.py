import os
import aiosqlite
import discord
import datetime
from quart import Quart, jsonify, request, send_file
from dotenv import load_dotenv
import database

load_dotenv()

app = Quart(__name__)

# L'instance du bot sera injectée ici par main.py
app.bot = None

# CORS et contrôle du cache manuels (évite d'installer des packages supplémentaires)
@app.after_request
async def after_request_func(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response

# Gestion globale du preflight CORS (OPTIONS)
@app.before_request
async def handle_options_requests():
    if request.method == "OPTIONS":
        return "", 200

# Servir directement le fichier dashboard.html sur la racine
@app.route("/")
async def index():
    return await send_file("dashboard.html")

# Vérification du mot de passe envoyé dans les headers API
def verify_auth(req):
    auth_header = req.headers.get("Authorization")
    if not auth_header:
        return False
    correct_password = os.getenv("DASHBOARD_PASSWORD", "admin")
    return auth_header == f"Bearer {correct_password}"

@app.route("/api/verify", methods=["POST"])
async def verify():
    correct_password = os.getenv("DASHBOARD_PASSWORD", "admin")
    try:
        data = await request.get_json()
    except Exception:
        data = None
        
    if data and data.get("password") == correct_password:
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Mot de passe incorrect"}), 401

@app.route("/api/logs", methods=["GET"])
async def api_logs():
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        if not os.path.exists("bot.log"):
            return jsonify({"logs": "Aucun log disponible."})
        with open("bot.log", "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
        last_lines = "".join(lines[-200:])
        return jsonify({"logs": last_lines})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/guild/<int:guild_id>/send-test-free-game", methods=["POST"])
async def api_send_test_free_game(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    config = await database.get_guild_config(guild_id) or {}
    channel_id = config.get("free_games_channel_id")
    if not channel_id:
        return jsonify({"error": "Veuillez d'abord choisir un salon d'alertes dans cet onglet."}), 400
        
    channel = guild.get_channel(int(channel_id))
    if not channel:
        return jsonify({"error": "Le salon configuré est introuvable."}), 404
        
    cog = app.bot.get_cog("FreeGamesCog")
    if not cog:
        return jsonify({"error": "Le module de Jeux Gratuits n'est pas chargé."}), 503
        
    try:
        giveaways = await cog.fetch_active_giveaways()
        if not giveaways:
            return jsonify({"error": "Impossible de joindre l'API GamerPower ou aucun jeu gratuit actif."}), 500
            
        latest_gw = giveaways[0]
        embed = cog.create_giveaway_embed(latest_gw)
        
        from cogs.free_games import FreeGamesView
        view = FreeGamesView(latest_gw.get("open_giveaway_url", "https://www.gamerpower.com"))
        
        await channel.send(content="🔔 **[TEST DASHBOARD]** Alerte de jeu gratuit détectée !", embed=embed, view=view)
        return jsonify({"success": True, "message": f"Alerte de test envoyée avec succès dans #{channel.name}."})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Erreur lors de l'envoi: {str(e)}"}), 500

@app.route("/invite", methods=["GET"])
async def invite_redirect():
    if app.bot and app.bot.is_ready():
        client_id = app.bot.user.id
        return redirect(f"https://discord.com/api/oauth2/authorize?client_id={client_id}&permissions=8&scope=bot%20applications.commands")
    return jsonify({"error": "Le bot démarre..."}), 503

@app.route("/api/bot-info", methods=["GET"])
async def bot_info():
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    bot_user = app.bot.user
    invite_url = f"https://discord.com/api/oauth2/authorize?client_id={bot_user.id}&permissions=8&scope=bot%20applications.commands"
    return jsonify({
        "id": str(bot_user.id),
        "username": bot_user.name,
        "avatar_url": bot_user.display_avatar.url if bot_user.avatar else "https://cdn.discordapp.com/embed/avatars/0.png",
        "invite_url": invite_url
    })

@app.route("/api/guilds", methods=["GET"])
async def guilds():
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guilds_data = []
    for g in app.bot.guilds:
        guilds_data.append({
            "id": str(g.id),
            "name": g.name,
            "icon_url": g.icon.url if g.icon else None
        })
    return jsonify(guilds_data)

# --- CONFIGURATION DU SERVEUR ---

@app.route("/api/guild/<int:guild_id>/config", methods=["GET"])
async def get_guild_config(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    try:
        guild = app.bot.get_guild(guild_id)
        if not guild:
            guild_ids = [g.id for g in app.bot.guilds]
            return jsonify({
                "error": f"Serveur introuvable dans le cache. ID demandé: {guild_id}. ID disponibles: {guild_ids}"
            }), 404
            
        config = await database.get_guild_config(guild_id) or {}
        
        channels = []
        for c in guild.text_channels:
            channels.append({
                "id": str(c.id),
                "name": c.name,
                "type": "text",
                "category": c.category.name if c.category else "Aucune"
            })
        for c in guild.voice_channels:
            channels.append({
                "id": str(c.id),
                "name": c.name,
                "type": "voice",
                "category": c.category.name if c.category else "Aucune"
            })
            
        categories = []
        for cat in guild.categories:
            categories.append({
                "id": str(cat.id),
                "name": cat.name
            })
            
        roles = []
        for r in guild.roles:
            if not r.is_default():
                roles.append({
                    "id": str(r.id),
                    "name": r.name
                })
                
        return jsonify({
            "config": {
                "welcome_channel_id": str(config.get("welcome_channel_id") or ""),
                "autorole_id": str(config.get("autorole_id") or ""),
                "autorole_bot_id": str(config.get("autorole_bot_id") or ""),
                "ticket_category_id": str(config.get("ticket_category_id") or ""),
                "log_channel_id": str(config.get("log_channel_id") or ""),
                
                "log_msg_delete": int(config.get("log_msg_delete") if config.get("log_msg_delete") is not None else 1),
                "log_msg_edit": int(config.get("log_msg_edit") if config.get("log_msg_edit") is not None else 1),
                "log_member_join": int(config.get("log_member_join") if config.get("log_member_join") is not None else 1),
                "log_member_leave": int(config.get("log_member_leave") if config.get("log_member_leave") is not None else 1),
                "log_mod_warn_timeout": int(config.get("log_mod_warn_timeout") if config.get("log_mod_warn_timeout") is not None else 1),
                
                "welcome_embed": int(config.get("welcome_embed") if config.get("welcome_embed") is not None else 1),
                "welcome_title": config.get("welcome_title", "Un nouveau membre sauvage apparaît ! 🎉"),
                "welcome_text": config.get("welcome_text", "Salut {user}, bienvenue sur **{server}** ! Nous sommes maintenant {count} membres."),
                "welcome_footer": config.get("welcome_footer", "N'oublie pas de lire les règles du serveur !"),
                "welcome_image_enabled": int(config.get("welcome_image_enabled") if config.get("welcome_image_enabled") is not None else 1),
                "welcome_image_color": config.get("welcome_image_color", "#ffffff"),
                "welcome_image_bg": config.get("welcome_image_bg", "neon_purple"),
                "welcome_image_mode": config.get("welcome_image_mode", "generated"),
                "welcome_image_url": config.get("welcome_image_url", ""),
                
                "goodbye_channel_id": str(config.get("goodbye_channel_id") or ""),
                "goodbye_embed": int(config.get("goodbye_embed") if config.get("goodbye_embed") is not None else 1),
                "goodbye_title": config.get("goodbye_title", "Oh non, un départ... 😢"),
                "goodbye_text": config.get("goodbye_text", "**{user}** vient de quitter le serveur. Nous ne sommes plus que {count} membres."),
                "goodbye_footer": config.get("goodbye_footer", "À bientôt peut-être !"),
                "goodbye_image_enabled": int(config.get("goodbye_image_enabled") if config.get("goodbye_image_enabled") is not None else 0),
                "goodbye_image_mode": config.get("goodbye_image_mode", "generated"),
                "goodbye_image_url": config.get("goodbye_image_url", ""),
                "goodbye_enabled": int(config.get("goodbye_enabled") if config.get("goodbye_enabled") is not None else 1),
                
                "economy_currency_symbol": config.get("economy_currency_symbol", "🪙"),
                "economy_currency_name": config.get("economy_currency_name", "pièces"),
                "economy_daily_amount": int(config.get("economy_daily_amount") if config.get("economy_daily_amount") is not None else 100),
                "economy_work_min": int(config.get("economy_work_min") if config.get("economy_work_min") is not None else 10),
                "economy_work_max": int(config.get("economy_work_max") if config.get("economy_work_max") is not None else 50),
                "economy_work_cooldown": int(config.get("economy_work_cooldown") if config.get("economy_work_cooldown") is not None else 60),
                
                "leveling_xp_min": int(config.get("leveling_xp_min") if config.get("leveling_xp_min") is not None else 15),
                "leveling_xp_max": int(config.get("leveling_xp_max") if config.get("leveling_xp_max") is not None else 25),
                "leveling_cooldown": int(config.get("leveling_cooldown") if config.get("leveling_cooldown") is not None else 60),
                "leveling_notify_channel": config.get("leveling_notify_channel", "current"),
                "leveling_msg": config.get("leveling_msg", "🎉 Bravo {user}, tu viens de passer au **niveau {level}** !"),
                "level_reward_role_1": str(config.get("level_reward_role_1") or ""),
                "level_reward_level_1": int(config.get("level_reward_level_1")) if config.get("level_reward_level_1") is not None else "",
                "level_reward_role_2": str(config.get("level_reward_role_2") or ""),
                "level_reward_level_2": int(config.get("level_reward_level_2")) if config.get("level_reward_level_2") is not None else "",
                "level_reward_role_3": str(config.get("level_reward_role_3") or ""),
                "level_reward_level_3": int(config.get("level_reward_level_3")) if config.get("level_reward_level_3") is not None else "",
                
                "ticket_title": config.get("ticket_title", "🎫 Centre de Support"),
                "ticket_desc": config.get("ticket_desc", "Cliquez sur le bouton ci-dessous pour ouvrir un ticket privé avec le staff."),
                "ticket_btn_text": config.get("ticket_btn_text", "Ouvrir un ticket"),
                "ticket_btn_emoji": config.get("ticket_btn_emoji", "🎫"),
                "ticket_btn_color": config.get("ticket_btn_color", "green"),
                "ticket_name_template": config.get("ticket_name_template", "ticket-{user}"),
                "ticket_message": config.get("ticket_message", "Bienvenue {user} ! Un membre du staff va vous répondre. Utilisez /ticket_close pour fermer."),
                "ticket_log_channel_id": str(config.get("ticket_log_channel_id") or ""),
                "ticket_setup_channel_id": str(config.get("ticket_setup_channel_id") or ""),
                "rc_command_enabled": int(config.get("rc_command_enabled") if config.get("rc_command_enabled") is not None else 0),
                "verif_log_channel_id": str(config.get("verif_log_channel_id") or ""),
                "ticket_image_url": config.get("ticket_image_url", ""),
                
                "automod_anti_link": int(config.get("automod_anti_link") if config.get("automod_anti_link") is not None else 1),
                "automod_anti_link_whitelist": config.get("automod_anti_link_whitelist", ""),
                "automod_bad_words_enabled": int(config.get("automod_bad_words_enabled") if config.get("automod_bad_words_enabled") is not None else 0),
                "automod_bad_words": config.get("automod_bad_words", ""),
                "automod_spam_enabled": int(config.get("automod_spam_enabled") if config.get("automod_spam_enabled") is not None else 0),
                "automod_spam_limit": int(config.get("automod_spam_limit") if config.get("automod_spam_limit") is not None else 5),
                "automod_spam_seconds": int(config.get("automod_spam_seconds") if config.get("automod_spam_seconds") is not None else 3),
                "automod_action": config.get("automod_action", "delete"),
                
                "custom_cmd_trigger_1": config.get("custom_cmd_trigger_1", ""),
                "custom_cmd_response_1": config.get("custom_cmd_response_1", ""),
                "custom_cmd_trigger_2": config.get("custom_cmd_trigger_2", ""),
                "custom_cmd_response_2": config.get("custom_cmd_response_2", ""),
                "custom_cmd_trigger_3": config.get("custom_cmd_trigger_3", ""),
                "custom_cmd_response_3": config.get("custom_cmd_response_3", ""),
                
                "security_role_id": str(config.get("security_role_id") or ""),
                "security_role_enabled": int(config.get("security_role_enabled") if config.get("security_role_enabled") is not None else 0),
                "leveling_enabled": int(config.get("leveling_enabled") if config.get("leveling_enabled") is not None else 1),
                "economy_enabled": int(config.get("economy_enabled") if config.get("economy_enabled") is not None else 1),
                "temp_voice_enabled": int(config.get("temp_voice_enabled") if config.get("temp_voice_enabled") is not None else 0),
                "temp_voice_channel_id": str(config.get("temp_voice_channel_id") or ""),
                "temp_voice_category_id": str(config.get("temp_voice_category_id") or ""),
                "security_mode": config.get("security_mode", "role"),
                "security_whitelist": config.get("security_whitelist", ""),
                "log_admin_channel_id": str(config.get("log_admin_channel_id") or ""),
                "log_ticket_channel_id": str(config.get("log_ticket_channel_id") or ""),
                "log_commu_channel_id": str(config.get("log_commu_channel_id") or ""),
                "free_games_channel_id": str(config.get("free_games_channel_id") or ""),
                "security_trap_enabled": int(config.get("security_trap_enabled") if config.get("security_trap_enabled") is not None else 0),
                "security_trap_channel_id": str(config.get("security_trap_channel_id") or ""),
                "vouch_channel_id": str(config.get("vouch_channel_id") or ""),
                "vouch_required_role_id": str(config.get("vouch_required_role_id") or ""),
                "custom_cmd_dm_1": int(config.get("custom_cmd_dm_1") or 0),
                "custom_cmd_role_1": str(config.get("custom_cmd_role_1") or ""),
                "custom_cmd_dm_2": int(config.get("custom_cmd_dm_2") or 0),
                "custom_cmd_role_2": str(config.get("custom_cmd_role_2") or ""),
                "custom_cmd_dm_3": int(config.get("custom_cmd_dm_3") or 0),
                "custom_cmd_role_3": str(config.get("custom_cmd_role_3") or "")
            },
            "channels": channels,
            "categories": categories,
            "roles": roles
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Erreur interne: {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/config", methods=["POST"])
async def save_guild_config(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        data = await request.get_json()
    except Exception:
        data = None
        
    if not data:
        return jsonify({"error": "Données invalides"}), 400
        
    try:
        for key in ["welcome_channel_id", "autorole_id", "autorole_bot_id", "ticket_category_id", "log_channel_id", "goodbye_channel_id", "ticket_log_channel_id", "ticket_setup_channel_id", "level_reward_role_1", "level_reward_role_2", "level_reward_role_3", "security_role_id", "temp_voice_channel_id", "temp_voice_category_id", "log_admin_channel_id", "log_ticket_channel_id", "log_commu_channel_id", "free_games_channel_id", "security_trap_channel_id", "vouch_channel_id", "vouch_required_role_id", "custom_cmd_role_1", "custom_cmd_role_2", "custom_cmd_role_3", "verif_log_channel_id"]:
            if key in data:
                val = int(data[key]) if data[key] else None
                await database.set_guild_config(guild_id, key, val)
                
        for key in ["log_msg_delete", "log_msg_edit", "log_member_join", "log_member_leave", "log_mod_warn_timeout", "welcome_embed", "welcome_image_enabled", "goodbye_embed", "goodbye_image_enabled", "economy_daily_amount", "economy_work_min", "economy_work_max", "economy_work_cooldown", "leveling_xp_min", "leveling_xp_max", "leveling_cooldown", "level_reward_level_1", "level_reward_level_2", "level_reward_level_3", "automod_anti_link", "automod_bad_words_enabled", "automod_spam_enabled", "automod_spam_limit", "automod_spam_seconds", "security_role_enabled", "temp_voice_enabled", "leveling_enabled", "economy_enabled", "goodbye_enabled", "security_trap_enabled", "rc_command_enabled", "custom_cmd_dm_1", "custom_cmd_dm_2", "custom_cmd_dm_3"]:
            if key in data:
                val = int(data[key]) if data[key] != "" and data[key] is not None else None
                await database.set_guild_config(guild_id, key, val)
                
        for key in ["welcome_title", "welcome_text", "welcome_footer", "welcome_image_color", "welcome_image_bg", "welcome_image_mode", "welcome_image_url", "goodbye_title", "goodbye_text", "goodbye_footer", "goodbye_image_mode", "goodbye_image_url", "economy_currency_symbol", "economy_currency_name", "leveling_notify_channel", "leveling_msg", "ticket_title", "ticket_desc", "ticket_btn_text", "ticket_btn_emoji", "ticket_btn_color", "ticket_name_template", "ticket_message", "ticket_image_url", "automod_anti_link_whitelist", "automod_bad_words", "automod_action", "custom_cmd_trigger_1", "custom_cmd_response_1", "custom_cmd_trigger_2", "custom_cmd_response_2", "custom_cmd_trigger_3", "custom_cmd_response_3", "security_mode", "security_whitelist"]:
            if key in data:
                await database.set_guild_config(guild_id, key, str(data[key]))
                
        return jsonify({"success": True})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Erreur lors de la sauvegarde: {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/create-security-role", methods=["POST"])
async def create_security_role(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        try:
            req_data = await request.get_json() or {}
        except Exception:
            req_data = {}
        role_name = req_data.get("role_name", "").strip() or "Secu-Role-Manager"
        
        # Create security role
        role = await guild.create_role(
            name=role_name,
            color=discord.Color.dark_red(),
            reason="Créé via le Dashboard Web pour la protection des rôles"
        )
        
        # Save to DB
        await database.set_guild_config(guild_id, "security_role_id", role.id)
        await database.set_guild_config(guild_id, "security_role_enabled", 1)
        
        return jsonify({
            "success": True,
            "role": {
                "id": str(role.id),
                "name": role.name
            }
        })
    except Exception as e:
        return jsonify({"error": f"Impossible de créer le rôle : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/create-trap-channel", methods=["POST"])
async def create_trap_channel(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        try:
            req_data = await request.get_json() or {}
        except Exception:
            req_data = {}
        raw_name = req_data.get("name", "").strip()
        channel_name = raw_name if (raw_name and raw_name != "⠀") else "salon-sécurité"
        
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        channel = await guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            topic="Salon piège de sécurité anti-token. Ne pas écrire sous peine d'expulsion.",
            reason="Créé via Dashboard Web - Salon piège de sécurité"
        )
        
        # Envoi de l'embed d'avertissement Honeypot dans le salon
        try:
            warning_embed = discord.Embed(
                title="⚠️ AVERTISSEMENT DE SÉCURITÉ - SALON PIÈGE 🪤",
                description=(
                    "**CE SALON SERT DE PIÈGE DE SÉCURITÉ ANTI-BOT / ANTI-TOKEN.**\n\n"
                    "⛔ **NE POSTEZ AUCUN MESSAGE DANS CE SALON !**\n\n"
                    "Toute personne (hors membres de la sécurité) qui écrit un message dans ce salon "
                    "sera **immédiatement et automatiquement expulsée (KICK)** du serveur."
                ),
                color=discord.Color.dark_red(),
                timestamp=discord.utils.utcnow()
            )
            if guild.icon:
                warning_embed.set_footer(text=f"{guild.name} • Protection Anti-Token SRT", icon_url=guild.icon.url)
            else:
                warning_embed.set_footer(text=f"{guild.name} • Protection Anti-Token SRT")
            await channel.send(embed=warning_embed)
        except Exception as embed_err:
            print(f"[Trap Channel Warning] Erreur d'envoi de l'embed d'avertissement: {embed_err}")

        await database.set_guild_config(guild_id, "security_trap_channel_id", channel.id)
        await database.set_guild_config(guild_id, "security_trap_enabled", 1)
        
        return jsonify({
            "success": True,
            "channel": {
                "id": str(channel.id),
                "name": channel.name
            }
        })
    except Exception as e:
        return jsonify({"error": f"Impossible de créer le salon piège : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/send-custom-panel", methods=["POST"])
async def send_custom_panel_api(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        try:
            req_data = await request.get_json() or {}
        except Exception:
            req_data = {}
            
        channel_id = req_data.get("channel_id")
        if not channel_id:
            return jsonify({"error": "Veuillez sélectionner un salon."}), 400
            
        channel = guild.get_channel(int(channel_id))
        if not channel:
            return jsonify({"error": "Salon introuvable."}), 404

        from cogs.custom_panel import CustomPanelView

        # Charger les catégories personnalisées de la guilde
        custom_items = await database.get_panel_items(guild.id)
        categories_dict = {}

        if custom_items:
            for it in custom_items:
                cat = it["category"]
                if cat not in categories_dict:
                    categories_dict[cat] = {"emoji": it.get("category_emoji", "📦"), "items": []}
                categories_dict[cat]["items"].append(it)

        embed = discord.Embed(
            title="🎛️ PANEL INTERACTIF DE SERVICES & RESSOURCES",
            description=(
                "Bienvenue sur le **Panel Interactif** du serveur !\n\n"
                "**Comment ça fonctionne ?**\n"
                "1. Choisissez une catégorie ou un service dans le menu ci-dessous.\n"
                "2. Sélectionnez le choix spécifique souhaité dans le sous-menu.\n"
                "3. Recevez instantanément les informations en **Message Privé (MP)** !\n\n"
                "⚡ *Système 100% automatisé, sécurisé et rapide.*"
            ),
            color=discord.Color.from_rgb(138, 79, 255),
            timestamp=discord.utils.utcnow()
        )
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        services_str = ""
        if categories_dict:
            for cat, data in categories_dict.items():
                services_str += f"`• {data.get('emoji', '📦')} {cat}`\n"
        else:
            services_str = "`• 🔫 Give Armes FiveM`\n`• 🚗 Véhicules FiveM`\n`• ⚡ Commandes Serveur`"

        embed.add_field(name="📦 Services disponibles", value=services_str[:1024], inline=True)
        embed.add_field(name="🛡️ Accès", value="`Membres autorisés`", inline=True)
        embed.set_footer(text=f"{guild.name} • Panel de Commandes Interactif")

        view = CustomPanelView(categories_dict if categories_dict else None)
        await channel.send(embed=embed, view=view)

        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": f"Erreur lors de l'envoi du panel : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/panel-items", methods=["GET"])
async def get_panel_items_api(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    items = await database.get_panel_items(guild_id)
    return jsonify(items)

@app.route("/api/guild/<int:guild_id>/panel-items", methods=["POST"])
async def add_panel_item_api(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        data = await request.get_json() or {}
        category = data.get("category", "").strip()
        category_emoji = data.get("category_emoji", "📦").strip()
        title = data.get("title", "").strip()
        description = data.get("description", "").strip()
        mp_content = data.get("mp_content", "").strip()
        role_id = data.get("role_id")
        role_id_val = int(role_id) if role_id and str(role_id).strip() not in ["0", "None", ""] else None

        if not category or not title or not mp_content:
            return jsonify({"error": "La catégorie, le titre et le contenu du MP sont obligatoires."}), 400

        item_id = await database.add_panel_item(guild_id, category, category_emoji, title, description, mp_content, role_id_val)
        return jsonify({"success": True, "id": item_id})
    except Exception as e:
        return jsonify({"error": f"Erreur : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/panel-items/<int:item_id>", methods=["PUT"])
async def update_panel_item_api(guild_id, item_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        data = await request.get_json() or {}
        category = data.get("category", "").strip()
        category_emoji = data.get("category_emoji", "📦").strip()
        title = data.get("title", "").strip()
        description = data.get("description", "").strip()
        mp_content = data.get("mp_content", "").strip()
        role_id = data.get("role_id")
        role_id_val = int(role_id) if role_id and str(role_id).strip() not in ["0", "None", ""] else None

        if not category or not title or not mp_content:
            return jsonify({"error": "La catégorie, le titre et le contenu du MP sont obligatoires."}), 400

        await database.update_panel_item(item_id, guild_id, category, category_emoji, title, description, mp_content, role_id_val)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": f"Erreur : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/panel-items/<int:item_id>", methods=["DELETE"])
async def delete_panel_item_api(guild_id, item_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        await database.delete_panel_item(item_id, guild_id)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": f"Erreur : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/panel-items/seed-defaults", methods=["POST"])
async def seed_default_panel_items_api(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        from cogs.custom_panel import WEAPONS_DATA, VEHICLES_DATA
        for k, v in WEAPONS_DATA.items():
            await database.add_panel_item(guild_id, "🔫 Give Armes FiveM", "🔫", v["title"], v["description"], v["content"])
        for k, v in VEHICLES_DATA.items():
            await database.add_panel_item(guild_id, "🚗 Véhicules FiveM", "🚗", v["title"], v["description"], v["content"])
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": f"Erreur : {str(e)}"}), 500


@app.route("/api/guild/<int:guild_id>/send-ticket-panel", methods=["POST"])
async def api_send_ticket_panel(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        req_data = None
        try:
            req_data = await request.get_json()
        except Exception:
            pass
            
        config = await database.get_guild_config(guild_id) or {}
        
        channel_id = None
        if req_data and req_data.get("channel_id"):
            channel_id = req_data.get("channel_id")
            await database.set_guild_config(guild_id, "ticket_setup_channel_id", int(channel_id))
        else:
            channel_id = config.get("ticket_setup_channel_id")
            
        if not channel_id:
            return jsonify({"error": "Salon de configuration des tickets non défini dans les paramètres."}), 400
            
        channel = guild.get_channel(int(channel_id))
        if not channel:
            return jsonify({"error": "Salon de configuration des tickets introuvable sur Discord."}), 404
            
        # Charger les options du panel
        title = config.get("ticket_title", "🎫 Centre de Support")
        desc = config.get("ticket_desc", "Cliquez sur le bouton ci-dessous pour ouvrir un ticket privé avec le staff.")
        btn_text = config.get("ticket_btn_text", "Ouvrir un ticket")
        btn_emoji = config.get("ticket_btn_emoji", "🎫")
        btn_color = config.get("ticket_btn_color", "green")
        
        # Déterminer la couleur de l'embed
        embed_color = discord.Color.from_str("#10b981") # Vert par défaut
        if btn_color == "blue":
            embed_color = discord.Color.from_str("#5865f2") # Bleu Discord
        elif btn_color == "gray":
            embed_color = discord.Color.from_str("#4f545c") # Gris
        elif btn_color == "red":
            embed_color = discord.Color.from_str("#f04747") # Rouge
            
        embed = discord.Embed(
            title=title,
            description=desc,
            color=embed_color
        )
        
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
        
        # Charger l'image ou GIF si configuré
        image_url = config.get("ticket_image_url", "").strip()
        if image_url:
            embed.set_image(url=image_url)
            
        embed.set_footer(text=f"{guild.name} • Système de Support SRT", icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()
        
        # Vérifier si des types de tickets personnalisés existent
        ticket_types = await database.get_ticket_types(guild_id)
        if ticket_types:
            from cogs.tickets import DynamicTicketSelectView
            view = DynamicTicketSelectView()
            options = []
            for tt in ticket_types[:25]:
                style_label = tt.get('label', 'Ticket')
                emoji_str = tt.get('emoji', '🎫')
                try:
                    opt = discord.SelectOption(
                        label=style_label[:100],
                        value=str(tt['id']),
                        emoji=emoji_str
                    )
                except Exception:
                    opt = discord.SelectOption(
                        label=style_label[:100],
                        value=str(tt['id'])
                    )
                options.append(opt)
            view.children[0].options = options
        else:
            from cogs.tickets import PersistentTicketView
            view = PersistentTicketView()
        
        await channel.send(embed=embed, view=view)
        return jsonify({"success": True, "message": f"Panel de ticket envoyé avec succès dans #{channel.name}."})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Erreur lors de l'envoi du panel : {str(e)}"}), 500


@app.route("/api/guild/<int:guild_id>/create-role", methods=["POST"])
async def api_create_role(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        data = await request.get_json()
        name = data.get("name")
        color_hex = data.get("color", "#99aab5").replace("#", "")
        perm_level = data.get("permissions_level", "guest")
        
        if not name:
            return jsonify({"error": "Le nom du rôle est requis"}), 400
            
        color_int = int(color_hex, 16)
        discord_color = discord.Color(color_int)
        
        # Déterminer les permissions
        perms = discord.Permissions.none()
        if perm_level == "guest":
            perms.update(
                send_messages=True,
                read_message_history=True,
                connect=True,
                speak=True,
                use_voice_activation=True
            )
        elif perm_level == "member":
            perms.update(
                send_messages=True,
                read_message_history=True,
                connect=True,
                speak=True,
                use_voice_activation=True,
                attach_files=True,
                add_reactions=True,
                use_external_emojis=True,
                create_public_threads=True
            )
        elif perm_level == "mod":
            perms.update(
                send_messages=True,
                read_message_history=True,
                connect=True,
                speak=True,
                use_voice_activation=True,
                attach_files=True,
                add_reactions=True,
                use_external_emojis=True,
                create_public_threads=True,
                manage_messages=True,
                mute_members=True,
                deafen_members=True,
                move_members=True,
                kick_members=True,
                ban_members=True,
                view_audit_log=True
            )
        elif perm_level == "admin":
            perms.update(administrator=True)
            
        role = await guild.create_role(
            name=name,
            color=discord_color,
            permissions=perms,
            reason=f"Créé via le Dashboard par l'admin (permissions: {perm_level})"
        )
        
        return jsonify({
            "success": True,
            "role": {
                "id": str(role.id),
                "name": role.name
            }
        })
    except Exception as e:
        return jsonify({"error": f"Erreur lors de la création du rôle : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/create-channel", methods=["POST"])
async def api_create_channel(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        data = await request.get_json()
        name = data.get("name")
        ch_type = data.get("type", "text")
        category_id = data.get("category_id")
        
        if not name:
            return jsonify({"error": "Le nom du salon est requis"}), 400
            
        category = None
        if category_id:
            category = guild.get_channel(int(category_id))
            
        if ch_type == "text":
            channel = await guild.create_text_channel(name=name, category=category)
        else:
            channel = await guild.create_voice_channel(name=name, category=category)
            
        return jsonify({
            "success": True,
            "channel": {
                "id": str(channel.id),
                "name": channel.name,
                "type": "text" if ch_type == "text" else "voice"
            }
        })
    except Exception as e:
        return jsonify({"error": f"Erreur lors de la création du salon : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/channel/<int:channel_id>", methods=["DELETE"])
async def api_delete_channel(guild_id, channel_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        channel = guild.get_channel(channel_id)
        if not channel:
            return jsonify({"error": "Salon introuvable"}), 404
            
        await channel.delete(reason="Supprimé via le Dashboard Web")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": f"Erreur lors de la suppression du salon : {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/create-temp-voice-trigger", methods=["POST"])
async def create_temp_voice_trigger(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        # 1. Créer une catégorie "🔊 Salons Temporaires"
        category = await guild.create_category(
            name="🔊 Salons Temporaires",
            reason="Créé via le Dashboard Web pour les vocaux temporaires"
        )
        
        # 2. Créer le salon vocal "➕ Créer Voc Perso"
        channel = await guild.create_voice_channel(
            name="➕ Créer Voc Perso",
            category=category,
            reason="Créé via le Dashboard Web pour les vocaux temporaires"
        )
        
        # 3. Enregistrer en base
        await database.set_guild_config(guild_id, "temp_voice_category_id", category.id)
        await database.set_guild_config(guild_id, "temp_voice_channel_id", channel.id)
        await database.set_guild_config(guild_id, "temp_voice_enabled", 1)
        
        return jsonify({
            "success": True,
            "channel_id": str(channel.id),
            "category_id": str(category.id)
        })
    except Exception as e:
        return jsonify({"error": f"Impossible de configurer le système vocal temporaire : {str(e)}"}), 500


@app.route("/api/guild/<int:guild_id>/temp-voice/active", methods=["GET"])
async def get_active_temp_voices(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        config = await database.get_guild_config(guild_id)
        if not config:
            return jsonify([])
            
        category_id = config.get("temp_voice_category_id")
        trigger_id = config.get("temp_voice_channel_id")
        if not category_id:
            return jsonify([])
            
        category = guild.get_channel(int(category_id))
        if not category or not isinstance(category, discord.CategoryChannel):
            return jsonify([])
            
        temp_voice_cog = app.bot.get_cog("TempVoiceCog")
        temp_channels_mem = temp_voice_cog.temp_channels if temp_voice_cog else {}
        
        active_channels = []
        for channel in category.voice_channels:
            if trigger_id and channel.id == int(trigger_id):
                continue
                
            # If name starts with Voc de or tracked
            if channel.name.startswith("Voc de ") or channel.id in temp_channels_mem:
                # Find owner
                owner_id = temp_channels_mem.get(channel.id)
                owner_name = "Inconnu"
                if not owner_id:
                    # Look in overwrites
                    for target, overwrite in channel.overwrites.items():
                        if isinstance(target, discord.Member) and overwrite.manage_channels is True:
                            owner_id = target.id
                            owner_name = target.display_name
                            break
                else:
                    member = guild.get_member(owner_id)
                    if member:
                        owner_name = member.display_name
                        
                # Check lock status (is @everyone connect permission False?)
                everyone_overwrite = channel.overwrites_for(guild.default_role)
                is_locked = everyone_overwrite.connect is False
                
                active_channels.append({
                    "id": str(channel.id),
                    "name": channel.name,
                    "owner_name": owner_name,
                    "owner_id": str(owner_id) if owner_id else "",
                    "member_count": len(channel.members),
                    "is_locked": is_locked
                })
                
        return jsonify(active_channels)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/guild/<int:guild_id>/temp-voice/<int:channel_id>/action", methods=["POST"])
async def action_temp_voice(guild_id, channel_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        channel = guild.get_channel(channel_id)
        if not channel or not isinstance(channel, discord.VoiceChannel):
            return jsonify({"error": "Salon introuvable"}), 404
            
        data = await request.get_json()
        action = data.get("action")
        
        if action == "lock":
            await channel.set_permissions(guild.default_role, connect=False)
            return jsonify({"success": True, "message": "Salon verrouillé"})
        elif action == "unlock":
            await channel.set_permissions(guild.default_role, connect=True)
            return jsonify({"success": True, "message": "Salon déverrouillé"})
        elif action == "delete":
            await channel.delete(reason="Supprimé via le Dashboard par l'admin")
            # Remove from cog tracking memory if present
            temp_voice_cog = app.bot.get_cog("TempVoiceCog")
            if temp_voice_cog:
                temp_voice_cog.temp_channels.pop(channel_id, None)
            return jsonify({"success": True, "message": "Salon supprimé"})
        else:
            return jsonify({"error": "Action invalide"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# --- NOUVEAUX ENDPOINTS : Onglet Modération Dashboard ---

@app.route("/api/guild/<int:guild_id>/moderation", methods=["GET"])
async def get_guild_moderation(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        # 1. Charger la liste des warnings
        warnings_list = []
        async with aiosqlite.connect(database.DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM warnings WHERE guild_id = ? ORDER BY timestamp DESC LIMIT 100", (guild_id,)) as cursor:
                rows = await cursor.fetchall()
                for row in rows:
                    r_dict = dict(row)
                    target_id = r_dict["user_id"]
                    mod_id = r_dict["moderator_id"]
                    
                    # Résoudre le pseudo de la cible
                    target = guild.get_member(target_id)
                    target_name = target.name if target else f"ID: {target_id}"
                    
                    # Résoudre le pseudo du modérateur
                    mod = guild.get_member(mod_id)
                    mod_name = mod.name if mod else f"ID: {mod_id}"
                    
                    warnings_list.append({
                        "id": r_dict["id"],
                        "user_id": str(target_id),
                        "username": target_name,
                        "moderator_id": str(mod_id),
                        "moderator_name": mod_name,
                        "reason": r_dict["reason"],
                        "timestamp": r_dict["timestamp"]
                    })
                    
        # 2. Charger la liste des bannissements
        bans_list = []
        try:
            async for ban_entry in guild.bans(limit=100):
                bans_list.append({
                    "user_id": str(ban_entry.user.id),
                    "username": ban_entry.user.name,
                    "reason": ban_entry.reason or "Aucune raison fournie"
                })
        except Exception as ban_err:
            print(f"[Moderation API] Impossible de lister les bans: {ban_err}")
            
        # 3. Charger la liste des membres actifs (humains)
        members_list = []
        try:
            # S'assurer que le cache des membres est peuplé
            if len(guild.members) < 5 and not guild.chunked:
                await guild.chunk()
            
            for m in guild.members:
                if not m.bot:
                    members_list.append({
                        "user_id": str(m.id),
                        "username": m.name,
                        "display_name": m.display_name,
                        "avatar_url": m.display_avatar.url if m.avatar else "https://cdn.discordapp.com/embed/avatars/0.png",
                        "is_timed_out": m.is_timed_out()
                    })
        except Exception as mem_err:
            print(f"[Moderation API] Impossible de charger les membres: {mem_err}")
            
        # 4. Charger la liste des membres sous timeout actif
        mutes_list = []
        try:
            for m in guild.members:
                if not m.bot and m.is_timed_out():
                    mutes_list.append({
                        "user_id": str(m.id),
                        "username": m.name,
                        "display_name": m.display_name,
                        "avatar_url": m.display_avatar.url if m.avatar else "https://cdn.discordapp.com/embed/avatars/0.png",
                        "timeout_until": m.timed_out_until.isoformat() if m.timed_out_until else None
                    })
        except Exception as mute_err:
            print(f"[Moderation API] Impossible de charger les mutes: {mute_err}")
            
        return jsonify({
            "warnings": warnings_list,
            "bans": bans_list,
            "members": members_list,
            "mutes": mutes_list
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Erreur interne: {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/moderation/action", methods=["POST"])
async def moderation_action(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404
        
    try:
        data = await request.get_json()
    except Exception:
        data = None
        
    if not data or "action" not in data:
        return jsonify({"error": "Données invalides"}), 400
        
    action = data["action"]
    
    try:
        # Helper to log action in channels
        async def api_log(action_name, target_user, reason_text, col=discord.Color.red()):
            config = await database.get_guild_config(guild_id) or {}
            log_channel_id = config.get("log_channel_id")
            if log_channel_id and config.get("log_mod_warn_timeout", 1) == 1:
                log_channel = guild.get_channel(int(log_channel_id))
                if log_channel:
                    embed = discord.Embed(
                        title=f"🛡️ Action de Modération : {action_name} (Dashboard)",
                        color=col,
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(name="Cible", value=f"{target_user.mention} (`{target_user.id}`)", inline=True)
                    embed.add_field(name="Opérateur", value="Dashboard Web (Admin)", inline=True)
                    embed.add_field(name="Raison", value=reason_text, inline=False)
                    await log_channel.send(embed=embed)

        # Action : Supprimer un Avertissement
        if action == "delete_warn":
            warn_id = int(data.get("warn_id"))
            async with aiosqlite.connect(database.DB_PATH) as db:
                await db.execute("DELETE FROM warnings WHERE id = ? AND guild_id = ?", (warn_id, guild_id))
                await db.commit()
            return jsonify({"success": True})
            
        # Action : Débannir un membre de Discord
        elif action == "unban":
            user_id = int(data.get("user_id"))
            user = await app.bot.fetch_user(user_id)
            await guild.unban(user, reason="Débanni via le Dashboard Web")
            await api_log("Débannissement", user, "Débanni via le Dashboard Web", col=discord.Color.green())
            return jsonify({"success": True})
            
        # Action : Purger des messages (Clear)
        elif action == "clear":
            channel_id = int(data["channel_id"])
            amount = int(data["amount"])
            member_id = data.get("member_id")
            keyword = data.get("keyword")
            
            channel = guild.get_channel(channel_id)
            if not channel:
                return jsonify({"error": "Salon introuvable"}), 404
                
            # Filtre de purge
            def check(m):
                if member_id:
                    try:
                        if m.author.id != int(member_id):
                            return False
                    except ValueError:
                        pass
                if keyword:
                    if keyword.lower() not in m.content.lower():
                        return False
                return True
                
            deleted = await channel.purge(limit=amount, check=check)
            count = len(deleted)
            
            # Envoyer log
            config = await database.get_guild_config(guild_id) or {}
            log_channel_id = config.get("log_channel_id")
            if log_channel_id and config.get("log_msg_delete", 1) == 1:
                log_channel = guild.get_channel(int(log_channel_id))
                if log_channel:
                    embed = discord.Embed(
                        title="🧹 Nettoyage de Salon (Dashboard)",
                        color=discord.Color.brand_green(),
                        timestamp=discord.utils.utcnow()
                    )
                    embed.add_field(name="Salon", value=channel.mention, inline=True)
                    embed.add_field(name="Opérateur", value="Dashboard Web (Admin)", inline=True)
                    embed.add_field(name="Messages supprimés", value=str(count), inline=True)
                    if member_id or keyword:
                        filter_details = []
                        if member_id:
                            filter_details.append(f"Cible: <@{member_id}>")
                        if keyword:
                            filter_details.append(f"Mot-clé: '{keyword}'")
                        embed.add_field(name="Filtres appliqués", value="\n".join(filter_details), inline=False)
                    await log_channel.send(embed=embed)
            return jsonify({"success": True, "count": count})
            
        # Action : Avertir un membre (Warn)
        elif action == "warn":
            user_id = int(data["user_id"])
            reason = data.get("reason", "Aucune raison fournie")
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    return jsonify({"error": "Membre introuvable sur le serveur"}), 404
                
            async with aiosqlite.connect(database.DB_PATH) as db:
                await db.execute('''
                    INSERT INTO warnings (user_id, guild_id, moderator_id, reason)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, guild_id, guild.me.id, f"Dashboard : {reason}"))
                await db.commit()
                
                async with db.execute("SELECT COUNT(*) FROM warnings WHERE user_id = ? AND guild_id = ?", (user_id, guild_id)) as cursor:
                    count = (await cursor.fetchone())[0]
                    
            # Envoi d'un MP d'avertissement au membre averti
            try:
                dm_embed = discord.Embed(
                    title="⚠️ Avertissement Reçu (Warn)",
                    description=f"Vous avez reçu un avertissement sur le serveur **{guild.name}**.",
                    color=discord.Color.orange(),
                    timestamp=discord.utils.utcnow()
                )
                dm_embed.add_field(name="Raison", value=reason, inline=False)
                dm_embed.add_field(name="Avertisseur", value="Staff (Dashboard)", inline=True)
                dm_embed.add_field(name="Total d'avertissements", value=f"**{count}**", inline=True)
                if count >= 3:
                    dm_embed.add_field(name="Sanction", value="Vous avez été rendu muet (timeout) pendant 1 heure pour cumul de 3 avertissements.", inline=False)
                dm_embed.set_footer(text=f"Bot : {guild.me.name}")
                await member.send(embed=dm_embed)
            except Exception as dm_err:
                print(f"[Dashboard Warn] Impossible d'envoyer un MP à {member.name}: {dm_err}")

            await api_log(f"Avertissement #{count}", member, reason, col=discord.Color.yellow())
            
            # Mute automatique au bout de 3 warns
            if count >= 3:
                try:
                    await member.timeout(datetime.timedelta(hours=1), reason="3 avertissements cumulés")
                    await api_log("Timeout Auto (3 warns)", member, "Cumul de 3 avertissements (1 heure)", col=discord.Color.red())
                except Exception:
                    pass
                # Réinitialiser les avertissements à 0
                async with aiosqlite.connect(database.DB_PATH) as db:
                    await db.execute("DELETE FROM warnings WHERE user_id = ? AND guild_id = ?", (user_id, guild_id))
                    await db.commit()
            return jsonify({"success": True, "warn_count": count})
            
        # Action : Mute temporaire (Timeout)
        elif action == "timeout":
            user_id = int(data["user_id"])
            minutes = int(data["minutes"])
            reason = data.get("reason", "Aucune raison fournie")
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    return jsonify({"error": "Membre introuvable sur le serveur"}), 404
                
            duration = datetime.timedelta(minutes=minutes)
            await member.timeout(duration, reason=f"Mute via Dashboard : {reason}")
            await api_log(f"Timeout ({minutes}m)", member, reason, col=discord.Color.orange())
            return jsonify({"success": True})
            
        # Action : Retirer le timeout (Untimeout / Unmute)
        elif action == "untimeout":
            user_id = int(data["user_id"])
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    return jsonify({"error": "Membre introuvable sur le serveur"}), 404
                
            await member.timeout(None, reason="Timeout révoqué via le Dashboard Web")
            await api_log("Fin de Timeout", member, "Timeout révoqué via le Dashboard Web", col=discord.Color.green())
            return jsonify({"success": True})
            
        # Action : Expulser (Kick)
        elif action == "kick":
            user_id = int(data["user_id"])
            reason = data.get("reason", "Aucune raison fournie")
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    return jsonify({"error": "Membre introuvable sur le serveur"}), 404
                
            await member.kick(reason=f"Expulsé via Dashboard : {reason}")
            await api_log("Expulsion", member, reason, col=discord.Color.red())
            return jsonify({"success": True})
            
        # Action : Bannir (Ban)
        elif action == "ban":
            user_id = int(data["user_id"])
            reason = data.get("reason", "Aucune raison fournie")
            member = guild.get_member(user_id)
            
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    pass
            
            if member:
                await member.ban(reason=f"Banni via Dashboard : {reason}")
                await api_log("Bannissement", member, reason, col=discord.Color.dark_red())
            else:
                user_obj = await app.bot.fetch_user(user_id)
                await guild.ban(discord.Object(id=user_id), reason=f"Banni par ID via Dashboard : {reason}")
                await api_log("Bannissement (par ID)", user_obj, reason, col=discord.Color.dark_red())
            return jsonify({"success": True})
            
        # Action : Poser une muselière (mute infini + renommage)
        elif action == "museliere":
            user_id = int(data["user_id"])
            reason = data.get("reason", "Aucune raison fournie – Dashboard")
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    return jsonify({"error": "Membre introuvable sur le serveur"}), 404

            existing = await database.get_museliere(user_id, guild_id)
            if existing:
                return jsonify({"error": "Ce membre est déjà muselé"}), 400

            original_nick = member.nick
            await database.set_museliere(user_id, guild_id, original_nick, 0)  # 0 = dashboard

            # Mute micro si dans un vocal
            if member.voice and member.voice.channel:
                try:
                    await member.edit(mute=True, reason=f"Muselière via Dashboard : {reason}")
                except Exception:
                    pass

            # Renommer
            try:
                await member.edit(nick="Musolé", reason="Muselière – Dashboard")
            except Exception:
                pass

            try:
                dm_embed = discord.Embed(
                    title="🔇 Muselière appliquée",
                    description=f"Une muselière vous a été posée sur le serveur **{guild.name}** via le Dashboard.",
                    color=discord.Color.dark_red(), timestamp=discord.utils.utcnow()
                )
                dm_embed.add_field(name="Raison", value=reason, inline=False)
                dm_embed.add_field(name="Effet", value="Micro coupé à chaque entrée vocale", inline=True)
                dm_embed.set_footer(text="Seul un membre de la sécurité peut retirer votre muselière.")
                await member.send(embed=dm_embed)
            except Exception:
                pass

            await api_log("Muselière posée", member, reason, col=discord.Color.dark_red())
            return jsonify({"success": True, "message": f"Muselière posée sur {member.display_name}"})

        # Action : Retirer une muselière
        elif action == "demuseliere":
            user_id = int(data["user_id"])
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    return jsonify({"error": "Membre introuvable sur le serveur"}), 404

            entry = await database.get_museliere(user_id, guild_id)
            if not entry:
                return jsonify({"error": "Ce membre n'a pas de muselière active"}), 400

            await database.remove_museliere(user_id, guild_id)

            # Démute micro si dans un vocal
            if member.voice and member.voice.channel:
                try:
                    await member.edit(mute=False, reason="Muselière retirée via Dashboard")
                except Exception:
                    pass
            try:
                await member.edit(nick=entry.get("original_nick"), reason="Muselière retirée – Dashboard")
            except Exception:
                pass

            try:
                dm_embed = discord.Embed(
                    title="🔊 Muselière retirée",
                    description=f"Votre muselière sur **{guild.name}** a été retirée. Votre micro est de nouveau libre.",
                    color=discord.Color.green(), timestamp=discord.utils.utcnow()
                )
                await member.send(embed=dm_embed)
            except Exception:
                pass

            await api_log("Muselière retirée", member, "Retrait via Dashboard", col=discord.Color.green())
            return jsonify({"success": True, "message": f"Muselière retirée pour {member.display_name}"})

        return jsonify({"error": "Action inconnue"}), 400
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Erreur lors de l'action: {str(e)}"}), 500

# Endpoint GET : liste des muselières actives
@app.route("/api/guild/<int:guild_id>/muselieres", methods=["GET"])
async def api_get_muselieres(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    muselieres = await database.get_all_muselieres(guild_id)
    result = []
    for entry in muselieres:
        member = guild.get_member(entry["user_id"])
        result.append({
            "user_id": str(entry["user_id"]),
            "username": member.name if member else f"ID:{entry['user_id']}",
            "display_name": member.display_name if member else f"ID:{entry['user_id']}",
            "avatar_url": member.display_avatar.url if member and member.avatar else "https://cdn.discordapp.com/embed/avatars/0.png",
            "original_nick": entry.get("original_nick") or "",
            "timestamp": entry.get("timestamp") or ""
        })
    return jsonify(result)

# --- NOUVEAUX ENDPOINTS : Onglet OSINT Lookup ---

@app.route("/api/guild/<int:guild_id>/lookup/user", methods=["GET"])
async def lookup_user(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    user_id_str = request.args.get("user_id")
    if not user_id_str:
        return jsonify({"error": "Identifiant requis"}), 400
        
    try:
        user_id = int(user_id_str)
        user = await app.bot.fetch_user(user_id)
        
        # Convert public flags/badges
        flags = []
        if user.public_flags:
            for flag_name, flag_val in user.public_flags:
                if flag_val:
                    flags.append(flag_name.replace("_", " "))
                    
        created_at = user.created_at.strftime("%d/%m/%Y %H:%M:%S")
        account_age = (datetime.datetime.now(datetime.timezone.utc) - user.created_at).days
        
        # Check if the user is in our FiveM player cache
        fivem_cached = await database.get_fivem_player_by_discord(user_id_str)
        
        return jsonify({
            "id": str(user.id),
            "username": user.name,
            "display_name": user.display_name,
            "avatar_url": user.display_avatar.url if user.avatar else "https://cdn.discordapp.com/embed/avatars/0.png",
            "created_at": created_at,
            "account_age_days": account_age,
            "is_bot": user.bot,
            "is_system": user.system,
            "accent_color": str(user.accent_color) if user.accent_color else None,
            "banner_url": user.banner.url if user.banner else None,
            "public_flags": flags,
            "fivem": fivem_cached
        })
    except ValueError:
        return jsonify({"error": "L'identifiant doit être un nombre."}), 400
    except discord.NotFound:
        return jsonify({"error": "Utilisateur introuvable sur Discord."}), 404
    except Exception as e:
        return jsonify({"error": f"Erreur lors de la recherche: {str(e)}"}), 500

@app.route("/api/guild/<int:guild_id>/lookup/invite", methods=["GET"])
async def lookup_invite(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503
        
    invite_raw = request.args.get("code")
    if not invite_raw:
        return jsonify({"error": "Code ou lien requis"}), 400
        
    code = invite_raw.split("/")[-1]
    
    try:
        invite = await app.bot.fetch_invite(code, with_counts=True)
        
        inviter_username = invite.inviter.name if invite.inviter else None
        inviter_display_name = invite.inviter.display_name if invite.inviter else None
        inviter_id = str(invite.inviter.id) if invite.inviter else None
        inviter_avatar = invite.inviter.display_avatar.url if invite.inviter and invite.inviter.avatar else "https://cdn.discordapp.com/embed/avatars/0.png"
        
        return jsonify({
            "code": invite.code,
            "guild_name": invite.guild.name if invite.guild else "Inconnu",
            "guild_id": str(invite.guild.id) if invite.guild else "Inconnu",
            "guild_icon": invite.guild.icon.url if invite.guild and invite.guild.icon else None,
            "guild_banner": invite.guild.banner.url if invite.guild and invite.guild.banner else None,
            "channel_name": invite.channel.name if invite.channel else "Inconnu",
            "channel_type": str(invite.channel.type) if invite.channel else "Inconnu",
            "approximate_member_count": invite.approximate_member_count,
            "approximate_presence_count": invite.approximate_presence_count,
            "inviter_username": inviter_username,
            "inviter_display_name": inviter_display_name,
            "inviter_id": inviter_id,
            "inviter_avatar": inviter_avatar
        })
    except discord.NotFound:
        return jsonify({"error": "Invitation introuvable ou expirée."}), 404
    except Exception as e:
        return jsonify({"error": f"Erreur lors du décodage: {str(e)}"}), 500

def _sync_ip_lookup(ip):
    import urllib.request
    import json
    url = f"http://ip-api.com/json/{ip}?fields=status,message,country,countryCode,region,regionName,city,zip,lat,lon,timezone,isp,org,as,query"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        return {"status": "fail", "message": str(e)}

@app.route("/api/guild/<int:guild_id>/lookup/ip", methods=["GET"])
async def lookup_ip(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    ip = request.args.get("ip")
    if not ip:
        return jsonify({"error": "Adresse IP requise"}), 400
        
    ip = ip.strip()
    
    try:
        import asyncio
        res_data = await asyncio.to_thread(_sync_ip_lookup, ip)
        if res_data.get("status") == "fail":
            return jsonify({"error": res_data.get("message", "IP invalide ou échec de l'OSINT.")}), 400
        return jsonify(res_data)
    except Exception as e:
        return jsonify({"error": f"Erreur de géolocalisation: {str(e)}"}), 500

# --- ENDPOINT : FiveM Live Player Lookup (via /players.json) ---

def _sync_fivem_player_lookup(discord_id, server_endpoint=None):
    import urllib.request
    import json

    # Build list of endpoints to try
    endpoints = []

    # 1. From .env direct endpoint
    env_endpoint = server_endpoint or os.getenv("FIVEM_SERVER_ENDPOINT", "")
    if env_endpoint:
        ep = env_endpoint.strip().rstrip("/")
        if not ep.startswith("http"):
            ep = f"http://{ep}"
        endpoints.append(ep)

    # 2. From Cfx code via Cfx API
    cfx_code = os.getenv("FIVEM_CFX_CODE", "")
    if cfx_code:
        try:
            cfx_url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_code.strip()}"
            req = urllib.request.Request(cfx_url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=6) as res:
                data = json.loads(res.read().decode())
                connect_eps = data.get("Data", {}).get("connectEndPoints", [])
                for ep in connect_eps:
                    ep_url = f"http://{ep}" if not ep.startswith("http") else ep
                    endpoints.append(ep_url.rstrip("/"))
        except Exception:
            pass

    if not endpoints:
        return {"status": "not_configured", "missing": ["FIVEM_SERVER_ENDPOINT ou FIVEM_CFX_CODE"]}

    clean_discord_id = discord_id.strip().replace("discord:", "")

    for base_url in endpoints:
        try:
            players_url = f"{base_url}/players.json"
            req = urllib.request.Request(players_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as res:
                players = json.loads(res.read().decode())

            # Search for matching player
            matched = []
            for p in players:
                identifiers = p.get("identifiers", [])
                for ident in identifiers:
                    if ident == f"discord:{clean_discord_id}" or ident.endswith(f":{clean_discord_id}"):
                        # Extract individual identifiers
                        steam_hex = next((i for i in identifiers if i.startswith("steam:")), None)
                        license_id = next((i for i in identifiers if i.startswith("license:")), None)
                        license2_id = next((i for i in identifiers if i.startswith("license2:")), None)
                        xbl_id = next((i for i in identifiers if i.startswith("xbl:")), None)
                        live_id = next((i for i in identifiers if i.startswith("live:")), None)
                        ip_raw = next((i for i in identifiers if i.startswith("ip:")), None)

                        # Convert Steam hex to SteamID64 if possible
                        steamid64 = None
                        if steam_hex:
                            try:
                                steamid64 = str(int(steam_hex.split(":")[1], 16))
                            except Exception:
                                pass

                        player_info = {
                            "name": p.get("name", "Inconnu"),
                            "server_id": p.get("id"),
                            "ping": p.get("ping"),
                            "all_identifiers": identifiers,
                            "discord": f"discord:{clean_discord_id}",
                            "steam_hex": steam_hex,
                            "steamid64": steamid64,
                            "license": license_id,
                            "license2": license2_id,
                            "xbl": xbl_id,
                            "live": live_id,
                            "ip_raw": ip_raw,
                            "endpoint": base_url
                        }
                        matched.append(player_info)
                        break

            return {"status": "success", "found": len(matched) > 0, "players": matched, "total_online": len(players), "endpoint": base_url}

        except Exception as e:
            continue

    return {"status": "error", "error": f"Impossible de joindre le serveur FiveM. Vérifiez FIVEM_SERVER_ENDPOINT dans .env"}

@app.route("/api/guild/<int:guild_id>/lookup/fivem-player", methods=["GET"])
async def lookup_fivem_player(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401

    discord_id = request.args.get("discord_id")
    server_ep = request.args.get("server_endpoint")
    if not discord_id:
        return jsonify({"error": "Discord ID requis"}), 400

    try:
        import asyncio
        res_data = await asyncio.to_thread(_sync_fivem_player_lookup, discord_id, server_ep)
        if res_data.get("status") == "not_configured":
            return jsonify(res_data), 200
        if res_data.get("status") == "error":
            return jsonify({"error": res_data.get("error")}), 400
        return jsonify(res_data)
    except Exception as e:
        return jsonify({"error": f"Erreur de recherche FiveM : {str(e)}"}), 500

# --- NOUVEAUX ENDPOINTS : Onglet OSINT Lookup FiveM & Steam ---

def _sync_steam_lookup(steamid64, api_key=None):
    import urllib.request
    import json
    import xml.etree.ElementTree as ET
    
    # If API key is set, use the official JSON web API
    if api_key:
        try:
            summary_url = f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v0002/?key={api_key}&steamids={steamid64}"
            bans_url = f"https://api.steampowered.com/ISteamUser/GetPlayerBans/v1/?key={api_key}&steamids={steamid64}"
            
            # Fetch summary
            req = urllib.request.Request(summary_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                summary_data = json.loads(response.read().decode())
            
            # Fetch bans
            req_bans = urllib.request.Request(bans_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req_bans, timeout=5) as response:
                bans_data = json.loads(response.read().decode())
                
            players = summary_data.get("response", {}).get("players", [])
            if not players:
                return {"error": "Joueur introuvable sur Steam."}
                
            player = players[0]
            ban_info = bans_data.get("players", [{}])[0] if bans_data.get("players") else {}
            
            created_at = None
            if player.get("timecreated"):
                import datetime
                created_at = datetime.datetime.fromtimestamp(player["timecreated"], datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S")
                
            return {
                "steamid": player.get("steamid"),
                "personaname": player.get("personaname"),
                "profileurl": player.get("profileurl"),
                "avatar": player.get("avatarfull"),
                "online_state": "En ligne" if player.get("personastate", 0) > 0 else "Hors ligne",
                "privacy_state": "Public" if player.get("communityvisibilitystate", 0) == 3 else "Privé",
                "vac_banned": ban_info.get("VACBanned", False),
                "number_of_vac_bans": ban_info.get("NumberOfVACBans", 0),
                "community_banned": ban_info.get("CommunityBanned", False),
                "game_bans": ban_info.get("NumberOfGameBans", 0),
                "created_at": created_at,
                "location": player.get("loccountrycode"),
                "realname": player.get("realname")
            }
        except Exception:
            pass

    # XML Fallback
    try:
        url = f"https://steamcommunity.com/profiles/{steamid64}/?xml=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            xml_data = response.read()
            
        root = ET.fromstring(xml_data)
        
        error = root.find("error")
        if error is not None:
            return {"error": error.text}
            
        privacy_state = getattr(root.find("privacyState"), "text", "public")
        vac_banned = getattr(root.find("vacBanned"), "text", "0") == "1"
        
        location = getattr(root.find("location"), "text", None)
        member_since = getattr(root.find("memberSince"), "text", None)
        realname = getattr(root.find("realname"), "text", None)
        
        return {
            "steamid": getattr(root.find("steamID64"), "text", steamid64),
            "personaname": getattr(root.find("steamID"), "text", "Inconnu"),
            "profileurl": f"https://steamcommunity.com/profiles/{steamid64}",
            "avatar": getattr(root.find("avatarFull"), "text", "https://cdn.discordapp.com/embed/avatars/0.png"),
            "online_state": "En ligne" if getattr(root.find("onlineState"), "text", "offline") != "offline" else "Hors ligne",
            "privacy_state": privacy_state.capitalize(),
            "vac_banned": vac_banned,
            "number_of_vac_bans": 1 if vac_banned else 0,
            "community_banned": False,
            "game_bans": 0,
            "created_at": member_since,
            "location": location,
            "realname": realname
        }
    except Exception as e:
        return {"error": f"Impossible d'interroger Steam : {str(e)}"}

@app.route("/api/guild/<int:guild_id>/lookup/steam", methods=["GET"])
async def lookup_steam(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    steam_id_raw = request.args.get("steam_id")
    if not steam_id_raw:
        return jsonify({"error": "Steam ID requis"}), 400
        
    steam_id_raw = steam_id_raw.strip()
    
    # Check if hex
    if steam_id_raw.startswith("steam:"):
        hex_part = steam_id_raw.split(":")[1]
        try:
            steamid64 = str(int(hex_part, 16))
        except ValueError:
            return jsonify({"error": "Format Steam Hex invalide"}), 400
    elif len(steam_id_raw) == 17 and steam_id_raw.isdigit():
        steamid64 = steam_id_raw
    else:
        # Check if hex without prefix
        try:
            steamid64 = str(int(steam_id_raw, 16))
        except ValueError:
            return jsonify({"error": "Steam ID invalide. Fournissez un Steam Hex ou un SteamID64"}), 400
            
    try:
        import asyncio
        api_key = os.getenv("STEAM_API_KEY")
        res_data = await asyncio.to_thread(_sync_steam_lookup, steamid64, api_key)
        if "error" in res_data:
            return jsonify({"error": res_data["error"]}), 404
        return jsonify(res_data)
    except Exception as e:
        return jsonify({"error": f"Erreur de recherche Steam: {str(e)}"}), 500

def _sync_cfx_lookup(code):
    import urllib.request
    import json
    url = f"https://servers-frontend.fivem.net/api/servers/single/{code}"
    try:
        req = urllib.request.Request(
            url, 
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json'
            }
        )
        with urllib.request.urlopen(req, timeout=8) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        return {"error": f"Impossible d'interroger Cfx.re : {str(e)}"}

@app.route("/api/guild/<int:guild_id>/lookup/cfx", methods=["GET"])
async def lookup_cfx(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    cfx_code_raw = request.args.get("code")
    if not cfx_code_raw:
        return jsonify({"error": "Code Cfx.re requis"}), 400
        
    code = cfx_code_raw.strip().split("/")[-1]
    
    try:
        import asyncio
        res_data = await asyncio.to_thread(_sync_cfx_lookup, code)
        if "error" in res_data:
            return jsonify({"error": res_data["error"]}), 404
        
        # Extract main fields
        data = res_data.get("Data", {})
        return jsonify({
            "server_name": data.get("hostname", "Serveur FiveM"),
            "owner_name": data.get("ownerName", "Inconnu"),
            "owner_avatar": data.get("ownerAvatar"),
            "connect_end_point": data.get("connectEndPoints", [""])[0] if data.get("connectEndPoints") else "N/A",
            "icon_url": f"https://servers-live.fivem.net/servers/icon/{code}.png" if data.get("iconVersion") else None,
            "clients": data.get("clients", 0),
            "sv_maxclients": data.get("sv_maxclients", 32),
            "gamename": data.get("gamename", "gta5"),
            "server_version": data.get("server", "N/A"),
            "resources": data.get("resources", []),
            "players": [{
                "id": p.get("id"),
                "name": p.get("name"),
                "ping": p.get("ping"),
                "identifiers": p.get("identifiers", [])
            } for p in data.get("players", [])]
        })
    except Exception as e:
        return jsonify({"error": f"Erreur de décodeur Cfx.re: {str(e)}"}), 500

def _sync_fivem_db_lookup(search_query):
    import pymysql
    import json
    
    db_host = os.getenv("FIVEM_DB_HOST")
    db_user = os.getenv("FIVEM_DB_USER")
    db_password = os.getenv("FIVEM_DB_PASSWORD")
    db_name = os.getenv("FIVEM_DB_NAME")
    db_port = int(os.getenv("FIVEM_DB_PORT", 3306))
    db_type = os.getenv("FIVEM_DB_TYPE", "qbcore").lower()
    
    if not db_host or not db_name:
        missing = []
        if not db_host: missing.append("FIVEM_DB_HOST")
        if not db_name: missing.append("FIVEM_DB_NAME")
        if not db_password: missing.append("FIVEM_DB_PASSWORD")
        return {"status": "not_configured", "missing": missing}
        
    try:
        conn = pymysql.connect(
            host=db_host,
            user=db_user,
            password=db_password,
            database=db_name,
            port=db_port,
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=4
        )
    except Exception as e:
        return {"error": f"Connexion SQL échouée : {str(e)}"}
        
    try:
        with conn.cursor() as cursor:
            sq = search_query.strip()
            
            if db_type == "esx":
                query = """
                    SELECT identifier, `group`, accounts, job, job_grade, firstname, lastname, dateofbirth, sex 
                    FROM users 
                    WHERE identifier = %s OR identifier LIKE %s
                """
                like_pattern = f"%{sq}%"
                cursor.execute(query, (sq, like_pattern))
                rows = cursor.fetchall()
                
                results = []
                for row in rows:
                    bank = 0
                    cash = 0
                    if row.get("accounts"):
                        try:
                            accs = json.loads(row["accounts"])
                            bank = accs.get("bank", 0)
                            cash = accs.get("money", 0)
                        except:
                            pass
                            
                    results.append({
                        "identifier": row.get("identifier"),
                        "fullname": f"{row.get('firstname', '')} {row.get('lastname', '')}".strip() or "Inconnu",
                        "job": f"{row.get('job', 'unemployed')} (Grade: {row.get('job_grade', 0)})",
                        "bank": bank,
                        "cash": cash,
                        "group": row.get("group", "user"),
                        "birthdate": row.get("dateofbirth", "N/A"),
                        "sex": row.get("sex", "N/A"),
                        "framework": "ESX"
                    })
                return {"status": "success", "results": results}
                
            else: # qbcore
                query = """
                    SELECT citizenid, cid, charinfo, money, job, gang, metadata 
                    FROM players 
                    WHERE citizenid = %s OR license LIKE %s OR steam LIKE %s OR discord LIKE %s OR citizenid LIKE %s
                """
                like_pattern = f"%{sq}%"
                cursor.execute(query, (sq, like_pattern, like_pattern, like_pattern, like_pattern))
                rows = cursor.fetchall()
                
                results = []
                for row in rows:
                    charinfo = {}
                    money = {}
                    job = {}
                    gang = {}
                    
                    try: charinfo = json.loads(row.get("charinfo") or "{}")
                    except: pass
                    try: money = json.loads(row.get("money") or "{}")
                    except: pass
                    try: job = json.loads(row.get("job") or "{}")
                    except: pass
                    try: gang = json.loads(row.get("gang") or "{}")
                    except: pass
                    
                    results.append({
                        "citizenid": row.get("citizenid"),
                        "cid": row.get("cid"),
                        "fullname": f"{charinfo.get('firstname', '')} {charinfo.get('lastname', '')}".strip() or "Inconnu",
                        "job": f"{job.get('label', 'Sans emploi')} ({job.get('grade', {}).get('name', 'N/A')})",
                        "gang": f"{gang.get('label', 'Aucun')}",
                        "bank": money.get("bank", 0),
                        "cash": money.get("cash", 0),
                        "crypto": money.get("crypto", 0),
                        "birthdate": charinfo.get("birthdate", "N/A"),
                        "phone": charinfo.get("phone", "N/A"),
                        "framework": "QB-Core"
                    })
                return {"status": "success", "results": results}
    except Exception as e:
        return {"error": f"Erreur de base de données : {str(e)}"}
    finally:
        try: conn.close()
        except: pass

@app.route("/api/guild/<int:guild_id>/lookup/fivem-db", methods=["GET"])
async def lookup_fivem_db(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    query = request.args.get("query")
    if not query:
        return jsonify({"error": "Requête de recherche manquante"}), 400
        
    query = query.strip()
    
    # 1. Try MySQL only if both Host and DB name are configured
    mysql_host = os.getenv("FIVEM_DB_HOST")
    mysql_name = os.getenv("FIVEM_DB_NAME")
    
    mysql_results = []
    if mysql_host and mysql_name:
        try:
            import asyncio
            res_data = await asyncio.to_thread(_sync_fivem_db_lookup, query)
            if res_data.get("status") == "success":
                mysql_results = res_data.get("results", [])
        except Exception as e:
            print(f"[Lookup FiveM] MySQL error: {e}")
            
    if mysql_results:
        return jsonify({"status": "success", "results": mysql_results})
        
    # 2. Falling back to Online Players lookup and Local SQLite Cache
    results = []
    seen_discords = set()
    
    # A. Search Online Players
    clean_id = query.replace("discord:", "")
    if clean_id.isdigit():
        try:
            import asyncio
            online_res = await asyncio.to_thread(_sync_fivem_player_lookup, clean_id)
            if online_res.get("status") == "success" and online_res.get("found"):
                for p in online_res.get("players", []):
                    disc_id = p.get("discord", "").replace("discord:", "")
                    if disc_id:
                        seen_discords.add(disc_id)
                    
                    ip_addr = None
                    if p.get("ip_raw"):
                        ip_addr = p.get("ip_raw").replace("ip:", "")
                        
                    results.append({
                        "identifier": p.get("discord") or f"discord:{clean_id}",
                        "fullname": p.get("name") or "Joueur en ligne",
                        "job": "En ligne sur le serveur",
                        "gang": "N/A",
                        "bank": 0,
                        "cash": 0,
                        "crypto": 0,
                        "birthdate": f"ID Serveur: {p.get('server_id')} | Ping: {p.get('ping')}ms",
                        "phone": "N/A",
                        "sex": "N/A",
                        "framework": "En Ligne",
                        "citizenid": disc_id,
                        "cid": "Online",
                        "steam_hex": p.get("steam_hex"),
                        "license": p.get("license"),
                        "license2": p.get("license2"),
                        "ip": ip_addr
                    })
        except Exception as e:
            print(f"[Lookup FiveM] Online lookup error: {e}")
            
    # B. Search SQLite Cache
    try:
        cached_players = await database.get_fivem_player_by_query(query)
        for p in cached_players:
            if p["discord_id"] in seen_discords:
                continue
            results.append({
                "identifier": f"discord:{p['discord_id']}" if not p['discord_id'].startswith("discord:") else p['discord_id'],
                "fullname": p["name"] or "Joueur inconnu",
                "job": "Sauvegardé en Cache",
                "gang": "N/A",
                "bank": 0,
                "cash": 0,
                "crypto": 0,
                "birthdate": f"Dernière visite: {p['last_seen']}",
                "phone": "N/A",
                "sex": "N/A",
                "framework": "Cache Bot",
                "citizenid": p["discord_id"],
                "cid": "Cache",
                "steam_hex": p["steam_hex"],
                "license": p["license"],
                "license2": p["license2"],
                "ip": p["ip"]
            })
    except Exception as e:
        print(f"[Lookup FiveM] SQLite cache lookup error: {e}")
    return jsonify({"status": "success", "results": results})


# --- RECHERCHE DE GIFS VIA GIPHY ---

def _sync_giphy_request(url):
    import urllib.request
    import urllib.error
    import json
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        with urllib.request.urlopen(req, timeout=6) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode()
            data = json.loads(body)
            meta = data.get("meta", {})
            return {"error": meta.get("msg") or f"Giphy Error {e.code}"}
        except:
            return {"error": f"Erreur HTTP {e.code} : {e.reason}"}
    except Exception as e:
        return {"error": str(e)}

@app.route("/api/gifs/trending", methods=["GET"])
async def gifs_trending():
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    
    api_key = os.getenv("GIPHY_API_KEY")
    if not api_key:
        return jsonify({
            "error": "config_missing",
            "message": "Clé API GIPHY manquante dans le fichier .env (GIPHY_API_KEY). Veuillez en créer une gratuite sur https://developers.giphy.com/ et l'ajouter à votre fichier .env"
        }), 200

    url = f"https://api.giphy.com/v1/gifs/trending?api_key={api_key}&limit=20&rating=g"
    import asyncio
    res_data = await asyncio.to_thread(_sync_giphy_request, url)
    if "error" in res_data:
        return jsonify({"error": "api_error", "message": res_data["error"]}), 200
        
    gifs = []
    for item in res_data.get("data", []):
        gif_id = item.get("id")
        title = item.get("title", "GIF")
        images = item.get("images", {})
        preview_url = images.get("fixed_height", {}).get("url") or images.get("fixed_width_downsampled", {}).get("url")
        gifs.append({
            "id": gif_id,
            "title": title,
            "url": f"https://i.giphy.com/{gif_id}.gif",
            "preview_url": preview_url
        })
        
    return jsonify(gifs)

@app.route("/api/gifs/search", methods=["GET"])
async def gifs_search():
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    query = request.args.get("q", "")
    if not query:
        return jsonify([])
        
    api_key = os.getenv("GIPHY_API_KEY")
    if not api_key:
        return jsonify({
            "error": "config_missing",
            "message": "Clé API GIPHY manquante dans le fichier .env (GIPHY_API_KEY). Veuillez en créer une gratuite sur https://developers.giphy.com/ et l'ajouter à votre fichier .env"
        }), 200

    import urllib.parse
    query_encoded = urllib.parse.quote(query)
    url = f"https://api.giphy.com/v1/gifs/search?api_key={api_key}&q={query_encoded}&limit=20&rating=g"
    
    import asyncio
    res_data = await asyncio.to_thread(_sync_giphy_request, url)
    if "error" in res_data:
        return jsonify({"error": "api_error", "message": res_data["error"]}), 200
        
    gifs = []
    for item in res_data.get("data", []):
        gif_id = item.get("id")
        title = item.get("title", "GIF")
        images = item.get("images", {})
        preview_url = images.get("fixed_height", {}).get("url") or images.get("fixed_width_downsampled", {}).get("url")
        gifs.append({
            "id": gif_id,
            "title": title,
            "url": f"https://i.giphy.com/{gif_id}.gif",
            "preview_url": preview_url
        })
        
    return jsonify(gifs)

# Helper to convert image URL to base64 Data URI scheme for Discord API
async def convert_url_to_base64_data_uri(url: str) -> str:
    if not url:
        return None
    import aiohttp
    import base64
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.read()
                    encoded = base64.b64encode(data).decode('utf-8')
                    raw_content = resp.headers.get("Content-Type", "image/png")
                    content_type = raw_content.split(';')[0].strip().lower()
                    
                    # Force fallback to PNG/JPEG if content_type is octet-stream or invalid
                    if content_type not in ["image/png", "image/jpeg", "image/jpg", "image/gif"]:
                        lower_url = url.lower()
                        if ".gif" in lower_url:
                            content_type = "image/gif"
                        elif ".jpg" in lower_url or ".jpeg" in lower_url:
                            content_type = "image/jpeg"
                        else:
                            content_type = "image/png"
                            
                    return f"data:{content_type};base64,{encoded}"
                else:
                    print(f"[Base64 Convert] Failed to download image. Status: {resp.status} for URL: {url}")
    except Exception as e:
        print(f"[Base64 Convert] Error converting {url}: {e}")
    return None

# Helper to fetch current profile from Discord API
async def fetch_bot_profile_from_discord(token: str):
    import aiohttp
    headers = {
        "Authorization": f"Bot {token}"
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get("https://discord.com/api/v10/users/@me", headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    bot_id = data.get("id")
                    username = data.get("username")
                    avatar_hash = data.get("avatar")
                    banner_hash = data.get("banner")
                    bio = data.get("bio", "")
                    
                    avatar_url = ""
                    if avatar_hash:
                        ext = "gif" if avatar_hash.startswith("a_") else "png"
                        avatar_url = f"https://cdn.discordapp.com/avatars/{bot_id}/{avatar_hash}.{ext}"
                    else:
                        avatar_url = f"https://cdn.discordapp.com/embed/avatars/0.png"
                        
                    banner_url = ""
                    if banner_hash:
                        ext = "gif" if banner_hash.startswith("a_") else "png"
                        banner_url = f"https://cdn.discordapp.com/banners/{bot_id}/{banner_hash}.{ext}"
                        
                    return {
                        "bot_name": username,
                        "bio": bio,
                        "avatar_url": avatar_url,
                        "banner_url": banner_url
                    }
    except Exception as e:
        print(f"[Profile Fetch] Error fetching bot profile: {e}")
    return None

# Helper to update profile via Discord API
async def update_bot_profile_on_discord(token: str, username: str = None, avatar_base64: str = None, banner_base64: str = None, bio: str = None):
    import aiohttp
    headers = {
        "Authorization": f"Bot {token}",
        "Content-Type": "application/json"
    }
    payload = {}
    if username:
        payload["username"] = username
    if avatar_base64:
        payload["avatar"] = avatar_base64
        
    # Note: banner and bio are saved in DB, but not supported via Discord /users/@me PATCH endpoint for bots.
    if not payload:
        return True, "No global settings to update on Discord"
        
    async with aiohttp.ClientSession() as session:
        async with session.patch("https://discord.com/api/v10/users/@me", headers=headers, json=payload) as resp:
            if resp.status == 200:
                return True, await resp.json()
            else:
                body = await resp.text()
                return False, f"HTTP {resp.status}: {body}"

# --- Endpoints API Custom Bot ---
@app.route("/api/guild/<int:guild_id>/custom-bot", methods=["GET"])
async def api_get_custom_bot(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    guild_config = await database.get_guild_config(guild_id) or {}
    bot_info = await database.get_custom_bot(guild_id)
    custom_bot_nick = guild_config.get("custom_bot_nick", "")

    payload = {
        "token_configured": False,
        "client_id": "",
        "enabled": 0,
        "status": "offline",
        "error_message": "",
        "custom_bot_nick": custom_bot_nick,
        "bot_name": "",
        "bio": "",
        "avatar_url": "",
        "banner_url": ""
    }

    if bot_info:
        payload["token_configured"] = bool(bot_info.get("token"))
        payload["client_id"] = bot_info.get("client_id") or ""
        payload["enabled"] = bot_info.get("enabled", 0)
        payload["status"] = bot_info.get("status", "offline")
        payload["error_message"] = bot_info.get("error_message") or ""
        # Charger les champs profil sauvegardés en DB
        payload["bot_name"] = bot_info.get("bot_name") or ""
        payload["avatar_url"] = bot_info.get("avatar_url") or ""
        payload["banner_url"] = bot_info.get("banner_url") or ""
        payload["bio"] = bot_info.get("bio") or ""

        # Si un token est configuré, ou s'il s'agit du bot principal, enrichir avec le profil Discord live
        token = bot_info.get("token")
        if not token:
            token = os.getenv("DISCORD_TOKEN")
        if token:
            discord_profile = await fetch_bot_profile_from_discord(token)
            if discord_profile:
                payload.update(discord_profile)

    return jsonify(payload)

@app.route("/api/guild/<int:guild_id>/custom-bot", methods=["POST"])
async def api_save_custom_bot(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    data = await request.get_json()
    action = data.get("action", "") # 'start', 'stop', 'save', or 'update_identity'
    
    existing = await database.get_custom_bot(guild_id)
    config = await database.get_guild_config(guild_id) or {}
    
    # Omitted fields fallback to DB values to prevent resetting
    token = data.get("token")
    if token is None:
        token = existing.get("token", "") if existing else ""
    else:
        token = token.strip()
        
    if token == "••••••••••••" and existing:
        token = existing.get("token", "")
        
    client_id = data.get("client_id")
    if client_id is None:
        client_id = existing.get("client_id", "") if existing else ""
    else:
        client_id = client_id.strip()
        
    nickname = data.get("nickname")
    if nickname is None:
        nickname = config.get("custom_bot_nick", "") or ""
    else:
        nickname = nickname.strip()
        
    bot_name = data.get("bot_name")
    if bot_name is None:
        bot_name = existing.get("bot_name", "") if existing else ""
    else:
        bot_name = bot_name.strip()
        
    bio = data.get("bio")
    if bio is None:
        bio = existing.get("bio", "") if existing else ""
    else:
        bio = bio.strip()
        
    avatar_url = data.get("avatar_url")
    if avatar_url is None:
        avatar_url = existing.get("avatar_url", "") if existing else ""
    else:
        avatar_url = avatar_url.strip()
        
    banner_url = data.get("banner_url")
    if banner_url is None:
        banner_url = existing.get("banner_url", "") if existing else ""
    else:
        banner_url = banner_url.strip()
        
    # 1. Enregistrer le surnom local (nickname)
    await database.set_guild_config(guild_id, "custom_bot_nick", nickname)
    
    # Appliquer le surnom immédiatement sur le bot principal si concerné
    if app.bot:
        guild = app.bot.get_guild(guild_id)
        if guild:
            try:
                await guild.me.edit(nick=nickname or None)
            except Exception as e:
                print(f"[Profile Update] Failed to update nickname for main bot: {e}")
                
    # Appliquer le surnom immédiatement sur le bot perso s'il tourne
    import custom_bot_manager
    custom_bot_entry = custom_bot_manager.running_bots.get(guild_id)
    if custom_bot_entry:
        c_bot = custom_bot_entry['bot']
        c_guild = c_bot.get_guild(guild_id)
        if c_guild:
            try:
                await c_guild.me.edit(nick=nickname or None)
            except Exception as e:
                print(f"[Profile Update] Failed to update nickname for custom bot: {e}")

    # 2. Si le token est présent ou qu'on utilise le bot principal, gérer la mise à jour de l'identité globale
    target_token = token
    if not target_token:
        target_token = os.getenv("DISCORD_TOKEN")
        
    if target_token:
        # Récupérer l'ancien profil pour ne pas télécharger les images existantes
        old_profile = await fetch_bot_profile_from_discord(target_token)
        
        avatar_base64 = None
        if avatar_url and (not old_profile or avatar_url != old_profile.get("avatar_url")):
            avatar_base64 = await convert_url_to_base64_data_uri(avatar_url)
            if not avatar_base64:
                return jsonify({"error": "Impossible de charger ou convertir l'URL de l'avatar fournie. Vérifiez que l'image est accessible publiquement."}), 400
                
        banner_base64 = None
        if banner_url and (not old_profile or banner_url != old_profile.get("banner_url")):
            banner_base64 = await convert_url_to_base64_data_uri(banner_url)
            if not banner_base64:
                return jsonify({"error": "Impossible de charger ou convertir l'URL de la bannière fournie. Vérifiez que l'image est accessible publiquement."}), 400
                
        # Appliquer les modifications globales si nécessaire
        should_update = False
        update_args = {}
        
        if bot_name and (not old_profile or bot_name != old_profile.get("bot_name")):
            update_args["username"] = bot_name
            should_update = True
        if avatar_base64:
            update_args["avatar_base64"] = avatar_base64
            should_update = True
            
        if should_update:
            success, err_msg = await update_bot_profile_on_discord(target_token, **update_args)
            if not success:
                return jsonify({"error": f"Erreur de mise à jour Discord : {err_msg}"}), 400

    # 3. Toujours sauvegarder le profil en base de données
    enabled = existing.get("enabled", 0) if existing else 0
    status = existing.get("status", "offline") if existing else "offline"
    error_msg = existing.get("error_message", "") if existing else ""
    await database.set_custom_bot(
        guild_id,
        token,
        client_id,
        enabled, status, error_msg,
        bot_name=bot_name or None,
        avatar_url=avatar_url or None,
        banner_url=banner_url or None,
        bio=bio or None
    )

    # 4. Gérer les actions de démarrage/arrêt
    if action == "start":
        if not token:
            return jsonify({"error": "Le token du bot est requis pour démarrer"}), 400
        await database.set_custom_bot(guild_id, token, client_id, enabled=1, status='online', error_message="",
                                      bot_name=bot_name or None, avatar_url=avatar_url or None,
                                      banner_url=banner_url or None, bio=bio or None)
        await custom_bot_manager.start_custom_bot(guild_id, token, client_id)
        return jsonify({"success": True, "message": "Configuration enregistrée et Bot démarré", "status": "online", "enabled": 1})
    elif action == "stop":
        await custom_bot_manager.stop_custom_bot(guild_id)
        return jsonify({"success": True, "message": "Bot arrêté avec succès", "status": "offline", "enabled": 0})
    else:
        return jsonify({"success": True, "message": "Configuration et profil mis à jour avec succès"})

@app.route("/api/guild/<int:guild_id>/custom-bot/toggle", methods=["POST"])
async def api_toggle_custom_bot(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
        
    existing = await database.get_custom_bot(guild_id)
    if not existing or not existing.get("token"):
        return jsonify({"error": "Veuillez d'abord configurer le token du bot."}), 400
        
    enabled = existing.get("enabled", 0)
    token = existing.get("token")
    client_id = existing.get("client_id")
    
    import custom_bot_manager
    if enabled == 1:
        await custom_bot_manager.stop_custom_bot(guild_id)
        return jsonify({"success": True, "message": "Bot arrêté", "enabled": 0, "status": "offline"})
    else:
        await database.set_custom_bot(guild_id, token, client_id, enabled=1, status='online', error_message="")
        await custom_bot_manager.start_custom_bot(guild_id, token, client_id)
        return jsonify({"success": True, "message": "Bot démarré", "enabled": 1, "status": "online"})


# --- APIs SUPPLÉMENTAIRES (AUTO-RÉPONDEUR, UPLOADS) ---

@app.route("/api/guild/<int:guild_id>/auto-responses", methods=["GET"])
async def api_get_auto_responses(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        res = await database.get_auto_responses(guild_id)
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/guild/<int:guild_id>/auto-responses", methods=["POST"])
async def api_add_auto_response(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        data = await request.get_json()
        trigger_text = data.get("trigger_text")
        response_text = data.get("response_text")
        match_type = data.get("match_type", "contains")
        
        if not trigger_text or not response_text:
            return jsonify({"error": "Déclencheur et Réponse requis"}), 400
            
        inserted_id = await database.add_auto_response(guild_id, trigger_text, response_text, match_type)
        return jsonify({"success": True, "id": inserted_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/guild/<int:guild_id>/auto-responses/<int:response_id>", methods=["DELETE"])
async def api_delete_auto_response(guild_id, response_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        await database.delete_auto_response(response_id, guild_id)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/upload", methods=["POST"])
async def api_upload_file():
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        files = await request.files
        if "file" not in files:
            return jsonify({"error": "Aucun fichier envoyé"}), 400
            
        uploaded_file = files["file"]
        if uploaded_file.filename == "":
            return jsonify({"error": "Nom de fichier vide"}), 400
            
        import uuid
        ext = os.path.splitext(uploaded_file.filename)[1].lower()
        if ext not in [".png", ".jpg", ".jpeg", ".gif", ".webp"]:
            return jsonify({"error": "Type de fichier non autorisé (PNG, JPG, JPEG, GIF, WEBP uniquement)"}), 400
            
        unique_filename = f"{uuid.uuid4()}{ext}"
        upload_dir = os.path.join(os.path.dirname(database.DB_PATH), "uploads")
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, unique_filename)
        await uploaded_file.save(file_path)
        
        proto = request.headers.get("X-Forwarded-Proto", "http")
        url = f"{proto}://{request.host}/uploads/{unique_filename}"
        return jsonify({"success": True, "url": url})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/uploads/<filename>")
async def serve_uploaded_file(filename):
    try:
        upload_dir = os.path.join(os.path.dirname(database.DB_PATH), "uploads")
        file_path = os.path.join(upload_dir, filename)
        if os.path.exists(file_path):
            return await send_file(file_path)
        return "Fichier introuvable", 404
    except Exception:
        return "Erreur lors du service du fichier", 500

# --- TROLL & VOICE CONTROLS API ---

@app.route("/api/guild/<int:guild_id>/troll/status", methods=["GET"])
async def api_troll_status(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    voice_channels = []
    voice_members = []

    for vc in guild.voice_channels:
        voice_channels.append({
            "id": str(vc.id),
            "name": vc.name,
            "members_count": len(vc.members)
        })
        for m in vc.members:
            if not m.bot:
                voice_members.append({
                    "id": str(m.id),
                    "name": m.display_name,
                    "avatar": m.display_avatar.url if m.display_avatar else "",
                    "channel_id": str(vc.id),
                    "channel_name": vc.name
                })

    bot_vc = guild.voice_client
    bot_connected_id = str(bot_vc.channel.id) if bot_vc and bot_vc.is_connected() else None

    from cogs.troll import TROLL_SOUNDS, SOUNDS_DIR
    sounds_list = [{"id": k, "name": v["name"], "description": v["description"]} for k, v in TROLL_SOUNDS.items()]

    return jsonify({
        "voice_channels": voice_channels,
        "voice_members": voice_members,
        "sounds": sounds_list,
        "bot_connected_channel_id": bot_connected_id
    })

@app.route("/api/guild/<int:guild_id>/troll/play-sound", methods=["POST"])
async def api_troll_play_sound(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    channel_id = data.get("channel_id")
    sound_key = data.get("sound_key")
    custom_url = data.get("custom_url")

    if not channel_id:
        return jsonify({"error": "Veuillez sélectionner un salon vocal."}), 400

    channel = guild.get_channel(int(channel_id))
    if not channel or not isinstance(channel, discord.VoiceChannel):
        return jsonify({"error": "Salon vocal introuvable."}), 404

    from cogs.troll import TROLL_SOUNDS, SOUNDS_DIR
    if custom_url and custom_url.strip():
        sound_target = custom_url.strip()
        is_local = False
    elif sound_key in TROLL_SOUNDS:
        sound_target = os.path.join(SOUNDS_DIR, TROLL_SOUNDS[sound_key]["file"])
        is_local = True
    else:
        return jsonify({"error": "Son introuvable ou invalide."}), 400

    troll_cog = app.bot.get_cog("TrollCog")
    if not troll_cog:
        return jsonify({"error": "Module Troll non chargé."}), 500

    import asyncio
    asyncio.create_task(troll_cog.play_sound_in_channel(channel, sound_target, is_local_file=is_local, auto_disconnect=True))
    return jsonify({"success": True, "message": f"Son lancé dans {channel.name} !"})

@app.route("/api/guild/<int:guild_id>/troll/play-tts", methods=["POST"])
async def api_troll_play_tts(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    channel_id = data.get("channel_id")
    text = data.get("text", "").strip()
    lang = data.get("lang", "fr")

    if not channel_id or not text:
        return jsonify({"error": "Salon et texte requis."}), 400

    channel = guild.get_channel(int(channel_id))
    if not channel or not isinstance(channel, discord.VoiceChannel):
        return jsonify({"error": "Salon vocal introuvable."}), 404

    troll_cog = app.bot.get_cog("TrollCog")
    if not troll_cog:
        return jsonify({"error": "Module Troll non chargé."}), 500

    from gtts import gTTS
    import uuid, asyncio
    filename = f"troll_web_tts_{uuid.uuid4().hex[:8]}.mp3"
    tts = gTTS(text=text, lang=lang)
    tts.save(filename)

    asyncio.create_task(troll_cog.play_sound_in_channel(channel, filename, is_local_file=True, auto_disconnect=True))
    return jsonify({"success": True, "message": f"TTS envoyé dans {channel.name} !"})

@app.route("/api/guild/<int:guild_id>/troll/move-user", methods=["POST"])
async def api_troll_move_user(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    user_id = data.get("user_id")
    times = int(data.get("times", 4))

    if not user_id:
        return jsonify({"error": "Membre non spécifié."}), 400

    member = guild.get_member(int(user_id))
    if not member or not member.voice or not member.voice.channel:
        return jsonify({"error": "Ce membre n'est pas dans un salon vocal."}), 400

    voice_channels = [ch for ch in guild.voice_channels if ch.permissions_for(guild.me).move_members and ch.id != member.voice.channel.id]
    if not voice_channels:
        return jsonify({"error": "Pas assez de salons vocaux pour déplacer."}), 400

    import asyncio
    async def do_move():
        orig = member.voice.channel if member.voice else None
        for _ in range(min(times, 6)):
            for ch in voice_channels[:2]:
                if member.voice:
                    try:
                        await member.move_to(ch)
                        await asyncio.sleep(0.6)
                    except Exception:
                        pass
        if member.voice and orig:
            try:
                await member.move_to(orig)
            except Exception:
                pass

    asyncio.create_task(do_move())
    return jsonify({"success": True, "message": f"Troll Move lancé sur {member.display_name} !"})

@app.route("/api/guild/<int:guild_id>/troll/disconnect-user", methods=["POST"])
async def api_troll_disconnect_user(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    user_id = data.get("user_id")
    if not user_id:
        return jsonify({"error": "Membre non spécifié."}), 400

    member = guild.get_member(int(user_id))
    if not member or not member.voice:
        return jsonify({"error": "Ce membre n'est pas dans un salon vocal."}), 400

    try:
        await member.move_to(None)
        return jsonify({"success": True, "message": f"{member.display_name} a été déconnecté du vocal !"})
    except discord.Forbidden:
        return jsonify({"error": "Permissions insuffisantes pour déconnecter ce membre."}), 403
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/guild/<int:guild_id>/troll/stop-bot", methods=["POST"])
async def api_troll_stop_bot(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    vc = guild.voice_client
    if vc and vc.is_connected():
        await vc.disconnect(force=True)
        return jsonify({"success": True, "message": "Bot déconnecté du vocal."})
    return jsonify({"success": True, "message": "Le bot n'était pas en vocal."})





# ============================================================
# API — Bot RP
# ============================================================

@app.route("/api/guild/<int:guild_id>/rp/presence", methods=["POST"])
async def api_rp_presence(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    operation = (data.get("operation") or "").strip()
    heure = (data.get("heure") or "").strip()
    lieu = (data.get("lieu") or "Non précisé").strip()
    channel_id = data.get("channel_id")
    author_name = (data.get("author_name") or "Dashboard").strip()
    author_avatar = data.get("author_avatar") or None

    if not operation or not heure:
        return jsonify({"error": "Opération et heure requis."}), 400

    if channel_id:
        channel = guild.get_channel(int(channel_id))
    else:
        return jsonify({"error": "Salon requis."}), 400

    if not channel:
        return jsonify({"error": "Salon introuvable."}), 404

    embed = discord.Embed(
        title="🟢 PRÉSENCE CONFIRMÉE",
        color=discord.Color.from_str("#2ecc71")
    )
    embed.set_author(name=author_name, icon_url=author_avatar)
    embed.add_field(name="📋 Opération", value=operation, inline=False)
    embed.add_field(name="🕐 Heure de début", value=heure, inline=True)
    embed.add_field(name="📍 Lieu", value=lieu, inline=True)
    embed.set_footer(text=f"Annoncé via Dashboard • {guild.name}",
                     icon_url=guild.icon.url if guild.icon else None)
    embed.timestamp = discord.utils.utcnow()

    await channel.send(embed=embed)
    return jsonify({"success": True, "message": f"Présence envoyée dans #{channel.name} !"})


@app.route("/api/guild/<int:guild_id>/rp/absence", methods=["POST"])
async def api_rp_absence(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    operation = (data.get("operation") or "").strip()
    raison = (data.get("raison") or "Non précisée").strip()
    channel_id = data.get("channel_id")
    author_name = (data.get("author_name") or "Dashboard").strip()
    author_avatar = data.get("author_avatar") or None

    if not operation:
        return jsonify({"error": "Opération requise."}), 400
    if not channel_id:
        return jsonify({"error": "Salon requis."}), 400

    channel = guild.get_channel(int(channel_id))
    if not channel:
        return jsonify({"error": "Salon introuvable."}), 404

    embed = discord.Embed(
        title="🔴 ABSENCE ANNONCÉE",
        color=discord.Color.from_str("#e74c3c")
    )
    embed.set_author(name=author_name, icon_url=author_avatar)
    embed.add_field(name="📋 Opération", value=operation, inline=False)
    embed.add_field(name="❗ Raison", value=raison, inline=False)
    embed.set_footer(text=f"Annoncé via Dashboard • {guild.name}",
                     icon_url=guild.icon.url if guild.icon else None)
    embed.timestamp = discord.utils.utcnow()

    await channel.send(embed=embed)
    return jsonify({"success": True, "message": f"Absence envoyée dans #{channel.name} !"})


@app.route("/api/guild/<int:guild_id>/rp/message", methods=["POST"])
async def api_rp_message(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    contenu = (data.get("contenu") or "").strip()
    titre = (data.get("titre") or "").strip()
    couleur = (data.get("couleur") or "#5865f2").strip()
    mention = (data.get("mention") or "").strip()
    channel_id = data.get("channel_id")

    if not contenu:
        return jsonify({"error": "Contenu requis."}), 400
    if not channel_id:
        return jsonify({"error": "Salon requis."}), 400

    channel = guild.get_channel(int(channel_id))
    if not channel:
        return jsonify({"error": "Salon introuvable."}), 404

    prefix = f"{mention} " if mention else ""

    if titre:
        try:
            color_obj = discord.Color.from_str(couleur if couleur.startswith("#") else f"#{couleur}")
        except Exception:
            color_obj = discord.Color.from_str("#5865f2")
        embed = discord.Embed(title=titre, description=contenu, color=color_obj)
        embed.set_footer(text=guild.name, icon_url=guild.icon.url if guild.icon else None)
        embed.timestamp = discord.utils.utcnow()
        await channel.send(content=prefix if prefix else None, embed=embed)
    else:
        await channel.send(content=f"{prefix}{contenu}")

    return jsonify({"success": True, "message": f"Message envoyé dans #{channel.name} !"})


@app.route("/api/guild/<int:guild_id>/rp/annonce", methods=["POST"])
async def api_rp_annonce(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    if not app.bot or not app.bot.is_ready():
        return jsonify({"error": "Le bot démarre..."}), 503

    guild = app.bot.get_guild(guild_id)
    if not guild:
        return jsonify({"error": "Serveur introuvable"}), 404

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    operation = (data.get("operation") or "").strip()
    date = (data.get("date") or "").strip()
    description = (data.get("description") or "").strip()
    mention = (data.get("mention") or "").strip()
    channel_id = data.get("channel_id")

    if not operation or not date or not description:
        return jsonify({"error": "Opération, date et description requis."}), 400
    if not channel_id:
        return jsonify({"error": "Salon requis."}), 400

    channel = guild.get_channel(int(channel_id))
    if not channel:
        return jsonify({"error": "Salon introuvable."}), 404

    embed = discord.Embed(
        title=f"📢 OPÉRATION RP — {operation.upper()}",
        description=description,
        color=discord.Color.from_str("#f39c12")
    )
    embed.add_field(name="📅 Date & Heure", value=date, inline=False)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    embed.set_footer(text=f"Annonce officielle • {guild.name}",
                     icon_url=guild.icon.url if guild.icon else None)
    embed.timestamp = discord.utils.utcnow()

    content = mention if mention else None
    await channel.send(content=content, embed=embed)
    return jsonify({"success": True, "message": f"Annonce envoyée dans #{channel.name} !"})


# ============================================================
# API — Types de Tickets Personnalisés
# ============================================================

@app.route("/api/guild/<int:guild_id>/ticket-types", methods=["GET"])
async def api_get_ticket_types(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        types = await database.get_ticket_types(guild_id)
        return jsonify({"ticket_types": types})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/guild/<int:guild_id>/ticket-types", methods=["POST"])
async def api_add_ticket_type(guild_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401

    try:
        data = await request.get_json()
    except Exception:
        data = {}

    label = (data.get("label") or "").strip()
    if not label:
        return jsonify({"error": "Le label est requis."}), 400

    try:
        new_id = await database.add_ticket_type(
            guild_id=guild_id,
            label=label,
            emoji=data.get("emoji", "🎫"),
            color=data.get("color", "primary"),
            modal_title=data.get("modal_title") or None,
            field1_label=data.get("field1_label") or "Raison de la demande",
            field1_placeholder=data.get("field1_placeholder") or "Décrivez votre demande...",
            field2_label=data.get("field2_label") or "",
            field2_placeholder=data.get("field2_placeholder") or "",
            staff_role_id=int(data["staff_role_id"]) if data.get("staff_role_id") else None,
            channel_prefix=data.get("channel_prefix") or "ticket",
            position=int(data.get("position", 0))
        )
        return jsonify({"success": True, "id": new_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/guild/<int:guild_id>/ticket-types/<int:type_id>", methods=["DELETE"])
async def api_delete_ticket_type(guild_id, type_id):
    if not verify_auth(request):
        return jsonify({"error": "Non autorisé"}), 401
    try:
        await database.delete_ticket_type(type_id, guild_id)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
