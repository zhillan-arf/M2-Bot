# M2 Multi-Platform Assistant Bot

A comprehensive bot for managing tasks, daily logs, financial transactions, and news search. **Works across Discord and Telegram** with unified user accounts and shared data.

## Features

### Multi-Platform Support
- **Discord** - Channel-based interaction (chats, logs, balances)
- **Telegram** - Command-based interaction (/chat, /log, /balance)
- **Unified Identity** - Link accounts to sync data across platforms
- **Cross-Platform Reminders** - Get reminders on both platforms

### News Search & Summarization
- Search Indonesian news articles from external Qdrant collection (~29M articles)
- Multi-faceted filtering by topics, entities, time scope, and language
- Extract direct statements/quotes from news articles
- LLM-powered summarization with coverage assessment
- Sentiment analysis and source attribution

### Task Management
- Parse tasks from natural language with automatic deadline detection
- Detect duplicate and overlapping tasks using semantic similarity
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
- **Database**: Supabase or PostgreSQL (configurable)
- **Qdrant**: Semantic embeddings and vector search
- **APScheduler**: Scheduled reminders
- **Provider Abstraction**: All services (LLM, DB, embeddings) are configurable via `.env`

### Deployment Options

| Component | Cloud | On-Premise |
|-----------|-------|------------|
| Database | Supabase | PostgreSQL |
| Vector DB | Qdrant Cloud | Qdrant (self-hosted) |
| LLM | OpenAI API | vLLM, Ollama, etc. |
| Embeddings | OpenAI API | text-embeddings-inference, etc. |

## Project Structure

```
m-2-bot-tg/
├── src/
│   ├── bot/              # Platform bot implementations
│   │   ├── discord_bot.py
│   │   ├── telegram_bot.py
│   │   └── scheduler.py
│   ├── controllers/      # Request orchestration (LLM tool calling)
│   │   ├── chat_controller.py    # Task/news/query routing
│   │   ├── log_controller.py     # Log session management
│   │   └── balance_controller.py # Transaction parsing
│   ├── orchestrators/    # Multi-step workflow coordination
│   │   ├── news_orchestrator.py  # Search + summarization
│   │   ├── log_orchestrator.py   # Log extraction
│   │   └── query_orchestrator.py # Query answering
│   ├── executors/        # Tool execution (no LLM)
│   │   └── task_executor.py      # Task CRUD operations
│   ├── repositories/     # Data access layer
│   │   ├── task_repository.py
│   │   ├── log_repository.py
│   │   ├── news_repository.py
│   │   ├── balance_repository.py
│   │   └── user_repository.py
│   ├── services/         # Application services (business logic)
│   │   └── reminder_service.py
│   ├── clients/          # Infrastructure adapters
│   │   ├── llm/            # LLM abstraction
│   │   │   ├── llm_factory.py
│   │   │   └── tools.py
│   │   ├── vector/         # Vector DB integration
│   │   │   ├── qdrant_client.py
│   │   │   └── embeddings.py
│   │   └── database/       # Database abstraction
│   │       ├── db_factory.py
│   │       ├── db_interface.py
│   │       ├── supabase_client.py
│   │       └── postgres_client.py
│   ├── prompts/          # Centralized LLM prompts
│   │   ├── chat.py
│   │   ├── news.py
│   │   ├── log.py
│   │   ├── query.py
│   │   └── balance.py
│   └── utils/            # Utility functions
│       ├── pipeline_logger.py
│       ├── date_utils.py
│       └── llm_utils.py
├── tests/
│   └── pipeline/         # Pipeline testing framework
│       ├── runner.py
│       ├── base.py
│       ├── stages/
│       └── fixtures/
├── config/
│   └── settings.py
├── migrations/
├── logs/
├── docker-compose.yml
├── main.py
└── pyproject.toml
```

## Prompt Storage

LLM prompts are centralized in the `src/prompts/` directory, organized by service domain:

| File | Prompt | Used By | Purpose |
|------|--------|---------|---------|
| `chat.py` | `CHAT_SYSTEM_PROMPT` | ChatController | Task management tool instructions and examples |
| `news.py` | `NEWS_SUMMARIZATION_PROMPT` | NewsOrchestrator | Indonesian news article summarization |
| `log.py` | `LOG_OBSERVATION_EXTRACTION_PROMPT` | LogOrchestrator | Extract people/places/concepts from logs |
| `query.py` | `QUERY_RESPONSE_PROMPT` | QueryOrchestrator | Answer questions using observations |
| `balance.py` | `TRANSACTION_SYSTEM_PROMPT` | BalanceController | Parse financial transactions |

