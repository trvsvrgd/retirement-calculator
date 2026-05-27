"""Parse balance-sheet CSV exports into account snapshot time series."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from schemas import AccountSnapshot, AssetType

AGGREGATE_HEADER_TERMS = ("total",)


class AccountColumn(BaseModel):
    model_config = ConfigDict(frozen=True)

    account_name: str = Field(min_length=1)
    asset_type: AssetType
    column_index: int = Field(ge=0)


class ParsedBalanceSheet(BaseModel):
    model_config = ConfigDict(frozen=True)

    accounts: list[AccountColumn]
    account_snapshots: list[AccountSnapshot]


def parse_balance_sheet_csv(path: str | Path) -> ParsedBalanceSheet:
    """Parse a CSV file whose first row contains balance-sheet account names."""
    with Path(path).open(newline="", encoding="utf-8-sig") as csv_file:
        return parse_balance_sheet_rows(csv.reader(csv_file))


def parse_balance_sheet_rows(rows: Iterable[Sequence[str]]) -> ParsedBalanceSheet:
    """Parse account headers and row balances into validated snapshots."""
    iterator = iter(rows)
    try:
        header_row = next(iterator)
    except StopIteration as exc:
        raise ValueError("balance sheet CSV is empty") from exc

    accounts = extract_account_columns(header_row)
    snapshots: list[AccountSnapshot] = []

    for row in iterator:
        timestamp = _parse_snapshot_timestamp(_cell(row, 0))
        if timestamp is None:
            continue

        for account in accounts:
            balance = _parse_balance(_cell(row, account.column_index))
            if balance is None:
                continue

            snapshots.append(
                AccountSnapshot(
                    account_name=account.account_name,
                    balance=balance,
                    asset_type=account.asset_type,
                    timestamp=timestamp,
                )
            )

    return ParsedBalanceSheet(accounts=accounts, account_snapshots=snapshots)


def extract_account_columns(header_row: Sequence[str]) -> list[AccountColumn]:
    """Extract unique account headers from the first CSV row."""
    accounts: list[AccountColumn] = []
    seen: set[str] = set()

    for column_index, raw_header in enumerate(header_row):
        header = raw_header.strip()
        if column_index == 0 or not header or _is_aggregate_header(header):
            continue

        normalized = header.casefold()
        if normalized in seen:
            continue

        seen.add(normalized)
        accounts.append(
            AccountColumn(
                account_name=header,
                asset_type=infer_asset_type(header),
                column_index=column_index,
            )
        )

    return accounts


def infer_asset_type(account_name: str) -> AssetType:
    """Infer the asset type from an account header."""
    normalized = account_name.casefold()
    if "529" in normalized:
        return AssetType.EDUCATION_529
    if "roth" in normalized:
        return AssetType.ROTH
    if "401k" in normalized or "401(k)" in normalized or "ira" in normalized:
        return AssetType.PRE_TAX
    return AssetType.TAXABLE


def build_ui_account_mapping_preview(
    parsed_balance_sheet: ParsedBalanceSheet,
    account_name: str,
    sample_size: int = 3,
) -> dict[str, Any]:
    """Build a small JSON-serializable account mapping preview for UI checks."""
    account = next(
        (
            item
            for item in parsed_balance_sheet.accounts
            if item.account_name.casefold() == account_name.casefold()
        ),
        None,
    )
    if account is None:
        raise ValueError(f"account header not found: {account_name}")

    matching_snapshots = [
        snapshot
        for snapshot in parsed_balance_sheet.account_snapshots
        if snapshot.account_name == account.account_name
    ]

    return {
        "accountName": account.account_name,
        "assetType": account.asset_type.value,
        "columnIndex": account.column_index,
        "snapshotCount": len(matching_snapshots),
        "sampleSnapshots": [
            {
                "accountName": snapshot.account_name,
                "balance": float(snapshot.balance),
                "assetType": snapshot.asset_type.value,
                "timestamp": snapshot.timestamp.isoformat(),
            }
            for snapshot in matching_snapshots[:sample_size]
        ],
    }


def _cell(row: Sequence[str], index: int) -> str:
    if index >= len(row):
        return ""
    return row[index].strip()


def _is_aggregate_header(header: str) -> bool:
    normalized = header.casefold()
    return any(term in normalized for term in AGGREGATE_HEADER_TERMS)


def _parse_snapshot_timestamp(value: str) -> datetime | None:
    if not value:
        return None

    for date_format in ("%B %Y", "%b %Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            parsed = datetime.strptime(value, date_format)
        except ValueError:
            continue
        return parsed.replace(tzinfo=UTC)

    return None


def _parse_balance(value: str) -> Decimal | None:
    if not value:
        return None

    cleaned = value.replace("$", "").replace(",", "").strip()
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = f"-{cleaned[1:-1]}"

    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"invalid balance value: {value}") from exc
