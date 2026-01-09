# News Service Pipeline Testing Framework

A modular testing framework for evaluating each stage of the news search pipeline independently.

## Pipeline Overview

The news search pipeline transforms a user query into a summarized news response through 6 stages:

```
User Query
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 1: Input Parsing                                         │
│  Extract SearchNews tool parameters from natural language       │
│  Input: user_message → Output: topics, entities, time_scope     │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 2: Filter Configuration                                  │
│  Compare different metadata filter strategies                   │
│  Tests: baseline vs language vs entity vs combined filters      │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 3: Embedding Generation                                  │
│  Convert query text to vector embedding                         │
│  Input: topics → Output: 1024-dim embedding vector              │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 4: Vector Search                                         │
│  Query Qdrant with filters and retrieve raw results             │
│  Filters: time_range, language, entities (OR logic)             │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 5: Result Filtering                                      │
│  Filter results by relevance score threshold                    │
│  Default min_score: 0.6, High relevance: 0.80+                  │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 6: Summarization                                         │
│  Generate narrative summary from filtered articles              │
│  Input: articles + query → Output: Indonesian news summary      │
└─────────────────────────────────────────────────────────────────┘
    │
    ▼
Chat Response
```

## Stage Details

### Stage 1: Input Parsing
**File:** `stages/stage1_input_parsing.py`

Extracts search parameters from user queries using LLM tool calling.

**Inputs:**
- `user_message`: Natural language query

**Outputs:**
- `topics`: List of search topics
- `entities`: Person/organization/location names
- `time_scope`: "today", "week", or "custom"
- `language`: "id" or "en"
- `extract_statements`: Whether to extract quotes

**Test focus:** Query understanding, parameter extraction accuracy

---

### Stage 2: Filter Configuration
**File:** `stages/stage2_filter_config.py`

Compares different Qdrant metadata filter configurations to measure effectiveness.

**Purpose:** Answer questions like:
- Does adding entity filters improve relevance?
- How does language filtering affect result quality?
- What's the tradeoff between filter strictness and result count?

**Configurations tested:**
- `baseline`: Time filter only (no metadata filters)
- `language`: Time + language filter
- `entities`: Time + entity filter
- `combined`: Time + language + entity filters

**Inputs:**
- `topics`: Search topics
- `time_scope`, `days_back`: Time range
- `language`: Language code
- `entities`: Entity names to filter by
- `configurations`: Which configs to compare

**Outputs:**
- `results_by_config`: Results for each configuration
- `comparison`: Metrics comparing configs (counts, scores, overlap)

**Test focus:** Filter effectiveness, A/B comparison

---

### Stage 3: Embedding Generation
**File:** `stages/stage3_embedding.py`

Converts query text to vector embedding using the news embedding service.

**Inputs:**
- `topics`: Topics to combine into query

**Outputs:**
- `embedding_dimensions`: Vector size (typically 1024)
- `embedding_hash`: SHA256 hash for reproducibility
- `generation_time_ms`: Performance metric
- `reference_similarity`: Cosine similarity to reference point (if provided)

**Test focus:** Embedding consistency, dimensionality

---

### Stage 4: Vector Search
**File:** `stages/stage4_vector_search.py`

Queries Qdrant with metadata filters and retrieves raw results.

**Metadata filters:**
- **Time range:** Unix timestamps (gte/lte on `metadata.timestamp`)
- **Language:** Exact match on `metadata.ann_lang`
- **Entities:** Substring match (MatchText) on:
  - `metadata.ann_person`
  - `metadata.ann_organization`
  - `metadata.ann_location`

**Filter logic:**
- Time and language use AND (must conditions)
- Entity filters use OR (should conditions)

**Inputs:**
- `topics` or `query_embedding`: Query vector
- `time_scope`, `days_back`: Time range
- `language`: "id", "en", or "all"
- `entities`: Entity filters
- `limit`: Max results

**Outputs:**
- `raw_results`: Results with scores and metadata
- `filters_applied`: Summary of applied filters
- `score_range`: Min/max/avg scores

**Test focus:** Filter correctness, result quality, query performance

---

### Stage 5: Result Filtering
**File:** `stages/stage5_filtering.py`

Filters raw Qdrant results by relevance score threshold.

**Thresholds:**
- Default minimum: 0.60
- High relevance: 0.80+
- Medium relevance: 0.65-0.80
- Low relevance: 0.60-0.65

**Inputs:**
- `raw_results`: Results from stage 4
- `min_score`: Minimum threshold (default 0.6)
- `limit`: Maximum results

**Outputs:**
- `filtered_results`: Passing results
- `score_distribution`: Counts by relevance tier
- `filtered_count`: How many filtered out

**Test focus:** Score threshold behavior, result quality

---

### Stage 6: Summarization
**File:** `stages/stage6_summarization.py`

Generates narrative summary from filtered articles using LLM.

