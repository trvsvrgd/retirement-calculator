import type {
  BudgetParseDraft,
  HealthResponse,
  LedgerAccountPreview,
  PlannerProjectApi,
  UserStory,
  ViabilityRun,
} from "./types";

export async function fetchHealth(): Promise<HealthResponse> {
  return requestJson("/api/health");
}

export async function parseBudgetText(rawText: string, model: string): Promise<BudgetParseDraft> {
  const draft = await requestJson<BudgetParseDraft>("/api/parse/budget-text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rawText, model }),
  });
  return {
    ...draft,
    rows: draft.rows.map((row) => ({
      ...row,
      monthlyAmount: Number(row.monthlyAmount),
      annualAmount: Number(row.annualAmount),
      confidence: Number(row.confidence ?? 0),
    })),
  };
}

export async function uploadSpreadsheet(file: File): Promise<{
  accounts: LedgerAccountPreview[];
  accountSnapshots: PlannerProjectApi["accountSnapshots"];
}> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson("/api/ingest/spreadsheet", {
    method: "POST",
    body: formData,
  });
}

export async function runSimulation(project: PlannerProjectApi): Promise<ViabilityRun> {
  return requestJson("/api/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(project),
  });
}

export async function saveProject(project: PlannerProjectApi): Promise<PlannerProjectApi> {
  return requestJson("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(project),
  });
}

export async function fetchUserStories(): Promise<UserStory[]> {
  return requestJson("/api/user-stories");
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}
