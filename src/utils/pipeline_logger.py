"""Unified pipeline logger for tracking latency and quality across all services.

This module provides structured JSON logging for tracing requests through the pipeline.
It uses contextvars for automatic context propagation across async calls.

Output: logs/pipeline.jsonl (one JSON object per line)
"""
import json
import uuid
import time
import logging
from contextvars import ContextVar
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Any

# Create logs directory if it doesn't exist
logs_dir = Path(__file__).parent.parent.parent / "logs"
logs_dir.mkdir(exist_ok=True)

# Context variable for request tracking across async calls
_current_request: ContextVar[Optional["RequestContext"]] = ContextVar("current_request", default=None)
_current_span: ContextVar[Optional["SpanContext"]] = ContextVar("current_span", default=None)

# Content truncation limit
CONTENT_TRUNCATE_LENGTH = 200

# File logger for pipeline logs
_pipeline_log_path = logs_dir / "pipeline.jsonl"


def _truncate(text: str, max_length: int = CONTENT_TRUNCATE_LENGTH) -> str:
    """Truncate text to max length with ellipsis."""
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


def _now_iso() -> str:
    """Get current time as ISO8601 string with timezone."""
    return datetime.now(timezone.utc).astimezone().isoformat()


def _generate_id() -> str:
    """Generate a short unique ID."""
    return uuid.uuid4().hex[:12]


@dataclass
class SpanContext:
    """Context for a single pipeline span (operation)."""
    span_id: str
    name: str
    service: str
    parent_span_id: Optional[str] = None
    start_time: float = field(default_factory=time.time)
    start_iso: str = field(default_factory=_now_iso)
    end_time: Optional[float] = None
    end_iso: Optional[str] = None
    duration_ms: Optional[float] = None
    status: str = "success"
    error: Optional[str] = None
    attributes: dict = field(default_factory=dict)

    def set_attributes(self, attrs: dict) -> None:
        """Add attributes to the span."""
        self.attributes.update(attrs)

    def set_error(self, error: str) -> None:
        """Set span status to error with message."""
        self.status = "error"
        self.error = error

    def finish(self, status: str = None, error: str = None) -> None:
        """Finish the span and calculate duration."""
        self.end_time = time.time()
        self.end_iso = _now_iso()
        self.duration_ms = round((self.end_time - self.start_time) * 1000, 2)
        if status:
            self.status = status
        if error:
            self.error = error
            self.status = "error"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            "span_id": self.span_id,
            "name": self.name,
            "service": self.service,
            "timing": {
                "start": self.start_iso,
                "end": self.end_iso,
                "duration_ms": self.duration_ms,
            },
            "status": self.status,
        }
        if self.parent_span_id:
            result["parent_span_id"] = self.parent_span_id
        if self.error:
            result["error"] = self.error
        if self.attributes:
            result["attributes"] = self.attributes
        return result


@dataclass
class RequestContext:
    """Context for a full request lifecycle."""
    request_id: str
    platform: str
    user: dict
    message: dict
    start_time: float = field(default_factory=time.time)
    start_iso: str = field(default_factory=_now_iso)
    end_time: Optional[float] = None
    end_iso: Optional[str] = None
    duration_ms: Optional[float] = None
    status: str = "success"
    error: Optional[str] = None
    response: Optional[dict] = None
    spans: list = field(default_factory=list)

    def add_span(self, span: SpanContext) -> None:
        """Add a completed span to the request."""
        self.spans.append(span)

    def finish(self, response: str = None, status: str = None, error: str = None) -> None:
        """Finish the request and calculate duration."""
        self.end_time = time.time()
        self.end_iso = _now_iso()
        self.duration_ms = round((self.end_time - self.start_time) * 1000, 2)
        if response is not None:
            self.response = {
                "content": _truncate(response),
                "length": len(response) if response else 0,
            }
        if status:
            self.status = status
        if error:
            self.error = error
            self.status = "error"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            "request_id": self.request_id,
            "timestamp": self.start_iso,
            "platform": self.platform,
            "user": self.user,
            "message": {
                "id": self.message.get("id"),
                "content": _truncate(self.message.get("content", "")),
                "mode": self.message.get("mode"),
            },
            "timing": {
                "start": self.start_iso,
                "end": self.end_iso,
                "duration_ms": self.duration_ms,
            },
            "status": self.status,
        }
        if self.response:
            result["response"] = self.response
        if self.error:
            result["error"] = self.error
        if self.spans:
            result["spans"] = [s.to_dict() for s in self.spans]
        return result


