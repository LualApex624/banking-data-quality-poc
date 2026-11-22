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

## Étape 7. Dashboard Power BI en ligne

Fichiers : `prepare_dashboard.py`, `dashboard_donnees.xlsx`, `dashboard/mesures.dax`

Statut : données importées et relation corrigée dans Power BI en ligne, mesures et visuels pas encore créés. L'étape est mise en pause pour avancer sur le processus et le README, puis reprise ensuite. Tout ce qu'il faut pour la reprendre est dans le dépôt.

Ce que fait chaque fichier :
* `prepare_dashboard.py` fabrique `dashboard_donnees.xlsx` à partir de `trades.csv` et `anomalies.csv`
* `dashboard_donnees.xlsx` contient deux tables Excel : `operations` (2 000 lignes, avec `row_id` et `trade_month` en plus) et `anomalies` (436 lignes). Le `trade_id` et le `source_system` ont été retirés de `anomalies`, car ils vivent déjà dans `operations`
* `dashboard/mesures.dax` contient les huit mesures à créer dans Power BI

### Pas à pas dans Power BI en ligne

1. Ouvre app.powerbi.com, dans **My workspace**.
2. Crée un nouveau modèle sémantique à partir d'un fichier Excel ou CSV, avec l'option d'import et pas un simple dépôt de fichier. Choisis `dashboard_donnees.xlsx` et coche les deux tables.
3. Ouvre le modèle de données (**Open data model**).
4. Relie `operations[row_id]` à `anomalies[row_id]`, en glissant une colonne sur l'autre. Vérifie que la cardinalité est **un à plusieurs** (1 côté `operations`) et que le filtre va dans un seul sens, de `operations` vers `anomalies`.
5. Crée les huit mesures avec **New measure**, en collant chaque ligne de `dashboard/mesures.dax`. Mets les deux taux au format pourcentage avec une décimale.
6. Crée le rapport à partir du modèle.

### Les visuels

| Indicateur | Visuel | Champ |
|---|---|---|
| Total des opérations | Carte | Total opérations |
| Conformes | Carte | Opérations conformes |
| Non conformes | Carte | Opérations non conformes |
| Taux de conformité | Carte | Taux de conformité |
| Erreurs par règle | Histogramme | Axe `anomalies[rule_id]`, valeur Anomalies |
| Anomalies par système source | Histogramme | Axe `operations[source_system]`, valeur Anomalies |
| Anomalies ouvertes et corrigées | Anneau ou histogramme | Axe `anomalies[status]`, valeur Anomalies |
| Taux de résolution | Carte | Taux de résolution |

Trois filtres (segments) : `operations[source_system]`, `operations[instrument_type]` et `operations[trade_month]`. Ils portent tous sur `operations` pour que tous les visuels réagissent de la même façon.

### Valeurs de contrôle sans aucun filtre

| Indicateur | Valeur attendue |
|---|---|
| Total opérations | 2 000 |
| Opérations conformes | 1 564 |
| Opérations non conformes | 436 |
| Taux de conformité | 78,2 % |
| Anomalies par règle | R1 140, R2 48, R3 78, R4 41, R5 66, R6 63 |
| Anomalies par système | SYS_A 157, SYS_B 130, SYS_C 149 |
| Anomalies ouvertes | 175 |
| Anomalies corrigées | 261 |
| Taux de résolution | 59,9 % |

Si un chiffre diffère, la cause la plus probable est la relation entre les deux tables.

À retenir :
* **Une mesure n'est pas une colonne.** Une colonne est calculée une fois par ligne au chargement. Une mesure est recalculée à chaque fois qu'un filtre change, ce qui est indispensable pour un taux : la moyenne de deux taux n'est pas le taux global.
* **Le contexte de filtre.** Quand tu choisis `SYS_A` dans un segment, Power BI filtre `operations`, et la relation propage le filtre à `anomalies`. Chaque mesure se calcule alors sur les lignes restantes seulement.
* **`DISTINCTCOUNT` pour les non conformes.** Un enregistrement peut violer plusieurs règles et donc apparaître sur plusieurs lignes d'`anomalies`. `COUNTROWS` compterait les anomalies, `DISTINCTCOUNT` compte les enregistrements. Ici les deux donnent 436 parce que chaque ligne n'a qu'une anomalie, mais seule la seconde reste juste si les données changent.
* **`CALCULATE`** modifie le contexte de filtre le temps d'une mesure. Il sert ici à ne compter que les anomalies `OPEN` ou `FIXED`.
* **`DIVIDE` plutôt que `/`.** `DIVIDE` renvoie un résultat vide quand le dénominateur est nul, au lieu d'une erreur, par exemple quand un filtre ne laisse aucune ligne.
* **Pourquoi deux tables.** Les attributs d'une opération (système source, instrument, mois) ne sont stockés qu'à un endroit, `operations`. Les anomalies s'y rattachent par `row_id`. C'est le principe d'un modèle en étoile simplifié, et cela évite deux colonnes `source_system` qui pourraient se contredire.
* **Limites à assumer.** Un rapport créé en ligne ne s'exporte pas en `.pbix`. Le livrable sera donc des captures et un export PDF, rangés dans `dashboard/`. Les statuts de résolution sont simulés.

