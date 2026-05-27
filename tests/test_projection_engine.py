from decimal import Decimal
from datetime import UTC, datetime

import pytest

from engine import (
    ProjectionInput,
    ViabilitySimulationInput,
    run_projection,
    run_viability_simulation,
    validate_immutable_ledger,
)
from schemas import AccountSnapshot


def test_projection_compounds_expenses_with_category_specific_coefficients() -> None:
    projection_input = ProjectionInput(
        starting_age=60,
        ending_age=62,
        baseline_budget={
            "housing": "30000",
            "healthcare": "10000",
            "education": "5000",
        },
        account_snapshots=[],
        budget_phases=[
            {
                "phase_name": "Early retirement",
                "start_age": 61,
                "end_age": 62,
                "category_expense_overwrites": {"housing": "28000"},
                "one_time_capital_events": [],
            }
        ],
        macro_assumptions={
            "baseline_cpi": "0.025",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {
                "healthcare": "1.6",
                "education": "1.2",
                "housing": "0.8",
            },
        },
    )

    projection = run_projection(projection_input)

    assert projection.years == [60, 61, 62]
    assert projection.yearly_expenses[0].active_phase_name is None
    assert projection.yearly_expenses[0].expenses["healthcare"] == Decimal("10000")

    assert projection.yearly_expenses[1].active_phase_name == "Early retirement"
    assert projection.yearly_expenses[1].expenses["housing"] == Decimal("28000")
    assert projection.yearly_expenses[1].expenses["healthcare"] == Decimal("10400.0000")
    assert projection.yearly_expenses[1].expenses["education"] == Decimal("5150.000")

    assert projection.yearly_expenses[2].active_phase_name == "Early retirement"
    assert projection.yearly_expenses[2].expenses["housing"] == Decimal("28000")
    assert projection.yearly_expenses[2].expenses["healthcare"] == Decimal("10816.000000")
    assert projection.yearly_expenses[2].expenses["education"] == Decimal("5304.500000")


