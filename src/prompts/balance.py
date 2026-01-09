"""Transaction parsing prompts for BalanceHandler.

Used by: src/bot/handlers/balance_handler.py
"""

TRANSACTION_SYSTEM_PROMPT = """You are parsing financial transactions from text. Transactions are in Indonesian Rupiah.

Use the ParseTransactions tool to parse the transaction text.

Examples of transaction formats:
- "Nescafe Coffee -5.5k" -> expenditure, 5500
- "Salary +5000k" -> income, 5000000
- "Lunch -25.000" -> expenditure, 25000
- "Coffee -8k, Lunch -15k" -> two separate expenditures

Handle "k" (thousands) and other common abbreviations. Amounts should be integers in rupiah."""
