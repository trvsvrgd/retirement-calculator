"""Economic and inflation assumptions used by projection runs."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class MacroAssumptions(BaseModel):
    model_config = ConfigDict(frozen=True)

    baseline_cpi: Decimal = Field(ge=Decimal("0"))
    asset_class_growth_rates: dict[str, Decimal] = Field(default_factory=dict)
    inflation_coefficients: dict[str, Decimal] = Field(default_factory=dict)
