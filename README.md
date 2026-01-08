# M2 Multi-Platform Assistant Bot

A comprehensive bot for managing tasks, daily logs, financial transactions, and news search. **Works across Discord and Telegram** with unified user accounts and shared data.

## Features

### Multi-Platform Support
- **Discord** - Channel-based interaction (chats, logs, balances)
- **Telegram** - Command-based interaction (/chat, /log, /balance)
- **Unified Identity** - Link accounts to sync data across platforms
- **Cross-Platform Reminders** - Get reminders on both platforms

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

### News Search & Summarization
- Search Indonesian news articles from external Qdrant collection (~29M articles)
- Multi-faceted filtering by topics, entities, time scope, and language
- Extract direct statements/quotes from news articles
- LLM-powered summarization with coverage assessment
- Sentiment analysis and source attribution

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
│   │   ├── llm_factory.py  # OpenAI / local LLM provider
│   │   ├── prompts.py
│   │   └── tools.py        # Pydantic tool definitions
│   ├── database/         # Database abstraction layer
│   │   ├── db_factory.py   # Supabase / PostgreSQL provider
│   │   ├── db_interface.py # Protocol definitions
│   │   ├── supabase_client.py
│   │   └── postgres_client.py
│   ├── vector/           # Vector DB integration
│   │   ├── qdrant_client.py
│   │   └── embeddings.py   # OpenAI / local embedding provider
│   ├── agents/           # AI agents for processing
│   │   ├── task_agent.py
│   │   ├── query_agent.py
│   │   ├── log_agent.py
│   │   └── news_agent.py
│   ├── services/         # Business logic services
│   │   ├── user_service.py  # Cross-platform identity
│   │   ├── task_service.py
│   │   ├── log_service.py
│   │   ├── balance_service.py
│   │   ├── news_service.py
│   │   └── reminder_service.py
│   └── utils/            # Utility functions
│       ├── llm_logger.py   # LLM debug logging
│       └── rag_logger.py   # RAG/search debug logging
├── tests/
│   └── pipeline/         # Pipeline testing framework
│       ├── runner.py       # CLI test runner
│       ├── base.py         # PipelineStage base class
│       ├── stages/         # Stage implementations
│       └── fixtures/       # YAML test cases
├── config/               # Configuration and env examples
│   ├── settings.py
│   ├── env.example       # On-premise config template
│   └── env.cloud.example # Cloud config template
├── migrations/           # Database migrations
│   ├── alembic/          # Alembic migrations (for PostgreSQL)
│   └── *.sql             # Raw SQL (for Supabase)
├── logs/                 # Debug logs (gitignored)
├── docker-compose.yml    # Container orchestration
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

## Debug Logging

The bot includes comprehensive debug logging for troubleshooting:

- **LLM operations**: `logs/llm_debug.log` - Tool calls, extractions, responses
- **RAG/Search operations**: `logs/rag_debug.log` - Search queries, results, quality metrics

Logs are automatically created in the `logs/` directory (gitignored).

## License

MIT
