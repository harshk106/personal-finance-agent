"""Rule-based categorisation. Deterministic, and always correctable by the user."""

import re
from dataclasses import dataclass

FEES_CATEGORY = "Fees & Charges"
CARD_PAYMENT_CATEGORY = "Credit Card Payment"
INVESTMENTS_CATEGORY = "Investments"
SALARY_CATEGORY = "Salary"


@dataclass(frozen=True)
class Rule:
    category: str
    kind: str  # EXPENSE, INCOME or TRANSFER
    keywords: tuple[str, ...]


# Order matters: the first matching rule wins.
RULES = (
    Rule("Credit Card Payment", "TRANSFER",
         ("credit card payment", "creditcard payment", "cc payment", "cred club")),
    Rule("Own Account Transfer", "TRANSFER", ("self transfer", "own account", "to self")),
    Rule("Investments", "TRANSFER", ("sip", "mutual fund", "zerodha", "groww", "ppf", "nps")),
    Rule("Salary", "INCOME", ("salary", "payroll")),
    Rule("Interest", "INCOME", ("interest", "int pd")),
    Rule("Groceries", "EXPENSE",
         ("bigbasket", "blinkit", "zepto", "dmart", "instamart", "grocery", "supermarket",
          "kirana")),
    Rule("Entertainment", "EXPENSE",
         ("netflix", "spotify", "hotstar", "bookmyshow", "pvr", "prime video", "amazon prime")),
    Rule("Food & Dining", "EXPENSE",
         ("swiggy", "zomato", "restaurant", "cafe", "dominos", "pizza", "tea", "mcdonalds",
          "starbucks")),
    Rule("Transport", "EXPENSE",
         ("uber", "ola", "rapido", "metro", "petrol", "fuel", "hpcl", "fastag")),
    Rule("Travel", "EXPENSE",
         ("irctc", "makemytrip", "indigo", "air india", "goibibo", "hotel", "oyo")),
    Rule("Shopping", "EXPENSE", ("amazon", "flipkart", "myntra", "ajio", "meesho")),
    Rule("Bills & Utilities", "EXPENSE",
         ("electricity", "airtel", "jio", "broadband", "recharge", "water bill", "gas bill",
          "bescom")),
    Rule("Rent", "EXPENSE", ("rent",)),
    Rule("Health", "EXPENSE", ("pharmacy", "apollo", "hospital", "clinic", "medplus", "1mg")),
    Rule("Education", "EXPENSE", ("school", "college", "tuition", "udemy", "coursera")),
    Rule("Cash Withdrawal", "EXPENSE", ("atm", "cash withdrawal")),
    Rule(FEES_CATEGORY, "EXPENSE", ("charge", "charges", "fee", "fees", "gst", "penalty")),
)  # fmt: skip

_PATTERNS = [
    (rule, re.compile(rf"(?<![a-z0-9])(?:{'|'.join(map(re.escape, rule.keywords))})(?![a-z])"))
    for rule in RULES
]
_REFUND = re.compile(r"(?<![a-z])(refund|reversal|reversed|cashback)(?![a-z])")


@dataclass(frozen=True)
class Classification:
    transaction_type: str
    category: str | None


def _match(description: str, kind: str) -> str | None:
    return next(
        (r.category for r, p in _PATTERNS if r.kind == kind and p.search(description)), None
    )


def classify(description: str, direction: str, account_type: str) -> Classification:
    text = description.lower()
    transfer = _match(text, "TRANSFER")
    expense = _match(text, "EXPENSE")

    if direction == "CREDIT":
        if _REFUND.search(text):
            return Classification("REFUND", expense)
        if transfer:
            return Classification("TRANSFER", transfer)
        if account_type == "CREDIT_CARD":
            # Money arriving on a card is either the bill being paid or a purchase returned.
            if "payment" in text:
                return Classification("TRANSFER", "Credit Card Payment")
            return Classification("REFUND", expense)
        return Classification("INCOME", _match(text, "INCOME"))

    if transfer:
        return Classification("TRANSFER", transfer)
    return Classification("FEE" if expense == FEES_CATEGORY else "EXPENSE", expense)