### Import Examples

```python
# Import specific prompt
from src.prompts.chat import CHAT_SYSTEM_PROMPT

# Import from package
from src.prompts import NEWS_SUMMARIZATION_PROMPT, LOG_OBSERVATION_EXTRACTION_PROMPT
```

## Message Flow Diagrams

### News Search Service

```mermaid
sequenceDiagram
    participant User
    participant Bot as TelegramBot/DiscordBot
    participant CC as ChatController
    participant LLM
    participant NO as NewsOrchestrator
    participant NR as NewsRepository
    participant Qdrant as News Qdrant

    User->>Bot: "Berita ekonomi Indonesia hari ini?"
    Bot->>CC: handle_message(content, user_id)

    Note over CC: CHAT_SYSTEM_PROMPT<br/>(src/prompts/chat.py)
    CC->>LLM: Invoke with tools bound
    LLM-->>CC: SearchNews tool call

    CC->>NO: search_and_summarize(topics, time_scope)
    NO->>NR: search_news(topics, filters)
    NR->>NR: Generate query embedding
    NR->>Qdrant: Vector search with filters
    Qdrant-->>NR: Matching articles (~29M collection)
    NR-->>NO: Articles with metadata

    Note over NO: NEWS_SUMMARIZATION_PROMPT<br/>(src/prompts/news.py)
    NO->>LLM: Summarize articles (Indonesian)
    LLM-->>NO: Narrative summary
    NO-->>CC: News response

    CC-->>Bot: Response
    Bot-->>User: Display summary with sources
```

### Task Management Service

```mermaid
sequenceDiagram
    participant User
    participant Bot as TelegramBot/DiscordBot
    participant CC as ChatController
    participant LLM
    participant TE as TaskExecutor
    participant TR as TaskRepository
    participant Qdrant

    User->>Bot: "Add task: finish report by Friday"
    Bot->>CC: handle_message(content, user_id)

    Note over CC: CHAT_SYSTEM_PROMPT<br/>(src/prompts/chat.py)
    CC->>LLM: Invoke with tools bound
    LLM-->>CC: CreateTask tool call

    CC->>TE: execute_tool_calls()
    TE->>TR: create_task(description, deadline)
    TR->>Qdrant: Check duplicate (vector similarity)
    Qdrant-->>TR: No duplicate found
    TR->>TR: Store task in database
    TR->>Qdrant: Store task embedding
    TR-->>TE: Task created
    TE-->>CC: "Task created: finish report"

    CC-->>Bot: Response
    Bot-->>User: Display confirmation
```

### Daily Logs Service

```mermaid
sequenceDiagram
    participant User
    participant Bot as TelegramBot/DiscordBot
    participant LC as LogController
    participant LO as LogOrchestrator
    participant LLM
    participant LR as LogRepository

    User->>Bot: LOG-START 2024-01-15
    Bot->>LC: handle_message()
    LC->>LC: Initialize active_logs[user_id]
    LC-->>Bot: None (silent)

    User->>Bot: Log entry content...
    Bot->>LC: handle_message()
    LC->>LC: Append to active_logs[user_id]
    LC-->>Bot: None (silent)

    User->>Bot: END-LOG
    Bot->>LC: handle_message()
    LC->>LR: create_log(date, content)
    LR-->>LC: Log saved

    LC->>LO: extract_observations(content, date)
    Note over LO: LOG_OBSERVATION_EXTRACTION_PROMPT<br/>(src/prompts/log.py)
    LO->>LLM: Extract observations (JSON)
    LLM-->>LO: Observations JSON
    LO->>LR: create_or_update_observation()
    LR-->>LO: Observations saved
    LO-->>LC: Observations list

    LC-->>Bot: "Log saved. Extracted N observations."
    Bot-->>User: Display confirmation
```

### Query Observations Service

