"""Handler for the 'logs' channel - log parsing and observation extraction."""
from typing import Dict, Optional
from src.agents.log_agent import LogAgent
from src.services.log_service import LogService
from src.utils.date_utils import extract_date_from_log_start, format_date, get_today


class LogHandler:
    """Handler for the logs channel."""
    
    def __init__(self):
        self.log_agent = LogAgent()
        self.log_service = LogService()
        self.active_logs: Dict[str, Dict] = {}  # user_id -> {date, content}
    
    async def handle_message(self, message, user_id: str) -> Optional[str]:
        """Handle a message in the logs channel."""
        content = message.content.strip()
        
        # Check for LOG-START
        if content.upper().startswith("LOG-START"):
            log_date = extract_date_from_log_start(content)
            if not log_date:
                log_date = get_today()
            
            self.active_logs[user_id] = {
                "date": log_date,
                "content": "",
            }
            return f"📝 Started logging for {format_date(log_date)}"
        
        # Check for END-LOG
        if content.upper() == "END-LOG":
            if user_id not in self.active_logs:
                return "⚠️ No active log session found. Start with LOG-START YYYY-MM-DD"
            
            log_data = self.active_logs[user_id]
            log_content = log_data["content"].strip()
            
            if not log_content:
                del self.active_logs[user_id]
                return "⚠️ Log is empty. Nothing to save."
            
            # Store log
            log = self.log_service.create_log(log_data["date"], log_content)
            
            # Extract observations (async)
            observations = await self.log_agent.extract_observations(log_content, log_data["date"])
            
            del self.active_logs[user_id]
            
            obs_count = len(observations)
            return f"✅ Log saved for {format_date(log_data['date'])}. Extracted {obs_count} observation(s)."
        
        # Append to active log
        if user_id in self.active_logs:
            if self.active_logs[user_id]["content"]:
                self.active_logs[user_id]["content"] += "\n\n" + content
            else:
                self.active_logs[user_id]["content"] = content
            return None  # Silent acknowledgment
        
        return None

