CREATE OR REPLACE TABLE trades AS
SELECT row_number() OVER () AS row_id, *
FROM read_csv(
    'trades.csv',
    header = true,
    columns = {
        'trade_id': 'VARCHAR',
        'counterparty_id': 'VARCHAR',
        'instrument_type': 'VARCHAR',
        'trade_date': 'DATE',
        'settlement_date': 'DATE',
        'quantity': 'BIGINT',
        'price': 'DOUBLE',
        'currency': 'VARCHAR',
        'status': 'VARCHAR',
        'source_system': 'VARCHAR'
    }
);

CREATE OR REPLACE TABLE rules AS
SELECT * FROM (VALUES
    ('R1', 'trade_id renseigné et unique', 'Haute'),
    ('R2', 'quantity strictement positive', 'Haute'),
    ('R3', 'price strictement positif', 'Haute'),
    ('R4', 'currency dans la liste autorisée', 'Moyenne'),
    ('R5', 'settlement_date non antérieure à trade_date', 'Haute'),
    ('R6', 'status dans les valeurs autorisées', 'Moyenne')
) AS r(rule_id, rule_label, criticality);

CREATE OR REPLACE TABLE anomalies_sql AS
SELECT row_id, 'R1' AS rule_id
FROM trades
WHERE trade_id IS NULL

UNION ALL
SELECT row_id, 'R1'
FROM (
    SELECT row_id, row_number() OVER (PARTITION BY trade_id ORDER BY row_id) AS occurrence
    FROM trades
    WHERE trade_id IS NOT NULL
)
WHERE occurrence > 1

UNION ALL
SELECT row_id, 'R2'
FROM trades
WHERE quantity IS NULL OR quantity <= 0

UNION ALL
SELECT row_id, 'R3'
FROM trades
WHERE price IS NULL OR price <= 0

UNION ALL
SELECT row_id, 'R4'
FROM trades
WHERE currency IS NULL OR currency NOT IN ('EUR', 'USD', 'GBP', 'JPY', 'CHF')

UNION ALL
SELECT row_id, 'R5'
FROM trades
WHERE settlement_date < trade_date

UNION ALL
SELECT row_id, 'R6'
FROM trades
WHERE status IS NULL OR status NOT IN ('NEW', 'CONFIRMED', 'SETTLED', 'CANCELLED');

SELECT r.rule_id, r.rule_label, r.criticality, count(a.row_id) AS detected
FROM rules r
LEFT JOIN anomalies_sql a USING (rule_id)
GROUP BY ALL
ORDER BY r.rule_id;
