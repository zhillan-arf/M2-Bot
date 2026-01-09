"""News search and summarization orchestrator."""
from typing import List, Literal, Optional, Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.clients.llm.llm_factory import get_llm
from src.prompts.news import NEWS_SUMMARIZATION_PROMPT, NEWS_SYSTEM_MESSAGE
from src.repositories.news_repository import NewsRepository, DEFAULT_LIMIT, MAX_LIMIT
from src.utils.response_utils import strip_thinking_tokens
from src.utils.pipeline_logger import span
from config.settings import settings


class NewsOrchestrator:
    """Orchestrator for searching and summarizing news."""

    def __init__(self):
        self.llm = get_llm()
        self.news_repository = NewsRepository()

    def _calculate_limit(self, topics: List[str], entities: Optional[List[str]]) -> int:
        """Calculate appropriate result limit based on query complexity.

        Args:
            topics: List of search topics
            entities: Optional list of entity filters

        Returns:
            Calculated limit (between DEFAULT_LIMIT and MAX_LIMIT)
        """
        base_limit = DEFAULT_LIMIT

        # Add 2 articles per additional topic beyond the first
        topic_bonus = max(0, (len(topics) - 1) * 2)

        # Add 3 articles if entity filtering is used
        entity_bonus = 3 if entities else 0

        return min(base_limit + topic_bonus + entity_bonus, MAX_LIMIT)

    def _get_time_label(
        self,
        time_scope: Literal["today", "week", "custom"],
        days_back: Optional[int] = None
    ) -> str:
        """Get human-readable time label.

        Args:
            time_scope: Time scope type
            days_back: Number of days for custom scope

        Returns:
            Human-readable time label in Indonesian
        """
        if time_scope == "today":
            return "Hari Ini"
        elif time_scope == "custom" and days_back:
            return f"{days_back} Hari Terakhir"
        else:
            return "Minggu Ini"

    def _format_articles_for_context(
        self,
        articles: List[Dict[str, Any]],
        max_content_length: int = 2000
    ) -> str:
        """Format articles as context for the LLM.

        Args:
            articles: List of article dictionaries
            max_content_length: Maximum content length per article

        Returns:
            Formatted string for LLM context
        """
        parts = []

        # Adjust truncation based on article count
        if len(articles) > 7:
            max_content_length = 1500
        elif len(articles) > 10:
            max_content_length = 1000

        for i, article in enumerate(articles, 1):
            content = article.get("content", "")
            if len(content) > max_content_length:
                content = content[:max_content_length] + "..."

            # Include relevance score indicator
            score = article.get("score", 0)
            score_indicator = "🎯" if score >= 0.80 else "📰" if score >= 0.70 else "📄"

            part = f"""
---
{score_indicator} **Artikel {i}** (skor: {score:.2f}): {article.get('title', 'Tanpa Judul')}
- Sumber: {article.get('source', 'Unknown')}
- Tanggal: {article.get('created_at', 'Unknown')}
- Bahasa: {article.get('language', 'id').upper()}
- Sentimen: {article.get('sentiment', 'neutral')}
- Kategori: {article.get('category', 'Tidak dikategorikan')}
- Tokoh: {', '.join(article.get('persons', [])) or 'Tidak disebutkan'}
- Organisasi: {', '.join(article.get('organizations', [])) or 'Tidak disebutkan'}
- Link: {article.get('link', '')}

Konten:
{content}
---"""
            parts.append(part)

        return "\n".join(parts)

    def _format_statements(self, statements: List[Dict[str, Any]]) -> str:
        """Format extracted statements for display in prompt.

        Args:
            statements: List of statement dictionaries

        Returns:
            Formatted string for statements section
        """
        if not statements:
            return ""

        parts = ["**Kutipan Langsung yang Ditemukan**:"]
        for i, stmt in enumerate(statements[:10], 1):  # Limit to 10 statements
            speaker = stmt.get("speaker", "Unknown")
            statement = stmt.get("statement", "")
            source = stmt.get("article_source", "")
            sentiment = stmt.get("sentiment", "neutral")

            # Sentiment indicator
            sentiment_icon = "⚠️" if sentiment == "negative" else "✅" if sentiment == "positive" else "💬"

            # Speaker title if available
            titles = stmt.get("title", [])
            title_str = f" ({', '.join(titles)})" if titles else ""

            parts.append(f'{i}. {sentiment_icon} **{speaker}{title_str}**: "{statement}"\n   — {source}')

        return "\n".join(parts)

    async def search_and_summarize(
        self,
        topics: List[str],
        time_scope: Literal["today", "week", "custom"] = "today",
        days_back: Optional[int] = None,
        entities: Optional[List[str]] = None,
        language: Literal["id", "en", "all"] = "id",
        extract_statements: bool = False,
        original_query: str = "",
    ) -> str:
        """Search for news and generate a summarized response.

        Args:
            topics: List of topics to search for
            time_scope: "today", "week", or "custom"
            days_back: Number of days for custom time range
            entities: Optional list of person/org names to filter by
            language: Language filter - "id", "en", or "all"
            extract_statements: Whether to extract and display direct quotes
            original_query: The user's original question for context

        Returns:
            Summarized news response in Indonesian
        """
        # Track the entire orchestration
        with span("news.orchestration", "news") as orch_span:
            # Calculate dynamic limit based on query complexity
            limit = self._calculate_limit(topics, entities)

            orch_span.set_attributes({
                "topics": topics,
                "topic_count": len(topics),
                "entities": entities,
                "entity_count": len(entities) if entities else 0,
                "time_scope": time_scope,
                "days_back": days_back,
                "language": language,
                "extract_statements": extract_statements,
                "calculated_limit": limit,
            })

            # Search for news with all filters (news_service has its own spans)
            articles = self.news_repository.search_news(
                topics=topics,
                time_scope=time_scope,
                days_back=days_back,
                entities=entities,
                language=language,
                limit=limit,
            )

            # Handle no results
            if not articles:
                time_label = self._get_time_label(time_scope, days_back)
                topics_str = ", ".join(topics)
                entities_str = f" tentang {', '.join(entities)}" if entities else ""
                orch_span.set_attributes({"result": "no_articles_found"})
                return (
                    f"Maaf, tidak ditemukan berita yang relevan tentang **{topics_str}**{entities_str} "
                    f"untuk {time_label}. Coba perluas rentang waktu atau gunakan kata kunci yang berbeda."
                )

            # Format articles for context
            articles_context = self._format_articles_for_context(articles)

            # Extract statements if requested
            statements_section = ""
            if extract_statements:
                statements = self.news_repository.extract_statements_for_entities(articles, entities)
                statements_section = self._format_statements(statements)

            # Check for negative sentiment
            negative_sentiment = self.news_repository.get_negative_sentiment_summary(articles)

            # Prepare prompt parameters
            time_scope_label = self._get_time_label(time_scope, days_back)
            topics_str = ", ".join(topics)
            entities_str = ", ".join(entities) if entities else "Tidak ada filter entitas"

            if negative_sentiment:
                sentiment_instruction = "Jika ada berita dengan sentimen negatif, sebutkan secara khusus setelah ringkasan utama"
                sentiment_section = negative_sentiment
            else:
                sentiment_instruction = "Tidak perlu menyebutkan sentimen karena tidak ada yang negatif"
                sentiment_section = ""

            # Use original query or fall back to topics
            query_for_prompt = original_query or f"Berita tentang {topics_str}"

            # Generate summary using LLM
            prompt = NEWS_SUMMARIZATION_PROMPT.format(
                original_query=query_for_prompt,
                topics_str=topics_str,
                entities_str=entities_str,
                time_scope_label=time_scope_label,
                article_count=len(articles),
                articles_context=articles_context,
                statements_section=statements_section,
                sentiment_instruction=sentiment_instruction,
                sentiment_section=sentiment_section,
            )

            messages = [
                SystemMessage(content=NEWS_SYSTEM_MESSAGE),
                HumanMessage(content=prompt),
            ]

            # Track LLM summarization call
            with span("news.summarization", "news") as sum_span:
                response = await self.llm.ainvoke(messages)
                result = strip_thinking_tokens(response.content)

                sum_span.set_attributes({
                    "llm_provider": settings.LLM_PROVIDER,
                    "llm_model": settings.LLM_MODEL,
                    "prompt_name": "NEWS_SUMMARIZATION_PROMPT",
                    "article_count": len(articles),
                    "response_length": len(result),
                })

            orch_span.set_attributes({
                "article_count": len(articles),
                "response_length": len(result),
            })

            return result
