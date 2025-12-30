"""Handler for the 'balances' channel - transaction parsing."""
from typing import Dict, Optional, List
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm
from src.llm.prompts import TRANSACTION_PARSING_PROMPT
from src.services.balance_service import BalanceService
from src.utils.date_utils import extract_date_from_balance_start, format_date, get_today
from src.utils.llm_utils import extract_json_from_response


class BalanceHandler:
    """Handler for the balances channel."""
    
    def __init__(self):
        self.balance_service = BalanceService()
        self.llm = get_llm()
        self.active_balances: Dict[str, Dict] = {}  # user_id -> {date, transactions}
    
    async def handle_message(self, message, user_id: str) -> Optional[str]:
        """Handle a message in the balances channel."""
        content = message.content.strip()
        
        # Check for BALANCE-START
        if content.upper().startswith("BALANCE-START"):
            balance_date = extract_date_from_balance_start(content)
            if not balance_date:
                balance_date = get_today()
            
            self.active_balances[user_id] = {
                "date": balance_date,
                "transactions": [],
            }
            return f"💰 Started balance tracking for {format_date(balance_date)}"
        
        # Check for END-BALANCE
        if content.upper() == "END-BALANCE":
            if user_id not in self.active_balances:
                return "⚠️ No active balance session found. Start with BALANCE-START YYYY-MM-DD"
            
            balance_data = self.active_balances[user_id]
            
            # Store all transactions
            for transaction in balance_data["transactions"]:
                self.balance_service.create_transaction(
                    transaction_date=balance_data["date"],
                    description=transaction["description"],
                    transaction_type=transaction["type"],
                    amount=transaction["amount"],
                )
            
            # Calculate and return summary
            summary = self.balance_service.calculate_daily_balance(balance_data["date"])
            
            del self.active_balances[user_id]
            
            message = f"✅ Balance summary for {format_date(balance_data['date'])}:\n"
            message += f"📈 Income: Rp {summary['income']:,}\n"
            message += f"📉 Expenditure: Rp {summary['expenditure']:,}\n"
            message += f"💰 Net Balance: Rp {summary['net_balance']:,}\n"
            message += f"📊 Transactions: {summary['transaction_count']}"
            
            return message
        
        # Parse transaction
        if user_id in self.active_balances:
            transaction = await self._parse_transaction(content)
            if transaction:
                self.active_balances[user_id]["transactions"].append(transaction)
            return None  # Silent acknowledgment
        
        return None
    
    async def _parse_transaction(self, text: str) -> Optional[Dict]:
        """Parse a transaction line using LLM."""
        messages = [
            SystemMessage(content=TRANSACTION_PARSING_PROMPT),
            HumanMessage(content=f"Parse this transaction: {text}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        # Parse JSON response using utility function
        transactions = extract_json_from_response(content)
        
        if transactions:
            if isinstance(transactions, list) and len(transactions) > 0:
                return transactions[0]
            elif isinstance(transactions, dict):
                return transactions
        
        # Fallback: try to parse manually for common patterns
        return self._manual_parse_transaction(text)
    
    def _manual_parse_transaction(self, text: str) -> Optional[Dict]:
        """Manual fallback parsing for transactions."""
        import re
        
        # Pattern: "Description -amount" or "Description +amount"
        match = re.match(r'(.+?)\s+([+-])([\d.,]+)k?', text, re.IGNORECASE)
        if match:
            description = match.group(1).strip()
            sign = match.group(2)
            amount_str = match.group(3).replace(",", "").replace(".", "")
            
            try:
                amount = int(amount_str)
                if "k" in text.lower():
                    amount *= 1000
                
                transaction_type = "income" if sign == "+" else "expenditure"
                return {
                    "description": description,
                    "type": transaction_type,
                    "amount": amount,
                }
            except ValueError:
                pass
        
        return None

