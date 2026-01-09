"""Main Discord bot implementation."""
import asyncio
import discord
from discord.ext import commands
from discord.errors import HTTPException, DiscordServerError
import logging
from collections import OrderedDict
from src.controllers.chat_controller import ChatController
from src.controllers.log_controller import LogController
from src.controllers.balance_controller import BalanceController
from src.repositories.user_repository import UserRepository
from src.utils.pipeline_logger import start_request, end_request
from config.settings import settings

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
INITIAL_RETRY_DELAY = 1.0  # seconds


async def send_with_retry(
    channel: discord.abc.Messageable,
    content: str,
    max_retries: int = MAX_RETRIES,
) -> bool:
    """Send a message with retry logic for transient Discord API failures.

    Args:
        channel: The Discord channel to send to
        content: The message content
        max_retries: Maximum number of retry attempts

    Returns:
        True if message was sent successfully, False otherwise
    """
    delay = INITIAL_RETRY_DELAY

    for attempt in range(max_retries + 1):
        try:
            await channel.send(content)
            return True
        except DiscordServerError as e:
            # 5xx errors - Discord server issues, retry
            if attempt < max_retries:
                logger.warning(
                    f"Discord server error on attempt {attempt + 1}/{max_retries + 1}: {e}. "
                    f"Retrying in {delay}s..."
                )
                await asyncio.sleep(delay)
                delay *= 2  # Exponential backoff
            else:
                logger.error(f"Failed to send message after {max_retries + 1} attempts: {e}")
                raise
        except HTTPException as e:
            # Check if it's a rate limit or server error
            if e.status >= 500 or e.status == 429:
                if attempt < max_retries:
                    # For rate limits, use retry_after if available
                    wait_time = getattr(e, 'retry_after', delay)
                    logger.warning(
                        f"Discord HTTP error {e.status} on attempt {attempt + 1}/{max_retries + 1}. "
                        f"Retrying in {wait_time}s..."
                    )
                    await asyncio.sleep(wait_time)
                    delay *= 2
                else:
                    logger.error(f"Failed to send message after {max_retries + 1} attempts: {e}")
                    raise
            else:
                # 4xx errors (except rate limit) are not retryable
                logger.error(f"Discord HTTP error (non-retryable): {e}")
                raise

    return False


