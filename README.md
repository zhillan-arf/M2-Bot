# M2 Multi-Platform Assistant Bot

A comprehensive bot for managing tasks, daily logs, and financial transactions. **Works across Discord and Telegram** with unified user accounts and shared data.

## Features

### Multi-Platform Support
- **Discord** - Channel-based interaction (chats, logs, balances)
- **Telegram** - Command-based interaction (/chat, /log, /balance)
- **Unified Identity** - Link accounts to sync data across platforms
- **Cross-Platform Reminders** - Get reminders on both platforms

### Task Management
- Parse tasks from natural language with automatic deadline detection
- Detect duplicate and overlapping tasks
- Track task status (wip, completed, dropped)
- Scheduled reminders at 9:00, 12:00, 15:00, 18:00, and 21:00 for today's tasks
- Weekly reminder at 21:00 for this week's tasks
- Query tasks by asking "what are my tasks for today?" or "tasks this week"

### Daily Logs
- Store daily logs with LOG-START and END-LOG markers
- Automatically extract observations (people, places, concepts) from logs
- Update existing observations when mentioned again
- Semantic search over observations for information retrieval

### Financial Tracking
- Track income and expenditure in Indonesian Rupiah
- Parse transactions from natural language (e.g., "Nescafe Coffee -5.5k")
- Calculate daily balance summaries
- Store all transactions with BALANCE-START and END-BALANCE markers

## Architecture

- **Discord.py + python-telegram-bot**: Multi-platform bot frameworks
- **LangChain**: LLM orchestration and tool calling
- **Supabase (Postgres)**: Structured data storage
- **Qdrant**: Semantic embeddings and vector search
- **APScheduler**: Scheduled reminders
- **Abstract LLM layer**: Supports OpenAI and future on-premise models

## Setup

### Prerequisites

- Python 3.10+
- `uv` package manager
- Discord Bot Token and/or Telegram Bot Token
- OpenAI API Key
- Supabase project URL and API key
- Qdrant instance URL and API key

### Installation

1. Clone the repository:
```bash
git clone <repo-url>
cd m-2-bot-tg
```

2. Install dependencies with `uv`:
```bash
uv sync
```

3. Set up environment variables in `.env`:
```bash
# Bot Tokens (at least one required)
DISCORD_BOT_TOKEN=your_discord_bot_token
TELEGRAM_BOT_TOKEN=your_telegram_bot_token

# API Keys
OPENAI_API_KEY=your_openai_key
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key
QDRANT_URL=https://your-qdrant-cluster.qdrant.io
QDRANT_API_KEY=your_qdrant_api_key

# Optional Configuration
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small
TIMEZONE=Asia/Jakarta
```

4. Set up the database:
   - Go to your Supabase project SQL editor
   - Run migration scripts in order:
     - `migrations/001_create_tables.sql`
     - `migrations/002_add_user_id_to_tasks.sql`
     - `migrations/004_create_users_table.sql` (for cross-platform linking)

5. Run the bot:
```bash
python main.py
```

## Usage

### Discord

Create three channels in your Discord server:
1. **chats** - Task management and queries
2. **logs** - Daily logs
3. **balances** - Financial transactions

**Commands:**
- `!getcode` - Generate a link code to connect Telegram
- `!link <code>` - Use a Telegram code to link accounts

### Telegram

**Commands:**
- `/start` - Welcome message
- `/chat` - Switch to chat mode (task management)
- `/log` - Switch to log mode (daily logging)
- `/balance` - Switch to balance mode (expense tracking)
- `/getcode` - Generate a link code to connect Discord
- `/link <code>` - Use a Discord code to link accounts
- `/status` - Show current mode and linked accounts

### Account Linking

To share tasks, logs, and balances across platforms:

1. **From Discord:** Run `!getcode` → Get a 6-character code
2. **From Telegram:** Run `/link ABC123` with the code

Or vice versa:
1. **From Telegram:** Run `/getcode` → Get a 6-character code
2. **From Discord:** Run `!link ABC123` with the code

Link codes expire after 10 minutes.

### Task Management

**Discord (in #chats):**
- Post tasks naturally: "I need to finish the report by Friday"
- Ask for tasks: "What are my tasks for today?"
- Mark completion: "I completed the report task"

**Telegram (in /chat mode):**
- Same natural language commands work!

### Daily Logs

**Discord (in #logs) or Telegram (/log mode):**
1. Start a log: `LOG-START 2024-01-15`
2. Write your log entries (can be multiple messages)
3. End the log: `END-LOG`

### Financial Tracking

**Discord (in #balances) or Telegram (/balance mode):**
1. Start tracking: `BALANCE-START 2024-01-15`
2. Add transactions: `Nescafe Coffee -5.5k` or `Salary +5000k`
3. End tracking: `END-BALANCE`

## Project Structure

```
m-2-bot-tg/
├── src/
│   ├── bot/              # Platform bot implementations
│   │   ├── discord_bot.py
│   │   ├── telegram_bot.py
│   │   ├── scheduler.py
│   │   └── handlers/     # Shared message handlers
│   ├── llm/              # LLM abstraction layer
│   ├── database/         # Supabase integration
│   ├── vector/           # Qdrant integration
│   ├── agents/           # AI agents for processing
│   ├── services/         # Business logic services
│   │   ├── user_service.py  # Cross-platform identity
│   │   ├── task_service.py
│   │   └── ...
│   └── utils/            # Utility functions
├── config/               # Configuration management
├── migrations/           # Database migration scripts
├── main.py               # Entry point
└── pyproject.toml        # Dependencies
```

## Database Schema

### Users & Platforms (Cross-Platform Identity)
- `users` - Unified user IDs
- `user_platforms` - Maps platform IDs to unified IDs
- `user_link_codes` - Temporary codes for account linking

### Tasks
- `id`, `date_created`, `date_deadline`, `description`, `type`, `status`, `user_id`

### Logs
- `id`, `date`, `content`

### Observations
- `id`, `date_created`, `type`, `name`, `description`, `updated_at`

### Transactions
- `id`, `date_created`, `description`, `type`, `amount`

## License

MIT
