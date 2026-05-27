import type { AccountSnapshot } from "../schemas/accountSnapshot";
import type { BudgetPhase } from "../schemas/budgetPhase";
import type { MacroAssumptions } from "../schemas/macroAssumptions";

export interface StagedPlanningData {
  accountSnapshots: AccountSnapshot[];
  budgetPhases: BudgetPhase[];
  macroAssumptions: MacroAssumptions;
}

export function stagePlanningData(payload: StagedPlanningData): StagedPlanningData {
  return payload;
}
