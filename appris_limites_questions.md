# Ce que j'ai appris, ce que le projet ne prouve pas, ce que je demanderais

## Appris

* **Hosted Agent et Secure Agent, chez Informatica.** Je pensais pouvoir lire mon CSV depuis le cloud. Le Hosted Agent tourne chez Informatica et ne voit que des sources en ligne. Un Secure Agent s'installe au plus près des données, dans le réseau de l'entreprise. Pour une banque, c'est logique : les données ne sortent pas. Je l'ai découvert en voyant ma seule option d'environnement d'exécution.
* **Comparer ligne à ligne, pas seulement les totaux.** Deux implémentations peuvent donner 436 en total et ne pas détecter les mêmes lignes. `compare_sql.py` compare les couples (ligne, règle), ce qui est beaucoup plus exigeant.
* **Les valeurs vides cassent les règles sans bruit.** En pandas, `duplicated()` traite deux valeurs vides comme des doublons. En SQL, `NULL NOT IN (...)` ne renvoie pas vrai. Dans les deux cas, une règle écrite naïvement manque des lignes ou en invente. Le code teste les vides explicitement.
* **Power BI devine, et se trompe.** À l'import, les dates sont arrivées comme des numéros parce que j'avais choisi les feuilles au lieu des tables. La relation détectée automatiquement entre les deux tables était en un à un avec filtre dans les deux sens, alors qu'il faut un à plusieurs avec un seul sens. Je sais maintenant vérifier les types et les relations avant de bâtir quoi que ce soit dessus.
* **Dessiner un processus oblige à décider.** En le redessinant seul dans bpmn.io, j'ai dû choisir où revient la boucle de recontrôle et qui fait quoi, ce que la liste d'étapes laissait flou.

## Limites

* **Un seul fichier, une seule source.** Pas de jointure entre systèmes, pas de décalage entre sources, pas de volumétrie réelle.
* **Les règles détectent ce que j'ai injecté, par construction.** Avoir 100 % de détection ne prouve pas que les règles tiendraient sur des données réelles, dont les erreurs sont plus variées.
* **Pas de référentiel.** `counterparty_id` est une donnée critique mais aucune règle ne vérifie qu'une contrepartie existe, faute de référentiel de contreparties.
* **Statuts, responsables et dates fictifs.** Le cycle de vie des anomalies est simulé : 60 % corrigées, dates tirées au hasard. Il montre la forme d'un suivi, pas un vrai délai de traitement.
* **Hypothèse sur les doublons.** La règle garde la première occurrence et signale la seconde. Dans la réalité, rien ne dit laquelle des deux lignes est la mauvaise.
* **Des choix de criticité discutables.** `price` est une donnée critique et `quantity` non, alors que R2 et R3 ont la même criticité.
* **Informatica non exécuté et dashboard inachevé.** Les expressions du mapping n'ont pas été testées dans l'outil, et le rapport Power BI n'est pas terminé.

## Questions pour l'équipe

* À partir de quel seuil une anomalie doit déclencher une alerte : un nombre de lignes, un taux, la criticité de la règle ?
* Qui valide qu'une anomalie est réellement clôturée : le responsable de la donnée, l'équipe qualité, les deux ?
* Comment sont choisies les données critiques, et avec quels responsables métier ? Qui peut remettre ce choix en cause ?
* Quand une donnée vient de plusieurs sources, laquelle fait foi en cas de désaccord ?
