export type AssetType = "Pre-Tax" | "Roth" | "Taxable" | "529";

export interface AccountSnapshot {
  accountName: string;
  balance: number;
  assetType: AssetType;
  timestamp: string;
}
