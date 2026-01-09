"""Main Telegram bot implementation."""
import asyncio
import logging
from contextlib import asynccontextmanager
from enum import Enum, auto
from telegram import Update
from telegram.error import TimedOut, NetworkError
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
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
    message,
    text: str,
    max_retries: int = MAX_RETRIES,
    parse_mode: str = None,
) -> bool:
    """Send a message with retry logic for transient network failures.

    Args:
        message: The Telegram message object to reply to
        text: The text to send
        max_retries: Maximum number of retry attempts
        parse_mode: Optional parse mode (e.g., "Markdown")

    Returns:
        True if message was sent successfully, False otherwise
    """
    delay = INITIAL_RETRY_DELAY

    for attempt in range(max_retries + 1):
        try:
            await message.reply_text(text, parse_mode=parse_mode)
            return True
        except TimedOut as e:
            if attempt < max_retries:
                logger.warning(
                    f"Telegram timeout on attempt {attempt + 1}/{max_retries + 1}, "
                    f"retrying in {delay}s..."
                )
                await asyncio.sleep(delay)
                delay *= 2  # Exponential backoff
            else:
                logger.error(f"Failed to send message after {max_retries + 1} attempts: {e}")
                raise
        except NetworkError as e:
            if attempt < max_retries:
                logger.warning(
                    f"Network error on attempt {attempt + 1}/{max_retries + 1}, "
                    f"retrying in {delay}s..."
                )
                await asyncio.sleep(delay)
                delay *= 2
            else:
                logger.error(f"Failed to send message after {max_retries + 1} attempts: {e}")
                raise

    return False


@asynccontextmanager
async def typing_action(chat):
    """Context manager that maintains typing indicator during async operations.
    
    Telegram's typing action expires after ~5 seconds, so we need to
    keep sending it periodically for longer operations like news search.
    """
    stop_typing = asyncio.Event()
    
    async def keep_typing():
        while not stop_typing.is_set():
            try:
                await chat.send_action("typing")
            except Exception:
                pass  # Ignore errors, just keep trying
            # Wait 4 seconds before sending again (action expires at ~5s)
            try:
                await asyncio.wait_for(stop_typing.wait(), timeout=4.0)
            except asyncio.TimeoutError:
                continue
    
    # Start the typing task
    typing_task = asyncio.create_task(keep_typing())
    
    try:
        yield
    finally:
        # Signal the typing task to stop
        stop_typing.set()
        # Wait for it to finish
        try:
            await asyncio.wait_for(typing_task, timeout=1.0)
        except asyncio.TimeoutError:
            typing_task.cancel()


class Mode(Enum):
    """User interaction mode."""
    CHAT = auto()
    LOG = auto()
    BALANCE = auto()


class TelegramAssistantBot:
    """Main Telegram bot for task, log, and balance management."""
    
    def __init__(self):
        self.user_repository = UserRepository()
        self.chat_controller = ChatController()
        self.log_controller = LogController()
        self.balance_controller = BalanceController()
        
        # Track user modes: telegram_user_id -> Mode
        self._user_modes: dict[int, Mode] = {}
        
        # Build application
        self.application = (
            Application.builder()
            .token(settings.TELEGRAM_BOT_TOKEN)
            .build()
        )
        
        # Register handlers
        self._register_handlers()
    
    def _register_handlers(self):
        """Register command and message handlers."""
        # Command handlers
        self.application.add_handler(CommandHandler("start", self.cmd_start))
        self.application.add_handler(CommandHandler("help", self.cmd_help))
        self.application.add_handler(CommandHandler("chat", self.cmd_chat))
        self.application.add_handler(CommandHandler("log", self.cmd_log))
        self.application.add_handler(CommandHandler("balance", self.cmd_balance))
        self.application.add_handler(CommandHandler("link", self.cmd_link))
        self.application.add_handler(CommandHandler("getcode", self.cmd_getcode))
        self.application.add_handler(CommandHandler("status", self.cmd_status))
        
        # Message handler for all text messages
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
        )
    
    def _get_user_id(self, telegram_user_id: int) -> str:
        """Get unified user ID for a Telegram user."""
        return self.user_repository.get_or_create_user("telegram", str(telegram_user_id))
    
    def _get_mode(self, telegram_user_id: int) -> Mode:
        """Get current mode for a user, defaults to CHAT."""
        return self._user_modes.get(telegram_user_id, Mode.CHAT)
    
    def _set_mode(self, telegram_user_id: int, mode: Mode):
        """Set mode for a user."""
        self._user_modes[telegram_user_id] = mode
    
    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        welcome_msg = """👋 Welcome to the Assistant Bot!

I can help you manage tasks, logs, and finances across Discord and Telegram.

**Commands:**
• /chat - Switch to chat mode (task management & queries)
• /log - Switch to log mode (daily logging)
• /balance - Switch to balance mode (expense tracking)
• /link <code> - Link your Telegram to Discord account
• /getcode - Get a code to link accounts
• /status - Show current mode and linked accounts

You're currently in **chat mode**. Just type naturally to manage tasks!
"""
        await update.message.reply_text(welcome_msg, parse_mode="Markdown")
    
    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command."""
        help_msg = """**Assistant Bot Help**

