"""LLM summarization stage testing.

Stage 6: Generate summarized news response from articles.

This stage:
- Takes formatted articles and query context as input
- Uses LLM to generate a narrative summary
- Validates response structure and content
- Tests various summarization scenarios
"""

import asyncio
from typing import Any, Dict, List, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from src.clients.llm.llm_factory import get_llm
from src.utils.response_utils import strip_thinking_tokens
from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage


# Simplified prompt for testing
TEST_SUMMARIZATION_PROMPT = """Kamu adalah asisten yang membantu merangkum berita. Berdasarkan artikel-artikel berita yang diberikan, buatlah ringkasan naratif dalam Bahasa Indonesia.

**Pertanyaan Asli Pengguna**: {original_query}

**Topik Pencarian**: {topics_str}
**Rentang Waktu**: {time_scope_label}

**Artikel Berita ({article_count} ditemukan)**:
{articles_context}

**Instruksi**:
1. Baca ulang pertanyaan asli pengguna dan pastikan kamu menjawab semua aspek yang ditanyakan
2. Buat ringkasan naratif 2-3 paragraf yang informatif
3. Sebutkan sumber-sumber berita
4. Berikan penilaian cakupan di akhir

**Format Output**:
📰 **Ringkasan Berita** ({time_scope_label})

[Ringkasan naratif]

📌 **Sumber**:
[Daftar sumber]
"""


@register_stage
class SummarizationStage(PipelineStage):
    """Test stage for LLM summarization.

    Input format:
        articles: List[Dict] - List of article dictionaries with title, content, source, etc.
        original_query: str - The user's original question
        topics: List[str] - Search topics
        time_scope: str - Time scope label (e.g., "Hari Ini", "Minggu Ini")

    Output format:
        summary: str - The generated summary
        has_sources: bool - Whether sources are mentioned
        word_count: int - Approximate word count
        mentions_query_topic: bool - Whether the summary addresses the query
        response_time_ms: float - Time to generate response
    """

    stage_name = "summarization"
    stage_number = 6
    service_name = "news"

    def __init__(self, settings: Optional[Dict[str, Any]] = None):
        super().__init__(settings)
        self._llm = None

    @property
    def llm(self):
        """Lazy-load LLM."""
        if self._llm is None:
            self._llm = get_llm()
        return self._llm

    def _format_articles_for_context(self, articles: List[Dict[str, Any]]) -> str:
        """Format articles for LLM context."""
        parts = []
        for i, article in enumerate(articles, 1):
            content = article.get("content", "")
            if len(content) > 1500:
                content = content[:1500] + "..."

            part = f"""
---
**Artikel {i}**: {article.get('title', 'Tanpa Judul')}
- Sumber: {article.get('source', 'Unknown')}
- Tanggal: {article.get('date', 'Unknown')}

{content}
---"""
            parts.append(part)
        return "\n".join(parts)

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary from articles."""
        import time

        articles = input_data.get("articles", [])
        original_query = input_data.get("original_query", "")
        topics = input_data.get("topics", [])
        time_scope = input_data.get("time_scope", "Hari Ini")

        # Format articles
        articles_context = self._format_articles_for_context(articles)
        topics_str = ", ".join(topics)

        # Build prompt
        prompt = TEST_SUMMARIZATION_PROMPT.format(
            original_query=original_query,
            topics_str=topics_str,
            time_scope_label=time_scope,
            article_count=len(articles),
            articles_context=articles_context,
        )

        messages = [
            SystemMessage(content="Kamu adalah asisten berita yang merangkum artikel dalam Bahasa Indonesia dengan gaya naratif yang informatif."),
            HumanMessage(content=prompt),
        ]

        # Invoke LLM
        start = time.time()

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        response = loop.run_until_complete(self.llm.ainvoke(messages))
        response_time_ms = (time.time() - start) * 1000

        # Process response
        summary = strip_thinking_tokens(response.content)

        # Analyze response
        summary_lower = summary.lower()

        # Check for source mentions
        has_sources = any(
            indicator in summary_lower
            for indicator in ["sumber", "📌", "source", "dari", "menurut"]
        )

        # Check if query topic is addressed
        mentions_query_topic = any(
            topic.lower() in summary_lower
            for topic in topics
        ) if topics else True

        # Word count (approximate)
        word_count = len(summary.split())

        # Check response structure
        has_emoji_header = "📰" in summary
        has_narrative = len(summary) > 200

        output = {
            "summary": summary,
            "has_sources": has_sources,
            "mentions_query_topic": mentions_query_topic,
            "word_count": word_count,
            "response_time_ms": round(response_time_ms, 2),
            "has_emoji_header": has_emoji_header,
            "has_narrative": has_narrative,
            "char_count": len(summary),
        }

        return output

    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate summarization output."""
        assertions = {}

        # Check summary is not empty
        if "has_summary" in expected:
            has_summary = len(output.get("summary", "")) > 50
            assertions["has_summary"] = {
                "expected": expected["has_summary"],
                "actual": has_summary,
                "pass": has_summary == expected["has_summary"],
            }

        # Check sources are mentioned
        if "has_sources" in expected:
            assertions["has_sources"] = {
                "expected": expected["has_sources"],
                "actual": output.get("has_sources"),
                "pass": output.get("has_sources") == expected["has_sources"],
            }

        # Check query topic is addressed
        if "mentions_query_topic" in expected:
            assertions["mentions_query_topic"] = {
                "expected": expected["mentions_query_topic"],
                "actual": output.get("mentions_query_topic"),
                "pass": output.get("mentions_query_topic") == expected["mentions_query_topic"],
            }

        # Check minimum word count
        if "min_word_count" in expected:
            word_count = output.get("word_count", 0)
            assertions["min_word_count"] = {
                "expected": f">= {expected['min_word_count']}",
                "actual": word_count,
                "pass": word_count >= expected["min_word_count"],
            }

        # Check maximum word count (to ensure conciseness)
        if "max_word_count" in expected:
            word_count = output.get("word_count", 0)
            assertions["max_word_count"] = {
                "expected": f"<= {expected['max_word_count']}",
                "actual": word_count,
                "pass": word_count <= expected["max_word_count"],
            }

        # Check response time
        if "max_response_time_ms" in expected:
            response_time = output.get("response_time_ms", float("inf"))
            assertions["max_response_time_ms"] = {
                "expected": f"<= {expected['max_response_time_ms']}ms",
                "actual": f"{response_time}ms",
                "pass": response_time <= expected["max_response_time_ms"],
            }

        # Check has narrative structure
        if "has_narrative" in expected:
            assertions["has_narrative"] = {
                "expected": expected["has_narrative"],
                "actual": output.get("has_narrative"),
                "pass": output.get("has_narrative") == expected["has_narrative"],
            }

        # Check summary contains specific text
        if "summary_contains" in expected:
            summary = output.get("summary", "").lower()
            expected_text = expected["summary_contains"].lower()
            assertions["summary_contains"] = {
                "expected": f"contains '{expected['summary_contains']}'",
                "actual": f"...{summary[:100]}...",
                "pass": expected_text in summary,
            }

        # Check Indonesian language (basic check for common words)
        if "is_indonesian" in expected and expected["is_indonesian"]:
            summary = output.get("summary", "").lower()
            indo_indicators = ["yang", "dan", "untuk", "dengan", "dari", "ini", "adalah", "pada"]
            has_indo = sum(1 for word in indo_indicators if word in summary) >= 3
            assertions["is_indonesian"] = {
                "expected": "Indonesian language",
                "actual": "appears Indonesian" if has_indo else "may not be Indonesian",
                "pass": has_indo,
            }

        return assertions
