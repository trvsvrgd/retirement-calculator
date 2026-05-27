"""Parse structured spreadsheet JSON into validated staging objects."""

from pydantic import BaseModel, ConfigDict, Field

from schemas import AccountSnapshot, BudgetPhase, MacroAssumptions


class StagedPlanningData(BaseModel):
    model_config = ConfigDict(frozen=True)

    account_snapshots: list[AccountSnapshot] = Field(default_factory=list)
    budget_phases: list[BudgetPhase] = Field(default_factory=list)
    macro_assumptions: MacroAssumptions


def stage_planning_data(payload: dict) -> StagedPlanningData:
    """Validate a structured spreadsheet JSON payload before persistence."""
    return StagedPlanningData.model_validate(payload)
