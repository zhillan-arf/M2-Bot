"""Handler for transaction parsing via tool calling.

This handler is platform-agnostic and works with both Discord and Telegram.
"""
import re
from typing import Dict, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm_with_tools
from src.llm.tools import ParseTransactions, Transaction
from src.services.balance_service import BalanceService
from src.utils.date_utils import extract_date_from_balance_start, format_date, get_today


TRANSACTION_SYSTEM_PROMPT = """You are parsing financial transactions from text. Transactions are in Indonesian Rupiah.

Use the ParseTransactions tool to parse the transaction text.

Examples of transaction formats:
- "Nescafe Coffee -5.5k" → expenditure, 5500
- "Salary +5000k" → income, 5000000
- "Lunch -25.000" → expenditure, 25000
- "Coffee -8k, Lunch -15k" → two separate expenditures

Handle "k" (thousands) and other common abbreviations. Amounts should be integers in rupiah."""


class BalanceHandler:
    """Handler for transaction/balance management using LLM tool calling.
    
    Platform-agnostic: works with both Discord and Telegram.
    """
    
    def __init__(self):
        self.balance_service = BalanceService()
        self.llm = get_llm_with_tools([ParseTransactions])
        self.active_balances: Dict[str, Dict] = {}  # user_id -> {date, transactions}
    
    async def handle_message(self, content: str, user_id: str) -> Optional[str]:
        """Handle a balance/transaction message.
        
        Args:
            content: The message text
            user_id: The unified user ID
            
        Returns:
            Response message or None
        """
        content = content.strip()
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
            
            # Parse all transactions in one LLM call with tool calling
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
            
            response_msg = f"✅ Balance summary for {format_date(balance_data['date'])}:\n"
            response_msg += f"📈 Income: Rp {summary['income']:,}\n"
            response_msg += f"📉 Expenditure: Rp {summary['expenditure']:,}\n"
            response_msg += f"💰 Net Balance: Rp {summary['net_balance']:,}\n"
            response_msg += f"📊 Transactions: {summary['transaction_count']}"
            
            return response_msg
        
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
        """Parse multiple transactions from text using LLM tool calling."""
        messages = [
            SystemMessage(content=TRANSACTION_SYSTEM_PROMPT),
            HumanMessage(content=f"Parse these transactions:\n{text}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        
        # Check for tool calls
        if hasattr(response, 'tool_calls') and response.tool_calls:
            transactions = []
            for tool_call in response.tool_calls:
                if tool_call["name"] == "ParseTransactions":
                    # The tool receives the raw text; we parse it here
                    # Since the LLM called the tool, we use manual parsing as the execution
                    transactions_text = tool_call["args"].get("transactions_text", text)
                    parsed = self._manual_parse_transactions(transactions_text)
                    transactions.extend(parsed)
            
            if transactions:
                return transactions
        
        # Fallback: try to parse manually for common patterns
        return self._manual_parse_transactions(text)
    
    def _manual_parse_transactions(self, text: str) -> List[Dict]:
        """Manual parsing for transactions - used as tool execution."""
        transactions = []
        
        # Split by newlines and commas to get individual transaction strings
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
