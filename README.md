# Contrôle qualité sur 2 000 opérations financières

Petit projet pour montrer, de bout en bout, comment on détecte des anomalies de données, comment on les documente et comment on suit leur résolution. Tout est synthétique : aucune donnée réelle, des responsables et des statuts fictifs.

## Ce que fait le projet

1. `generate_data.py` fabrique 2 000 opérations avec une graine fixe, puis corrompt 436 lignes de sept façons connues. Les comptes injectés sont gardés dans `injected_counts.csv`.
2. `rules.py` applique six règles en pandas et écrit le journal `anomalies.csv`.
3. `rules.sql` refait les mêmes règles en SQL avec DuckDB, et `compare_sql.py` compare les deux résultats ligne par ligne.
4. `dictionnaire_donnees.xlsx` décrit les dix champs, les cinq données critiques et la criticité de chaque règle.
5. `processus.bpmn` décrit le traitement d'une anomalie, de la détection à la clôture.

## Résultats

| Règle | Contrôle | Anomalies |
|---|---|---|
| R1 | trade_id renseigné et unique | 140 |
| R2 | quantity strictement positive | 48 |
| R3 | price strictement positif | 78 |
| R4 | currency dans la liste autorisée | 41 |
| R5 | settlement_date non antérieure à trade_date | 66 |
| R6 | status dans les valeurs autorisées | 63 |

436 opérations sont non conformes, 1 564 sont conformes, soit 78,2 % de conformité. Les comptes détectés égalent les comptes injectés pour chaque règle, et Python et SQL trouvent exactement les mêmes 436 couples (ligne, règle). Le tableau est dans `reconciliation.xlsx`.

## Les outils : utilisés ou remplacés

| Outil | Statut | Pourquoi |
|---|---|---|
| Python, pandas | Utilisé | Implémentation de référence des règles |
| SQL, DuckDB | Utilisé | Seconde implémentation, pour vérifier la première |
| Excel | Utilisé | Dictionnaire de données et réconciliation |
| Informatica | Conçu, pas exécuté | Mon organisation n'a que le Hosted Agent, qui ne voit pas un fichier local. Lire `trades.csv` demande un Secure Agent, qui s'installe sous Windows ou Linux et pas sur mon Mac. Le mapping est décrit dans `informatica_workflow.md` et la colonne Informatica de la réconciliation est vide, volontairement |
| Power BI | En cours, version en ligne | Power BI Desktop n'existe pas sur Mac. Les données sont importées, le modèle est relié et les mesures sont écrites dans `dashboard/mesures.dax`. Le rapport n'est pas terminé, et un rapport créé en ligne ne s'exporte pas en `.pbix` |
| bpmn.io | Utilisé | Remplace iGrafx, même norme BPMN 2.0 |
| Zeenea | Non accessible | Je n'y ai pas eu accès. Le dictionnaire Excel joue le rôle d'un catalogue : définition, responsable, donnée critique, règle associée |

## Lancer le projet

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python generate_data.py
python rules.py
python compare_sql.py
```

`rules.py` s'arrête avec une erreur si un compte détecté diffère du compte injecté, et `compare_sql.py` fait de même si Python et SQL divergent.

## Pour aller plus loin

* `GUIDE.md` explique chaque étape, ce qu'il faut en retenir, et liste les commits.
* `appris_limites_questions.md` dit ce que j'ai appris, ce que ce travail ne prouve pas, et ce que je demanderais à l'équipe.