### Si la modélisation en ligne est bloquée

Si l'option d'édition du modèle n'apparaît pas ou si la relation ou les mesures ne peuvent pas être créées, c'est le plan B du cahier des charges : un dashboard en Python avec Plotly, qui reprend les mêmes huit indicateurs et les mêmes filtres.

## Étape 8. Processus BPMN

Fichier : `processus.bpmn`

Ce que décrit le diagramme : ce qui se passe quand les contrôles trouvent une anomalie, de l'arrivée du lot jusqu'à la clôture. Il tient dans un seul participant avec trois couloirs, un par rôle : Opérations, Data Quality, Responsable de la donnée.

Le déroulé :
1. Un lot de transactions arrive (Opérations). Data Quality exécute les contrôles R1 à R6.
2. **Décision : anomalie détectée ?** Si non, le lot est conforme et le processus s'arrête.
3. Si oui, Data Quality qualifie l'anomalie (règle, criticité) puis l'attribue au responsable de la donnée.
4. Le responsable analyse la cause. Opérations corrige la donnée à la source.
5. Data Quality relance le contrôle sur les lignes corrigées.
6. **Décision : anomalie corrigée ?** Si non, retour à l'analyse de la cause. Si oui, le responsable valide la clôture.

Comment l'ouvrir : sur demo.bpmn.io, glisser le fichier dans la page, ou passer par le bouton d'ouverture. Le fichier contient aussi les coordonnées du dessin, donc il s'affiche tel quel.

À retenir :
* **Les couloirs montrent qui fait quoi.** Chaque flèche qui traverse un couloir est une passation entre deux équipes. C'est là qu'un processus réel se grippe : une anomalie attribuée à personne, une correction jamais signalée. Sur le chemin principal, jusqu'à la clôture, il y a cinq passations, à pouvoir citer en entretien.
* **La passerelle exclusive ouvre un seul chemin.** Chaque sortie porte une étiquette (Oui, Non), sinon le diagramme est ambigu. Le critère du cahier des charges est qu'il y ait au moins une décision et une boucle de recontrôle : il y en a deux et une.
* **Pourquoi la boucle revient à l'analyse et pas à la correction.** Si le recontrôle échoue, c'est que la cause n'était pas la bonne. Corriger une deuxième fois la même chose ne servirait à rien. C'est un choix de modélisation, et on peut le discuter.
* **Tâche de service et tâche utilisateur.** L'engrenage marque une étape automatique (les contrôles, le recontrôle), le bonhomme une étape humaine. On voit d'un coup d'œil quelle part du processus est déjà automatisée.
* **Le lien avec le reste du projet.** L'étape de détection correspond à `rules.py`. La qualification utilise la criticité du dictionnaire. Les statuts `OPEN` et `FIXED` et les dates de `anomalies.csv` suivent ce processus : `detected_date` à la détection, `resolved_date` à la clôture. Le cycle de vie simulé n'est donc pas arbitraire.
* **Limites à assumer.** Pas de délai maximal de traitement, pas d'escalade quand une anomalie critique traîne, et le même chemin pour toutes les criticités. C'est une base à compléter avec l'équipe, pas un processus validé.

À faire de ta main :
* Ouvre `processus.bpmn` dans bpmn.io, déplace un élément et renomme une étape avec tes mots, pour t'assurer de savoir l'éditer.
* Exporte l'image (SVG depuis demo.bpmn.io) et enregistre-la sous `processus.svg` à la racine du projet. Si le cahier des charges exige du PNG, je convertis.

## Étape 9. README et page « appris, limites, questions »

Fichiers : `README.md`, `appris_limites_questions.md`

Le README tient sur une page : ce que fait le projet, les résultats, le statut de chaque outil avec la raison, la commande pour tout relancer. La page `appris_limites_questions.md` regroupe ce qui a été appris, ce que le projet ne prouve pas, et les questions à poser à l'équipe.

À retenir :
* **Le statut de chaque outil est dit sans arrondir.** Informatica est conçu et pas exécuté, Power BI est en cours, Zeenea n'a pas été accessible. C'est ce qui rend le reste crédible.
* **Les commandes du README ont été rejouées.** Les trois scripts relancés depuis zéro redonnent exactement les mêmes fichiers.
* **Les limites sont une force à l'oral.** Dire que 100 % de détection est vrai par construction, puisque les erreurs sont injectées par moi, montre qu'on sait ce que le résultat prouve.
* **À faire de ta main.** Relis les deux fichiers et reformule avec tes mots, surtout la page « appris », qui doit refléter ce que tu as vraiment vécu.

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
20. Ajoute la préparation des données du dashboard
21. Ajoute le classeur de données du dashboard
22. Ajoute les mesures DAX du dashboard
23. Documente l'étape 7 dans le guide
24. Ajoute le processus BPMN de traitement des anomalies
25. Documente l'étape 8 et la pause de l'étape 7 dans le guide
26. Ajoute le README
27. Ajoute la page appris, limites et questions
28. Documente l'étape 9 dans le guide
