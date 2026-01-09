"""News repository using external Qdrant collection."""
import logging
import time
from typing import List, Dict, Any, Literal, Optional
from datetime import datetime, timedelta
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, Range, MatchAny, MatchValue, MatchText
from langchain_openai import OpenAIEmbeddings
from httpx import TimeoutException, ConnectError
from config.settings import settings
from src.utils.pipeline_logger import span

logger = logging.getLogger(__name__)

# Relevance thresholds
MIN_RELEVANCE_SCORE = 0.6
HIGH_RELEVANCE_SCORE = 0.80

# Default limits
DEFAULT_LIMIT = 5
MAX_LIMIT = 15

# Timeout and retry configuration
QDRANT_TIMEOUT = 30  # seconds
MAX_RETRIES = 2
INITIAL_RETRY_DELAY = 1.0  # seconds


class NewsRepository:
    """Repository for searching news from external Qdrant collection."""
    
    def __init__(self):
        """Initialize the news service with external Qdrant client."""
        self._client = None
        self._embedding_model = None
    
    
    @property
    def client(self) -> QdrantClient:
        """Lazy-load the Qdrant client with timeout configuration."""
        if self._client is None:
            if settings.NEWS_QDRANT_API_KEY:
                self._client = QdrantClient(
                    url=settings.NEWS_QDRANT_URL,
                    api_key=settings.NEWS_QDRANT_API_KEY,
                    timeout=QDRANT_TIMEOUT,
                )
            else:
                self._client = QdrantClient(
                    url=settings.NEWS_QDRANT_URL,
                    timeout=QDRANT_TIMEOUT,
                )
        return self._client
    
    @property
    def embedding_model(self) -> OpenAIEmbeddings:
        """Get the embedding model for news search.
        
        Uses a dedicated embedding service that matches the model used
        to index the news collection (ebbge model).
        """
        if self._embedding_model is None:
            self._embedding_model = OpenAIEmbeddings(
                model=settings.NEWS_EMBEDDING_MODEL,
                base_url=settings.NEWS_EMBEDDING_BASE_URL,
                api_key=settings.NEWS_EMBEDDING_API_KEY,
                check_embedding_ctx_length=False,  # Skip tokenization for non-OpenAI services
            )
        return self._embedding_model
    
    
    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using the news-specific embedding model."""
        return self.embedding_model.embed_query(text)
    
    def _get_time_range(
        self,
        time_scope: Literal["today", "week", "custom"],
        days_back: Optional[int] = None
    ) -> tuple[float, float]:
        """Get Unix timestamp range for the given time scope.

        Note: The news Qdrant collection stores timestamps in local time (WIB/UTC+7),
        so we use local time here for consistent comparison.

        Args:
            time_scope: "today", "week", or "custom"
            days_back: Number of days to search back (used when time_scope="custom")

        Returns:
            Tuple of (start_timestamp, end_timestamp)
        """
        now = datetime.now()
        end_timestamp = now.timestamp()

        if time_scope == "today":
            # Start of today (midnight local time)
            start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
            start_timestamp = start_of_day.timestamp()
        elif time_scope == "custom" and days_back:
            # Custom range: clamp to 1-30 days
            days = max(1, min(30, days_back))
            start_time = now - timedelta(days=days)
            start_timestamp = start_time.timestamp()
        else:  # week
            # 7 days ago
            start_of_week = now - timedelta(days=7)
            start_timestamp = start_of_week.timestamp()

        return start_timestamp, end_timestamp

    def _build_entity_filter(self, entities: List[str]) -> List[FieldCondition]:
        """Build Qdrant filter conditions for entity matching.

        Uses MatchText for substring matching across ann_person, ann_organization,
        and ann_location fields. This allows partial matches like "tangerang selatan"
        to match "kota tangerang selatan" or "pemerintah kota tangerang selatan".

        Args:
            entities: List of person, organization, or location names to filter by

        Returns:
            List of FieldCondition for should clause (OR logic)
        """
        if not entities:
            return []

        # Build conditions for each entity across all relevant fields
        # Using MatchText for substring/full-text matching
        conditions = []
        for entity in entities:
            entity_lower = entity.lower().strip()
            # Search in person names
            conditions.append(
                FieldCondition(
                    key="metadata.ann_person",
                    match=MatchText(text=entity_lower),
                )
            )
            # Search in organization names
            conditions.append(
                FieldCondition(
                    key="metadata.ann_organization",
                    match=MatchText(text=entity_lower),
                )
            )
            # Search in location names (NEW: handles city/region names)
            conditions.append(
                FieldCondition(
                    key="metadata.ann_location",
                    match=MatchText(text=entity_lower),
                )
            )

        return conditions

    def _build_language_filter(self, language: str) -> Optional[FieldCondition]:
        """Build language filter condition.

        Args:
            language: Language code ("id", "en", or "all")

        Returns:
            FieldCondition for language filtering, or None if "all"
        """
        if language == "all":
            return None
        return FieldCondition(
            key="metadata.ann_lang",
            match=MatchValue(value=language),
        )
        

    def _query_with_retry(
        self,
        query_embedding: List[float],
        query_filter: Filter,
        fetch_limit: int,
    ) -> List[Any]:
        """Execute Qdrant query with retry logic for transient failures.

        Args:
            query_embedding: The query vector
            query_filter: Qdrant filter conditions
            fetch_limit: Maximum results to fetch

        Returns:
            List of query result points

        Raises:
            Exception: If all retries fail
        """
        delay = INITIAL_RETRY_DELAY
        last_error = None

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self.client.query_points(
                    collection_name=settings.NEWS_QDRANT_COLLECTION,
                    query=query_embedding,
                    query_filter=query_filter,
                    limit=fetch_limit,
                    with_payload=True,
                )
                return response.points
            except (TimeoutException, ConnectError) as e:
                last_error = e
                if attempt < MAX_RETRIES:
                    logger.warning(
                        f"Qdrant query failed on attempt {attempt + 1}/{MAX_RETRIES + 1}: {e}. "
                        f"Retrying in {delay}s..."
                    )
                    time.sleep(delay)
                    delay *= 2  # Exponential backoff
                else:
                    logger.error(
                        f"Qdrant query failed after {MAX_RETRIES + 1} attempts: {e}"
                    )
            except Exception as e:
                # For non-transient errors, don't retry
                logger.error(f"Qdrant query error (non-retryable): {e}")
                raise

        # All retries exhausted
        raise last_error or Exception("Qdrant query failed after all retries")

    def search_news(
        self,
        topics: List[str],
        time_scope: Literal["today", "week", "custom"] = "today",
        days_back: Optional[int] = None,
        entities: Optional[List[str]] = None,
        language: Literal["id", "en", "all"] = "id",
        limit: int = DEFAULT_LIMIT,
        min_score: float = MIN_RELEVANCE_SCORE,
    ) -> List[Dict[str, Any]]:
        """Search for news articles with multi-faceted filtering.

        Args:
            topics: List of topics to search for (combined into query)
            time_scope: Time range - "today", "week", or "custom"
            days_back: Number of days for custom time range
            entities: Optional list of person/org names to filter by
            language: Language filter - "id", "en", or "all"
            limit: Maximum number of results
            min_score: Minimum relevance score threshold

        Returns:
            List of news articles with metadata
        """
        # Track the entire search operation
        with span("news.search", "news") as search_span:
            # Build combined query from topics
            combined_query = " ".join(topics)
            query_text = f"Find a text passage that could answer below query:\n{combined_query}"

            # Track embedding generation
            with span("news.embedding", "news") as emb_span:
                query_embedding = self._generate_embedding(query_text)
                emb_span.set_attributes({
                    "query_length": len(query_text),
                    "embedding_model": settings.NEWS_EMBEDDING_MODEL,
                })

            # Get time range for filtering
            start_timestamp, end_timestamp = self._get_time_range(time_scope, days_back)

            # Build must conditions (AND logic)
            must_conditions = [
                FieldCondition(
                    key="metadata.timestamp",
                    range=Range(
                        gte=start_timestamp,
                        lte=end_timestamp,
                    ),
                ),
            ]

            # Add language filter if specified
            lang_filter = self._build_language_filter(language)
            if lang_filter:
                must_conditions.append(lang_filter)

            # Build entity filter (should/OR logic)
            should_conditions = self._build_entity_filter(entities) if entities else []

            # Construct Qdrant filter
            if should_conditions:
                # When entities specified: must match time+lang AND (person OR org)
                query_filter = Filter(
                    must=must_conditions,
                    should=should_conditions,
                )
            else:
                query_filter = Filter(must=must_conditions)

            # Search Qdrant using query_points with retry logic
            # Request more results than limit to account for score filtering
            fetch_limit = min(limit * 2, MAX_LIMIT * 2)

            # Track Qdrant query
            with span("news.qdrant_query", "news") as qdrant_span:
                results = self._query_with_retry(
                    query_embedding=query_embedding,
                    query_filter=query_filter,
                    fetch_limit=fetch_limit,
                )
                qdrant_span.set_attributes({
                    "collection": settings.NEWS_QDRANT_COLLECTION,
                    "fetch_limit": fetch_limit,
                    "raw_results": len(results),
                })

            # Track filtering stage
            with span("news.filtering", "news") as filter_span:
                # Parse results with score filtering
                news_articles = []
                filtered_count = 0
                scores = []

                for result in results:
                    scores.append(result.score)

                    # Skip low-relevance results
                    if result.score < min_score:
                        filtered_count += 1
                        continue

                    # Stop if we have enough articles
                    if len(news_articles) >= limit:
                        break

                    payload = result.payload
                    metadata = payload.get("metadata", {})

                    article = {
                        "id": metadata.get("id", ""),
                        "title": metadata.get("title", ""),
                        "link": metadata.get("link", ""),
                        "source": metadata.get("source", ""),
                        "author": metadata.get("author", ""),
                        "timestamp": metadata.get("timestamp"),
                        "created_at": metadata.get("created_at", ""),
                        "content": payload.get("page_content", ""),
                        "sentiment": metadata.get("ann_sentiment", "neutral"),
                        "sentiment_title": metadata.get("ann_sentiment_title", "neutral"),
                        "category": metadata.get("ann_content_category", ""),
                        "persons": metadata.get("ann_person", []),
                        "organizations": metadata.get("ann_organization", []),
                        "locations": metadata.get("ann_location", []),
                        "keywords": metadata.get("ann_keywords", []),
                        "statements": metadata.get("ann_statements", []),
                        "language": metadata.get("ann_lang", ""),
                        "images": metadata.get("images", []),
                        "score": result.score,
                    }
                    news_articles.append(article)

                # Calculate quality metrics
                avg_score = sum(scores) / len(scores) if scores else 0
                final_scores = [a["score"] for a in news_articles]
                negative_count = sum(1 for a in news_articles if a.get("sentiment") == "negative")

                filter_span.set_attributes({
                    "raw_count": len(results),
                    "filtered_out": filtered_count,
                    "final_count": len(news_articles),
                    "min_score_threshold": min_score,
                    "avg_raw_score": round(avg_score, 4),
                    "avg_final_score": round(sum(final_scores) / len(final_scores), 4) if final_scores else 0,
                    "score_range_min": round(min(final_scores), 4) if final_scores else 0,
                    "score_range_max": round(max(final_scores), 4) if final_scores else 0,
                    "negative_sentiment_count": negative_count,
                })

            # Set overall search span attributes
            search_span.set_attributes({
                "query": combined_query,
                "time_scope": time_scope,
                "days_back": days_back,
                "language": language,
                "entities": entities,
                "entity_count": len(entities) if entities else 0,
                "limit": limit,
                "final_count": len(news_articles),
            })

            return news_articles
    
    def format_news_for_display(self, articles: List[Dict[str, Any]]) -> str:
        """Format news articles for display in chat.
        
        Args:
            articles: List of news article dictionaries
            
        Returns:
            Formatted string for display
        """
        if not articles:
            return "Tidak ditemukan berita yang relevan."
        
        formatted_parts = []
        for i, article in enumerate(articles, 1):
            # Format timestamp
            timestamp = article.get("timestamp")
            if timestamp:
                dt = datetime.fromtimestamp(timestamp)
                date_str = dt.strftime("%d %b %Y, %H:%M")
            else:
                date_str = article.get("created_at", "Unknown date")
            
            # Build article summary
            part = f"**{i}. {article['title']}**\n"
            part += f"📰 {article['source']} | 📅 {date_str}\n"
            
            # Add sentiment indicator if negative
            if article.get("sentiment") == "negative":
                part += "⚠️ Sentimen: Negatif\n"
            
            # Add link
            if article.get("link"):
                part += f"🔗 {article['link']}\n"
            
            formatted_parts.append(part)
        
        return "\n".join(formatted_parts)
    
    def get_negative_sentiment_summary(self, articles: List[Dict[str, Any]]) -> str | None:
        """Check for negative sentiment articles and return summary.

        Args:
            articles: List of news articles

        Returns:
            Summary of negative sentiment if found, None otherwise
        """
        negative_articles = [a for a in articles if a.get("sentiment") == "negative"]

        if not negative_articles:
            return None

        titles = [a["title"] for a in negative_articles]
        return f"⚠️ **Peringatan Sentimen Negatif**: Ditemukan {len(negative_articles)} berita dengan sentimen negatif:\n" + "\n".join(f"- {t}" for t in titles)

    def extract_statements_for_entities(
        self,
        articles: List[Dict[str, Any]],
        target_entities: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Extract and filter statements from articles.

        Args:
            articles: List of news articles with 'statements' field
            target_entities: Optional list of entity names to filter statements by speaker

        Returns:
            List of statement dictionaries with source article info
        """
        all_statements = []
        normalized_targets = [e.lower() for e in (target_entities or [])]

        for article in articles:
            statements = article.get("statements", [])
            for stmt in statements:
                # Get speaker/influencer from statement
                influencer = stmt.get("influencer", "").lower()

                # If targets specified, filter by speaker
                if normalized_targets:
                    # Check if any target entity is mentioned in the speaker name
                    if not any(target in influencer for target in normalized_targets):
                        continue

                all_statements.append({
                    "speaker": stmt.get("influencer", "Unknown"),
                    "statement": stmt.get("opinion", "") or stmt.get("sentence", ""),
                    "sentiment": stmt.get("sentiment", "neutral"),
                    "target": stmt.get("target", ""),
                    "title": stmt.get("title", []),
                    "article_title": article.get("title", ""),
                    "article_source": article.get("source", ""),
                    "article_link": article.get("link", ""),
                    "article_date": article.get("created_at", ""),
                })

        return all_statements