def test_projection_rejects_overlapping_budget_phases() -> None:
    projection_input = ProjectionInput(
        starting_age=60,
        ending_age=60,
        baseline_budget={"housing": "30000"},
        account_snapshots=[],
        budget_phases=[
            {
                "phase_name": "Phase one",
                "start_age": 60,
                "end_age": 65,
                "category_expense_overwrites": {},
                "one_time_capital_events": [],
            },
            {
                "phase_name": "Phase two",
                "start_age": 60,
                "end_age": 70,
                "category_expense_overwrites": {},
                "one_time_capital_events": [],
            },
        ],
        macro_assumptions={
            "baseline_cpi": "0.025",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    with pytest.raises(ValueError, match="multiple active budget phases"):
        run_projection(projection_input)


def test_projection_liquidates_taxable_pre_tax_then_roth_for_income_gap() -> None:
    projection_input = ProjectionInput(
        starting_age=60,
        ending_age=60,
        budget_income="40000",
        baseline_tax_bracket_threshold="10000",
        baseline_budget={"living": "80000"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "15000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
            {
                "account_name": "Traditional 401K",
                "balance": "50000",
                "asset_type": "Pre-Tax",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
            {
                "account_name": "Roth IRA",
                "balance": "50000",
                "asset_type": "Roth",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    year = run_projection(projection_input).yearly_expenses[0]

    assert year.funding_gap == Decimal("40000")
    assert [
        (draw.account_name, draw.asset_type.value, draw.amount)
        for draw in year.liquidation_draws
    ] == [
        ("Brokerage", "Taxable", Decimal("15000")),
        ("Traditional 401K", "Pre-Tax", Decimal("10000")),
        ("Roth IRA", "Roth", Decimal("15000")),
    ]
    assert year.ending_account_balances == {
        "Brokerage": Decimal("0"),
        "Traditional 401K": Decimal("40000"),
        "Roth IRA": Decimal("35000"),
    }


def test_projection_does_not_liquidate_when_income_covers_expenses() -> None:
    projection_input = ProjectionInput(
        starting_age=60,
        ending_age=60,
        budget_income="90000",
        baseline_tax_bracket_threshold="10000",
        baseline_budget={"living": "80000"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "15000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            }
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    year = run_projection(projection_input).yearly_expenses[0]

    assert year.funding_gap == Decimal("0")
    assert year.liquidation_draws == []
    assert year.ending_account_balances == {"Brokerage": Decimal("15000")}


def test_immutable_ledger_validation_rejects_duplicate_account_timestamp() -> None:
    snapshots = [
        {
            "account_name": "Brokerage",
            "balance": "10000",
            "asset_type": "Taxable",
            "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
        },
        {
            "account_name": "Brokerage",
            "balance": "12000",
            "asset_type": "Taxable",
            "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
        },
    ]
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=60,
        budget_income="0",
        baseline_budget={"living": "1000"},
        account_snapshots=snapshots,
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    with pytest.raises(ValueError, match="duplicate account snapshot"):
        run_viability_simulation(simulation_input)


def test_immutable_ledger_validation_rejects_empty_ledger_when_funding_needed() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=60,
        budget_income="1000",
        baseline_budget={"living": "2000"},
        account_snapshots=[],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    with pytest.raises(ValueError, match="historical account snapshot ledger is required"):
        run_viability_simulation(simulation_input)


def test_immutable_ledger_validation_counts_latest_accounts() -> None:
    snapshots = [
        {
            "account_name": "Brokerage",
            "balance": "10000",
            "asset_type": "Taxable",
            "timestamp": datetime(2025, 1, 1, tzinfo=UTC),
        },
        {
            "account_name": "Brokerage",
            "balance": "12000",
            "asset_type": "Taxable",
            "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
        },
        {
            "account_name": "Roth IRA",
            "balance": "5000",
            "asset_type": "Roth",
            "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
        },
    ]

    result = validate_immutable_ledger(
        [AccountSnapshot.model_validate(snapshot) for snapshot in snapshots]
    )

    assert result.is_valid is True
    assert result.snapshot_count == 3
    assert result.account_count == 2


def test_viability_simulation_applies_asset_type_growth_before_liquidation() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=60,
        budget_income="0",
        baseline_tax_bracket_threshold="0",
        baseline_budget={"living": "1100"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "1000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            }
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {"Taxable": "0.10"},
            "inflation_coefficients": {},
        },
    )

    result = run_viability_simulation(simulation_input)
    year = result.yearly_audit[0]

    assert result.is_viable is True
    assert year.beginning_account_balances == {"Brokerage": Decimal("1000")}
    assert year.account_growth_applied == {"Brokerage": Decimal("100.00")}
    assert year.liquidation_draws[0].amount == Decimal("1100.00")
    assert year.ending_account_balances == {"Brokerage": Decimal("0.00")}


def test_viability_simulation_defaults_missing_growth_rate_to_zero() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=60,
        budget_income="0",
        baseline_budget={"living": "500"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "1000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            }
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    year = run_viability_simulation(simulation_input).yearly_audit[0]

    assert year.account_growth_applied == {"Brokerage": Decimal("0")}
    assert year.ending_account_balances == {"Brokerage": Decimal("500")}


def test_viability_simulation_reports_exhaustion_and_ui_audit_contract() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=62,
        budget_income="0",
        baseline_tax_bracket_threshold="0",
        baseline_budget={"living": "1000"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "1500",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            }
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    result = run_viability_simulation(simulation_input)

    assert result.is_viable is False
    assert result.exhaustion_age == 61
    assert result.success_percent == Decimal("33.33333333333333333333333333")
    assert result.ledger_validation.is_valid is True
    assert result.headline_messages[0] == (
        "Plan first has an unresolved shortfall at age 61."
    )
    assert len(result.chart_rows) == 3
    assert result.chart_rows[1].unresolved_shortfall == Decimal("500")
    assert result.yearly_audit[1].funding_gap == Decimal("1000")
    assert result.yearly_audit[1].liquidation_draws[0].amount == Decimal("500")
    assert result.yearly_audit[1].unresolved_shortfall == Decimal("500")


def test_viability_simulation_reports_fully_funded_horizon() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=61,
        budget_income="0",
        baseline_tax_bracket_threshold="1000",
        baseline_budget={"living": "1000"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "3000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            }
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    result = run_viability_simulation(simulation_input)

    assert result.is_viable is True
    assert result.exhaustion_age is None
    assert result.success_percent == Decimal("100")
    assert result.headline_messages[0] == "Plan funds all 2 projected years."


def test_viability_simulation_uses_latest_snapshot_per_account() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=60,
        budget_income="0",
        baseline_budget={"living": "12000"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "10000",
                "asset_type": "Taxable",
                "timestamp": datetime(2025, 1, 1, tzinfo=UTC),
            },
            {
                "account_name": "Brokerage",
                "balance": "15000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    year = run_viability_simulation(simulation_input).yearly_audit[0]

    assert year.beginning_account_balances == {"Brokerage": Decimal("15000")}
    assert year.ending_account_balances == {"Brokerage": Decimal("3000")}


def test_viability_simulation_liquidates_taxable_pre_tax_then_roth() -> None:
    simulation_input = ViabilitySimulationInput(
        starting_age=60,
        ending_age=60,
        budget_income="0",
        baseline_tax_bracket_threshold="10000",
        baseline_budget={"living": "40000"},
        account_snapshots=[
            {
                "account_name": "Brokerage",
                "balance": "15000",
                "asset_type": "Taxable",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
            {
                "account_name": "Traditional 401K",
                "balance": "50000",
                "asset_type": "Pre-Tax",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
            {
                "account_name": "Roth IRA",
                "balance": "50000",
                "asset_type": "Roth",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
            {
                "account_name": "Kyla 529",
                "balance": "50000",
                "asset_type": "529",
                "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            },
        ],
        budget_phases=[],
        macro_assumptions={
            "baseline_cpi": "0",
            "asset_class_growth_rates": {},
            "inflation_coefficients": {},
        },
    )

    year = run_viability_simulation(simulation_input).yearly_audit[0]

    assert [
        (draw.account_name, draw.asset_type.value, draw.amount)
        for draw in year.liquidation_draws
    ] == [
        ("Brokerage", "Taxable", Decimal("15000")),
        ("Traditional 401K", "Pre-Tax", Decimal("10000")),
        ("Roth IRA", "Roth", Decimal("15000")),
    ]
    assert year.ending_account_balances["Kyla 529"] == Decimal("50000")
