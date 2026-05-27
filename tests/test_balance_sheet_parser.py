from ingestion import (
    build_ui_account_mapping_preview,
    extract_account_columns,
    parse_balance_sheet_rows,
)
from schemas import AssetType


def test_extract_account_columns_ignores_blank_and_aggregate_headers() -> None:
    accounts = extract_account_columns(
        [
            "",
            "House",
            "LOL 401K",
            "Kelsi Roth",
            "Total",
            "",
            "Kyla 529",
            "Retirement Total (include Other Edward Jones)",
        ]
    )

    assert [account.account_name for account in accounts] == [
        "House",
        "LOL 401K",
        "Kelsi Roth",
        "Kyla 529",
    ]
    assert accounts[1].asset_type == AssetType.PRE_TAX


def test_parse_balance_sheet_rows_maps_account_time_series() -> None:
    parsed = parse_balance_sheet_rows(
        [
            ["", "House", "LOL 401K", "Kelsi Roth", "Total"],
            ["August 2017", "0", "50,200", "24,800", "144,200"],
            ["December 2017", "0", "57,700", "26,400", "171,200"],
            ["", "", "", "", ""],
        ]
    )

    lol_snapshots = [
        snapshot
        for snapshot in parsed.account_snapshots
        if snapshot.account_name == "LOL 401K"
    ]

    assert len(lol_snapshots) == 2
    assert lol_snapshots[0].balance == 50200
    assert lol_snapshots[0].asset_type == AssetType.PRE_TAX
    assert lol_snapshots[0].timestamp.isoformat() == "2017-08-01T00:00:00+00:00"


def test_build_ui_account_mapping_preview_confirms_lol_401k_pre_tax() -> None:
    parsed = parse_balance_sheet_rows(
        [
            ["", "House", "LOL 401K", "Total"],
            ["August 2017", "0", "50,200", "50,200"],
            ["December 2017", "0", "57,700", "57,700"],
        ]
    )

    preview = build_ui_account_mapping_preview(parsed, "LOL 401K")

    assert preview["accountName"] == "LOL 401K"
    assert preview["assetType"] == "Pre-Tax"
    assert preview["snapshotCount"] == 2
    assert preview["sampleSnapshots"][0]["balance"] == 50200.0
