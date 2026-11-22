from pathlib import Path

import pandas as pd
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

HERE = Path(__file__).parent
TARGET = HERE / "dashboard_donnees.xlsx"

ANOMALY_COLUMNS = [
    "anomaly_id", "row_id", "rule_id", "rule_label", "field", "dimension", "criticality",
    "observed_value", "status", "owner", "detected_date", "resolved_date",
]


def build_operations():
    trades = pd.read_csv(HERE / "trades.csv", keep_default_na=False, na_values=[""])
    trades.insert(0, "row_id", range(1, len(trades) + 1))
    trades["trade_month"] = trades.trade_date.str[:7]
    for column in ["trade_date", "settlement_date"]:
        trades[column] = pd.to_datetime(trades[column])
    return trades


def build_anomalies():
    anomalies = pd.read_csv(HERE / "anomalies.csv", keep_default_na=False, na_values=[""])
    for column in ["detected_date", "resolved_date"]:
        anomalies[column] = pd.to_datetime(anomalies[column])
    return anomalies[ANOMALY_COLUMNS]


def add_table(sheet, name, frame):
    last_column = get_column_letter(frame.shape[1])
    table = Table(displayName=name, ref=f"A1:{last_column}{len(frame) + 1}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    sheet.add_table(table)
    for index, column in enumerate(frame.columns, start=1):
        width = max(len(column), int(frame[column].astype(str).str.len().quantile(0.9))) + 2
        sheet.column_dimensions[get_column_letter(index)].width = min(width, 46)
    sheet.freeze_panes = "A2"


def main():
    operations = build_operations()
    anomalies = build_anomalies()

    with pd.ExcelWriter(TARGET, engine="openpyxl", datetime_format="yyyy-mm-dd") as writer:
        operations.to_excel(writer, sheet_name="operations", index=False)
        anomalies.to_excel(writer, sheet_name="anomalies", index=False)
        add_table(writer.sheets["operations"], "operations", operations)
        add_table(writer.sheets["anomalies"], "anomalies", anomalies)

    print(f"operations : {len(operations)} lignes")
    print(f"anomalies  : {len(anomalies)} lignes")


if __name__ == "__main__":
    main()
