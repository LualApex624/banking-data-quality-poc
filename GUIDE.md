# Guide de réalisation

Notes de travail pour suivre le POC étape par étape. Chaque étape dit ce qui est fait, ce qu'il faut en retenir et quel commit la matérialise. Le README, lui, tient sur une page et sert à la présentation.

## Cadre

Le POC simule le travail d'une équipe Oversight, Quality & Controls : détecter des anomalies dans des données, les documenter, les corriger et suivre leur résolution. Tout part d'une seule table de 2 000 opérations financières et de six règles de qualité.

Principe directeur : Python et SQL servent de référence. Les chiffres d'Informatica doivent retomber sur les leurs, ou l'écart doit être expliqué.

## Outils réellement utilisés

| Outil | Statut | Remarque |
|---|---|---|
| Python (pandas) | Utilisé | Génération des données, règles, journal d'anomalies |
| SQL (DuckDB) | Utilisé | Seconde vérification des règles |
| Excel | Utilisé | Dictionnaire de données, réconciliation |
| Informatica | Accès obtenu | Utilisé à l'étape 6, avec Python et SQL comme référence |
| Power BI | Version en ligne | Power BI Desktop ne tourne que sous Windows, ce poste est un Mac. Le rapport est construit dans le navigateur |
| bpmn.io | Utilisé | Remplace iGrafx, choix assumé : même norme BPMN 2.0 |
| Zeenea | Non accessible | Remplacé par un dictionnaire Excel construit comme un catalogue |

## Étape 1. Accès aux outils

Plus de demande d'essai iGrafx : le BPMN sera dessiné dans bpmn.io. L'accès à Informatica est déjà obtenu et Power BI sera utilisé en ligne.

Conséquence pour Power BI : un rapport créé dans le navigateur ne s'exporte pas en `dashboard.pbix`. Le livrable L6 sera donc remplacé par des captures et un export PDF du rapport en ligne, et le README le dira.

## Étape 2. Données synthétiques

Fichiers : `generate_data.py`, `trades.csv`, `injected_counts.csv`

Ce que fait le script :
* il fabrique 2 000 opérations propres, avec une graine fixe (`SEED = 2026`), donc le CSV est identique à chaque exécution
* il choisit ensuite des lignes distinctes pour chaque type d'anomalie et les corrompt
* il affiche le nombre injecté par type et l'enregistre dans `injected_counts.csv`

À retenir :
* **Pourquoi des lignes distinctes.** Une ligne ne porte qu'une anomalie, donc le nombre détecté par une règle doit être exactement le nombre injecté. C'est ce qui rend la réconciliation de l'étape 3 vérifiable.
* **Pourquoi une graine fixe.** Sans elle, chaque exécution donnerait un autre fichier et les chiffres du reste du projet changeraient.
* **Le doublon.** On copie le `trade_id` d'une ligne située plus haut dans le fichier. La règle signalera la seconde occurrence, celle qui a réellement été injectée. En vrai, rien ne dit laquelle des deux lignes est la mauvaise : c'est une hypothèse à assumer et à documenter.
* **Pourquoi `injected_counts.csv`.** C'est la vérité de référence. Il ne fait pas partie du jeu de données métier, il sert uniquement à contrôler les règles.
* **R1 vaut deux types d'anomalie.** Un identifiant manquant et un identifiant en doublon sont deux contrôles pour une seule règle.

Comptes injectés avec la graine retenue :

| Règle | Anomalie | Injectées |
|---|---|---|
| R1 | trade_id manquant | 69 |
| R1 | trade_id en doublon | 71 |
| R2 | quantity négative ou nulle | 48 |
| R3 | price négatif ou nul | 78 |
| R4 | currency hors liste | 41 |
| R5 | settlement_date avant trade_date | 66 |
| R6 | status non conforme | 63 |

Au total 436 lignes sur 2 000 sont touchées. R1 doit donc remonter 140 lignes.

## Étape 3. Règles de qualité en pandas

Fichiers : `rules.py`, `anomalies.csv`

Ce que fait le script :
* il lit `trades.csv` et applique les six règles, une fonction par règle
* il écrit `anomalies.csv`, une ligne par enregistrement et par règle violée
* il compare ses comptes à `injected_counts.csv` et s'arrête en erreur au moindre écart

Résultat obtenu :

| Règle | Contrôle | Criticité | Détectées | Injectées |
|---|---|---|---|---|
| R1 | trade_id renseigné et unique | Haute | 140 | 140 |
| R2 | quantity strictement positive | Haute | 48 | 48 |
| R3 | price strictement positif | Haute | 78 | 78 |
| R4 | currency dans la liste autorisée | Moyenne | 41 | 41 |
| R5 | settlement_date non antérieure à trade_date | Haute | 66 | 66 |
| R6 | status dans les valeurs autorisées | Moyenne | 63 | 63 |

