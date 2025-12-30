# M2 Discord Assistant Bot

A comprehensive Discord bot for managing tasks, daily logs, and financial transactions using LLM, Supabase, Qdrant, and LangChain.

## Features

### Task Management
- Parse tasks from chat messages with automatic deadline detection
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

- **Discord.py**: Discord bot framework
- **LangChain**: LLM orchestration and tool calling
- **Supabase (Postgres)**: Structured data storage
- **Qdrant**: Semantic embeddings and vector search
- **APScheduler**: Scheduled reminders
- **Abstract LLM layer**: Supports OpenAI and future on-premise models

## Setup

### Prerequisites

- Python 3.10+
- `uv` package manager
- Discord Bot Token
- OpenAI API Key
- Supabase project URL and API key
- Qdrant instance URL and API key (optional)

### Installation

1. Clone the repository and navigate to the project directory:
```bash
cd pkv2-extend
```

2. Create a virtual environment using `uv`:
```bash
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
uv pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys and configuration
```

5. Set up the database:
   - Go to your Supabase project SQL editor
   - Run the migration script: `migrations/001_create_tables.sql`

6. Run the bot:
```bash
python main.py
```

## Configuration

Environment variables in `.env`:

- `DISCORD_BOT_TOKEN`: Your Discord bot token
- `OPENAI_API_KEY`: OpenAI API key
- `SUPABASE_URL`: Supabase project URL
- `SUPABASE_KEY`: Supabase API key
- `QDRANT_URL`: Qdrant instance URL
- `QDRANT_API_KEY`: Qdrant API key (optional)
- `LLM_PROVIDER`: `openai` or `local` (default: `openai`)
- `LLM_MODEL`: Model name (default: `gpt-4-turbo-preview`)
- `EMBEDDING_MODEL`: Embedding model (default: `text-embedding-3-small`)
- `TIMEZONE`: Timezone for reminders (default: `Asia/Jakarta`)

## Usage

### Discord Server Setup

Create three channels in your Discord server:
1. **chats** - For general chat and task management
2. **logs** - For daily logs (only you will post here)
3. **balances** - For financial transactions

### Task Management

In the **chats** channel:
- Post tasks naturally: "I need to finish the report by Friday"
- Ask for tasks: "What are my tasks for today?"
- Mark completion: "I completed the report task"

### Daily Logs

In the **logs** channel:
1. Start a log: `LOG-START 2024-01-15`
2. Write your log entries (can be multiple messages)
3. End the log: `END-LOG`

The bot will automatically extract observations (people, places, concepts) from your logs.

### Financial Tracking

In the **balances** channel:
1. Start tracking: `BALANCE-START 2024-01-15`
2. Add transactions: `Nescafe Coffee -5.5k` or `Salary +5000k`
3. End tracking: `END-BALANCE`

The bot will calculate and display the daily summary.

### Querying Information

In the **chats** channel, ask questions about stored observations:
- "Who is John?"
- "Tell me about the project X"
- "What do you know about Jakarta?"

## Project Structure

```
pkv2-extend/
├── src/
│   ├── bot/              # Discord bot implementation
│   ├── llm/              # LLM abstraction layer
│   ├── database/         # Supabase integration
│   ├── vector/           # Qdrant integration
│   ├── agents/           # AI agents for processing
│   ├── services/         # Business logic services
│   └── utils/            # Utility functions
├── config/               # Configuration management
├── migrations/           # Database migration scripts
├── main.py               # Entry point
└── requirements.txt      # Python dependencies
```

## Database Schema

### Tasks
- `id` (text, primary key)
- `date_created` (timestamp)
- `date_deadline` (date)
- `description` (text)
- `type` (personal | company)
- `status` (wip | completed | dropped)

### Logs
- `id` (text, primary key)
- `date` (date)
- `content` (text)

### Observations
- `id` (text, primary key)
- `date_created` (date)
- `type` (person | place | concept)
- `name` (text)
- `description` (text)
- `updated_at` (timestamp)

### Transactions
- `id` (text, primary key)
- `date_created` (date)
- `description` (text)
- `type` (income | expenditure)
- `amount` (integer, in rupiah)

## Development

### Adding On-Premise LLM Support

The LLM abstraction layer is designed to support on-premise models. To add support:

1. Update `src/llm/llm_factory.py` to add a new provider
2. Use LangChain's compatible LLM classes (e.g., `ChatOllama` for Ollama)
3. Update `config/settings.py` to add configuration options

### Extending Functionality

- Add new handlers in `src/bot/handlers/`
- Create new agents in `src/agents/`
- Add new services in `src/services/`

## License

MIT
