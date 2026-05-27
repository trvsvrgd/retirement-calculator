export interface MacroAssumptions {
  baselineCpi: number;
  assetClassGrowthRates: Record<string, number>;
  inflationCoefficients: Record<string, number>;
}
