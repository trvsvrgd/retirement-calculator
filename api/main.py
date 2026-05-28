"""FastAPI backend for the local retirement planner UI."""

from __future__ import annotations

import json
import os
import csv
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from api.models import (
    BudgetCategoryRow,
    BudgetParseDraft,
    BudgetParseRequest,
    LedgerAccountPreview,
    ParserReviewIssue,
    PlannerProject,
    ProjectSummary,
    UserStory,
    project_path,
)
from api.ollama import DEFAULT_MODEL, generate_budget_parse, get_ollama_status
from engine import ViabilitySimulationInput, run_viability_simulation
from ingestion import parse_balance_sheet_rows


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
PROJECTS_DIR = DATA_DIR / "projects"
USER_STORIES_PATH = DATA_DIR / "user_stories.json"
SELECTED_MODEL = os.getenv("RETIREMENT_LLM_MODEL", DEFAULT_MODEL)


@asynccontextmanager
async def lifespan(_: FastAPI):
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="Retirement Calculator Local API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    status = get_ollama_status(SELECTED_MODEL)
    return {
        "backend": "ok",
        "ollama": {
            "available": status.available,
            "models": status.models,
            "selectedModel": status.selected_model,
            "message": status.message,
        },
    }


@app.post("/api/parse/budget-text", response_model=BudgetParseDraft)
def parse_budget_text(request_body: BudgetParseRequest) -> BudgetParseDraft:
    selected_model = request_body.model or SELECTED_MODEL
    status = get_ollama_status(selected_model)
    model_to_run = _resolve_ollama_model(selected_model, status.models)
    if not status.available or model_to_run is None:
        return BudgetParseDraft(
            parserAvailable=False,
            model=selected_model,
            rows=[],
            reviewIssues=[
                ParserReviewIssue(
                    severity="warning",
                    message=status.message,
                    sourceText=request_body.raw_text[:240],
                )
            ],
        )

    try:
        raw = generate_budget_parse(request_body.raw_text, model_to_run)
        rows = [
            BudgetCategoryRow.model_validate(_normalize_budget_row(row))
            for row in raw.get("rows", [])
        ]
        issues = [
            ParserReviewIssue.model_validate(_normalize_issue(issue))
            for issue in raw.get("reviewIssues", raw.get("review_issues", []))
        ]
    except Exception as exc:
        return BudgetParseDraft(
            parserAvailable=True,
            model=selected_model,
            rows=[],
            reviewIssues=[
                ParserReviewIssue(
                    severity="error",
                    message=f"Local model returned an unreadable budget draft: {exc}",
                    sourceText=request_body.raw_text[:240],
                )
            ],
        )

    return BudgetParseDraft(
        parserAvailable=True,
        model=model_to_run,
        rows=rows,
        reviewIssues=issues,
        rawResponse=raw,
    )


@app.post("/api/ingest/spreadsheet")
async def ingest_spreadsheet(file: UploadFile = File(...)) -> dict[str, Any]:
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV uploads are supported in this local v1.")

    content = (await file.read()).decode("utf-8-sig")
    rows = list(csv.reader(content.splitlines()))
    parsed = parse_balance_sheet_rows(rows)
    previews: list[LedgerAccountPreview] = []
    for account in parsed.accounts:
        snapshots = [
            snapshot
            for snapshot in parsed.account_snapshots
            if snapshot.account_name == account.account_name
        ]
        latest = max(snapshots, key=lambda snapshot: snapshot.timestamp, default=None)
        previews.append(
            LedgerAccountPreview(
                accountName=account.account_name,
                assetType=account.asset_type,
                columnIndex=account.column_index,
                snapshotCount=len(snapshots),
                latestBalance=latest.balance if latest else None,
            )
        )

    return {
        "accounts": [preview.model_dump(mode="json", by_alias=True) for preview in previews],
        "accountSnapshots": [
            snapshot.model_dump(mode="json") for snapshot in parsed.account_snapshots
        ],
    }


