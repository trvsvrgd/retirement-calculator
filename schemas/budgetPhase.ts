export interface CapitalEvent {
  name: string;
  age: number;
  amount: number;
  category?: string;
}

export interface BudgetPhase {
  phaseName: string;
  startAge: number;
  endAge: number;
  categoryExpenseOverwrites: Record<string, number>;
  oneTimeCapitalEvents: CapitalEvent[];
}
