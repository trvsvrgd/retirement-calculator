"""Budget phase schemas for age-bounded spending plans."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CapitalEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1)
    age: int = Field(ge=0)
    amount: Decimal = Field(ge=Decimal("0"))
    category: str | None = None


class BudgetPhase(BaseModel):
    model_config = ConfigDict(frozen=True)

    phase_name: str = Field(min_length=1)
    start_age: int = Field(ge=0)
    end_age: int = Field(ge=0)
    category_expense_overwrites: dict[str, Decimal] = Field(default_factory=dict)
    one_time_capital_events: list[CapitalEvent] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_age_range(self) -> "BudgetPhase":
        if self.end_age < self.start_age:
            raise ValueError("end_age must be greater than or equal to start_age")
        return self
