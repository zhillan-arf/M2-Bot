"""Balance repository for managing financial transactions."""
from datetime import date
from typing import List, Dict, Any
from src.clients.database.db_factory import get_db_client
from src.clients.database.models import Transaction
from src.utils.nanoid import generate_id
from src.utils.date_utils import format_date


class BalanceRepository:
    """Repository for managing financial transactions."""
    
    def __init__(self):
        self.db = get_db_client()
    
    def create_transaction(
        self,
        transaction_date: date,
        description: str,
        transaction_type: str,
        amount: int,
    ) -> Transaction:
        """Create a new transaction."""
        transaction_id = generate_id()
        
        transaction = Transaction(
            id=transaction_id,
            date_created=transaction_date,
            description=description,
            type=transaction_type,
            amount=amount,
        )
        
        self.db.table("transactions").insert({
            "id": transaction_id,
            "date_created": format_date(transaction_date),
            "description": description,
            "type": transaction_type,
            "amount": amount,
        }).execute()
        
        return transaction
    
    def get_transactions_by_date(self, target_date: date) -> List[Transaction]:
        """Get all transactions for a specific date."""
        result = (
            self.db.table("transactions")
            .select("*")
            .eq("date_created", format_date(target_date))
            .execute()
        )
        
        transactions = []
        for data in result.data:
            transactions.append(Transaction(
                id=data["id"],
                date_created=date.fromisoformat(data["date_created"]),
                description=data["description"],
                type=data["type"],
                amount=data["amount"],
            ))
        
        return transactions
    
    def calculate_daily_balance(self, target_date: date) -> Dict[str, Any]:
        """Calculate daily income, expenditure, and net balance."""
        transactions = self.get_transactions_by_date(target_date)
        
        total_income = sum(t.amount for t in transactions if t.type == "income")
        total_expenditure = sum(t.amount for t in transactions if t.type == "expenditure")
        net_balance = total_income - total_expenditure
        
        return {
            "date": target_date,
            "income": total_income,
            "expenditure": total_expenditure,
            "net_balance": net_balance,
            "transaction_count": len(transactions),
        }

