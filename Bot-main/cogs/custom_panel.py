import discord
from discord.ext import commands
from discord import app_commands
import database

# --- PRÉRÉGLAGES PAR DÉFAUT FIVEM ---

WEAPONS_DATA = {
    "pistols": {
        "title": "🔫 Pistolets & Armes de poing",
        "description": "Liste complète des codes de spawn des pistolets FiveM / GTA V",
        "content": (
            "--- PISTOLETS & HANDGUNS ---\n"
            "Pistol standard: WEAPON_PISTOL\n"
            "Combat Pistol: WEAPON_COMBATPISTOL\n"
            "AP Pistol (Pistolet perforant): WEAPON_APPISTOL\n"
            "Pistol .50: WEAPON_PISTOL50\n"
            "SNS Pistol (Pétoire): WEAPON_SNSPISTOL\n"
            "SNS Pistol Mk II: WEAPON_SNSPISTOL_MK2\n"
            "Heavy Pistol (Pistolet lourd): WEAPON_HEAVYPISTOL\n"
            "Vintage Pistol: WEAPON_VINTAGEPISTOL\n"
            "Marksman Pistol: WEAPON_MARKSMANPISTOL\n"
            "Heavy Revolver: WEAPON_REVOLVER\n"
            "Heavy Revolver Mk II: WEAPON_REVOLVER_MK2\n"
            "Double Action Revolver: WEAPON_DOUBLEACTION\n"
            "Ceramic Pistol: WEAPON_CERAMICPISTOL\n"
            "Navy Revolver: WEAPON_NAVYREVOLVER\n"
            "Perico / Gadget Pistol: WEAPON_GADGETPISTOL\n"
            "WM 29 Pistol: WEAPON_PISTOLXM3\n"
            "Stun Gun (Taser): WEAPON_STUNGUN\n"
            "Flare Gun (Pistolet de détresse): WEAPON_FLAREGUN\n"
            "Up-n-Atomizer: WEAPON_RAYPISTOL"
        )
    },
    "rifles": {
        "title": "💥 Fusils d'assaut & Carabines",
        "description": "Liste complète des fusils d'assaut FiveM",
        "content": (
            "--- FUSILS D'ASSAUT & CARABINES ---\n"
            "Assault Rifle (AK-47): WEAPON_ASSAULTRIFLE\n"
            "Assault Rifle Mk II: WEAPON_ASSAULTRIFLE_MK2\n"
            "Carbine Rifle (M4): WEAPON_CARBINERIFLE\n"
            "Carbine Rifle Mk II: WEAPON_CARBINERIFLE_MK2\n"
            "Advanced Rifle (Tar-21): WEAPON_ADVANCEDRIFLE\n"
            "Special Carbine (G36C): WEAPON_SPECIALCARBINE\n"
            "Special Carbine Mk II: WEAPON_SPECIALCARBINE_MK2\n"
            "Bullpup Rifle (FAMAS): WEAPON_BULLPUPRIFLE\n"
            "Bullpup Rifle Mk II: WEAPON_BULLPUPRIFLE_MK2\n"
            "Compact Rifle (Mini AK): WEAPON_COMPACTRIFLE\n"
            "Military Rifle (AUG): WEAPON_MILITARYRIFLE\n"
            "Heavy Rifle (SCAR-L): WEAPON_HEAVYRIFLE\n"
            "Tactical Rifle (M16): WEAPON_TACTICALRIFLE\n"
            "Service Carbine: WEAPON_TACTICALRIFLE\n"
            "Battle Rifle: WEAPON_BATTLERIFLE"
        )
    },
    "smg": {
        "title": "⚡ Mitraillettes & Submachine Guns",
        "description": "Liste des pistolets mitrailleurs FiveM",
        "content": (
            "--- MITRAILLETTES & SMG ---\n"
            "Micro SMG (Uzi): WEAPON_MICROSMG\n"
            "SMG (MP5): WEAPON_SMG\n"
            "SMG Mk II: WEAPON_SMG_MK2\n"
            "Assault SMG (P90): WEAPON_ASSAULTSMG\n"
            "Combat PDW (SIG MPX): WEAPON_COMBATPDW\n"
            "Machine Pistol (TEC-9): WEAPON_MACHINEPISTOL\n"
            "Mini SMG (Skorpion): WEAPON_MINISMG\n"
            "Tactical SMG: WEAPON_TECPISTOL\n"
            "Gusenberg Sweeper (Thompson): WEAPON_GUSENBERG\n"
            "Unholy Hellbringer: WEAPON_RAYCARBINE"
        )
    },
    "snipers": {
        "title": "🎯 Fusils de précision & Snipers",
        "description": "Liste des snipers FiveM",
        "content": (
            "--- SNIPERS & FUSILS DE PRÉCISION ---\n"
            "Sniper Rifle: WEAPON_SNIPERRIFLE\n"
            "Heavy Sniper (Barrett .50): WEAPON_HEAVYSNIPER\n"
            "Heavy Sniper Mk II: WEAPON_HEAVYSNIPER_MK2\n"
            "Marksman Rifle: WEAPON_MARKSMANRIFLE\n"
            "Marksman Rifle Mk II: WEAPON_MARKSMANRIFLE_MK2\n"
            "Precision Rifle: WEAPON_PRECISIONRIFLE"
        )
    },
    "shotguns": {
        "title": "💣 Fusils à pompe & Calibres 12",
        "description": "Liste des fusils à pompe FiveM",
        "content": (
            "--- FUSILS À POMPE ---\n"
            "Pump Shotgun: WEAPON_PUMPSHOTGUN\n"
            "Pump Shotgun Mk II: WEAPON_PUMPSHOTGUN_MK2\n"
            "Sawed-Off Shotgun: WEAPON_SAWNOFFSHOTGUN\n"
            "Bullpup Shotgun: WEAPON_BULLPUPSHOTGUN\n"
            "Assault Shotgun: WEAPON_ASSAULTSHOTGUN\n"
            "Musket: WEAPON_MUSKET\n"
            "Heavy Shotgun: WEAPON_HEAVYSHOTGUN\n"
            "Double Barrel Shotgun: WEAPON_DBSHOTGUN\n"
            "Sweeper Shotgun: WEAPON_AUTOSHOTGUN\n"
            "Combat Shotgun (SPAS-12): WEAPON_COMBATSHOTGUN"
        )
    },
    "melee": {
        "title": "🔪 Armes blanches & Corps à corps",
        "description": "Liste des armes de corps à corps et jetables",
        "content": (
            "--- CORPS À CORPS & BLANCHES ---\n"
            "Knife (Couteau): WEAPON_KNIFE\n"
            "Nightstick (Matraque): WEAPON_NIGHTSTICK\n"
            "Hammer (Marteau): WEAPON_HAMMER\n"
            "Baseball Bat (Batte): WEAPON_BAT\n"
            "Crowbar (Pied de biche): WEAPON_CROWBAR\n"
            "Golf Club (Club de golf): WEAPON_GOLFCLUB\n"
            "Bottle (Bouteille cassée): WEAPON_BOTTLE\n"
            "Dagger (Dague antique): WEAPON_DAGGER\n"
            "Hatchet (Hachette): WEAPON_HATCHET\n"
            "Knuckle Duster (Poing américain): WEAPON_KNUCKLE\n"
            "Machete (Machette): WEAPON_MACHETE\n"
            "Flashlight (Lampe torche): WEAPON_FLASHLIGHT\n"
            "Switchblade (Cran d'arrêt): WEAPON_SWITCHBLADE\n"
            "Battle Axe (Hache de combat): WEAPON_BATTLEAXE\n"
            "Pool Cue (Queue de billard): WEAPON_POOLCUE\n"
            "Wrench (Clé anglaise): WEAPON_WRENCH\n"
            "Stone Hatchet: WEAPON_STONE_HATCHET\n"
            "--- EXPLOSIFS & JETABLES ---\n"
            "Grenade: WEAPON_GRENADE\n"
            "Molotov Cocktail: WEAPON_MOLOTOV\n"
            "Sticky Bomb (C4): WEAPON_STICKYBOMB\n"
            "Proximity Mine: WEAPON_PROXMINE\n"
            "Pipe Bomb: WEAPON_PIPEBOMB\n"
            "Smoke Grenade: WEAPON_SMOKEGRENADE\n"
            "BZ Gas: WEAPON_BZGAS"
        )
    }
}