436 enregistrements sur 2 000 sont non conformes, soit 1 564 conformes et un taux de conformité de 78,2 %.

À retenir :
* **Une règle, un libellé.** Les libellés sont définis une seule fois dans `RULES`. Ce sont eux qui devront apparaître à l'identique dans le SQL, Informatica, le dictionnaire et le dashboard.
* **Un enregistrement peut violer plusieurs règles.** C'est pour cela que `anomalies.csv` a une ligne par couple enregistrement et règle, et pas une ligne par enregistrement. Ici chaque ligne ne porte qu'une anomalie, donc 436 lignes pour 436 enregistrements.
* **Le piège des valeurs vides.** Un champ vide est lu comme `NaN`. `NaN` n'est ni dans une liste ni supérieur à zéro, donc `~isin(...)` le signale bien pour `currency` et `status`. À l'inverse, `duplicated()` considère deux `NaN` comme des doublons : sans `notna()` devant, les 69 identifiants vides seraient comptés deux fois, une fois comme manquants et une fois comme doublons.
* **Hypothèse sur les valeurs nulles.** Une `quantity` ou un `price` vide serait signalé par R2 et R3, car une valeur absente n'est pas strictement positive. Le jeu de données n'en contient pas.
* **Ce qui est simulé.** Le statut (`OPEN` ou `FIXED`), le responsable, la date de détection et la date de résolution sont tirés au hasard avec une graine fixe. Le responsable est attribué par règle et ses intitulés sont fictifs. Il n'y a que deux statuts, et les anomalies ouvertes sont celles qui ne sont pas `FIXED`.
* **Limite de R5.** Une date absente ou illisible ne serait pas signalée, car on ne peut pas la comparer. Les dates invalides au format texte sont hors périmètre dans le cahier des charges.
* **`row_id`** est la position de la ligne dans `trades.csv`, en partant de 1. C'est la seule clé fiable quand le `trade_id` est vide ou en doublon, et c'est elle qui permettra de rapprocher les résultats du SQL et d'Informatica.

## Étape 4. Règles de qualité en SQL

Fichiers : `rules.sql`, `compare_sql.py`

Ce que font les fichiers :
* `rules.sql` charge le CSV dans DuckDB avec des types explicites, applique les six règles et affiche le nombre d'anomalies par règle, avec le même libellé et la même criticité qu'en Python
* `compare_sql.py` exécute `rules.sql` et le compare à `anomalies.csv` couple par couple, pas seulement en totaux

Résultat obtenu : 436 couples (ligne, règle) en Python, 436 en SQL, aucune différence dans un sens ou dans l'autre.

À retenir :
* **Comparer les lignes, pas les totaux.** Deux méthodes peuvent trouver 140 anomalies sur R1 en se trompant sur des lignes différentes. La comparaison couple par couple le détecte, un simple total non.
* **`NULL NOT IN (...)` ne renvoie pas vrai.** En SQL, comparer une valeur absente à une liste donne `NULL`, et un `WHERE` rejette `NULL`. La version naïve de R4 ne trouve que 24 anomalies au lieu de 41, parce qu'elle rate les 17 devises vides. D'où le `IS NULL OR` explicite. C'est le même piège que `NaN` en pandas, avec un comportement opposé.
* **Le doublon en SQL.** `row_number() OVER (PARTITION BY trade_id ORDER BY row_id)` numérote les occurrences d'un même identifiant. Toute ligne dont le numéro dépasse 1 est une répétition, ce qui revient à garder la première occurrence. Sans le filtre `trade_id IS NOT NULL`, les identifiants vides seraient traités comme un même identifiant répété : 139 doublons au lieu de 71.
* **Types explicites à l'import.** Les colonnes sont déclarées une par une (`DATE`, `BIGINT`, `DOUBLE`). C'est le même réflexe qu'à l'import dans Informatica : vérifier les types avant d'appliquer les règles. Un type mal détecté fausse tout ce qui suit.
* **`row_id` en SQL.** `row_number() OVER ()` reproduit l'ordre du fichier. Le script de comparaison le confirme, puisque tous les couples concordent.

## Étape 5. Dictionnaire de données

Fichier : `dictionnaire_donnees.xlsx`

Contenu :
* feuille `Champs` : les 10 champs du CSV, avec définition métier, type, valeurs ou format, source, responsable fictif, donnée critique (oui ou non) et règle associée
* feuille `Règles` : les six règles avec leur dimension, leur criticité et une justification de cette criticité

Les cinq données critiques sont `trade_id`, `counterparty_id`, `trade_date`, `settlement_date` et `price`. Elles sont surlignées dans le fichier.

