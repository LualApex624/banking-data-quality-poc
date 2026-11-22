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

## Historique des commits

1. Initialise le dépôt avec l'environnement Python
2. Ajoute le générateur de données synthétiques
3. Ajoute le jeu de 2 000 opérations et les comptes injectés
4. Ajoute le guide de réalisation