VEHICLES_DATA = {
    "super": {
        "title": "🏎️ Super Sportives (FiveM)",
        "description": "Liste des supercars GTA V",
        "content": (
            "--- SUPERCARS ---\n"
            "Adder, T20, Zentorno, Osiris, Cheetah, Turismo R, Entity XF\n"
            "X80 Proto, FMJ, Reaper, Tempesta, Itali GTB, Nero, GP1, Autarch\n"
            "Tezeract, Tyrant, Taipan, Thrax, Emerus, Krieger, Zorrusso, Furia\n"
            "Tigon, Ignus, Deveste Eight, Weaponized Ignus"
        )
    },
    "sports": {
        "title": "🏁 Sportives & Muscle Cars (FiveM)",
        "description": "Liste des sportives et muscle cars",
        "content": (
            "--- SPORTS & MUSCLES ---\n"
            "Elegy RH8, Jester, Massacro, Feltzer, Comet, Banshee, Sultan\n"
            "Dominator, Gauntlet, Sabre Turbo, Buccaneer, Phoenix, Ruiner\n"
            "Pariah, Itali GTO, Schafter V12, Kamacho, Buffalo STX"
        )
    },
    "bikes": {
        "title": "🏍️ Motos & Deux-roues (FiveM)",
        "description": "Liste des motos",
        "content": (
            "--- MOTOS & BIKES ---\n"
            "Bati 801, Akuma, Double T, Hakuchou, Carbon RS, Sanchez\n"
            "Shotaro, Shinobi, Reever, Bagger, Daemon, Zombie Chopper, Manchez"
        )
    },
    "services": {
        "title": "🚓 Véhicules de Service (Police / EMS)",
        "description": "Liste des véhicules d'urgence et de service",
        "content": (
            "--- SERVICES / POLICE / EMS ---\n"
            "Police Cruiser: police, police2, police3, police4, policeold1, policeold2\n"
            "Police Interceptor: police3\n"
            "Police Buffalo: police2\n"
            "Unmarked Cruiser: fbi, fbi2\n"
            "Police Motorcycle: policeb\n"
            "Sheriff Cruiser: sheriff, sheriff2\n"
            "Ranger (Forest): pranger\n"
            "Ambulance: ambulance\n"
            "Fire Truck (Pompiers): firetruck\n"
            "Police Riot: riot\n"
            "Police Transporter: pbus\n"
            "Police Maverick (Hélico): polmav"
        )
    }
}