À retenir :
* **Le dictionnaire joue le rôle d'un catalogue.** Zeenea fait industriellement ce que fait ce fichier : décrire chaque donnée, dire d'où elle vient, qui en répond, si elle est critique et quelles règles la contrôlent. En construisant ces colonnes à la main, on voit quelles métadonnées un catalogue doit gérer.
* **Donnée critique et criticité d'une règle sont deux notions distinctes.** Une donnée critique est une désignation de gouvernance : elle alimente des processus ou des rapports importants et on la surveille de près. La criticité d'une règle mesure l'impact d'une erreur sur ce champ. Les deux se recoupent mais ne sont pas identiques.
* **Point à anticiper en entretien.** `price` est une donnée critique mais pas `quantity`, alors que R2 et R3 ont toutes deux une criticité Haute. La justification est dans la feuille `Règles` : quantité et prix déterminent ensemble le montant, donc une erreur sur l'un ou l'autre a un impact fort. Mais le choix de ne retenir que cinq données critiques laisse `quantity` de côté, et on peut le discuter. Il vaut mieux le dire soi-même que se le faire demander.
* **`counterparty_id` est critique mais sans règle.** Vérifier qu'une contrepartie existe demande un référentiel de contreparties, qui est hors périmètre. C'est une limite à nommer clairement dans le README.
* **Responsables fictifs.** Ce sont les mêmes intitulés que dans `anomalies.csv`, pour que le dictionnaire, le journal et le dashboard racontent la même chose.
* **À faire de ta main.** Relis les définitions métier et les justifications des criticités, et reformule-les avec tes mots. C'est ta réponse à la question « pourquoi ces criticités ? », elle doit sonner comme toi.

## Étape 6. Informatica, plan B appliqué

Fichiers : `informatica_workflow.md`, `reconciliation.xlsx`

Ce qui s'est passé : l'organisation Informatica n'a que le Hosted Agent comme environnement d'exécution. Lire un CSV local exige un Secure Agent, qui s'installe sous Windows ou Linux et pas sur ce Mac. Les connecteurs de l'essai ne comprennent aucun stockage cloud de fichiers. Le cahier des charges prévoit ce cas : le plan B documente les règles et le workflow, et montre l'implémentation Python et SQL.

Ce que contiennent les fichiers :
* `informatica_workflow.md` décrit le mapping complet, transformation par transformation, avec l'expression de chaque règle, le résultat attendu et les points de vigilance. Il dit clairement que rien n'a été exécuté.
* `reconciliation.xlsx` contient les colonnes injectées, Python et SQL remplies, et une colonne Informatica volontairement vide, avec la raison inscrite dans le fichier.

À retenir :
* **Hosted Agent et Secure Agent.** Le Hosted Agent tourne chez Informatica et ne voit que des sources cloud. Le Secure Agent tourne dans l'infrastructure de l'entreprise, au plus près des données. En banque, les données ne quittent pas le réseau interne, c'est pour cela que ce second modèle existe. C'est l'enseignement concret à retenir pour l'entretien, et il vient d'une vraie constatation.
* **Les règles se traduisent presque mot pour mot.** `IIF`, `ISNULL`, `IN` et `DATE_COMPARE` jouent le rôle de `WHERE`, `IS NULL`, `IN` et de la comparaison de dates en SQL. Seul le doublon demande une construction à part, avec un Sorter et une variable qui garde l'identifiant précédent.
* **Un mapping sépare les flux.** Le Router envoie chaque ligne vers un groupe conforme ou vers un groupe par règle violée, ce qui produit à la fois le jeu nettoyé et le journal d'anomalies.
* **Ce qui est assumé.** Les expressions n'ont pas été testées dans l'outil. Il faut le dire tel quel et ne pas présenter ce travail comme une exécution.
* **Si tu veux quand même manipuler l'outil.** Une base MySQL gratuite hébergée chez un tiers pourrait servir de source au Hosted Agent. Cela demande de créer un compte externe et rien ne garantit que l'essai le permette, donc c'est une option, pas une étape.

## Historique des commits

1. Initialise le dépôt avec l'environnement Python
2. Ajoute le générateur de données synthétiques
3. Ajoute le jeu de 2 000 opérations et les comptes injectés
4. Ajoute le guide de réalisation
5. Précise les outils retenus : bpmn.io, Informatica et Power BI en ligne
6. Ajoute les six règles de qualité en pandas
7. Ajoute le journal des anomalies détectées
8. Documente l'étape 3 dans le guide
9. Ajoute duckdb aux dépendances
10. Réécrit les six règles en SQL avec DuckDB
11. Ajoute la comparaison ligne à ligne entre Python et SQL
12. Documente l'étape 4 dans le guide
13. Ajoute openpyxl aux dépendances
14. Ajoute le dictionnaire de données
15. Documente l'étape 5 dans le guide
16. Ajoute le tableau de réconciliation, colonne Informatica à compléter
17. Documente le workflow Informatica prévu
18. Explique l'absence de résultats Informatica dans la réconciliation
19. Documente l'étape 6 dans le guide
