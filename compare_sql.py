import sys
from pathlib import Path

import duckdb
import pandas as pd

HERE = Path(__file__).parent


def main():
    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{HERE}'")
    con.execute((HERE / "rules.sql").read_text(encoding="utf-8"))

    sql_pairs = set(con.execute("SELECT row_id, rule_id FROM anomalies_sql").fetchall())
    python = pd.read_csv(HERE / "anomalies.csv", keep_default_na=False)
    python_pairs = set(zip(python.row_id, python.rule_id))

    sql_counts = pd.Series([rule for _, rule in sql_pairs]).value_counts()
    python_counts = python.rule_id.value_counts()

    print(f"{'Règle':<8}{'Python':>8}{'SQL':>8}")
    for rule_id in sorted(python_counts.index):
        print(f"{rule_id:<8}{python_counts[rule_id]:>8}{sql_counts.get(rule_id, 0):>8}")

    only_sql = sql_pairs - python_pairs
    only_python = python_pairs - sql_pairs
    print(f"\nCouples (row_id, règle) : {len(python_pairs)} en Python, {len(sql_pairs)} en SQL")
    print(f"Seulement en SQL : {len(only_sql)}   Seulement en Python : {len(only_python)}")

    if only_sql or only_python:
        sys.exit(1)
    print("Python et SQL détectent exactement les mêmes lignes")


if __name__ == "__main__":
    main()