def format_color_tags(text: str) -> tuple[str, str]:
    """Convertit les balises de couleur simples ([vert], [blanc], [rouge], etc.) en codes ANSI Discord."""
    import re
    has_ansi = False
    color_map = {
        r"\[vert\](.*?)\[/vert\]": ("\u001b[0;32m", "\u001b[0m"),
        r"\[green\](.*?)\[/green\]": ("\u001b[0;32m", "\u001b[0m"),
        r"\[blanc\](.*?)\[/blanc\]": ("\u001b[1;37m", "\u001b[0m"),
        r"\[white\](.*?)\[/white\]": ("\u001b[1;37m", "\u001b[0m"),
        r"\[rouge\](.*?)\[/rouge\]": ("\u001b[0;31m", "\u001b[0m"),
        r"\[red\](.*?)\[/red\]": ("\u001b[0;31m", "\u001b[0m"),
        r"\[jaune\](.*?)\[/jaune\]": ("\u001b[0;33m", "\u001b[0m"),
        r"\[yellow\](.*?)\[/yellow\]": ("\u001b[0;33m", "\u001b[0m"),
        r"\[bleu\](.*?)\[/bleu\]": ("\u001b[0;34m", "\u001b[0m"),
        r"\[blue\](.*?)\[/blue\]": ("\u001b[0;34m", "\u001b[0m"),
        r"\[cyan\](.*?)\[/cyan\]": ("\u001b[0;36m", "\u001b[0m"),
        r"\[rose\](.*?)\[/rose\]": ("\u001b[0;35m", "\u001b[0m"),
        r"\[magenta\](.*?)\[/magenta\]": ("\u001b[0;35m", "\u001b[0m"),
        r"\[gris\](.*?)\[/gris\]": ("\u001b[0;30m", "\u001b[0m"),
    }

    res = text
    for pattern, (prefix, suffix) in color_map.items():
        if re.search(pattern, res, flags=re.IGNORECASE | re.DOTALL):
            has_ansi = True
            res = re.sub(pattern, lambda m: f"{prefix}{m.group(1)}{suffix}", res, flags=re.IGNORECASE | re.DOTALL)

    block_lang = "ansi" if has_ansi else "yaml"
    return res, block_lang

