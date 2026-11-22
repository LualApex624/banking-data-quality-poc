import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SEED = 2027

CURRENCIES = ["EUR", "USD", "GBP", "JPY", "CHF"]
STATUSES = ["NEW", "CONFIRMED", "SETTLED", "CANCELLED"]

RULES = {
    "R1": ("trade_id renseigné et unique", "trade_id", "Complétude, unicité", "Haute", "Responsable Opérations"),
    "R2": ("quantity strictement positive", "quantity", "Validité", "Haute", "Responsable Front Office"),
    "R3": ("price strictement positif", "price", "Validité", "Haute", "Responsable Front Office"),
    "R4": ("currency dans la liste autorisée", "currency", "Validité", "Moyenne", "Responsable Référentiel"),
    "R5": ("settlement_date non antérieure à trade_date", "settlement_date", "Cohérence", "Haute", "Responsable Règlement"),
    "R6": ("status dans les valeurs autorisées", "status", "Validité", "Moyenne", "Responsable Référentiel"),
}


def load_trades():
    return pd.read_csv(HERE / "trades.csv", keep_default_na=False, na_values=[""])


def check_r1(t):
    missing = t.trade_id.isna()
    duplicate = t.trade_id.notna() & t.trade_id.duplicated(keep="first")
    observed = np.where(missing, "vide", "doublon " + t.trade_id.fillna(""))
    return missing | duplicate, pd.Series(observed, index=t.index)


def check_r2(t):
    return t.quantity.isna() | (t.quantity <= 0), t.quantity.astype(str)


def check_r3(t):
    return t.price.isna() | (t.price <= 0), t.price.astype(str)


def check_r4(t):
    return ~t.currency.isin(CURRENCIES), t.currency.fillna("vide")


def check_r5(t):
    trade = pd.to_datetime(t.trade_date)
    settlement = pd.to_datetime(t.settlement_date)
    return settlement < trade, t.settlement_date + " avant " + t.trade_date


def check_r6(t):
    return ~t.status.isin(STATUSES), t.status.fillna("vide")


CHECKS = {"R1": check_r1, "R2": check_r2, "R3": check_r3, "R4": check_r4, "R5": check_r5, "R6": check_r6}


def detect(trades):
    parts = []
    for rule_id, check in CHECKS.items():
        mask, observed = check(trades)
        parts.append(
            pd.DataFrame(
                {
                    "row_id": trades.index[mask] + 1,
                    "rule_id": rule_id,
                    "observed_value": observed[mask].to_numpy(),
                }
            )
        )
    found = pd.concat(parts).sort_values(["row_id", "rule_id"], ignore_index=True)

    found["trade_id"] = trades.trade_id.reindex(found.row_id - 1).to_numpy()
    found["source_system"] = trades.source_system.reindex(found.row_id - 1).to_numpy()
    found["rule_label"] = found.rule_id.map(lambda r: RULES[r][0])
    found["field"] = found.rule_id.map(lambda r: RULES[r][1])
    found["dimension"] = found.rule_id.map(lambda r: RULES[r][2])
    found["criticality"] = found.rule_id.map(lambda r: RULES[r][3])
    found["owner"] = found.rule_id.map(lambda r: RULES[r][4])
    found.insert(0, "anomaly_id", [f"A{i:04d}" for i in range(1, len(found) + 1)])
    return simulate_lifecycle(found)


def simulate_lifecycle(found):
    rng = np.random.default_rng(SEED)
    n = len(found)
    detected = pd.Timestamp("2026-11-01") + pd.to_timedelta(rng.integers(0, 10, n), unit="D")
    fixed = rng.random(n) < 0.6
    resolved = detected + pd.to_timedelta(rng.integers(1, 11, n), unit="D")

    found["status"] = np.where(fixed, "FIXED", "OPEN")
    found["detected_date"] = detected.strftime("%Y-%m-%d")
    found["resolved_date"] = np.where(fixed, resolved.strftime("%Y-%m-%d"), "")

    columns = [
        "anomaly_id", "row_id", "trade_id", "rule_id", "rule_label", "field", "dimension",
        "criticality", "observed_value", "source_system", "status", "owner",
        "detected_date", "resolved_date",
    ]
    return found[columns]


def reconcile(anomalies, n_trades):
    injected = pd.read_csv(HERE / "injected_counts.csv").groupby("rule").injected.sum()
    detected = anomalies.groupby("rule_id").size().reindex(injected.index, fill_value=0)

    print(f"{'Règle':<6}{'Libellé':<46}{'Criticité':<11}{'Détectées':>10}{'Injectées':>10}{'Écart':>7}")
    ok = True
    for rule_id in injected.index:
        gap = int(detected[rule_id] - injected[rule_id])
        ok = ok and gap == 0
        print(f"{rule_id:<6}{RULES[rule_id][0]:<46}{RULES[rule_id][3]:<11}{detected[rule_id]:>10}{injected[rule_id]:>10}{gap:>7}")

    bad = anomalies.row_id.nunique()
    print(f"\nEnregistrements non conformes : {bad} sur {n_trades}")
    print(f"Enregistrements conformes     : {n_trades - bad}")
    print(f"Taux de conformité            : {(n_trades - bad) / n_trades:.1%}")
    return ok


def main():
    trades = load_trades()
    anomalies = detect(trades)
    anomalies.to_csv(HERE / "anomalies.csv", index=False)
    print(f"{len(anomalies)} lignes écrites dans anomalies.csv\n")
    if not reconcile(anomalies, len(trades)):
        print("\nLes comptes détectés ne correspondent pas aux comptes injectés")
        sys.exit(1)


if __name__ == "__main__":
    main()
