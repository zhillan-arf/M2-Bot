"""Handler for the 'balances' channel - transaction parsing."""
from typing import Dict, List, Optional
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
        content_upper = content.upper()
        
        # Check for BALANCE-START or BALANCES-START anywhere in the message
        has_balance_start = "BALANCE-START" in content_upper or "BALANCES-START" in content_upper
        # Check for END-BALANCE or END-BALANCES anywhere in the message
        has_end_balance = "END-BALANCE" in content_upper or "END-BALANCES" in content_upper
        
        # Handle BALANCE-START
        if has_balance_start:
            balance_date = extract_date_from_balance_start(content)
            if not balance_date:
                balance_date = get_today()
            
            self.active_balances[user_id] = {
                "date": balance_date,
                "transactions": [],
            }
        
        # Parse transactions if there's an active balance session
        if user_id in self.active_balances:
            # Extract transaction content from the message (remove BALANCE-START and END-BALANCE lines)
            transaction_content = self._extract_transaction_content(content)
            
            # Parse all transactions in one LLM call
            if transaction_content.strip():
                transactions = await self._parse_transactions(transaction_content)
                if transactions:
                    self.active_balances[user_id]["transactions"].extend(transactions)
        
        # Handle END-BALANCE
        if has_end_balance:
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
        
        # Silent acknowledgment for transaction-only messages
        return None
    
    def _extract_transaction_content(self, content: str) -> str:
        """Extract transaction content from message, removing BALANCE-START and END-BALANCE lines."""
        lines = []
        
        # Split by newlines
        content_lines = content.split('\n')
        
        for line in content_lines:
            line_upper = line.upper().strip()
            # Skip lines containing BALANCE-START/BALANCES-START or END-BALANCE/END-BALANCES
            if ("BALANCE-START" in line_upper or "BALANCES-START" in line_upper or 
                "END-BALANCE" in line_upper or "END-BALANCES" in line_upper):
                continue
            
            # Keep the line as-is (LLM will handle comma-separated transactions)
            if line.strip():
                lines.append(line.strip())
        
        # Return the cleaned content as a single string
        return '\n'.join(lines)
    
    async def _parse_transactions(self, text: str) -> List[Dict]:
        """Parse multiple transactions from text using LLM in a single call."""
        messages = [
            SystemMessage(content=TRANSACTION_PARSING_PROMPT),
            HumanMessage(content=f"Parse these transactions:\n{text}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        # Parse JSON response using utility function
        transactions = extract_json_from_response(content)
        
        if transactions:
            if isinstance(transactions, list):
                # Validate that all items are dicts with required fields
                valid_transactions = []
                for txn in transactions:
                    if isinstance(txn, dict) and all(key in txn for key in ["description", "type", "amount"]):
                        valid_transactions.append(txn)
                if valid_transactions:
                    return valid_transactions
            elif isinstance(transactions, dict):
                # Single transaction returned as dict
                if all(key in transactions for key in ["description", "type", "amount"]):
                    return [transactions]
        
        # Fallback: try to parse manually for common patterns
        return self._manual_parse_transactions(text)
    
    def _manual_parse_transactions(self, text: str) -> List[Dict]:
        """Manual fallback parsing for multiple transactions."""
        import re
        
        transactions = []
        
        # Split by newlines and commas to get individual transaction strings
        # First split by newlines, then by commas
        lines = text.split('\n')
        transaction_strings = []
        for line in lines:
            if ',' in line:
                # Split by comma
                parts = [p.strip() for p in line.split(',') if p.strip()]
                transaction_strings.extend(parts)
            else:
                if line.strip():
                    transaction_strings.append(line.strip())
        
        # Parse each transaction string
        for txn_str in transaction_strings:
            # Pattern: "Description -amount" or "Description +amount"
            match = re.match(r'(.+?)\s+([+-])([\d.,]+)k?', txn_str, re.IGNORECASE)
            if match:
                description = match.group(1).strip()
                sign = match.group(2)
                amount_str = match.group(3).replace(",", "").replace(".", "")
                
                try:
                    amount = int(amount_str)
                    if "k" in txn_str.lower():
                        amount *= 1000
                    
                    transaction_type = "income" if sign == "+" else "expenditure"
                    transactions.append({
                        "description": description,
                        "type": transaction_type,
                        "amount": amount,
                    })
                except ValueError:
                    pass
        
        return transactions

