import asyncio
import database

# Dictionary to hold running bot instances
# Key: guild_id (int) -> Value: dict with 'bot' and 'task' keys
running_bots = {}

def is_custom_bot_running(guild_id: int) -> bool:
    """Check if a custom bot is currently running for a guild."""
    return int(guild_id) in running_bots

async def start_custom_bot(guild_id: int, token: str, client_id: str):
    """Start a custom bot instance for a specific guild."""
    # If a bot is already running for this guild, stop it first
    if guild_id in running_bots:
        await stop_custom_bot(guild_id)

    print(f"[Custom Bot Manager] Starting custom bot for guild {guild_id}...")
    
    # Import CommuBot locally to avoid circular dependencies
    from main import CommuBot
    
    # Create the custom bot client instance
    bot = CommuBot(is_custom=True, target_guild_id=guild_id)
    
    # Launch bot.start(token) as a background asyncio task
    task = asyncio.create_task(run_bot_task(bot, token, guild_id))
    
    running_bots[guild_id] = {
        'bot': bot,
        'task': task
    }
    
    # Update status in database to 'online' initially.
    await database.set_custom_bot(guild_id, token, client_id, enabled=1, status='online')

async def run_bot_task(bot, token: str, guild_id: int):
    """Background task runner for a custom bot instance."""
    try:
        await bot.start(token)
    except Exception as e:
        print(f"[Custom Bot Manager] Error starting bot for guild {guild_id}: {e}")
        # Update database status to 'error'
        bot_info = await database.get_custom_bot(guild_id)
        if bot_info:
            await database.set_custom_bot(
                guild_id, 
                token=bot_info['token'], 
                client_id=bot_info['client_id'], 
                enabled=0, # Auto-disable on connection failure
                status='error', 
                error_message=str(e)
            )
        # Remove from running bots
        if guild_id in running_bots:
            running_bots.pop(guild_id)

async def stop_custom_bot(guild_id: int):
    """Stop a running custom bot instance."""
    if guild_id not in running_bots:
        print(f"[Custom Bot Manager] No running custom bot found for guild {guild_id}")
        return
        
    print(f"[Custom Bot Manager] Stopping custom bot for guild {guild_id}...")
    bot_data = running_bots.pop(guild_id)
    bot = bot_data['bot']
    task = bot_data['task']
    
    try:
        # Close connection cleanly
        await bot.close()
    except Exception as e:
        print(f"[Custom Bot Manager] Error closing bot connection for guild {guild_id}: {e}")
        
    try:
        # Cancel the task
        task.cancel()
    except Exception:
        pass
        
    # Get current config from DB to preserve fields
    bot_info = await database.get_custom_bot(guild_id)
    if bot_info:
        await database.set_custom_bot(
            guild_id,
            token=bot_info['token'],
            client_id=bot_info['client_id'],
            enabled=0,
            status='offline'
        )

async def init_custom_bots(main_bot):
    """Initialize and start all active custom bots from the database on startup."""
    print("[Custom Bot Manager] Loading active custom bots...")
    active_bots = await database.get_all_active_custom_bots()
    for bot_info in active_bots:
        guild_id = bot_info['guild_id']
        token = bot_info['token']
        client_id = bot_info['client_id']
        if token:
            try:
                # Run the startup in the background loop
                asyncio.create_task(start_custom_bot(guild_id, token, client_id))
            except Exception as e:
                print(f"[Custom Bot Manager] Failed to load custom bot for guild {guild_id}: {e}")