```mermaid
sequenceDiagram
    participant User
    participant Bot as TelegramBot/DiscordBot
    participant CC as ChatController
    participant LLM
    participant QO as QueryOrchestrator
    participant LR as LogRepository
    participant Qdrant

    User->>Bot: "What do I know about John?"
    Bot->>CC: handle_message(content, user_id)

    Note over CC: CHAT_SYSTEM_PROMPT<br/>(src/prompts/chat.py)
    CC->>LLM: Invoke with tools bound
    LLM-->>CC: QueryObservation tool call

    CC->>QO: answer_query(question)
    QO->>LR: search_observations(query)
    LR->>Qdrant: Vector similarity search
    Qdrant-->>LR: Matching observations
    LR-->>QO: Observations context

    Note over QO: QUERY_RESPONSE_PROMPT<br/>(src/prompts/query.py)
    QO->>LLM: Generate response from observations
    LLM-->>QO: Answer
    QO-->>CC: Query response

    CC-->>Bot: Response
    Bot-->>User: Display answer
```

### Balance Service (Financial Tracking)

```mermaid
sequenceDiagram
    participant User
    participant Bot as TelegramBot/DiscordBot
    participant BC as BalanceController
    participant LLM
    participant BR as BalanceRepository

    User->>Bot: BALANCE-START 2024-01-15
    Bot->>BC: handle_message()
    BC->>BC: Initialize active_balances[user_id]
    BC-->>Bot: None (silent)

    User->>Bot: Nescafe Coffee -5.5k, Lunch -15k
    Bot->>BC: handle_message()
    Note over BC: TRANSACTION_SYSTEM_PROMPT<br/>(src/prompts/balance.py)
    BC->>LLM: Parse transactions with tool
    LLM-->>BC: ParseTransactions tool call
    BC->>BC: _manual_parse_transactions()
    BC->>BC: Append to active_balances[user_id]
    BC-->>Bot: None (silent)

    User->>Bot: END-BALANCE
    Bot->>BC: handle_message()

    loop For each transaction
        BC->>BR: create_transaction()
    end

    BC->>BR: calculate_daily_balance(date)
    BR-->>BC: Summary

    BC-->>Bot: Balance summary
    Bot-->>User: Display income/expenditure/net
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

## External News Collection (Qdrant)

The bot can search an external Qdrant collection containing Indonesian news articles for semantic search.

### Configuration

```bash
NEWS_QDRANT_URL=http://192.168.180.129:6300
NEWS_QDRANT_API_KEY=your_api_key
NEWS_QDRANT_COLLECTION=ima_knowledge_prod_online_news_ebbge_v2
NEWS_EMBEDDING_BASE_URL=http://your-embedding-server/v1
NEWS_EMBEDDING_MODEL=ebbge-v2
NEWS_EMBEDDING_API_KEY=not-needed
```

### Collection Schema

**Collection**: `ima_knowledge_prod_online_news_ebbge_v2`
- **Points**: ~29M news articles
- **Vector**: 1024 dimensions, cosine distance
- **Embedding model**: ebbge-v2 (created 2024-11)

### Payload Structure

Each point has two top-level keys: `page_content` (string) and `metadata` (object).

#### Key Metadata Fields

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique article ID (hash) |
| `title` | string | Article title |
| `link` | string | Original article URL |
| `source` | string | News source domain (e.g., "kompas.com") |
| `author` | string | Article author |
| `timestamp` | float | Unix timestamp (**local time WIB/UTC+7**) |
| `created_at` | string | Publication datetime (format: "YYYY-MM-DD HH:MM:SS") |
| `first_par` | string | First paragraph of article |
| `desc` | string | Article description/summary |

#### Annotation Fields (AI-generated)

| Field | Type | Description |
|-------|------|-------------|
| `ann_sentiment` | string | Content sentiment: "positive", "neutral", "negative" |
| `ann_sentiment_title` | string | Title sentiment: "positive", "neutral", "negative" |
| `ann_content_category` | string | Category (e.g., "business and economy", "law and crimes") |
| `ann_sub_content_category` | string | Sub-category (e.g., "macro") |
| `ann_person` | list[str] | Named persons mentioned |
| `ann_organization` | list[str] | Organizations mentioned |
| `ann_location` | list[str] | Locations mentioned |
| `ann_keywords` | list[str] | Extracted keywords/phrases |
| `ann_lang` | string | Detected language (e.g., "id") |
| `ann_content_type` | string | Content type classification |
| `ann_info_class` | string | Information classification |

#### Media Metadata

| Field | Type | Description |
|-------|------|-------------|
| `images` | list[str] | Image URLs |
| `media_tags` | list[str] | Media classification tags |
| `media_location` | object | Media geographic metadata |
| `category` | string | Original category from source |
| `tags` | list[str] | Original tags from source |

#### Analytics Fields

| Field | Type | Description |
|-------|------|-------------|
| `pr_value` | int | PR value estimate |
| `ads_value` | int | Advertising value estimate |
| `daily_visitors` | object | Traffic estimates from various sources |

### Timestamp Handling

**Important**: The `timestamp` field stores Unix timestamps in **local time (WIB/UTC+7)**, not UTC. When filtering by time, use local datetime:

```python
# Correct - use local time
now = datetime.now()
start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
start_timestamp = start_of_day.timestamp()

