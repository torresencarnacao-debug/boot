import aiosqlite
import os

DB_PATH = os.getenv("DATABASE_PATH", os.path.join(os.path.dirname(__file__), 'bot_data.db'))

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # Table de l'économie
        await db.execute('''
            CREATE TABLE IF NOT EXISTS economy (
                user_id INTEGER PRIMARY KEY,
                balance INTEGER DEFAULT 0
            )
        ''')
        
        # Table des niveaux (Leveling)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS levels (
                user_id INTEGER,
                guild_id INTEGER,
                xp INTEGER DEFAULT 0,
                level INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, guild_id)
            )
        ''')
        
        # Table de configuration du serveur (pour le Dashboard - Version Ultra Avancée)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS guild_config (
                guild_id INTEGER PRIMARY KEY,
                welcome_channel_id INTEGER,
                autorole_id INTEGER,
                autorole_bot_id INTEGER,
                ticket_category_id INTEGER,
                log_channel_id INTEGER,
                log_msg_delete INTEGER DEFAULT 1,
                log_msg_edit INTEGER DEFAULT 1,
                log_member_join INTEGER DEFAULT 1,
                log_member_leave INTEGER DEFAULT 1,
                log_mod_warn_timeout INTEGER DEFAULT 1,
                
                welcome_embed INTEGER DEFAULT 1,
                welcome_title TEXT DEFAULT 'Un nouveau membre sauvage apparaît ! 🎉',
                welcome_text TEXT DEFAULT 'Salut {user}, bienvenue sur **{server}** ! Nous sommes maintenant {count} membres.',
                welcome_footer TEXT DEFAULT 'N''oublie pas de lire les règles du serveur !',
                welcome_image_enabled INTEGER DEFAULT 1,
                welcome_image_color TEXT DEFAULT '#ffffff',
                welcome_image_bg TEXT DEFAULT 'neon_purple',
                
                goodbye_channel_id INTEGER,
                goodbye_embed INTEGER DEFAULT 1,
                goodbye_title TEXT DEFAULT 'Oh non, un départ... 😢',
                goodbye_text TEXT DEFAULT '**{user}** vient de quitter le serveur. Nous ne sommes plus que {count} membres.',
                goodbye_footer TEXT DEFAULT 'À bientôt peut-être !',
                goodbye_image_enabled INTEGER DEFAULT 0,
                goodbye_enabled INTEGER DEFAULT 1,
                
                economy_currency_symbol TEXT DEFAULT '🪙',
                economy_currency_name TEXT DEFAULT 'pièces',
                economy_daily_amount INTEGER DEFAULT 100,
                economy_work_min INTEGER DEFAULT 10,
                economy_work_max INTEGER DEFAULT 50,
                economy_work_cooldown INTEGER DEFAULT 60,
                
                leveling_xp_min INTEGER DEFAULT 15,
                leveling_xp_max INTEGER DEFAULT 25,
                leveling_cooldown INTEGER DEFAULT 60,
                leveling_notify_channel TEXT DEFAULT 'current',
                leveling_msg TEXT DEFAULT '🎉 Bravo {user}, tu viens de passer au **niveau {level}** !',
                level_reward_role_1 INTEGER,
                level_reward_level_1 INTEGER,
                level_reward_role_2 INTEGER,
                level_reward_level_2 INTEGER,
                level_reward_role_3 INTEGER,
                level_reward_level_3 INTEGER,
                
                ticket_title TEXT DEFAULT '🎫 Centre de Support',
                ticket_desc TEXT DEFAULT 'Cliquez sur le bouton ci-dessous pour ouvrir un ticket privé avec le staff.',
                ticket_btn_text TEXT DEFAULT 'Ouvrir un ticket',
                ticket_btn_emoji TEXT DEFAULT '🎫',
                ticket_btn_color TEXT DEFAULT 'green',
                ticket_name_template TEXT DEFAULT 'ticket-{user}',
                ticket_message TEXT DEFAULT 'Bienvenue {user} ! Un membre du staff va vous répondre. Utilisez /ticket_close pour fermer.',
                ticket_log_channel_id INTEGER,
                
                automod_anti_link INTEGER DEFAULT 1,
                automod_anti_link_whitelist TEXT DEFAULT '',
                automod_bad_words_enabled INTEGER DEFAULT 0,
                automod_bad_words TEXT DEFAULT '',
                automod_spam_enabled INTEGER DEFAULT 0,
                automod_spam_limit INTEGER DEFAULT 5,
                automod_spam_seconds INTEGER DEFAULT 3,
                automod_action TEXT DEFAULT 'delete',
                
                custom_cmd_trigger_1 TEXT DEFAULT '',
                custom_cmd_response_1 TEXT DEFAULT '',
                custom_cmd_trigger_2 TEXT DEFAULT '',
                custom_cmd_response_2 TEXT DEFAULT '',
                custom_cmd_trigger_3 TEXT DEFAULT '',
                custom_cmd_response_3 TEXT DEFAULT '',

                security_role_id INTEGER,
                security_role_enabled INTEGER DEFAULT 0,
                temp_voice_enabled INTEGER DEFAULT 0,
                temp_voice_channel_id INTEGER,
                temp_voice_category_id INTEGER,
                custom_bot_nick TEXT DEFAULT ''
            )
        ''')
        
        # Table des avertissements (Warns)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                guild_id INTEGER,
                moderator_id INTEGER,
                reason TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Table de cache FiveM (pour le Lookup hors ligne et en direct)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS fivem_player_cache (
                discord_id TEXT PRIMARY KEY,
                name TEXT,
                steam_hex TEXT,
                steamid64 TEXT,
                license TEXT,
                license2 TEXT,
                xbl TEXT,
                live TEXT,
                ip TEXT,
                last_seen DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Table des bots personnalisés (Custom Bots)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS custom_bots (
                guild_id INTEGER PRIMARY KEY,
                token TEXT,
                client_id TEXT,
                enabled INTEGER DEFAULT 0,
                status TEXT DEFAULT 'offline',
                error_message TEXT,
                bot_name TEXT DEFAULT '',
                avatar_url TEXT DEFAULT '',
                banner_url TEXT DEFAULT '',
                bio TEXT DEFAULT ''
            )
        ''')

        # Table des muselières (Muzzle – mute infini + renommage)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS museliere (
                user_id INTEGER,
                guild_id INTEGER,
                original_nick TEXT,
                moderator_id INTEGER,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, guild_id)
            )
        ''')

        # Table des réponses automatiques (Auto-Répondeur)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS auto_responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                trigger_text TEXT,
                response_text TEXT,
                match_type TEXT DEFAULT 'contains'
            )
        ''')

        # Table des giveaways de jeux gratuits notifiés
        await db.execute('''
            CREATE TABLE IF NOT EXISTS sent_giveaways (
                giveaway_id INTEGER PRIMARY KEY
            )
        ''')

        # Table des vouches (Avis / Recommandations)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS vouches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                target_id INTEGER,
                author_id INTEGER,
                rating INTEGER DEFAULT 5,
                comment TEXT,
                proof TEXT,
                product TEXT DEFAULT '',
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        try:
            await db.execute("ALTER TABLE vouches ADD COLUMN product TEXT DEFAULT ''")
        except Exception:
            pass

        # Table des items du panel interactif personnalisable
        await db.execute('''
            CREATE TABLE IF NOT EXISTS custom_panel_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                category_emoji TEXT DEFAULT '📦',
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                mp_content TEXT NOT NULL,
                role_id INTEGER,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Add columns dynamically if they do not exist
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN vouch_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN vouch_required_role_id INTEGER")
        except Exception:
            pass
        for i in range(1, 4):
            try:
                await db.execute(f"ALTER TABLE guild_config ADD COLUMN custom_cmd_dm_{i} INTEGER DEFAULT 0")
            except Exception:
                pass
            try:
                await db.execute(f"ALTER TABLE guild_config ADD COLUMN custom_cmd_role_{i} INTEGER")
            except Exception:
                pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN security_role_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN security_role_enabled INTEGER DEFAULT 0")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN temp_voice_enabled INTEGER DEFAULT 0")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN temp_voice_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN temp_voice_category_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN custom_bot_nick TEXT DEFAULT ''")
        except Exception:
            pass
        # Colonnes profil custom bot
        for col in ["bot_name TEXT DEFAULT ''", "avatar_url TEXT DEFAULT ''", "banner_url TEXT DEFAULT ''", "bio TEXT DEFAULT ''"]:
            try:
                await db.execute(f"ALTER TABLE custom_bots ADD COLUMN {col}")
            except Exception:
                pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN welcome_image_mode TEXT DEFAULT 'generated'")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN welcome_image_url TEXT DEFAULT ''")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN goodbye_image_mode TEXT DEFAULT 'generated'")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN goodbye_image_url TEXT DEFAULT ''")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN ticket_setup_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN ticket_image_url TEXT DEFAULT ''")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN leveling_enabled INTEGER DEFAULT 1")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN economy_enabled INTEGER DEFAULT 1")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN security_mode TEXT DEFAULT 'role'")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN security_whitelist TEXT DEFAULT ''")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN log_admin_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN log_ticket_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN log_commu_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN goodbye_enabled INTEGER DEFAULT 1")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN free_games_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN security_trap_enabled INTEGER DEFAULT 0")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN security_trap_channel_id INTEGER")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN rc_command_enabled INTEGER DEFAULT 0")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE guild_config ADD COLUMN verif_log_channel_id INTEGER")
        except Exception:
            pass
        
        # Table des types de tickets personnalisés
        await db.execute('''
            CREATE TABLE IF NOT EXISTS ticket_types (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                label TEXT,
                emoji TEXT DEFAULT '🎫',
                color TEXT DEFAULT 'primary',
                modal_title TEXT,
                field1_label TEXT DEFAULT 'Raison de la demande',
                field1_placeholder TEXT DEFAULT 'Décrivez votre demande...',
                field2_label TEXT DEFAULT '',
                field2_placeholder TEXT DEFAULT '',
                staff_role_id INTEGER,
                channel_prefix TEXT DEFAULT 'ticket',
                position INTEGER DEFAULT 0
            )
        ''')

        await db.commit()

