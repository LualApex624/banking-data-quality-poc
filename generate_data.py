from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
N_ROWS = 2000
MIN_DUPLICATE_ROW = 100

INSTRUMENTS = ["EQUITY", "BOND", "FX", "DERIVATIVE"]
CURRENCIES = ["EUR", "USD", "GBP", "JPY", "CHF"]
STATUSES = ["NEW", "CONFIRMED", "SETTLED", "CANCELLED"]
SYSTEMS = ["SYS_A", "SYS_B", "SYS_C"]

PRICE_RANGES = {
    "EQUITY": (5, 500, 2),
    "BOND": (90, 110, 2),
    "FX": (0.6, 1.6, 4),
    "DERIVATIVE": (0.5, 50, 2),
}

ANOMALY_TYPES = [
    ("trade_id manquant", "R1"),
    ("trade_id en doublon", "R1"),
    ("quantity négative ou nulle", "R2"),
    ("price négatif ou nul", "R3"),
    ("currency hors liste", "R4"),
    ("settlement_date avant trade_date", "R5"),
    ("status non conforme", "R6"),
]


def build_clean_trades(rng):
    start = pd.Timestamp("2026-01-01")
    span = (pd.Timestamp("2026-10-31") - start).days
    trade_date = start + pd.to_timedelta(rng.integers(0, span + 1, N_ROWS), unit="D")
    trade_date = trade_date.sort_values()
    settlement_date = trade_date + pd.to_timedelta(rng.integers(1, 4, N_ROWS), unit="D")

    instrument = rng.choice(INSTRUMENTS, N_ROWS, p=[0.40, 0.25, 0.20, 0.15])
    price = np.empty(N_ROWS)
    for name, (low, high, decimals) in PRICE_RANGES.items():
        mask = instrument == name
        price[mask] = np.round(rng.uniform(low, high, mask.sum()), decimals)

    return pd.DataFrame(
        {
            "trade_id": [f"T{i:06d}" for i in range(1, N_ROWS + 1)],
            "counterparty_id": [f"CP{i:04d}" for i in rng.integers(1, 61, N_ROWS)],
            "instrument_type": instrument,
            "trade_date": trade_date.strftime("%Y-%m-%d"),
            "settlement_date": settlement_date.strftime("%Y-%m-%d"),
            "quantity": rng.integers(1, 10_001, N_ROWS),
            "price": price,
            "currency": rng.choice(CURRENCIES, N_ROWS),
            "status": rng.choice(STATUSES, N_ROWS, p=[0.15, 0.30, 0.45, 0.10]),
            "source_system": rng.choice(SYSTEMS, N_ROWS),
        }
    )


def pick_rows(rng, counts):
    duplicates = rng.choice(
        np.arange(MIN_DUPLICATE_ROW, N_ROWS), counts["trade_id en doublon"], replace=False
    )
    remaining = np.setdiff1d(np.arange(N_ROWS), duplicates)
    others = [name for name, _ in ANOMALY_TYPES if name != "trade_id en doublon"]
    chosen = rng.choice(remaining, sum(counts[name] for name in others), replace=False)

    rows = {"trade_id en doublon": duplicates}
    start = 0
    for name in others:
        rows[name] = chosen[start : start + counts[name]]
        start += counts[name]
    return rows


def inject_anomalies(trades, rng):
    trades = trades.copy()
    counts = {name: int(rng.integers(40, 81)) for name, _ in ANOMALY_TYPES}
    rows = pick_rows(rng, counts)
    touched = np.concatenate(list(rows.values()))

    trades.loc[rows["trade_id manquant"], "trade_id"] = None

    available = np.setdiff1d(np.arange(N_ROWS), touched)
    for target in np.sort(rows["trade_id en doublon"]):
        source = rng.choice(available[available < target])
        available = available[available != source]
        trades.loc[target, "trade_id"] = trades.loc[source, "trade_id"]

    idx = rows["quantity négative ou nulle"]
    trades.loc[idx, "quantity"] = rng.integers(-500, 1, len(idx))

    idx = rows["price négatif ou nul"]
    bad_price = np.where(rng.random(len(idx)) < 0.3, 0.0, -np.round(rng.uniform(0.5, 100, len(idx)), 2))
    trades.loc[idx, "price"] = bad_price

    idx = rows["currency hors liste"]
    trades.loc[idx, "currency"] = rng.choice(["XXX", ""], len(idx))

    idx = rows["settlement_date avant trade_date"]
    trade_date = pd.to_datetime(trades.loc[idx, "trade_date"])
    shift = pd.to_timedelta(rng.integers(1, 6, len(idx)), unit="D")
    trades.loc[idx, "settlement_date"] = (trade_date - shift).dt.strftime("%Y-%m-%d")

    idx = rows["status non conforme"]
    trades.loc[idx, "status"] = rng.choice(["PENDING_X", "REJECTED", "DONE"], len(idx))

    return trades, counts


def main():
    here = Path(__file__).parent
    rng = np.random.default_rng(SEED)

    trades, counts = inject_anomalies(build_clean_trades(rng), rng)
    trades.to_csv(here / "trades.csv", index=False)

    injected = pd.DataFrame(
        [(name, rule, counts[name]) for name, rule in ANOMALY_TYPES],
        columns=["anomaly_type", "rule", "injected"],
    )
    injected.to_csv(here / "injected_counts.csv", index=False)

    print(f"{len(trades)} opérations écrites dans trades.csv\n")
    print("Anomalies injectées")
    for name, rule in ANOMALY_TYPES:
        print(f"  {rule}  {name:<36}{counts[name]:>4}  ({counts[name] / N_ROWS:.1%})")
    print(f"\nLignes touchées : {sum(counts.values())} sur {N_ROWS}")


if __name__ == "__main__":
    main()