# The created_at field matches local time interpretation
# e.g., timestamp=1741904879.0 → created_at="2025-03-14 05:27:59" (WIB)
```

## Setup

### Prerequisites

- Python 3.10+
- `uv` package manager
- Discord Bot Token and/or Telegram Bot Token
- Database: Supabase OR PostgreSQL
- Vector DB: Qdrant (cloud or self-hosted)
- LLM: OpenAI API OR local OpenAI-compatible server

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

3. Copy the environment template:
```bash
# For cloud/Supabase setup:
cp config/env.cloud.example .env

# For on-premise setup:
cp config/env.example .env
```

4. Edit `.env` with your configuration (see examples below)

5. Set up the database (see Database Setup section)

6. Run the bot:
```bash
python main.py
```

### Cloud Setup (Supabase + OpenAI)

```bash
# .env for cloud deployment
DB_PROVIDER=supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key

QDRANT_URL=https://your-cluster.qdrant.io:6333
QDRANT_API_KEY=your_qdrant_api_key

LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-openai-key
LLM_MODEL=gpt-4o-mini

EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

For Supabase, run migration scripts in the SQL editor:
- `migrations/001_create_tables.sql`
- `migrations/002_add_user_id_to_tasks.sql`
- `migrations/004_create_users_table.sql`

### On-Premise Setup (PostgreSQL + Local LLM)

```bash
# .env for on-premise deployment
DB_PROVIDER=postgres
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=m2bot
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DATABASE=m2bot

QDRANT_URL=http://localhost:6333

LLM_PROVIDER=local
LLM_BASE_URL=http://localhost:8000/v1
LLM_MODEL=deepseek-r1
LLM_API_KEY=not-needed

EMBEDDING_PROVIDER=local
EMBEDDING_BASE_URL=http://localhost:8001/v1
EMBEDDING_MODEL=bge-m3
EMBEDDING_API_KEY=not-needed

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

### Database Setup

#### Option A: Using Docker Compose (Recommended for On-Premise)

```bash
# Start PostgreSQL and Qdrant
docker-compose --profile onprem up -d postgres qdrant

# Run migrations
docker-compose --profile tools run --rm migrate
```

#### Option B: Manual PostgreSQL Setup

1. Install PostgreSQL 16+
2. Create database and user:
```sql
CREATE USER m2bot WITH PASSWORD 'your_password';
CREATE DATABASE m2bot OWNER m2bot;
```

3. Run Alembic migrations:
```bash
uv run alembic upgrade head
```

#### Option C: Using Supabase

Run the SQL migration files in the Supabase SQL editor (see Cloud Setup above).

### Docker Deployment

```bash
# Cloud services (Supabase + Qdrant Cloud)
docker-compose up -d bot

# Full on-premise stack
docker-compose --profile onprem up -d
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

### News Search

