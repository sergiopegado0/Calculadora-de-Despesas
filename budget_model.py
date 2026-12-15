from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
import json
from pathlib import Path


DEFAULT_CATEGORIES: tuple[str, ...] = (
    "Alimentação",
    "Transporte",
    "Lazer",
    "Moradia",
    "Saúde",
    "Educação",
    "Contas",
    "Outros",
)

CURRENCIES: tuple[str, ...] = ("R$", "Kz", "€", "$")


def parse_monetary_value(raw_value: str) -> float:
    """Parse a user-entered monetary string (supports '.' or ',' decimals)."""
    cleaned = raw_value.strip()
    for token in ("R$", "r$", "Kz", "kz", "KZ", "€", "$"):
        cleaned = cleaned.replace(token, "")
    cleaned = cleaned.strip()
    if not cleaned:
        raise ValueError("Informe um valor numérico.")

    # Handle Brazilian/European formatting such as 1.250,50 or 250,50
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")

    try:
        value = float(cleaned)
    except ValueError as exc:
        raise ValueError("Valor inválido. Use apenas números (ex: 150,50).") from exc

    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("Valor numérico inválido.")

    return round(value, 2)


def format_currency(value: float, symbol: str = "R$") -> str:
    """Format a float amount using Portuguese-style separators."""
    negative = value < 0
    abs_val = abs(value)
    formatted = f"{abs_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    prefix = f"-{symbol} " if negative else f"{symbol} "
    return f"{prefix}{formatted}"


@dataclass
class Expense:
    id: int
    description: str
    category: str
    amount: float
    created_at: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Expense:
        return cls(
            id=int(data["id"]),
            description=str(data["description"]),
            category=str(data["category"]),
            amount=round(float(data["amount"]), 2),
            created_at=str(data.get("created_at", "")),
        )


@dataclass(frozen=True)
class BudgetSummary:
    income: float
    total_spent: float
    remaining: float
    used_percentage: float
    over_budget: bool


class BudgetManager:
    """Manages monthly income, expenses, summaries, and JSON persistence."""

    def __init__(self, storage_path: Path | None = None) -> None:
        self.income: float = 0.0
        self.currency: str = "R$"
        self.expenses: list[Expense] = []
        self._next_id: int = 1
        self.storage_path: Path | None = storage_path
        if self.storage_path and self.storage_path.exists():
            self.load()

    def set_income(self, amount: float) -> None:
        if amount < 0:
            raise ValueError("A renda mensal não pode ser negativa.")
        self.income = round(amount, 2)
        self.save()

    def set_currency(self, symbol: str) -> None:
        if symbol not in CURRENCIES:
            raise ValueError(f"Moeda não suportada: {symbol}")
        self.currency = symbol
        self.save()

    def add_expense(self, description: str, category: str, amount: float) -> Expense:
        clean_category = category.strip() or "Outros"
        clean_description = description.strip() or clean_category
        if amount <= 0:
            raise ValueError("O valor do gasto deve ser maior que zero.")

        expense = Expense(
            id=self._next_id,
            description=clean_description,
            category=clean_category,
            amount=round(amount, 2),
            created_at=datetime.now().strftime("%d/%m %H:%M"),
        )
        self._next_id += 1
        self.expenses.append(expense)
        self.save()
        return expense

    def remove_expense(self, expense_id: int) -> bool:
        for index, expense in enumerate(self.expenses):
            if expense.id == expense_id:
                del self.expenses[index]
                self.save()
                return True
        return False

    def clear_expenses(self) -> None:
        self.expenses.clear()
        self.save()

    def get_summary(self) -> BudgetSummary:
        total_spent = round(sum(exp.amount for exp in self.expenses), 2)
        remaining = round(self.income - total_spent, 2)
        if self.income > 0:
            used_percentage = round((total_spent / self.income) * 100.0, 1)
        elif total_spent > 0:
            used_percentage = 100.0
        else:
            used_percentage = 0.0

        return BudgetSummary(
            income=self.income,
            total_spent=total_spent,
            remaining=remaining,
            used_percentage=used_percentage,
            over_budget=total_spent > self.income and (self.income > 0 or total_spent > 0),
        )

    def get_category_totals(self) -> list[tuple[str, float]]:
        totals: dict[str, float] = {}
        for exp in self.expenses:
            totals[exp.category] = round(totals.get(exp.category, 0.0) + exp.amount, 2)
        return sorted(totals.items(), key=lambda item: item[1], reverse=True)

    def save(self) -> None:
        if not self.storage_path:
            return
        payload = {
            "income": self.income,
            "currency": self.currency,
            "next_id": self._next_id,
            "expenses": [exp.to_dict() for exp in self.expenses],
        }
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.storage_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load(self) -> None:
        if not self.storage_path or not self.storage_path.exists():
            return
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        self.income = round(float(raw.get("income", 0.0)), 2)
        currency = raw.get("currency", "R$")
        self.currency = currency if currency in CURRENCIES else "R$"

        loaded_expenses: list[Expense] = []
        for item in raw.get("expenses", []):
            try:
                loaded_expenses.append(Expense.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue

        self.expenses = loaded_expenses
        max_id = max((exp.id for exp in self.expenses), default=0)
        self._next_id = max(int(raw.get("next_id", 1)), max_id + 1)
