"""Year-by-year projection runner placeholder."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas import AccountSnapshot, AssetType, BudgetPhase, MacroAssumptions


class LedgerValidationResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    is_valid: bool
    snapshot_count: int = Field(ge=0)
    account_count: int = Field(ge=0)
    messages: list[str] = Field(default_factory=list)


class LiquidationDraw(BaseModel):
    model_config = ConfigDict(frozen=True)

    account_name: str = Field(min_length=1)
    asset_type: AssetType
    amount: Decimal = Field(ge=Decimal("0"))


class ProjectionYear(BaseModel):
    model_config = ConfigDict(frozen=True)

    age: int = Field(ge=0)
    active_phase_name: str | None = None
    expenses: dict[str, Decimal] = Field(default_factory=dict)
    budget_income: Decimal = Field(ge=Decimal("0"))
    total_expenses: Decimal = Field(ge=Decimal("0"))
    funding_gap: Decimal = Field(ge=Decimal("0"))
    liquidation_draws: list[LiquidationDraw] = Field(default_factory=list)
    ending_account_balances: dict[str, Decimal] = Field(default_factory=dict)


class ProjectionInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    starting_age: int = Field(ge=0)
    ending_age: int = Field(ge=0)
    budget_income: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    baseline_tax_bracket_threshold: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    baseline_budget: dict[str, Decimal] = Field(default_factory=dict)
    account_snapshots: list[AccountSnapshot] = Field(default_factory=list)
    budget_phases: list[BudgetPhase] = Field(default_factory=list)
    macro_assumptions: MacroAssumptions

    @model_validator(mode="after")
    def validate_age_range(self) -> "ProjectionInput":
        if self.ending_age < self.starting_age:
            raise ValueError("ending_age must be greater than or equal to starting_age")
        return self


class ProjectionRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    years: list[int]
    yearly_expenses: list[ProjectionYear] = Field(default_factory=list)


class ViabilityChartRow(BaseModel):
    model_config = ConfigDict(frozen=True)

    age: int = Field(ge=0)
    total_expenses: Decimal = Field(ge=Decimal("0"))
    budget_income: Decimal = Field(ge=Decimal("0"))
    portfolio_balance: Decimal = Field(ge=Decimal("0"))
    unresolved_shortfall: Decimal = Field(ge=Decimal("0"))


class ViabilityYear(BaseModel):
    model_config = ConfigDict(frozen=True)

    age: int = Field(ge=0)
    active_phase_name: str | None = None
    beginning_account_balances: dict[str, Decimal] = Field(default_factory=dict)
    account_growth_applied: dict[str, Decimal] = Field(default_factory=dict)
    expenses: dict[str, Decimal] = Field(default_factory=dict)
    budget_income: Decimal = Field(ge=Decimal("0"))
    total_expenses: Decimal = Field(ge=Decimal("0"))
    funding_gap: Decimal = Field(ge=Decimal("0"))
    liquidation_draws: list[LiquidationDraw] = Field(default_factory=list)
    unresolved_shortfall: Decimal = Field(ge=Decimal("0"))
    ending_account_balances: dict[str, Decimal] = Field(default_factory=dict)


class ViabilitySimulationInput(ProjectionInput):
    """Input contract for deterministic long-term viability simulation."""


class ViabilitySimulationRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    is_viable: bool
    success_percent: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    exhaustion_age: int | None = None
    headline_messages: list[str] = Field(default_factory=list)
    chart_rows: list[ViabilityChartRow] = Field(default_factory=list)
    ledger_validation: LedgerValidationResult
    yearly_audit: list[ViabilityYear] = Field(default_factory=list)


def run_projection(projection_input: ProjectionInput) -> ProjectionRun:
    """Create a chronological projection frame with category-level expenses."""
    years = list(range(projection_input.starting_age, projection_input.ending_age + 1))
    current_expenses = dict(projection_input.baseline_budget)
    account_balances = _initial_account_balances(projection_input.account_snapshots)
    account_types = _account_asset_types(projection_input.account_snapshots)
    yearly_expenses: list[ProjectionYear] = []

    for year_index, age in enumerate(years):
        active_phase = _active_budget_phase(age, projection_input.budget_phases)

        if year_index > 0:
            current_expenses = {
                category: _compound_expense(
                    amount,
                    category,
                    projection_input.macro_assumptions,
                )
                for category, amount in current_expenses.items()
            }

        if active_phase is not None:
            current_expenses = {
                **current_expenses,
                **active_phase.category_expense_overwrites,
            }

        total_expenses = sum(current_expenses.values(), Decimal("0"))
        funding_gap = max(
            Decimal("0"),
            total_expenses - projection_input.budget_income,
        )
        liquidation_draws = _liquidate_funding_gap(
            funding_gap=funding_gap,
            account_balances=account_balances,
            account_types=account_types,
            pre_tax_threshold=projection_input.baseline_tax_bracket_threshold,
        )

        yearly_expenses.append(
            ProjectionYear(
                age=age,
                active_phase_name=active_phase.phase_name if active_phase else None,
                expenses=current_expenses,
                budget_income=projection_input.budget_income,
                total_expenses=total_expenses,
                funding_gap=funding_gap,
                liquidation_draws=liquidation_draws,
                ending_account_balances=dict(account_balances),
            )
        )

    return ProjectionRun(years=years, yearly_expenses=yearly_expenses)


def run_viability_simulation(
    simulation_input: ViabilitySimulationInput,
) -> ViabilitySimulationRun:
    """Run a deterministic viability simulation over an immutable snapshot ledger."""
    ledger_validation = validate_immutable_ledger(
        simulation_input.account_snapshots,
        requires_funding_balances=_requires_funding_balances(simulation_input),
    )
    account_balances = _initial_account_balances(simulation_input.account_snapshots)
    account_types = _account_asset_types(simulation_input.account_snapshots)
    current_expenses = dict(simulation_input.baseline_budget)
    years = list(range(simulation_input.starting_age, simulation_input.ending_age + 1))
    yearly_audit: list[ViabilityYear] = []
    chart_rows: list[ViabilityChartRow] = []
    funded_years = 0
    exhaustion_age: int | None = None

    for year_index, age in enumerate(years):
        beginning_balances = dict(account_balances)
        growth_applied = _apply_account_growth(
            account_balances,
            account_types,
            simulation_input.macro_assumptions,
        )
        active_phase = _active_budget_phase(age, simulation_input.budget_phases)

        if year_index > 0:
            current_expenses = {
                category: _compound_expense(
                    amount,
                    category,
                    simulation_input.macro_assumptions,
                )
                for category, amount in current_expenses.items()
            }

        if active_phase is not None:
            current_expenses = {
                **current_expenses,
                **active_phase.category_expense_overwrites,
            }

        total_expenses = sum(current_expenses.values(), Decimal("0"))
        funding_gap = max(Decimal("0"), total_expenses - simulation_input.budget_income)
        liquidation_draws = _liquidate_funding_gap(
            funding_gap=funding_gap,
            account_balances=account_balances,
            account_types=account_types,
            pre_tax_threshold=simulation_input.baseline_tax_bracket_threshold,
        )
        liquidated_total = sum(
            (draw.amount for draw in liquidation_draws),
            Decimal("0"),
        )
        unresolved_shortfall = funding_gap - liquidated_total

        if unresolved_shortfall == 0:
            funded_years += 1
        elif exhaustion_age is None:
            exhaustion_age = age

        ending_balances = dict(account_balances)
        yearly_audit.append(
            ViabilityYear(
                age=age,
                active_phase_name=active_phase.phase_name if active_phase else None,
                beginning_account_balances=beginning_balances,
                account_growth_applied=growth_applied,
                expenses=current_expenses,
                budget_income=simulation_input.budget_income,
                total_expenses=total_expenses,
                funding_gap=funding_gap,
                liquidation_draws=liquidation_draws,
                unresolved_shortfall=unresolved_shortfall,
                ending_account_balances=ending_balances,
            )
        )
        chart_rows.append(
            ViabilityChartRow(
                age=age,
                total_expenses=total_expenses,
                budget_income=simulation_input.budget_income,
                portfolio_balance=sum(ending_balances.values(), Decimal("0")),
                unresolved_shortfall=unresolved_shortfall,
            )
        )

    success_percent = (
        Decimal(funded_years) / Decimal(len(years)) * Decimal("100")
        if years
        else Decimal("100")
    )
    is_viable = exhaustion_age is None

    return ViabilitySimulationRun(
        is_viable=is_viable,
        success_percent=success_percent,
        exhaustion_age=exhaustion_age,
        headline_messages=_build_viability_messages(
            is_viable,
            exhaustion_age,
            funded_years,
            len(years),
            chart_rows[-1].portfolio_balance if chart_rows else Decimal("0"),
        ),
        chart_rows=chart_rows,
        ledger_validation=ledger_validation,
        yearly_audit=yearly_audit,
    )


def validate_immutable_ledger(
    account_snapshots: list[AccountSnapshot],
    requires_funding_balances: bool = True,
) -> LedgerValidationResult:
    """Validate snapshot history before deriving simulation state."""
    messages: list[str] = []
    seen_snapshot_keys: set[tuple[str, str]] = set()

    if requires_funding_balances and not account_snapshots:
        messages.append("historical account snapshot ledger is required")

    for snapshot in account_snapshots:
        snapshot_key = (snapshot.account_name, snapshot.timestamp.isoformat())
        if snapshot_key in seen_snapshot_keys:
            messages.append(
                f"duplicate account snapshot for {snapshot.account_name} "
                f"at {snapshot.timestamp.isoformat()}"
            )
        seen_snapshot_keys.add(snapshot_key)

    latest_balances = _initial_account_balances(account_snapshots)
    latest_types = _account_asset_types(account_snapshots)
    for account_name in latest_balances:
        if account_name not in latest_types:
            messages.append(f"missing asset type for latest account {account_name}")

    if messages:
        raise ValueError("; ".join(messages))

    return LedgerValidationResult(
        is_valid=True,
        snapshot_count=len(account_snapshots),
        account_count=len(latest_balances),
        messages=["ledger validation passed"],
    )


def _active_budget_phase(age: int, budget_phases: list[BudgetPhase]) -> BudgetPhase | None:
    matches = [
        phase for phase in budget_phases if phase.start_age <= age <= phase.end_age
    ]
    if len(matches) > 1:
        phase_names = ", ".join(phase.phase_name for phase in matches)
        raise ValueError(f"multiple active budget phases for age {age}: {phase_names}")
    if not matches:
        return None
    return matches[0]


def _compound_expense(
    amount: Decimal,
    category: str,
    macro_assumptions: MacroAssumptions,
) -> Decimal:
    category_coefficient = macro_assumptions.inflation_coefficients.get(
        category,
        Decimal("1"),
    )
    inflation_rate = macro_assumptions.baseline_cpi * category_coefficient
    return amount * (Decimal("1") + inflation_rate)


def _initial_account_balances(
    account_snapshots: list[AccountSnapshot],
) -> dict[str, Decimal]:
    latest_by_account: dict[str, AccountSnapshot] = {}
    for snapshot in account_snapshots:
        current = latest_by_account.get(snapshot.account_name)
        if current is None or snapshot.timestamp > current.timestamp:
            latest_by_account[snapshot.account_name] = snapshot

    return {
        account_name: snapshot.balance
        for account_name, snapshot in latest_by_account.items()
    }


def _account_asset_types(
    account_snapshots: list[AccountSnapshot],
) -> dict[str, AssetType]:
    latest_by_account: dict[str, AccountSnapshot] = {}
    for snapshot in account_snapshots:
        current = latest_by_account.get(snapshot.account_name)
        if current is None or snapshot.timestamp > current.timestamp:
            latest_by_account[snapshot.account_name] = snapshot

    return {
        account_name: snapshot.asset_type
        for account_name, snapshot in latest_by_account.items()
    }


def _liquidate_funding_gap(
    funding_gap: Decimal,
    account_balances: dict[str, Decimal],
    account_types: dict[str, AssetType],
    pre_tax_threshold: Decimal,
) -> list[LiquidationDraw]:
    remaining_gap = funding_gap
    draws: list[LiquidationDraw] = []

    remaining_gap = _draw_from_asset_type(
        remaining_gap,
        AssetType.TAXABLE,
        account_balances,
        account_types,
        draws,
    )
    remaining_gap = _draw_from_asset_type(
        remaining_gap,
        AssetType.PRE_TAX,
        account_balances,
        account_types,
        draws,
        draw_limit=pre_tax_threshold,
    )
    _draw_from_asset_type(
        remaining_gap,
        AssetType.ROTH,
        account_balances,
        account_types,
        draws,
    )

    return draws


def _draw_from_asset_type(
    remaining_gap: Decimal,
    asset_type: AssetType,
    account_balances: dict[str, Decimal],
    account_types: dict[str, AssetType],
    draws: list[LiquidationDraw],
    draw_limit: Decimal | None = None,
) -> Decimal:
    remaining_limit = draw_limit

    for account_name, balance in account_balances.items():
        if remaining_gap <= 0:
            break
        if remaining_limit is not None and remaining_limit <= 0:
            break
        if account_types.get(account_name) != asset_type or balance <= 0:
            continue

        available_draw = min(balance, remaining_gap)
        if remaining_limit is not None:
            available_draw = min(available_draw, remaining_limit)

        account_balances[account_name] = balance - available_draw
        remaining_gap -= available_draw
        if remaining_limit is not None:
            remaining_limit -= available_draw

        draws.append(
            LiquidationDraw(
                account_name=account_name,
                asset_type=asset_type,
                amount=available_draw,
            )
        )

    return remaining_gap


def _apply_account_growth(
    account_balances: dict[str, Decimal],
    account_types: dict[str, AssetType],
    macro_assumptions: MacroAssumptions,
) -> dict[str, Decimal]:
    growth_applied: dict[str, Decimal] = {}

    for account_name, balance in list(account_balances.items()):
        asset_type = account_types[account_name]
        growth_rate = macro_assumptions.asset_class_growth_rates.get(
            asset_type.value,
            Decimal("0"),
        )
        growth_amount = balance * growth_rate
        account_balances[account_name] = balance + growth_amount
        growth_applied[account_name] = growth_amount

    return growth_applied


def _requires_funding_balances(simulation_input: ViabilitySimulationInput) -> bool:
    current_expenses = dict(simulation_input.baseline_budget)
    years = list(range(simulation_input.starting_age, simulation_input.ending_age + 1))

    for year_index, age in enumerate(years):
        active_phase = _active_budget_phase(age, simulation_input.budget_phases)
        if year_index > 0:
            current_expenses = {
                category: _compound_expense(
                    amount,
                    category,
                    simulation_input.macro_assumptions,
                )
                for category, amount in current_expenses.items()
            }
        if active_phase is not None:
            current_expenses = {
                **current_expenses,
                **active_phase.category_expense_overwrites,
            }
        if sum(current_expenses.values(), Decimal("0")) > simulation_input.budget_income:
            return True

    return False


def _build_viability_messages(
    is_viable: bool,
    exhaustion_age: int | None,
    funded_years: int,
    total_years: int,
    final_portfolio_balance: Decimal,
) -> list[str]:
    if is_viable:
        return [
            f"Plan funds all {total_years} projected years.",
            f"Ending portfolio balance is {final_portfolio_balance}.",
        ]

    return [
        f"Plan first has an unresolved shortfall at age {exhaustion_age}.",
        f"{funded_years} of {total_years} projected years are fully funded.",
    ]
