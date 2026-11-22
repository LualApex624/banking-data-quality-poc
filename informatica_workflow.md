# Workflow Informatica prévu

Statut : conçu, non exécuté. Les expressions ci-dessous n'ont pas été testées dans l'outil. Les chiffres de référence sont ceux de Python et de SQL, qui concordent ligne à ligne.

## Pourquoi le workflow n'a pas été exécuté

Ce que j'ai constaté dans mon organisation Informatica Intelligent Cloud Services :

* un seul environnement d'exécution existe, l'Informatica Cloud Hosted Agent, qui tourne chez Informatica
* une connexion Flat File lit le fichier à travers un Secure Agent, un programme installé sur une machine qui a accès au fichier
* le Secure Agent s'installe sous Windows ou Linux, et la documentation ne mentionne pas macOS, alors que mon poste est un Mac
* le Hosted Agent n'a aucun accès à mon disque local, donc `trades.csv` ne peut pas lui être fourni
* les connecteurs proposés par l'essai sont Flat File, FTP/SFTP, MS Access, MySQL, ODBC, Oracle, SAP, SQL Server et Web Service, sans stockage cloud de fichiers

Dans un usage réel, le Secure Agent serait installé sur un serveur proche des données, et le CSV serait déposé sur ce serveur.

## Mapping prévu : m_controle_qualite_trades

1. **Source Flat File `trades.csv`.** Les 10 champs sont déclarés avec leur type : texte pour les identifiants, date au format AAAA-MM-JJ pour `trade_date` et `settlement_date`, entier pour `quantity`, décimal pour `price`. C'est ici qu'on vérifie les types avant d'appliquer les règles.

2. **Expression `exp_row_id`.** Elle numérote les lignes dans l'ordre du fichier.

   | Port | Type | Expression |
   |---|---|---|
   | v_row | Variable | v_row + 1 |
   | row_id | Sortie | v_row |

3. **Sorter `srt_trade_id`.** Tri par `trade_id` croissant, puis par `row_id` croissant. Les doublons se retrouvent côte à côte, et la première occurrence reste la plus ancienne dans le fichier.

4. **Expression `exp_regles`.** Les ports variables sont évalués de haut en bas, donc `v_prev_id` doit rester placé sous `v_is_dup`. À ce moment, `v_prev_id` contient encore l'identifiant de la ligne précédente.

   | Port | Type | Expression |
   |---|---|---|
   | v_is_dup | Variable | IIF(NOT ISNULL(trade_id) AND trade_id = v_prev_id, 1, 0) |
   | v_prev_id | Variable | trade_id |
   | o_r1 | Sortie | IIF(ISNULL(trade_id) OR LENGTH(LTRIM(RTRIM(trade_id))) = 0 OR v_is_dup = 1, 1, 0) |
   | o_r2 | Sortie | IIF(ISNULL(quantity) OR quantity <= 0, 1, 0) |
   | o_r3 | Sortie | IIF(ISNULL(price) OR price <= 0, 1, 0) |
   | o_r4 | Sortie | IIF(ISNULL(currency) OR LENGTH(LTRIM(RTRIM(currency))) = 0 OR NOT IN(currency, 'EUR', 'USD', 'GBP', 'JPY', 'CHF', 1), 1, 0) |
   | o_r5 | Sortie | IIF(NOT ISNULL(settlement_date) AND NOT ISNULL(trade_date) AND DATE_COMPARE(settlement_date, trade_date) < 0, 1, 0) |
   | o_r6 | Sortie | IIF(ISNULL(status) OR LENGTH(LTRIM(RTRIM(status))) = 0 OR NOT IN(status, 'NEW', 'CONFIRMED', 'SETTLED', 'CANCELLED', 1), 1, 0) |
   | o_total | Sortie | o_r1 + o_r2 + o_r3 + o_r4 + o_r5 + o_r6 |

   Le dernier argument de `IN` vaut 1 pour que la comparaison respecte la casse.

5. **Router `rtr_conformite`.** Une ligne entre dans tous les groupes dont la condition est vraie.

   | Groupe | Condition |
   |---|---|
   | CONFORME | o_total = 0 |
   | R1 à R6 | o_r1 = 1, puis o_r2 = 1, et ainsi de suite |

6. **Cible des enregistrements conformes.** Le groupe CONFORME alimente `trades_propres.csv`, avec les 10 colonnes d'origine.

7. **Cible du journal d'anomalies.** Chaque groupe R1 à R6 passe par une expression qui ajoute `rule_id`, `rule_label` et `criticality` en constantes, avec les libellés du fichier `rules.py`. Un Union rassemble les six branches, et la cible `anomalies_informatica.csv` reçoit une ligne par enregistrement et par règle violée.

8. **Résumé par règle.** Un Aggregator groupé sur `rule_id` compte les lignes du journal et alimente `resume_regles.csv`. C'est ce fichier qui remplirait la colonne Informatica de `reconciliation.xlsx`.

## Résultat attendu

| Règle | Anomalies attendues |
|---|---|
| R1 | 140 |
| R2 | 48 |
| R3 | 78 |
| R4 | 41 |
| R5 | 66 |
| R6 | 63 |

Le fichier des enregistrements conformes devrait contenir 1 564 lignes et le journal d'anomalies 436 lignes.

## Points de vigilance à l'exécution

* **Champs vides.** Selon la configuration de la source, un champ vide arrive comme `NULL` ou comme chaîne vide. Les expressions testent les deux cas pour cette raison.
* **Ordre des lignes.** Le `row_id` suppose une lecture du fichier dans l'ordre, sur une seule partition. Sans cela, il ne correspondrait plus à celui de Python et de SQL.
* **Dates.** Un format de date qui ne correspond pas à celui déclaré dans la source ferait échouer la lecture de la ligne ou produirait des dates nulles, ce qui fausserait R5.
* **Si un écart apparaît**, les pistes à explorer dans l'ordre sont les champs vides, le format des dates, puis la façon dont les doublons sont départagés.