**Modes:**
• `/chat` - Natural language task management
  - Create tasks: "Add task to finish report by Friday"
  - List tasks: "What are my tasks for today?"
  - Complete tasks: "I finished the report"
  - Query observations: "What do I know about John?"

• `/log` - Daily logging with observation extraction
  - Start with: LOG-START 2025-01-02
  - Write your log entries
  - End with: END-LOG

• `/balance` - Expense and income tracking
  - Start with: BALANCE-START 2025-01-02
  - Add transactions: Coffee -15k, Lunch -25k
  - End with: END-BALANCE

**Account Linking:**
• `/getcode` - Generate a 6-character code (valid 10 min)
• `/link <code>` - Use a code from Discord to link accounts

Once linked, your tasks, logs, and balances sync across platforms!
"""
        await update.message.reply_text(help_msg, parse_mode="Markdown")
    
    async def cmd_chat(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /chat command - switch to chat mode."""
        self._set_mode(update.effective_user.id, Mode.CHAT)
        await update.message.reply_text(
            "💬 Switched to **chat mode**.\n\n"
            "You can now manage tasks and query observations. "
            "Just type naturally!\n\n"
            "Examples:\n"
            "• 'Add a task to review the proposal by tomorrow'\n"
            "• 'What are my tasks for this week?'\n"
            "• 'I finished the Discord bot task'",
            parse_mode="Markdown"
        )
    
    async def cmd_log(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /log command - switch to log mode."""
        self._set_mode(update.effective_user.id, Mode.LOG)
        await update.message.reply_text(
            "📝 Switched to **log mode**.\n\n"
            "Start your log with:\n"
            "`LOG-START 2025-01-02`\n\n"
            "Then write your log entries, and end with:\n"
            "`END-LOG`\n\n"
            "Observations will be automatically extracted!",
            parse_mode="Markdown"
        )
    
    async def cmd_balance(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /balance command - switch to balance mode."""
        self._set_mode(update.effective_user.id, Mode.BALANCE)
        await update.message.reply_text(
            "💰 Switched to **balance mode**.\n\n"
            "Start tracking with:\n"
            "`BALANCE-START 2025-01-02`\n\n"
            "Add transactions like:\n"
            "• `Coffee -15k`\n"
            "• `Salary +5000k`\n"
            "• `Lunch -25k, Snacks -10k`\n\n"
            "End with:\n"
            "`END-BALANCE`",
            parse_mode="Markdown"
        )
    
    async def cmd_getcode(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /getcode command - generate a link code."""
        telegram_user_id = str(update.effective_user.id)
        
        code = self.user_repository.generate_link_code("telegram", telegram_user_id)
        
        await update.message.reply_text(
            f"🔗 Your link code is: `{code}`\n\n"
            f"Use this code in Discord with: `!link {code}`\n\n"
            f"⏰ This code expires in 10 minutes.",
            parse_mode="Markdown"
        )
    
    async def cmd_link(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /link command - link to another platform account."""
        if not context.args:
            await update.message.reply_text(
                "❌ Please provide a link code.\n\n"
                "Usage: `/link ABC123`\n\n"
                "Get a code from Discord using the `!getcode` command.",
                parse_mode="Markdown"
            )
            return
        
        code = context.args[0].upper()
        telegram_user_id = str(update.effective_user.id)
        
        user_id = self.user_repository.use_link_code(code, "telegram", telegram_user_id)
        
        if user_id:
            platforms = self.user_repository.get_linked_platforms(user_id)
            platform_list = ", ".join(p["platform"].capitalize() for p in platforms)
            
            await update.message.reply_text(
                f"✅ Account linked successfully!\n\n"
                f"Your accounts are now connected: {platform_list}\n\n"
                f"Tasks, logs, and balances will sync across platforms.",
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                "❌ Invalid or expired link code.\n\n"
                "Please request a new code and try again.",
                parse_mode="Markdown"
            )
    
    async def cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command - show current mode and linked accounts."""
        telegram_user_id = update.effective_user.id
        user_id = self._get_user_id(telegram_user_id)
        mode = self._get_mode(telegram_user_id)
        
        platforms = self.user_repository.get_linked_platforms(user_id)
        
        if len(platforms) > 1:
            platform_list = ", ".join(p["platform"].capitalize() for p in platforms)
            link_status = f"✅ Linked accounts: {platform_list}"
        else:
            link_status = "⚠️ Only Telegram connected. Use /getcode to link Discord."
        
        mode_names = {
            Mode.CHAT: "💬 Chat",
            Mode.LOG: "📝 Log",
            Mode.BALANCE: "💰 Balance",
        }
        
        await update.message.reply_text(
            f"**Current Status**\n\n"
            f"Mode: {mode_names[mode]}\n"
            f"{link_status}",
            parse_mode="Markdown"
        )
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle regular text messages based on current mode."""
        telegram_user_id = update.effective_user.id
        user_id = self._get_user_id(telegram_user_id)
        mode = self._get_mode(telegram_user_id)
        content = update.message.text

        # Start pipeline request tracking
        request_ctx = start_request(
            platform="telegram",
            user={
                "platform_id": str(telegram_user_id),
                "unified_id": user_id,
            },
            message={
                "id": str(update.message.message_id),
                "content": content,
                "mode": mode.name,
            },
        )

        response = None
        # Show typing indicator while processing (keeps active during long operations)
        async with typing_action(update.message.chat):
            try:
                if mode == Mode.CHAT:
                    response = await self.chat_controller.handle_message(content, user_id)
                elif mode == Mode.LOG:
                    response = await self.log_controller.handle_message(content, user_id)
                elif mode == Mode.BALANCE:
                    response = await self.balance_controller.handle_message(content, user_id)

                if response:
                    # Telegram has a 4096 character limit per message
                    if len(response) > 4000:
                        # Split long messages
                        chunks = [response[i:i+4000] for i in range(0, len(response), 4000)]
                        for chunk in chunks:
                            await send_with_retry(update.message, chunk)
                    else:
                        await send_with_retry(update.message, response)

                # End request tracking - success
                end_request(request_ctx, response=response, status="success")

            except (TimedOut, NetworkError) as e:
                # End request tracking - network error
                end_request(request_ctx, status="error", error=f"NetworkError: {e}")
                # If all retries failed, inform the user with a simple message
                logger.error(f"Network error after retries: {e}", exc_info=True)
                try:
                    await update.message.reply_text(
                        "❌ Network timeout. Please try again in a moment."
                    )
                except Exception:
                    pass  # If even this fails, we can't do much

            except Exception as e:
                # End request tracking - error
                end_request(request_ctx, status="error", error=str(e))
                logger.error(f"Error handling message: {e}", exc_info=True)
                await send_with_retry(
                    update.message,
                    f"❌ An error occurred: {str(e)}"
                )
    
    async def start(self):
        """Start the bot (non-blocking, for use with asyncio)."""
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(drop_pending_updates=True)
        logger.info("Telegram bot started")
    
    async def stop(self):
        """Stop the bot gracefully."""
        if self.application.updater and self.application.updater.running:
            await self.application.updater.stop()
        if self.application.running:
            await self.application.stop()
        await self.application.shutdown()
        logger.info("Telegram bot stopped")