@app.post("/api/simulate")
def simulate(project: PlannerProject) -> dict[str, Any]:
    baseline_budget = {
        row.category: row.annual_amount
        for row in project.budget_rows
        if row.enabled and row.annual_amount > 0
    }
    simulation_input = ViabilitySimulationInput(
        starting_age=project.starting_age,
        ending_age=project.ending_age,
        budget_income=project.budget_income,
        baseline_tax_bracket_threshold=project.baseline_tax_bracket_threshold,
        baseline_budget=baseline_budget,
        account_snapshots=project.account_snapshots,
        budget_phases=project.budget_phases,
        macro_assumptions=project.macro_assumptions,
    )
    result = run_viability_simulation(simulation_input)
    return result.model_dump(mode="json", by_alias=True)


@app.get("/api/projects", response_model=list[ProjectSummary])
def list_projects() -> list[ProjectSummary]:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    summaries: list[ProjectSummary] = []
    for path in sorted(PROJECTS_DIR.glob("*.json")):
        project = PlannerProject.model_validate_json(path.read_text(encoding="utf-8"))
        summaries.append(
            ProjectSummary(
                id=project.id,
                name=project.name,
                updatedAt=project.updated_at,
                budgetRowCount=len(project.budget_rows),
            )
        )
    return summaries


@app.get("/api/projects/{project_id}", response_model=PlannerProject)
def get_project(project_id: str) -> PlannerProject:
    path = project_path(PROJECTS_DIR, project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    return PlannerProject.model_validate_json(path.read_text(encoding="utf-8"))


@app.post("/api/projects", response_model=PlannerProject)
def save_project(project: PlannerProject) -> PlannerProject:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    path = project_path(PROJECTS_DIR, project.id)
    path.write_text(project.model_dump_json(indent=2, by_alias=True), encoding="utf-8")
    return project


@app.get("/api/user-stories", response_model=list[UserStory])
def list_user_stories() -> list[UserStory]:
    return _load_user_stories()


@app.get("/api/user-stories/{story_id}", response_model=UserStory)
def get_user_story(story_id: str) -> UserStory:
    for story in _load_user_stories():
        if story.id == story_id:
            return story
    raise HTTPException(status_code=404, detail="User story not found")


def _load_user_stories() -> list[UserStory]:
    payload = json.loads(USER_STORIES_PATH.read_text(encoding="utf-8"))
    return [UserStory.model_validate(item) for item in payload]


def _resolve_ollama_model(selected_model: str, installed_models: list[str]) -> str | None:
    if selected_model in installed_models:
        return selected_model
    for installed_model in installed_models:
        if installed_model.removesuffix(":latest") == selected_model:
            return installed_model
    return None


def _normalize_budget_row(row: dict[str, Any]) -> dict[str, Any]:
    monthly = Decimal(str(row.get("monthlyAmount", row.get("monthly_amount", 0)) or 0))
    annual = Decimal(str(row.get("annualAmount", row.get("annual_amount", 0)) or 0))
    cadence = str(row.get("cadence", "monthly") or "monthly")
    if annual == 0 and monthly > 0:
        annual = monthly * Decimal("12")
    if monthly == 0 and annual > 0:
        monthly = annual / Decimal("12")
    return {
        "category": row.get("category", "Uncategorized"),
        "monthlyAmount": monthly,
        "annualAmount": annual,
        "cadence": cadence,
        "inflationCategory": row.get("inflationCategory", row.get("inflation_category", "baseline")),
        "enabled": True,
        "notes": row.get("notes", ""),
        "sourceText": row.get("sourceText", row.get("source_text", "")),
        "confidence": row.get("confidence", 0.5),
    }


def _normalize_issue(issue: dict[str, Any]) -> dict[str, Any]:
    return {
        "severity": issue.get("severity", "info"),
        "message": issue.get("message", "Review parser output."),
        "sourceText": issue.get("sourceText", issue.get("source_text", "")),
    }
