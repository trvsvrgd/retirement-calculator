"""Account balance snapshots captured from historical balance sheets."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class AssetType(StrEnum):
    PRE_TAX = "Pre-Tax"
    ROTH = "Roth"
    TAXABLE = "Taxable"
    EDUCATION_529 = "529"


class AccountSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    account_name: str = Field(min_length=1)
    balance: Decimal = Field(ge=Decimal("0"))
    asset_type: AssetType
    timestamp: datetime
