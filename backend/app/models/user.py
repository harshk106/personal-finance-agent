from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric, Text, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UuidPrimaryKeyMixin


class User(UuidPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        CheckConstraint("role IN ('USER', 'ADMIN')", name="role"),
        CheckConstraint("monthly_salary > 0", name="salary_positive"),
    )

    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    full_name: Mapped[str | None] = mapped_column(Text)
    phone_number: Mapped[str | None] = mapped_column(Text)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    role: Mapped[str] = mapped_column(Text, server_default=text("'USER'"))
    # Entered by the user: monthly in-hand salary, and money in the bank on a given day.
    monthly_salary: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    bank_balance: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    bank_balance_on: Mapped[date | None]
    # Salary paid at month end funds the month after it.
    salary_next_month: Mapped[bool] = mapped_column(server_default=false())
    # First day of the last month the entered salary applies to; None means no end.
    salary_until: Mapped[date | None]
