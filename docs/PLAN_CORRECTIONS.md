# Plan de corrections à valider

Les changements ci-dessous sont proposés pour une phase ultérieure. Les identifiants renvoient aux causes et aux reproductions du [diagnostic](DIAGNOSTIC_CONVERSATION.md).

| Ordre | Priorité | Changement proposé | Critère d’acceptation |
| --- | --- | --- | --- |
| 1 | P1 · D5 | Traiter la consigne anti-divulgation avant le classement par mots et garder la préférence dans la session. | La consigne seule est comprise. Avec « quel est le meilleur coup ? » dans la même phrase, le chat ne révèle ni coup ni variante. Une demande explicite ultérieure rétablit la réponse directe. |
| 2 | P1 · D2 | Ajouter une normalisation SAN française à l’entrée des branches de calcul, puis résoudre le coup avec `python-chess`. Conserver UCI et SAN internationale. | Sur le FEN de référence, `Cf5`, `Nf5` et `h4f5` résolvent le même coup et examinent la position après ce coup. Une ambiguïté ou une illégalité est signalée. |
| 3 | P1 · D1/D3/D4 | Résoudre l’acte de dialogue, le sujet et le référent avant de choisir théorie, plateau ou moteur. Utiliser la question et la réponse précédentes. Un modèle disponible peut aider à interpréter un cas ambigu avec une sortie structurée. Le serveur vérifie le référent, les coups et la position. Prévoir une clarification ciblée en mode local lorsque plusieurs interprétations restent possibles. | « Pourquoi ce coup ? », « Comment ça ? » et le désaccord réutilisent le coup ou l’argument visé. Un but formulé avec la tour reçoit une réponse sur le plateau ou une question demandant quelle colonne. |
| 4 | P2 · D6/D7/D9 | Séparer coup, variante, justification et indice. Donner au modèle des éléments de preuve associés à la position et limiter la recherche documentaire aux concepts utiles. Corriger les faux positifs du validateur sans autoriser de coups non rejoués. | Le meilleur coup apparaît dès la première phrase et la suite est réservée aux demandes qui en ont besoin. Un exemple fictif est distingué du plateau réel et une affirmation concrète sans preuve est écartée. |
| 5 | P2 · D8/D10 | Garder un contexte de conversation distinct de la position, avec provenance du FEN pour tout fait concret. Afficher la raison du repli sans exposer les secrets. | Après un coup, le sujet peut rester accessible. Une relance ne peut pas présenter un fait de l’ancienne position comme actuel. Le chat distingue mode local, fournisseur indisponible et rejet. |

## Validation de la phase suivante

Rejouer la conversation complète du diagnostic avec les mêmes coups et ajouter les contrôles de notation, de négation, de FEN chargé sans historique et de changement de révision. Pour chaque tour, relever l’acte de dialogue, le référent, les appels moteur, les faits vérifiés et la source de la réponse. Le critère est que la réponse traite le besoin du tour, reprenne le bon référent et ne révèle pas la solution en mode guidé. Comparer les réponses d’Ollama et de NVIDIA lorsque chacun est disponible. Rapporter séparément les résultats de simulation, les réponses réellement générées et les replis.

Réutiliser le moteur, le RAG, les routes API et les protections de légalité et de fraîcheur. Toute modification applicative est soumise à la validation de l’utilisateur après cet audit.