def start_request(
    platform: str,
    user: dict,
    message: dict,
) -> RequestContext:
    """Start tracking a new request.

    Args:
        platform: "telegram" or "discord"
        user: {"platform_id": "...", "unified_id": "..."}
        message: {"id": "...", "content": "...", "mode": "CHAT|LOG|BALANCE"}

    Returns:
        RequestContext that should be passed to end_request()
    """
    ctx = RequestContext(
        request_id=_generate_id(),
        platform=platform,
        user=user,
        message=message,
    )
    _current_request.set(ctx)
    return ctx


def end_request(
    ctx: RequestContext,
    response: str = None,
    status: str = "success",
    error: str = None,
) -> None:
    """End tracking a request and write to log file.

    Args:
        ctx: The RequestContext from start_request()
        response: The response text sent to user (will be truncated)
        status: "success" or "error"
        error: Error message if status is error
    """
    ctx.finish(response=response, status=status, error=error)

    # Write to JSON Lines file
    try:
        with open(_pipeline_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(ctx.to_dict(), ensure_ascii=False) + "\n")
    except Exception as e:
        logging.getLogger(__name__).error(f"Failed to write pipeline log: {e}")

    # Clear context
    _current_request.set(None)
    _current_span.set(None)


@contextmanager
def span(name: str, service: str, attributes: dict = None):
    """Context manager for tracking a pipeline span.

    Args:
        name: Span name (e.g., "news.embedding", "chat.llm_tool_selection")
        service: Service name (e.g., "news", "chat", "log")
        attributes: Optional initial attributes

    Yields:
        SpanContext that can be used to add attributes or set error

    Example:
        with span("news.embedding", "news") as s:
            embedding = generate_embedding(query)
            s.set_attributes({"query_length": len(query)})
    """
    request_ctx = _current_request.get()
    parent_span = _current_span.get()

    span_ctx = SpanContext(
        span_id=_generate_id(),
        name=name,
        service=service,
        parent_span_id=parent_span.span_id if parent_span else None,
        attributes=attributes or {},
    )

    # Set as current span for child spans
    token = _current_span.set(span_ctx)

    try:
        yield span_ctx
        span_ctx.finish()
    except Exception as e:
        span_ctx.finish(error=str(e))
        raise
    finally:
        # Restore parent span
        _current_span.reset(token)

        # Add to request context if we have one
        if request_ctx:
            request_ctx.add_span(span_ctx)


def get_current_request() -> Optional[RequestContext]:
    """Get the current request context (if any)."""
    return _current_request.get()


def get_current_span() -> Optional[SpanContext]:
    """Get the current span context (if any)."""
    return _current_span.get()


def log_span(
    name: str,
    service: str,
    duration_ms: float,
    attributes: dict = None,
    status: str = "success",
    error: str = None,
) -> None:
    """Log a span without using context manager (for sync code or external timing).

    Args:
        name: Span name
        service: Service name
        duration_ms: Pre-calculated duration in milliseconds
        attributes: Span attributes
        status: "success" or "error"
        error: Error message if any
    """
    request_ctx = _current_request.get()
    parent_span = _current_span.get()

    now = _now_iso()
    span_ctx = SpanContext(
        span_id=_generate_id(),
        name=name,
        service=service,
        parent_span_id=parent_span.span_id if parent_span else None,
        start_iso=now,
        end_iso=now,
        duration_ms=duration_ms,
        status=status,
        error=error,
        attributes=attributes or {},
    )

    if request_ctx:
        request_ctx.add_span(span_ctx)
