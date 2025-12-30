"""Main Discord bot implementation."""
import discord
from discord.ext import commands
import logging
from src.bot.handlers.chat_handler import ChatHandler
from src.bot.handlers.log_handler import LogHandler
from src.bot.handlers.balance_handler import BalanceHandler
from config.settings import settings

logger = logging.getLogger(__name__)


class DiscordAssistantBot(commands.Bot):
    """Main Discord bot for task, log, and balance management."""
    
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.messages = True
        
        super().__init__(command_prefix="!", intents=intents)
        
        self.chat_handler = ChatHandler()
        self.log_handler = LogHandler()
        self.balance_handler = BalanceHandler()
    
    async def setup_hook(self):
        """Called when the bot is starting up."""
        logger.info("Bot is starting up...")
    
    async def on_ready(self):
        """Called when the bot is ready."""
        logger.info(f"{self.user} has connected to Discord!")
        logger.info(f"Bot is in {len(self.guilds)} guild(s)")
    
    async def on_message(self, message: discord.Message):
        """Handle incoming messages."""
        # Ignore bot messages
        if message.author.bot:
            return
        
        # Process commands first
        await self.process_commands(message)
        
        # Route to appropriate handler based on channel name
        channel_name = message.channel.name.lower()
        
        # Show typing indicator while processing
        async with message.channel.typing():
            try:
                if channel_name == "chats":
                    response = await self.chat_handler.handle_message(message)
                    if response:
                        await message.channel.send(response)
                
                elif channel_name == "logs":
                    response = await self.log_handler.handle_message(message, str(message.author.id))
                    if response:
                        await message.channel.send(response)
                
                elif channel_name == "balances":
                    response = await self.balance_handler.handle_message(message, str(message.author.id))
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

