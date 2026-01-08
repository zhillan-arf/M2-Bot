"""RAG debug logger for tracking retrieved contexts and similarity scores."""
import logging
import os
from pathlib import Path
from typing import List, Dict, Any

# Create logs directory if it doesn't exist
logs_dir = Path(__file__).parent.parent.parent / "logs"
logs_dir.mkdir(exist_ok=True)

# Create dedicated RAG logger
rag_logger = logging.getLogger("rag_debug")
rag_logger.setLevel(logging.DEBUG)

# Prevent propagation to root logger to avoid duplicate logs
rag_logger.propagate = False

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)
console_format = logging.Formatter("%(message)s")
console_handler.setFormatter(console_format)

# File handler
file_handler = logging.FileHandler(logs_dir / "rag_debug.log", encoding="utf-8")
file_handler.setLevel(logging.DEBUG)
file_format = logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
file_handler.setFormatter(file_format)

# Add handlers (only if not already added)
if not rag_logger.handlers:
    rag_logger.addHandler(console_handler)
    rag_logger.addHandler(file_handler)


def log_observation_search(query: str, results: List[Dict[str, Any]]) -> None:
    """Log observation search query and results with scores."""
    lines = [
        "",
        "[RAG] Observation Search",
        f"  Query: \"{query}\"",
        "  Results:",
    ]
    
    if not results:
        lines.append("    (no results)")
    else:
        for i, obs in enumerate(results, 1):
            score = obs.get("score", 0)
            obs_type = obs.get("type", "unknown")
            name = obs.get("name", "unnamed")
            description = obs.get("description", "")
            # Truncate description for readability
            desc_preview = description[:80] + "..." if len(description) > 80 else description
            desc_preview = desc_preview.replace("\n", " ")
            lines.append(f"    {i}. [{score:.2f}] {obs_type}: {name} - {desc_preview}")
    
    rag_logger.info("\n".join(lines))


def log_task_search(query: str, results: List[Dict[str, Any]]) -> None:
    """Log task similarity search query and results with scores."""
    lines = [
        "",
        "[RAG] Task Search",
        f"  Query: \"{query}\"",
        "  Results:",
    ]
    
    if not results:
        lines.append("    (no results)")
    else:
        for i, result in enumerate(results, 1):
            score = result.get("score", 0)
            task = result.get("task")
            if task:
                description = task.description[:60] + "..." if len(task.description) > 60 else task.description
                status = task.status
                lines.append(f"    {i}. [{score:.2f}] {description} - status: {status}")
            else:
                lines.append(f"    {i}. [{score:.2f}] (task data unavailable)")
    
    rag_logger.info("\n".join(lines))


def log_news_search(
    query: str,
    time_scope: str,
    results: List[Dict[str, Any]],
    search_time_ms: float = 0,
    entities: List[str] = None,
    language: str = "id",
    days_back: int = None,
    filtered_count: int = 0,
    raw_results: List[Dict[str, Any]] = None,
    min_score: float = 0.65,
) -> None:
    """Log news search query and results with quality evaluation metrics.

    Args:
        query: The combined search query (from topics)
        time_scope: Time range ("today", "week", or "custom")
        results: List of news article dictionaries (after filtering)
        search_time_ms: Time taken for the search in milliseconds
        entities: List of entity filters applied (persons/orgs/locs)
        language: Language filter applied
        days_back: Custom days back (when time_scope="custom")
        filtered_count: Number of results filtered out due to low score
        raw_results: List of raw results from Qdrant before score filtering
        min_score: Minimum relevance score threshold used
    """
    # Build time label
    if time_scope == "custom" and days_back:
        time_label = f"custom ({days_back} days)"
    else:
        time_label = time_scope

    lines = [
        "",
        "=" * 60,
        "[RAG] News Search",
        f"  Query: \"{query}\"",
        f"  Time Scope: {time_label}",
        f"  Language: {language}",
        f"  Entity Filters: {', '.join(entities) if entities else 'None'}",
        f"  Min Score: {min_score:.2f}",
        f"  Search Time: {search_time_ms:.0f}ms",
        f"  Raw Retrieved: {len(raw_results) if raw_results else 0}",
        f"  After Filtering: {len(results)} (filtered out: {filtered_count})",
        "-" * 60,
    ]

    # Show RAW retrieved results first (before score filtering)
    if raw_results:
        lines.append("  RAW RETRIEVED (before score filter):")
        for i, item in enumerate(raw_results[:15], 1):  # Show up to 15
            score = item.get("score", 0)
            title = item.get("title", "No Title")
            if len(title) > 55:
                title = title[:52] + "..."
            # Mark if it passed or failed the score threshold
            status = "✓" if score >= min_score else "✗"
            lines.append(f"    {i}. [{score:.4f}] {status} {title}")
        lines.append("-" * 60)

    if not results:
        lines.append("  FINAL RESULTS: (no results after filtering)")
    else:
        # Quality metrics
        scores = [r.get("score", 0) for r in results]
        avg_score = sum(scores) / len(scores) if scores else 0
        sentiments = [r.get("sentiment", "neutral") for r in results]
        negative_count = sentiments.count("negative")
        
        lines.append(f"  Quality Metrics:")
        lines.append(f"    Avg Score: {avg_score:.4f}")
        lines.append(f"    Score Range: {min(scores):.4f} - {max(scores):.4f}")
        lines.append(f"    Negative Sentiment: {negative_count}/{len(results)}")
        lines.append("-" * 60)
        lines.append("  FINAL RESULTS (after score filter):")
        
        for i, article in enumerate(results, 1):
            score = article.get("score", 0)
            title = article.get("title", "No Title")
            # Truncate title for readability
            if len(title) > 60:
                title = title[:57] + "..."
            source = article.get("source", "Unknown")
            sentiment = article.get("sentiment", "neutral")
            date = article.get("created_at", "Unknown date")
            
            # Sentiment indicator
            sent_icon = "⚠️" if sentiment == "negative" else "✓" if sentiment == "positive" else "○"
            
            lines.append(f"    {i}. [{score:.4f}] {sent_icon} {title}")
            lines.append(f"       Source: {source} | Date: {date}")
            
            # Show key entities if available
            persons = article.get("persons", [])
            orgs = article.get("organizations", [])
            locs = article.get("locations", [])
            lang = article.get("language", "")
            statements = article.get("statements", [])

            if persons or orgs or locs:
                entity_parts = []
                if persons:
                    entity_parts.append(f"Persons: {', '.join(persons[:3])}")
                if orgs:
                    entity_parts.append(f"Orgs: {', '.join(orgs[:3])}")
                if locs:
                    entity_parts.append(f"Locs: {', '.join(locs[:3])}")
                lines.append(f"       Entities: {' | '.join(entity_parts)}")

            # Show language and statement count
            meta_parts = []
            if lang:
                meta_parts.append(f"Lang: {lang.upper()}")
            if statements:
                meta_parts.append(f"Statements: {len(statements)}")
            if meta_parts:
                lines.append(f"       Meta: {' | '.join(meta_parts)}")

    lines.append("=" * 60)
    rag_logger.info("\n".join(lines))