async def send_formatted_dm(user: discord.User, title: str, raw_content: str):
    """Envoie un message en MP avec formatage ANSI/YAML propre et découpage intelligent."""
    content_clean = raw_content.strip()
    if content_clean.startswith("```"):
        lines = content_clean.split("\n")
        inner_content = "\n".join(lines[1:-1]) if len(lines) > 2 else content_clean
    else:
        inner_content = content_clean

    parsed_content, block_lang = format_color_tags(inner_content)
    full_message = f"{title}\n```{block_lang}\n{parsed_content}\n```"

    if len(full_message) <= 1950:
        return await user.send(full_message)

    # Découpage si > 1950 caractères
    lines = parsed_content.split("\n")
    current_chunk = ""
    is_first = True

    for line in lines:
        if len(current_chunk) + len(line) + 1 > 1850:
            if current_chunk:
                header = f"{title}\n" if is_first else ""
                await user.send(f"{header}```{block_lang}\n{current_chunk.strip()}\n```")
                is_first = False
                current_chunk = ""
        current_chunk += line + "\n"

    if current_chunk.strip():
        header = f"{title}\n" if is_first else ""
        await user.send(f"{header}```{block_lang}\n{current_chunk.strip()}\n```")


def check_item_role_permission(member: discord.Member, req_role_id) -> bool:
    """Vérifie si un membre possède le rôle requis ou est administrateur."""
    if not req_role_id:
        return True
    req_str = str(req_role_id).strip()
    if req_str in ["", "0", "None", "null"]:
        return True
    if member.guild_permissions.administrator:
        return True
    try:
        r_id = int(req_str)
        return any(r.id == r_id for r in member.roles)
    except Exception:
        return True

# --- SOUS-MENU DE NIVEAU 2 : SÉLECTION DU TYPE SPÉCIFIQUE ---

