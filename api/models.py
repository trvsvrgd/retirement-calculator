"""API-facing models for the local planner app."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from schemas import AccountSnapshot, AssetType, BudgetPhase, MacroAssumptions


class BudgetCategoryRow(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(default_factory=lambda: str(uuid4()))
    category: str = Field(min_length=1)
    monthly_amount: Decimal = Field(default=Decimal("0"), alias="monthlyAmount")
    annual_amount: Decimal = Field(default=Decimal("0"), alias="annualAmount")
    cadence: str = "monthly"
    inflation_category: str = Field(default="baseline", alias="inflationCategory")
    enabled: bool = True
    notes: str = ""
    source_text: str = Field(default="", alias="sourceText")
    confidence: float = Field(default=1, ge=0, le=1)


class ParserReviewIssue(BaseModel):
    severity: Literal["info", "warning", "error"] = "info"
    message: str
    source_text: str = Field(default="", alias="sourceText")


class BudgetParseRequest(BaseModel):
    raw_text: str = Field(alias="rawText", min_length=1)
    model: str | None = None


class BudgetParseDraft(BaseModel):
    parser_available: bool = Field(alias="parserAvailable")
    model: str
    rows: list[BudgetCategoryRow] = Field(default_factory=list)
    review_issues: list[ParserReviewIssue] = Field(default_factory=list, alias="reviewIssues")
    raw_response: dict | None = Field(default=None, alias="rawResponse")


class LedgerAccountPreview(BaseModel):
    account_name: str = Field(alias="accountName")
    asset_type: AssetType = Field(alias="assetType")
    column_index: int = Field(alias="columnIndex")
    snapshot_count: int = Field(alias="snapshotCount")
    latest_balance: Decimal | None = Field(default=None, alias="latestBalance")


class PlannerProject(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = "Untitled retirement plan"
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), alias="updatedAt")
    budget_rows: list[BudgetCategoryRow] = Field(default_factory=list, alias="budgetRows")
    account_snapshots: list[AccountSnapshot] = Field(default_factory=list, alias="accountSnapshots")
    budget_phases: list[BudgetPhase] = Field(default_factory=list, alias="budgetPhases")
    macro_assumptions: MacroAssumptions = Field(
        default_factory=lambda: MacroAssumptions(
            baseline_cpi=Decimal("0.025"),
            asset_class_growth_rates={
                "Taxable": Decimal("0.045"),
                "Pre-Tax": Decimal("0.055"),
                "Roth": Decimal("0.055"),
                "529": Decimal("0.045"),
            },
            inflation_coefficients={
                "baseline": Decimal("1"),
                "healthcare": Decimal("2.6"),
                "education": Decimal("2"),
                "housing": Decimal("1.2"),
                "lifestyle": Decimal("1"),
            },
        ),
        alias="macroAssumptions",
    )
    budget_income: Decimal = Field(default=Decimal("0"), alias="budgetIncome")
    starting_age: int = Field(default=45, alias="startingAge")
    ending_age: int = Field(default=90, alias="endingAge")
    baseline_tax_bracket_threshold: Decimal = Field(
        default=Decimal("50000"),
        alias="baselineTaxBracketThreshold",
    )


class ProjectSummary(BaseModel):
    id: str
    name: str
    updated_at: datetime = Field(alias="updatedAt")
    budget_row_count: int = Field(alias="budgetRowCount")


class UserStory(BaseModel):
    id: str
    persona: str
    story: str
    status: Literal["planned", "implemented", "partial", "blocked"]
    navigation_path: str = Field(alias="navigationPath")
    how_to_use: str = Field(alias="howToUse")
    fulfilled_by: list[str] = Field(alias="fulfilledBy")
    acceptance_criteria: list[str] = Field(alias="acceptanceCriteria")
    known_gaps: list[str] = Field(alias="knownGaps")
    last_updated: str = Field(alias="lastUpdated")


def project_path(projects_dir: Path, project_id: str) -> Path:
    safe_id = "".join(char for char in project_id if char.isalnum() or char in ("-", "_"))
    return projects_dir / f"{safe_id}.json"
