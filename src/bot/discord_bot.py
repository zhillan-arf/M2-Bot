"""Main Discord bot implementation."""
import discord
from discord.ext import commands
import logging
from collections import OrderedDict
from src.bot.handlers.chat_handler import ChatHandler
from src.bot.handlers.log_handler import LogHandler
from src.bot.handlers.balance_handler import BalanceHandler
from src.services.user_service import UserService
from config.settings import settings

logger = logging.getLogger(__name__)


class DiscordAssistantBot(commands.Bot):
    """Main Discord bot for task, log, and balance management."""
    
    # Maximum number of message IDs to track for deduplication
    MAX_PROCESSED_MESSAGES = 1000
    
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.messages = True
        
        super().__init__(command_prefix="!", intents=intents)
        
        self.user_service = UserService()
        self.chat_handler = ChatHandler()
        self.log_handler = LogHandler()
        self.balance_handler = BalanceHandler()
        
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
            code = self.user_service.generate_link_code("discord", discord_user_id)
            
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
            user_id = self.user_service.use_link_code(code.upper(), "discord", discord_user_id)
            
            if user_id:
                platforms = self.user_service.get_linked_platforms(user_id)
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
        
        # Get unified user ID
        user_id = self.user_service.get_or_create_user("discord", str(message.author.id))
        
        # Show typing indicator while processing
        async with message.channel.typing():
            try:
                if channel_name == "chats":
                    response = await self.chat_handler.handle_message(message.content, user_id)
                    if response:
                        await message.channel.send(response)
                
                elif channel_name == "logs":
                    response = await self.log_handler.handle_message(message.content, user_id)
                    if response:
                        await message.channel.send(response)
                
                elif channel_name == "balances":
                    response = await self.balance_handler.handle_message(message.content, user_id)
                    if response:
                        await message.channel.send(response)
            
            except Exception as e:
                logger.error(f"Error handling message: {e}", exc_info=True)
                await message.channel.send(f"❌ An error occurred: {str(e)}")
    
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