class DiscordAssistantBot(commands.Bot):
    """Main Discord bot for task, log, and balance management."""
    
    # Maximum number of message IDs to track for deduplication
    MAX_PROCESSED_MESSAGES = 1000
    
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.messages = True
        
        super().__init__(command_prefix="!", intents=intents)
        
        self.user_repository = UserRepository()
        self.chat_controller = ChatController()
        self.log_controller = LogController()
        self.balance_controller = BalanceController()
        
        # Track processed message IDs to prevent duplicate processing
        # This handles cases where multiple bot instances receive the same message
        self._processed_messages: OrderedDict[int, bool] = OrderedDict()
    
    async def setup_hook(self):
        """Called when the bot is starting up."""
        logger.info("Discord bot is starting up...")
        
        # Register commands
        @self.command(name="getcode")
        async def getcode_command(ctx):
            """Generate a link code to connect Telegram account."""
            discord_user_id = str(ctx.author.id)
            code = self.user_repository.generate_link_code("discord", discord_user_id)
            
            await ctx.reply(
                f"🔗 Your link code is: `{code}`\n\n"
                f"Use this code in Telegram with: `/link {code}`\n\n"
                f"⏰ This code expires in 10 minutes."
            )
        
        @self.command(name="link")
        async def link_command(ctx, code: str = None):
            """Link your Discord account to a Telegram account."""
            if not code:
                await ctx.reply(
                    "❌ Please provide a link code.\n\n"
                    "Usage: `!link ABC123`\n\n"
                    "Get a code from Telegram using the `/getcode` command."
                )
                return
            
            discord_user_id = str(ctx.author.id)
            user_id = self.user_repository.use_link_code(code.upper(), "discord", discord_user_id)
            
            if user_id:
                platforms = self.user_repository.get_linked_platforms(user_id)
                platform_list = ", ".join(p["platform"].capitalize() for p in platforms)
                
                await ctx.reply(
                    f"✅ Account linked successfully!\n\n"
                    f"Your accounts are now connected: {platform_list}\n\n"
                    f"Tasks, logs, and balances will sync across platforms."
                )
            else:
                await ctx.reply(
                    "❌ Invalid or expired link code.\n\n"
                    "Please request a new code and try again."
                )
    
    async def on_ready(self):
        """Called when the bot is ready."""
        logger.info(f"{self.user} has connected to Discord!")
        logger.info(f"Bot is in {len(self.guilds)} guild(s)")
    
    async def on_message(self, message: discord.Message):
        """Handle incoming messages."""
        # Ignore bot messages
        if message.author.bot:
            return

        # Check for duplicate message processing (prevents issues with multiple bot instances)
        if message.id in self._processed_messages:
            logger.warning(f"Skipping duplicate message processing: {message.id}")
            return

        # Mark message as being processed
        self._processed_messages[message.id] = True

        # Prune old message IDs to prevent memory growth
        while len(self._processed_messages) > self.MAX_PROCESSED_MESSAGES:
            self._processed_messages.popitem(last=False)

        # Process commands first
        await self.process_commands(message)

        # Route to appropriate handler based on channel name
        channel_name = message.channel.name.lower()

        # Skip non-handler channels
        if channel_name not in ("chats", "logs", "balances"):
            return

        # Determine mode from channel name
        mode_map = {"chats": "CHAT", "logs": "LOG", "balances": "BALANCE"}
        mode = mode_map.get(channel_name)

        # Get unified user ID
        user_id = self.user_repository.get_or_create_user("discord", str(message.author.id))

        # Start pipeline request tracking
        request_ctx = start_request(
            platform="discord",
            user={
                "platform_id": str(message.author.id),
                "unified_id": user_id,
            },
            message={
                "id": str(message.id),
                "content": message.content,
                "mode": mode,
            },
        )

        response = None
        # Show typing indicator while processing
        async with message.channel.typing():
            try:
                if channel_name == "chats":
                    response = await self.chat_controller.handle_message(message.content, user_id)
                    if response:
                        await send_with_retry(message.channel, response)

                elif channel_name == "logs":
                    response = await self.log_controller.handle_message(message.content, user_id)
                    if response:
                        await send_with_retry(message.channel, response)

                elif channel_name == "balances":
                    response = await self.balance_controller.handle_message(message.content, user_id)
                    if response:
                        await send_with_retry(message.channel, response)

                # End request tracking - success
                end_request(request_ctx, response=response, status="success")

            except (HTTPException, DiscordServerError) as e:
                # End request tracking - network error
                end_request(request_ctx, status="error", error=f"DiscordAPIError: {e}")
                # If all retries failed, try one simple error message
                logger.error(f"Discord API error after retries: {e}", exc_info=True)
                try:
                    await message.channel.send("❌ Network error. Please try again in a moment.")
                except Exception:
                    pass  # If even this fails, we can't do much

            except Exception as e:
                # End request tracking - error
                end_request(request_ctx, status="error", error=str(e))
                logger.error(f"Error handling message: {e}", exc_info=True)
                await send_with_retry(message.channel, f"❌ An error occurred: {str(e)}")
    
    async def send_reminder(self, channel: discord.TextChannel, message: str):
        """Send a reminder message to a channel."""
        try:
            embed = discord.Embed(
                title="📋 Task Reminder",
                description=message,
                color=discord.Color.blue(),
            )
            await channel.send(embed=embed)
        except Exception as e:
            logger.error(f"Error sending reminder: {e}", exc_info=True)

