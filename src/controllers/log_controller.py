"""Controller for log parsing and observation extraction.

This controller is platform-agnostic and works with both Discord and Telegram.
"""
from typing import Dict, Optional
from src.orchestrators.log_orchestrator import LogOrchestrator
from src.repositories.log_repository import LogRepository
from src.utils.date_utils import extract_date_from_log_start, format_date, get_today


class LogController:
    """Controller for log parsing and observation extraction.

    Platform-agnostic: works with both Discord and Telegram.
    """
    
    def __init__(self):
        self.log_orchestrator = LogOrchestrator()
        self.log_repository = LogRepository()
        self.active_logs: Dict[str, Dict] = {}  # user_id -> {date, content}
    
    async def handle_message(self, content: str, user_id: str) -> Optional[str]:
        """Handle a log message.
        
        Args:
            content: The message text
            user_id: The unified user ID
            
        Returns:
            Response message or None
        """
        content = content.strip()
        content_upper = content.upper()
        
        # Check for LOG-START or LOGS-START anywhere in the message
        has_log_start = "LOG-START" in content_upper or "LOGS-START" in content_upper
        # Check for END-LOG or END-LOGS anywhere in the message
        has_end_log = "END-LOG" in content_upper or "END-LOGS" in content_upper
        
        # Handle LOG-START
        if has_log_start:
            log_date = extract_date_from_log_start(content)
            if not log_date:
                log_date = get_today()
            
            self.active_logs[user_id] = {
                "date": log_date,
                "content": "",
            }
        
        # Append log content if there's an active log session
        if user_id in self.active_logs:
            # Extract log content from the message (remove LOG-START and END-LOG lines)
            log_content = self._extract_log_content(content)
            
            if log_content.strip():
                if self.active_logs[user_id]["content"]:
                    self.active_logs[user_id]["content"] += "\n\n" + log_content
                else:
                    self.active_logs[user_id]["content"] = log_content
        
        # Handle END-LOG
        if has_end_log:
            if user_id not in self.active_logs:
                return "⚠️ No active log session found. Start with LOG-START YYYY-MM-DD"
            
            log_data = self.active_logs[user_id]
            log_content = log_data["content"].strip()
            
            if not log_content:
                del self.active_logs[user_id]
                return "⚠️ Log is empty. Nothing to save."
            
            # Store log
            log = self.log_repository.create_log(log_data["date"], log_content)
            
            # Extract observations (async)
            observations = await self.log_orchestrator.extract_observations(log_content, log_data["date"])
            
            del self.active_logs[user_id]
            
            obs_count = len(observations)
            return f"✅ Log saved for {format_date(log_data['date'])}. Extracted {obs_count} observation(s)."
        
        # Silent acknowledgment for log content messages
        return None
    
    def _extract_log_content(self, content: str) -> str:
        """Extract log content from message, removing LOG-START and END-LOG lines."""
        lines = []
        
        # Split by newlines
        content_lines = content.split('\n')
        
        for line in content_lines:
            line_upper = line.upper().strip()
            # Skip lines containing LOG-START/LOGS-START or END-LOG/END-LOGS
            if ("LOG-START" in line_upper or "LOGS-START" in line_upper or
                "END-LOG" in line_upper or "END-LOGS" in line_upper):
                continue
            
            # Keep the line as-is
            if line.strip():
                lines.append(line.strip())
        
        # Return the cleaned content as a single string
        return '\n'.join(lines)