**Discord (in #chats) or Telegram (/chat mode):**
- "Apa berita tentang ekonomi Indonesia hari ini?"
- "Berita minggu ini tentang Bank Indonesia"
- "Apa yang dikatakan Sri Mulyani soal APBN?"

## Pipeline Logging

The bot includes comprehensive structured logging for monitoring and debugging:

- **File**: `logs/pipeline.jsonl` - JSON Lines format, one request per line
- **Content**: Request lifecycle tracking with timing, user info, and nested pipeline spans

### Log Structure

Each request log includes:
- Request metadata (platform, user IDs, message content)
- Response metadata (content preview, length)
- Timing information (start, end, duration in ms)
- Status (success/error)
- Pipeline spans with hierarchical parent-child relationships

### Pipeline Spans Tracked

| Span Name | Service | Description |
|-----------|---------|-------------|
| `chat.llm_tool_selection` | chat | LLM call for tool/intent selection |
| `chat.tool_execution` | task/query | Tool execution timing |
| `news.orchestration` | news | Overall news search orchestration |
| `news.search` | news | News service search operation |
| `news.embedding` | news | Query embedding generation |
| `news.qdrant_query` | news | Qdrant vector search |
| `news.filtering` | news | Score filtering and result parsing |
| `news.summarization` | news | LLM summarization call |
| `log.observation_extraction` | log | LLM observation extraction |
| `log.observation_search` | log | Observation semantic search |
| `task.search` | task | Task similarity search |

### Analyzing Logs

```bash
# View recent requests
tail -5 logs/pipeline.jsonl | jq .

# Average request duration
cat logs/pipeline.jsonl | jq -s 'map(.timing.duration_ms) | add/length'

# Find slowest pipeline stages
cat logs/pipeline.jsonl | jq '[.spans[]?] | group_by(.name) | map({name: .[0].name, avg_ms: (map(.timing.duration_ms) | add/length)}) | sort_by(.avg_ms) | reverse'

# Filter by platform
cat logs/pipeline.jsonl | jq 'select(.platform == "telegram")'

# Find errors
cat logs/pipeline.jsonl | jq 'select(.status == "error")'
```

Logs are automatically created in the `logs/` directory (gitignored).

## Setup

### Prerequisites

- Python 3.10+
- `uv` package manager
- Discord Bot Token and/or Telegram Bot Token
- Database: Supabase OR PostgreSQL
- Vector DB: Qdrant (cloud or self-hosted)
- LLM: OpenAI API OR local OpenAI-compatible server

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

3. Copy the environment template:
```bash
# For cloud/Supabase setup:
cp config/env.cloud.example .env

# For on-premise setup:
cp config/env.example .env
```

4. Edit `.env` with your configuration (see examples below)

5. Set up the database (see Database Setup section)

6. Run the bot:
```bash
python main.py
```

### Cloud Setup (Supabase + OpenAI)

```bash
# .env for cloud deployment
DB_PROVIDER=supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key

QDRANT_URL=https://your-cluster.qdrant.io:6333
QDRANT_API_KEY=your_qdrant_api_key

LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-openai-key
LLM_MODEL=gpt-4o-mini

EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

For Supabase, run migration scripts in the SQL editor:
- `migrations/001_create_tables.sql`
- `migrations/002_add_user_id_to_tasks.sql`
- `migrations/004_create_users_table.sql`

### On-Premise Setup (PostgreSQL + Local LLM)

```bash
# .env for on-premise deployment
DB_PROVIDER=postgres
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=m2bot
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DATABASE=m2bot

QDRANT_URL=http://localhost:6333

LLM_PROVIDER=local
LLM_BASE_URL=http://localhost:8000/v1
LLM_MODEL=deepseek-r1
LLM_API_KEY=not-needed

EMBEDDING_PROVIDER=local
EMBEDDING_BASE_URL=http://localhost:8001/v1
EMBEDDING_MODEL=bge-m3
EMBEDDING_API_KEY=not-needed

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

### Database Setup

#### Option A: Using Docker Compose (Recommended for On-Premise)

```bash
# Start PostgreSQL and Qdrant
docker-compose --profile onprem up -d postgres qdrant

# Run migrations
docker-compose --profile tools run --rm migrate
```

#### Option B: Manual PostgreSQL Setup

1. Install PostgreSQL 16+
2. Create database and user:
```sql
CREATE USER m2bot WITH PASSWORD 'your_password';
CREATE DATABASE m2bot OWNER m2bot;
```

3. Run Alembic migrations:
```bash
uv run alembic upgrade head
```

#### Option C: Using Supabase

Run the SQL migration files in the Supabase SQL editor (see Cloud Setup above).

### Docker Deployment

```bash
# Cloud services (Supabase + Qdrant Cloud)
docker-compose up -d bot

# Full on-premise stack
docker-compose --profile onprem up -d
```

## Pipeline Testing Framework

The project includes a comprehensive testing framework for evaluating and debugging individual pipeline stages. This is especially useful for:

- **Debugging issues** like embedding service problems or unexpected results
- **Experimenting with inputs** to understand how each stage behaves
- **Comparing outputs** across changes to detect regressions
- **Evaluating quality** of embeddings, search results, and LLM responses

### Quick Start

```bash
# List all available stages and fixtures
uv run python -m tests.pipeline.runner --list

# Run all tests for a stage
uv run python -m tests.pipeline.runner --stage embedding

# Run a specific test case
uv run python -m tests.pipeline.runner --stage filtering --case default_threshold

# Run with verbose output
uv run python -m tests.pipeline.runner --stage input_parsing --verbose
```

### Available Pipeline Stages

| Stage | Name | Description | External Dependencies |
|-------|------|-------------|----------------------|
| 1 | `input_parsing` | LLM extracts SearchNews parameters from user query | LLM |
| 3 | `embedding` | Generate embedding vectors from query text | Embedding API |
| 4 | `vector_search` | Query Qdrant with filters and retrieve results | Qdrant |
| 5 | `filtering` | Filter results by relevance score threshold | None |
| 6 | `summarization` | LLM generates narrative summary from articles | LLM |

### Test Fixtures

Test cases are defined in YAML files under `tests/pipeline/fixtures/`. Each fixture specifies inputs and expected outputs:

```yaml
# tests/pipeline/fixtures/stage3_embedding/sample_queries.yaml
stage: embedding_generation
description: "Test embedding generation with various query formats"
service: news

test_cases:
  - id: basic_single_topic
    name: "Basic single topic query"
    input:
      topics: ["ekonomi Indonesia"]
    expected:
      embedding_dimensions: 1024
      query_contains: "ekonomi Indonesia"

  - id: reference_comparison
    name: "Compare embedding against known article"
    input:
      topics: ["libur tahun baru"]
      reference_point_id: "00000417b77061987f6e3f1f121a937d"
    expected:
      min_similarity_to_reference: 0.60
```

### Output Formats

Tests generate two output formats for analysis:

**Human-readable logs** (`.log`):
```
================================================================================
PIPELINE STAGE TEST: Embedding
================================================================================
Run ID: 20260108_110523
Fixture: sample_queries.yaml

TEST CASE: basic_single_topic
  Status: PASS
  Duration: 156.23ms

  INPUT:
    topics: ["ekonomi Indonesia"]

  OUTPUT:
    embedding_dimensions: 1024
    generation_time_ms: 156.23

  ASSERTIONS:
    [PASS] embedding_dimensions == 1024
    [PASS] query_contains "ekonomi Indonesia"
```

**Machine-readable JSON** (`.json`) - sorted keys for easy `diff` comparison.

### Use Cases for Pipeline Testing

#### 1. Debugging Embedding Issues

If you notice poor search results, test the embedding stage in isolation:

```bash
# Test embedding generation
uv run python -m tests.pipeline.runner --stage embedding --verbose

# Check a specific query against a known good article
uv run python -m tests.pipeline.runner --stage embedding --case reference_comparison
```

#### 2. Evaluating Search Quality

Test how different filters affect search results:

```bash
# Run all vector search tests
uv run python -m tests.pipeline.runner --stage vector_search

# Check specific filter combination
uv run python -m tests.pipeline.runner --stage 4 --case entity_filter_person
```

#### 3. Tuning Score Thresholds

The filtering stage tests various score thresholds without external dependencies:

```bash
# Run all filtering tests (no external services needed)
uv run python -m tests.pipeline.runner --stage filtering
```

#### 4. Comparing Before/After Changes

```bash
# Run before making changes
uv run python -m tests.pipeline.runner --stage embedding

# Make your changes...

# Run again and compare
uv run python -m tests.pipeline.runner --stage embedding
diff tests/pipeline/outputs/BEFORE/stageembedding/*.json \
     tests/pipeline/outputs/AFTER/stageembedding/*.json
```

#### 5. Adding New Test Cases

Create a new YAML file or add cases to existing fixtures:

```yaml
# tests/pipeline/fixtures/stage3_embedding/my_debug_cases.yaml
stage: embedding_generation
description: "Debug cases for specific issues"
service: news

test_cases:
  - id: problematic_query
    name: "Query that was returning bad results"
    input:
      topics: ["specific problematic query"]
    expected:
      embedding_dimensions: 1024
```

Then run:
```bash
uv run python -m tests.pipeline.runner --stage embedding --fixture my_debug_cases.yaml
```

### Extending to Other Services

The framework is designed for extensibility. To add a new stage for another service:

```python
# tests/pipeline/stages/stage_new_feature.py
from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage

@register_stage
class NewFeatureStage(PipelineStage):
    stage_name = "new_feature"
    stage_number = 7
    service_name = "task"  # or "log", "balance", etc.

    def execute(self, input_data):
        # Your stage logic
        return {"result": ...}

    def validate(self, output, expected):
        # Your assertions
        return {
            "assertion_name": {
                "expected": expected.get("value"),
                "actual": output.get("value"),
                "pass": output.get("value") == expected.get("value")
            }
        }
```

## License

MIT
