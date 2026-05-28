from fastapi.testclient import TestClient

from api.main import app


client = TestClient(app)


def test_health_reports_backend_and_ollama_shape() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["backend"] == "ok"
    assert "available" in payload["ollama"]
    assert "models" in payload["ollama"]
    assert payload["ollama"]["selectedModel"] == "phi4-mini"


def test_parse_budget_text_fails_gracefully_without_model() -> None:
    response = client.post(
        "/api/parse/budget-text",
        json={"rawText": "Mortgage 2000 monthly\nGroceries 900", "model": "missing-test-model"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model"] == "missing-test-model"
    assert "parserAvailable" in payload
    if payload["parserAvailable"] is False:
        assert payload["reviewIssues"]


def test_user_story_endpoints_return_requirement_guidance() -> None:
    response = client.get("/api/user-stories")

    assert response.status_code == 200
    stories = response.json()
    assert stories
    assert {"implemented", "partial"} & {story["status"] for story in stories}

    story_id = stories[0]["id"]
    detail = client.get(f"/api/user-stories/{story_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["navigationPath"]
    assert payload["howToUse"]
    assert payload["acceptanceCriteria"]


def test_project_save_load_round_trip() -> None:
    project = {
        "id": "pytest-project",
        "name": "Pytest project",
        "budgetRows": [
            {
                "id": "housing",
                "category": "housing",
                "monthlyAmount": "2000",
                "annualAmount": "24000",
                "cadence": "monthly",
                "inflationCategory": "housing",
                "enabled": True,
            }
        ],
        "accountSnapshots": [],
        "budgetPhases": [],
        "budgetIncome": "30000",
        "startingAge": 45,
        "endingAge": 46,
        "baselineTaxBracketThreshold": "50000",
    }

    save_response = client.post("/api/projects", json=project)
    assert save_response.status_code == 200
    load_response = client.get("/api/projects/pytest-project")
    assert load_response.status_code == 200
    assert load_response.json()["name"] == "Pytest project"


def test_simulation_endpoint_returns_preview_and_audit() -> None:
    project = {
        "id": "simulate-project",
        "name": "Simulate project",
        "budgetRows": [
            {
                "id": "living",
                "category": "living",
                "monthlyAmount": "1000",
                "annualAmount": "12000",
                "cadence": "monthly",
                "inflationCategory": "baseline",
                "enabled": True,
            }
        ],
        "accountSnapshots": [
            {
                "account_name": "Brokerage",
                "balance": "50000",
                "asset_type": "Taxable",
                "timestamp": "2026-01-01T00:00:00+00:00",
            }
        ],
        "budgetPhases": [],
        "budgetIncome": "0",
        "startingAge": 45,
        "endingAge": 46,
        "baselineTaxBracketThreshold": "50000",
    }

    response = client.post("/api/simulate", json=project)

    assert response.status_code == 200
    payload = response.json()
    assert payload["is_viable"] is True
    assert payload["chart_rows"]
    assert payload["yearly_audit"]


def test_csv_spreadsheet_ingestion_returns_accounts_and_snapshots() -> None:
    csv_content = (
        ",LOL 401K,Kelsi Roth,Total\n"
        "August 2017,\"50,200\",\"24,800\",\"75,000\"\n"
    )

    response = client.post(
        "/api/ingest/spreadsheet",
        files={"file": ("budget.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["accounts"][0]["accountName"] == "LOL 401K"
    assert payload["accounts"][0]["assetType"] == "Pre-Tax"
    assert payload["accountSnapshots"][0]["account_name"] == "LOL 401K"