**Inputs:**
- `articles`: Filtered news articles
- `original_query`: User's original question
- `topics`: Search topics
- `time_scope`: Time scope label

**Outputs:**
- `summary`: Generated narrative in Indonesian
- `has_sources`: Whether sources mentioned
- `mentions_query_topic`: Addresses the query
- `word_count`, `char_count`: Length metrics

**Test focus:** Summary quality, topic coverage

---

## Usage

### List all stages and fixtures

```bash
uv run python -m tests.pipeline.runner --list
```

### Run all tests for a stage

```bash
# By name
uv run python -m tests.pipeline.runner --stage filter_config

# By number
uv run python -m tests.pipeline.runner --stage 2
```

### Run specific fixture file

```bash
uv run python -m tests.pipeline.runner --stage filter_config -f filter_comparison.yaml
```

### Run specific test case

```bash
uv run python -m tests.pipeline.runner --stage 2 --case language_filter_effectiveness
```

### Output formats

```bash
# Human-readable logs (default)
uv run python -m tests.pipeline.runner --stage 2 --output log

# Machine-readable JSON
uv run python -m tests.pipeline.runner --stage 2 --output json

# Both formats
uv run python -m tests.pipeline.runner --stage 2 --output both
```

### Verbose mode

```bash
uv run python -m tests.pipeline.runner --stage 2 --verbose
```

---

## Fixture Format

All fixtures use YAML format:

```yaml
stage: stage_name
description: "What's being tested"
service: news
settings: {}  # Optional overrides

test_cases:
  - id: unique_test_id
    name: "Human-readable description"
    input:
      param1: value1
      param2: value2
    expected:
      assertion1: expected_value
      assertion2: expected_value
    tags: ["optional", "tags"]
```

---

## Directory Structure

```
tests/pipeline/
├── README.md                    # This file
├── base.py                      # PipelineStage base class
├── registry.py                  # Stage registration
├── runner.py                    # CLI test runner
├── output_formatter.py          # Result formatting
├── fixtures/
│   ├── stage1_input_parsing/
│   │   └── query_extraction.yaml
│   ├── stage2_filter_config/
│   │   └── filter_comparison.yaml
│   ├── stage3_embedding/
│   │   └── sample_queries.yaml
│   ├── stage4_vector_search/
│   │   ├── filter_combinations.yaml
│   │   └── filter_effectiveness.yaml
│   ├── stage5_filtering/
│   │   └── score_thresholds.yaml
│   └── stage6_summarization/
│       └── article_sets.yaml
├── stages/
│   ├── helpers.py               # Shared utilities
│   ├── stage1_input_parsing.py
│   ├── stage2_filter_config.py
│   ├── stage3_embedding.py
│   ├── stage4_vector_search.py
│   ├── stage5_filtering.py
│   └── stage6_summarization.py
└── outputs/                     # Test output files
    └── YYYYMMDD_HHMMSS/
```

---

## Qdrant Metadata Fields

The news collection uses these metadata fields for filtering:

| Field | Type | Description | Filter Type |
|-------|------|-------------|-------------|
| `metadata.timestamp` | float | Unix timestamp | Range (gte/lte) |
| `metadata.ann_lang` | string | Language code ("id", "en") | MatchValue (exact) |
| `metadata.ann_person` | string | Person names | MatchText (substring) |
| `metadata.ann_organization` | string | Organization names | MatchText (substring) |
| `metadata.ann_location` | string | Location names | MatchText (substring) |
| `metadata.ann_sentiment` | string | Sentiment label | - |
| `metadata.ann_content_category` | string | Content category | - |
| `metadata.title` | string | Article title | - |
| `metadata.source` | string | News source | - |

---

## Adding New Test Cases

1. **Identify the stage** you want to test
2. **Create or edit a fixture file** in `fixtures/stage{N}_{name}/`
3. **Define test cases** with:
   - Unique `id`
   - Clear `name`
   - Appropriate `input` parameters
   - Measurable `expected` assertions
4. **Run the tests** to verify

### Example: Testing Entity Filter Effectiveness

```yaml
- id: entity_filter_person
  name: "Entity filter finds person-related news"
  input:
    topics: ["kebijakan ekonomi"]
    time_scope: "week"
    language: "id"
    entities: ["Jokowi"]
    limit: 10
    configurations: ["all"]
  expected:
    min_configurations: 4
    entity_filter_has_matches: true
```

---

## Extending the Framework

### Adding a new stage

1. Create `stages/stage{N}_{name}.py`
2. Extend `PipelineStage` base class
3. Implement `execute()` and `validate()` methods
4. Add `@register_stage` decorator
5. Import in `registry.py`
6. Create fixture directory and test cases

### Adding new assertions

1. Add the assertion logic in the stage's `validate()` method
2. Return a dict with `expected`, `actual`, and `pass` keys
3. Document the assertion in fixture files
