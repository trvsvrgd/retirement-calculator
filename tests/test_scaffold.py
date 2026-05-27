from datetime import UTC, datetime
from decimal import Decimal

from engine import ProjectionInput, run_projection
from ingestion import stage_planning_data


def test_stage_planning_data_validates_structured_payload() -> None:
    staged = stage_planning_data(
        {
            "account_snapshots": [
                {
                    "account_name": "Traditional IRA",
                    "balance": "125000.00",
                    "asset_type": "Pre-Tax",
                    "timestamp": datetime(2026, 1, 1, tzinfo=UTC).isoformat(),
                }
            ],
            "budget_phases": [
                {
                    "phase_name": "Early retirement",
                    "start_age": 60,
                    "end_age": 70,
                    "category_expense_overwrites": {"healthcare": "18000"},
                    "one_time_capital_events": [
                        {
                            "name": "Home upgrade",
                            "age": 63,
                            "amount": "45000",
                            "category": "housing",
                        }
                    ],
                }
            ],
            "macro_assumptions": {
                "baseline_cpi": "0.025",
                "asset_class_growth_rates": {"equities": "0.06"},
                "inflation_coefficients": {"healthcare": "1.6", "education": "1.9"},
            },
        }
    )

    assert staged.account_snapshots[0].balance == Decimal("125000.00")
    assert staged.budget_phases[0].one_time_capital_events[0].name == "Home upgrade"


def test_projection_runner_builds_chronological_frame_only() -> None:
    projection_input = ProjectionInput(
        starting_age=60,
        ending_age=62,
        account_snapshots=[],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0.025",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    assert run_projection(projection_input).years == [60, 61, 62]