class SubCategorySelect(discord.ui.Select):
    def __init__(self, category_key: str, items_list: list):
        self.category_key = category_key
        self.items_list = items_list
        options = []

        for idx, item in enumerate(items_list[:25]): # Limite de 25 options par select Discord
            title = item.get("title", f"Option #{idx+1}")
            desc = item.get("description") or ""
            req_role = item.get("role_id")
            role_hint = " 🔒" if req_role and str(req_role).strip() not in ["0", "None", ""] else ""
            options.append(discord.SelectOption(
                label=f"{title}{role_hint}"[:100],
                value=str(idx),
                description=desc[:100] if desc else None
            ))

        super().__init__(
            placeholder="Sélectionnez le choix spécifique souhaité...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        try:
            choice_idx = int(self.values[0])
            selected_item = self.items_list[choice_idx]
        except (ValueError, IndexError):
            return await interaction.response.send_message("❌ Option invalide.", ephemeral=True)

        req_role_id = selected_item.get("role_id")
        if not check_item_role_permission(interaction.user, req_role_id):
            role_mention = f"<@&{req_role_id}>" if req_role_id else "spécifique"
            return await interaction.response.send_message(
                f"❌ **Accès restreint** : Vous devez posséder le rôle {role_mention} pour accéder à cette ressource.",
                ephemeral=True
            )

        title = selected_item.get("title", "Données demandées")
        content = selected_item.get("mp_content") or selected_item.get("content", "")

        # Remplacement de variables éventuelles
        content_formatted = (
            content.replace("{user}", interaction.user.name)
            .replace("{mention}", interaction.user.mention)
            .replace("{server}", interaction.guild.name)
        )

        try:
            await send_formatted_dm(interaction.user, title, content_formatted)
            await interaction.response.send_message(
                f"📬 **{title}** vous a été envoyé directement en **Message Privé (MP)** !",
                ephemeral=True
            )
        except Exception:
            # Fallback en message éphémère si les MP sont fermés
            await interaction.response.send_message(
                f"❌ Impossible de vous envoyer de MP (vos messages privés sont fermés).\nVoici vos données :\n{title}\n```yaml\n{content_formatted}\n```",
                ephemeral=True
            )


class SubCategoryView(discord.ui.View):
    def __init__(self, category_key: str, items_list: list):
        super().__init__(timeout=120)
        self.add_item(SubCategorySelect(category_key, items_list))


# --- MENU PRINCIPAL (NIVEAU 1) : CHOIX DE LA CATÉGORIE ---

class MainCategorySelect(discord.ui.Select):
    def __init__(self, categories_dict: dict = None):
        options = []
        if categories_dict:
            for cat_name, info in list(categories_dict.items())[:25]:
                emoji = info.get("emoji") or "📦"
                count = len(info.get("items", []))
                options.append(discord.SelectOption(
                    label=cat_name[:100],
                    value=cat_name,
                    description=f"{count} option(s) disponible(s)",
                    emoji=emoji if len(emoji) <= 2 else None
                ))
        else:
            options = [
                discord.SelectOption(
                    label="🔫 Give Armes FiveM",
                    value="default_weapons",
                    description="Pistolets, Fusils d'assaut, SMG, Snipers, Armes blanches...",
                    emoji="🔫"
                ),
                discord.SelectOption(
                    label="🚗 Véhicules FiveM",
                    value="default_vehicles",
                    description="Supercars, Sportives, Motos, Véhicules d'urgence...",
                    emoji="🚗"
                ),
                discord.SelectOption(
                    label="⚡ Commandes du Serveur",
                    value="default_custom",
                    description="Accéder aux informations personnalisées",
                    emoji="⚡"
                )
            ]

        super().__init__(
            placeholder="📌 Choisissez une catégorie / service...",
            min_values=1,
            max_values=1,
            custom_id="panel_main_select",
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        config = await database.get_guild_config(guild.id) or {}
        selected_cat = self.values[0]

        # Récupérer les items personnalisés depuis SQLite pour cette guilde
        custom_items = await database.get_panel_items(guild.id)
        items_for_category = []
        
        if custom_items:
            for item in custom_items:
                if item["category"] == selected_cat:
                    items_for_category.append({
                        "title": item["title"],
                        "description": item.get("description", ""),
                        "mp_content": item["mp_content"],
                        "role_id": item.get("role_id")
                    })
        else:
            # Mode par défaut / Préréglages FiveM
            if selected_cat in ["default_weapons", "🔫 Give Armes FiveM"]:
                for k, v in WEAPONS_DATA.items():
                    items_for_category.append({"title": v["title"], "description": v["description"], "content": v["content"], "role_id": None})
            elif selected_cat in ["default_vehicles", "🚗 Véhicules FiveM"]:
                for k, v in VEHICLES_DATA.items():
                    items_for_category.append({"title": v["title"], "description": v["description"], "content": v["content"], "role_id": None})
            elif selected_cat in ["default_custom", "⚡ Commandes du Serveur"]:
                for i in range(1, 4):
                    trig = (config.get(f"custom_cmd_trigger_{i}") or "").strip()
                    resp = (config.get(f"custom_cmd_response_{i}") or "").strip()
                    role_req = config.get(f"custom_cmd_role_{i}")
                    if trig and resp:
                        items_for_category.append({"title": f"Commande {trig}", "description": "Obtenir la réponse en MP", "content": resp, "role_id": role_req})

        if not items_for_category:
            return await interaction.response.send_message(
                "❌ Aucune option disponible dans cette catégorie.",
                ephemeral=True
            )

        sub_view = SubCategoryView(selected_cat, items_for_category)

        embed = discord.Embed(
            title=f"📂 {selected_cat}",
            description="👉 Choisissez précisément ce que vous souhaitez recevoir dans le menu ci-dessous :",
            color=discord.Color.from_rgb(138, 79, 255)
        )
        embed.set_footer(text="CommuBot • Système de distribution automatique en MP")

        await interaction.response.send_message(embed=embed, view=sub_view, ephemeral=True)


class CustomPanelView(discord.ui.View):
    def __init__(self, categories_dict: dict = None):
        super().__init__(timeout=None)
        self.add_item(MainCategorySelect(categories_dict))


# --- COG PRINCIPAL & SLASH COMMAND ---

class CustomPanelCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="panel_custom", description="📤 Affiche le panel interactif à menus déroulants dans ce salon")
    @app_commands.describe(salon="Le salon où envoyer le panel interactif (optionnel)")
    async def panel_custom(self, interaction: discord.Interaction, salon: discord.TextChannel = None):
        if not interaction.user.guild_permissions.administrator and not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message("❌ Vous devez être administrateur ou modérateur pour poster le panel.", ephemeral=True)
        target_channel = salon or interaction.channel
        guild = interaction.guild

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
        await target_channel.send(embed=embed, view=view)

        await interaction.response.send_message(f"✅ Panel interactif envoyé avec succès dans {target_channel.mention} !", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(CustomPanelCog(bot))