# --- Fonctions Utilitaires d'Économie ---
async def get_balance(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT balance FROM economy WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

async def add_money(user_id: int, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO economy (user_id, balance) 
            VALUES (?, ?) 
            ON CONFLICT(user_id) DO UPDATE SET balance = balance + ?
        ''', (user_id, amount, amount))
        await db.commit()

# --- Fonctions Utilitaires de Niveaux ---
async def get_user_xp(user_id: int, guild_id: int) -> tuple[int, int]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT xp, level FROM levels WHERE user_id = ? AND guild_id = ?", (user_id, guild_id)) as cursor:
            row = await cursor.fetchone()
            return (row[0], row[1]) if row else (0, 0)

async def add_xp(user_id: int, guild_id: int, xp_amount: int, required_xp_factor: int = 100):
    async with aiosqlite.connect(DB_PATH) as db:
        current_xp, current_level = await get_user_xp(user_id, guild_id)
        new_xp = current_xp + xp_amount
        
        # Formule de niveau : chaque niveau demande (niveau + 1) * 100 XP
        new_level = current_level
        while new_xp >= (new_level + 1) * required_xp_factor:
            new_level += 1
            
        await db.execute('''
            INSERT INTO levels (user_id, guild_id, xp, level) 
            VALUES (?, ?, ?, ?) 
            ON CONFLICT(user_id, guild_id) DO UPDATE SET xp = ?, level = ?
        ''', (user_id, guild_id, new_xp, new_level, new_xp, new_level))
        await db.commit()
        
        # Retourne True si le niveau a augmenté
        return new_level > current_level

# --- Fonctions Utilitaires de Configuration ---
async def get_guild_config(guild_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM guild_config WHERE guild_id = ?", (guild_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
            return None

async def set_guild_config(guild_id: int, key: str, value):
    valid_keys = [
        'welcome_channel_id', 'autorole_id', 'autorole_bot_id', 'ticket_category_id', 'log_channel_id',
        'log_msg_delete', 'log_msg_edit', 'log_member_join', 'log_member_leave', 'log_mod_warn_timeout',
        'welcome_embed', 'welcome_title', 'welcome_text', 'welcome_footer', 'welcome_image_enabled',
        'welcome_image_color', 'welcome_image_bg',
        'goodbye_channel_id', 'goodbye_embed', 'goodbye_title', 'goodbye_text', 'goodbye_footer', 'goodbye_image_enabled',
        'economy_currency_symbol', 'economy_currency_name', 'economy_daily_amount', 'economy_work_min', 'economy_work_max', 'economy_work_cooldown',
        'leveling_xp_min', 'leveling_xp_max', 'leveling_cooldown', 'leveling_notify_channel', 'leveling_msg',
        'level_reward_role_1', 'level_reward_level_1', 'level_reward_role_2', 'level_reward_level_2', 'level_reward_role_3', 'level_reward_level_3',
        'ticket_title', 'ticket_desc', 'ticket_btn_text', 'ticket_btn_emoji', 'ticket_btn_color', 'ticket_name_template', 'ticket_message', 'ticket_log_channel_id',
        'ticket_setup_channel_id', 'ticket_image_url', 'rc_command_enabled', 'verif_log_channel_id',
        'automod_anti_link', 'automod_anti_link_whitelist', 'automod_bad_words_enabled', 'automod_bad_words',
        'automod_spam_enabled', 'automod_spam_limit', 'automod_spam_seconds', 'automod_action',
        'custom_cmd_trigger_1', 'custom_cmd_response_1', 'custom_cmd_trigger_2', 'custom_cmd_response_2', 'custom_cmd_trigger_3', 'custom_cmd_response_3',
        'security_role_id', 'security_role_enabled',
        'temp_voice_enabled', 'temp_voice_channel_id', 'temp_voice_category_id',
        'welcome_image_mode', 'welcome_image_url', 'goodbye_image_mode', 'goodbye_image_url',
        'custom_bot_nick', 'leveling_enabled', 'economy_enabled',
        'security_mode', 'security_whitelist', 'log_admin_channel_id', 'log_ticket_channel_id', 'log_commu_channel_id',
        'goodbye_enabled', 'free_games_channel_id', 'security_trap_enabled', 'security_trap_channel_id',
        'vouch_channel_id', 'custom_cmd_dm_1', 'custom_cmd_role_1', 'custom_cmd_dm_2', 'custom_cmd_role_2', 'custom_cmd_dm_3', 'custom_cmd_role_3'
    ]
    if key not in valid_keys:
        return
        
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute(f'''
                INSERT INTO guild_config (guild_id, {key}) 
                VALUES (?, ?) 
                ON CONFLICT(guild_id) DO UPDATE SET {key} = ?
            ''', (guild_id, value, value))
        except Exception:
            try:
                col_type = "INTEGER" if "id" in key or "enabled" in key or "amount" in key or "min" in key or "max" in key or "cooldown" in key or "limit" in key or "seconds" in key else "TEXT"
                await db.execute(f"ALTER TABLE guild_config ADD COLUMN {key} {col_type}")
                await db.execute(f'''
                    INSERT INTO guild_config (guild_id, {key}) 
                    VALUES (?, ?) 
                    ON CONFLICT(guild_id) DO UPDATE SET {key} = ?
                ''', (guild_id, value, value))
            except Exception as inner_e:
                print(f"[DB set_guild_config] Erreur pour {key}: {inner_e}")
        await db.commit()

# --- Cache FiveM ---
async def save_fivem_player(discord_id: str, name: str, steam_hex: str, steamid64: str, license: str, license2: str, xbl: str, live: str, ip: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO fivem_player_cache (discord_id, name, steam_hex, steamid64, license, license2, xbl, live, ip, last_seen)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(discord_id) DO UPDATE SET
                name = EXCLUDED.name,
                steam_hex = COALESCE(EXCLUDED.steam_hex, steam_hex),
                steamid64 = COALESCE(EXCLUDED.steamid64, steamid64),
                license = COALESCE(EXCLUDED.license, license),
                license2 = COALESCE(EXCLUDED.license2, license2),
                xbl = COALESCE(EXCLUDED.xbl, xbl),
                live = COALESCE(EXCLUDED.live, live),
                ip = COALESCE(EXCLUDED.ip, ip),
                last_seen = CURRENT_TIMESTAMP
        ''', (discord_id, name, steam_hex, steamid64, license, license2, xbl, live, ip))
        await db.commit()

async def get_fivem_player_by_discord(discord_id: str) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        clean_id = discord_id.strip().replace("discord:", "")
        async with db.execute("SELECT * FROM fivem_player_cache WHERE discord_id = ? OR discord_id = ?", (clean_id, f"discord:{clean_id}")) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def get_fivem_player_by_query(query: str) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        sq = query.strip()
        like_pattern = f"%{sq}%"
        async with db.execute('''
            SELECT * FROM fivem_player_cache 
            WHERE discord_id = ? OR name LIKE ? OR steam_hex = ? OR license = ? OR ip = ? OR discord_id LIKE ? OR steam_hex LIKE ? OR license LIKE ?
        ''', (sq, like_pattern, sq, sq, sq, like_pattern, like_pattern, like_pattern)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

# --- Fonctions Utilitaires Custom Bots ---
async def get_custom_bot(guild_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM custom_bots WHERE guild_id = ?", (guild_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def set_custom_bot(guild_id: int, token: str, client_id: str, enabled: int, status: str = 'offline',
                         error_message: str = None, bot_name: str = None, avatar_url: str = None,
                         banner_url: str = None, bio: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO custom_bots (guild_id, token, client_id, enabled, status, error_message, bot_name, avatar_url, banner_url, bio)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                token = EXCLUDED.token,
                client_id = EXCLUDED.client_id,
                enabled = EXCLUDED.enabled,
                status = EXCLUDED.status,
                error_message = EXCLUDED.error_message,
                bot_name = CASE WHEN EXCLUDED.bot_name IS NOT NULL THEN EXCLUDED.bot_name ELSE bot_name END,
                avatar_url = CASE WHEN EXCLUDED.avatar_url IS NOT NULL THEN EXCLUDED.avatar_url ELSE avatar_url END,
                banner_url = CASE WHEN EXCLUDED.banner_url IS NOT NULL THEN EXCLUDED.banner_url ELSE banner_url END,
                bio = CASE WHEN EXCLUDED.bio IS NOT NULL THEN EXCLUDED.bio ELSE bio END
        ''', (guild_id, token, client_id, enabled, status, error_message, bot_name, avatar_url, banner_url, bio))
        await db.commit()

async def get_all_active_custom_bots() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM custom_bots WHERE enabled = 1") as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

# --- Fonctions Muselière ---

async def get_museliere(user_id: int, guild_id: int) -> dict | None:
    """Renvoie l'entrée de muselière si elle existe, sinon None."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM museliere WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def set_museliere(user_id: int, guild_id: int, original_nick: str | None, moderator_id: int):
    """Enregistre ou met à jour une muselière."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO museliere (user_id, guild_id, original_nick, moderator_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, guild_id) DO UPDATE SET
                original_nick = EXCLUDED.original_nick,
                moderator_id = EXCLUDED.moderator_id,
                timestamp = CURRENT_TIMESTAMP
        ''', (user_id, guild_id, original_nick, moderator_id))
        await db.commit()

async def remove_museliere(user_id: int, guild_id: int):
    """Supprime une muselière."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM museliere WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
        await db.commit()

async def get_all_muselieres(guild_id: int) -> list:
    """Renvoie toutes les muselières actives d'un serveur."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM museliere WHERE guild_id = ?",
            (guild_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

# --- Fonctions Réponses Automatiques ---

async def get_auto_responses(guild_id: int) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM auto_responses WHERE guild_id = ?", (guild_id,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

async def add_auto_response(guild_id: int, trigger_text: str, response_text: str, match_type: str = 'contains') -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('''
            INSERT INTO auto_responses (guild_id, trigger_text, response_text, match_type)
            VALUES (?, ?, ?, ?)
        ''', (guild_id, trigger_text.strip(), response_text.strip(), match_type))
        await db.commit()
        return cursor.lastrowid

async def delete_auto_response(response_id: int, guild_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM auto_responses WHERE id = ? AND guild_id = ?", (response_id, guild_id))
        await db.commit()

# --- Fonctions Jeux Gratuits ---

async def is_giveaway_sent(giveaway_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM sent_giveaways WHERE giveaway_id = ?", (giveaway_id,)) as cursor:
            row = await cursor.fetchone()
            return row is not None

async def mark_giveaway_sent(giveaway_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO sent_giveaways (giveaway_id) VALUES (?)", (giveaway_id,))
        await db.commit()

async def get_all_guilds_with_free_games() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT guild_id, free_games_channel_id FROM guild_config WHERE free_games_channel_id IS NOT NULL AND free_games_channel_id != ''") as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

# --- Fonctions Vouch (Avis) ---

async def add_vouch(guild_id: int, target_id: int, author_id: int, rating: int, comment: str, proof: str = None, product: str = "") -> int:
    """Enregistre un nouveau vouch pour un membre."""
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            cursor = await db.execute('''
                INSERT INTO vouches (guild_id, target_id, author_id, rating, comment, proof, product)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (guild_id, target_id, author_id, rating, comment, proof, product))
        except Exception:
            try:
                await db.execute("ALTER TABLE vouches ADD COLUMN product TEXT DEFAULT ''")
            except Exception:
                pass
            cursor = await db.execute('''
                INSERT INTO vouches (guild_id, target_id, author_id, rating, comment, proof, product)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (guild_id, target_id, author_id, rating, comment, proof, product))
        await db.commit()
        return cursor.lastrowid

async def get_user_vouch_stats(guild_id: int, target_id: int) -> dict:
    """Renvoie le total des vouches et la note moyenne d'un membre."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('''
            SELECT COUNT(*) as count, AVG(rating) as avg_rating
            FROM vouches
            WHERE guild_id = ? AND target_id = ?
        ''', (guild_id, target_id)) as cursor:
            row = await cursor.fetchone()
            if row and row[0] > 0:
                return {
                    "count": row[0],
                    "avg_rating": round(row[1], 1) if row[1] is not None else 0.0
                }
            return {"count": 0, "avg_rating": 0.0}

async def get_user_vouches(guild_id: int, target_id: int, limit: int = 5) -> list:
    """Renvoie les derniers vouches reçus par un membre."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute('''
            SELECT * FROM vouches
            WHERE guild_id = ? AND target_id = ?
            ORDER BY id DESC LIMIT ?
        ''', (guild_id, target_id, limit)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

# --- Fonctions Panel Interactif Custom ---

async def get_panel_items(guild_id: int) -> list:
    """Récupère toutes les options configurées pour le panel interactif d'un serveur."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM custom_panel_items WHERE guild_id = ? ORDER BY category, id ASC",
            (guild_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

async def add_panel_item(guild_id: int, category: str, category_emoji: str, title: str, description: str, mp_content: str, role_id: int = None) -> int:
    """Ajoute une nouvelle option au panel interactif."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('''
            INSERT INTO custom_panel_items (guild_id, category, category_emoji, title, description, mp_content, role_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (guild_id, category.strip(), (category_emoji or '📦').strip(), title.strip(), description.strip(), mp_content.strip(), role_id))
        await db.commit()
        return cursor.lastrowid

async def delete_panel_item(item_id: int, guild_id: int):
    """Supprime une option du panel interactif."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM custom_panel_items WHERE id = ? AND guild_id = ?", (item_id, guild_id))
        await db.commit()

async def update_panel_item(item_id: int, guild_id: int, category: str, category_emoji: str, title: str, description: str, mp_content: str, role_id: int = None):
    """Met à jour une option existante du panel interactif."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            UPDATE custom_panel_items
            SET category = ?, category_emoji = ?, title = ?, description = ?, mp_content = ?, role_id = ?
            WHERE id = ? AND guild_id = ?
        ''', (category.strip(), (category_emoji or '📦').strip(), title.strip(), description.strip(), mp_content.strip(), role_id, item_id, guild_id))
        await db.commit()


# --- Fonctions Types de Tickets ---

async def get_ticket_types(guild_id: int) -> list:
    """Retourne la liste des types de tickets configurés pour un serveur."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM ticket_types WHERE guild_id = ? ORDER BY position ASC, id ASC",
            (guild_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

async def add_ticket_type(guild_id: int, label: str, emoji: str = '🎫', color: str = 'primary',
                           modal_title: str = None, field1_label: str = 'Raison de la demande',
                           field1_placeholder: str = 'Décrivez votre demande...', field2_label: str = '',
                           field2_placeholder: str = '', staff_role_id: int = None,
                           channel_prefix: str = 'ticket', position: int = 0) -> int:
    """Ajoute un nouveau type de ticket."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('''
            INSERT INTO ticket_types (guild_id, label, emoji, color, modal_title, field1_label,
                field1_placeholder, field2_label, field2_placeholder, staff_role_id, channel_prefix, position)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (guild_id, label.strip(), emoji.strip(), color, modal_title, field1_label,
              field1_placeholder, field2_label, field2_placeholder, staff_role_id, channel_prefix, position))
        await db.commit()
        return cursor.lastrowid

async def delete_ticket_type(type_id: int, guild_id: int):
    """Supprime un type de ticket."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM ticket_types WHERE id = ? AND guild_id = ?", (type_id, guild_id))
        await db.commit()

async def update_ticket_type(type_id: int, guild_id: int, **kwargs):
    """Met à jour un type de ticket existant."""
    allowed = {'label', 'emoji', 'color', 'modal_title', 'field1_label', 'field1_placeholder',
                'field2_label', 'field2_placeholder', 'staff_role_id', 'channel_prefix', 'position'}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates:
        return
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [type_id, guild_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"UPDATE ticket_types SET {set_clause} WHERE id = ? AND guild_id = ?",
            values
        )
        await db.commit()
