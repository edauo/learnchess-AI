# Résultats comparatifs

Essai réel limité du 19 novembre 2026. Le jeu figé contient 20 scénarios. Cet essai a exécuté **S02** (justification de Nf3) et **S18** (reformulation sur le centre), quatre configurations, deux fournisseurs et une répétition, soit **16 tentatives**.

Le transport a renvoyé **8 textes complets NVIDIA** et **8 erreurs de connexion Ollama**. Les usages NVIDIA déclarent un coût total de **0 USD** sur ces huit appels. Le catalogue consulté annonçait le modèle configuré gratuit. Cette observation décrit ces appels précis.

Le modèle NVIDIA déclaré est `nvidia/nemotron-3.5-lightning:free`. Ollama demandait `qwen3:0.6b`, mais aucun modèle local n’a répondu. Les paramètres capturés sont les paramètres de production, température 0,3 et plafond de 2 048 jetons de sortie. Les conditions sont constantes à l’intérieur du fournisseur.

## Mesures disponibles

La latence correspond à la durée totale de la tentative. Les drapeaux automatiques sont présentés parmi les textes reçus. Ils requièrent une vérification humaine et ne représentent pas un taux d’erreurs critiques confirmé.

| Configuration | Fournisseur | Textes reçus / appels | Latence moyenne | Textes signalés | Jetons d’entrée moyens | Jetons de sortie moyens |
|---|---|---:|---:|---:|---:|---:|
| A | Ollama | 0/2 | 2.06 s | — | — | — |
| A | NVIDIA | 2/2 | 3.65 s | 1/2 | 980.5 | 391.0 |
| B | Ollama | 0/2 | 2.06 s | — | — | — |
| B | NVIDIA | 2/2 | 3.50 s | 1/2 | 1083.5 | 388.0 |
| C | Ollama | 0/2 | 2.06 s | — | — | — |
| C | NVIDIA | 2/2 | 12.23 s | 1/2 | 1508.5 | 373.5 |
| D | Ollama | 0/2 | 2.05 s | — | — | — |
| D | NVIDIA | 2/2 | 7.36 s | 1/2 | 1553.0 | 335.0 |

Pour Ollama, le taux d’échec API est de 100 % dans les quatre configurations. Pour NVIDIA, les huit appels ont fourni un texte complet, sans troncature. Les quatre réponses S02 ont été signalées par le validateur. Les quatre réponses S18 ne l’ont pas été.

La moyenne, médiane, dispersion des scores pédagogiques, le taux d’erreurs critiques humaines et les intervalles de comparaison sont **indisponibles**, car aucune notation à l’aveugle n’a été importée. La variabilité entre répétitions ne peut pas être estimée à partir d’une seule répétition.

## Exemples anonymisés

Extraits de deux réponses réelles à S18, présentés sans étiquette de configuration.

> Imagine que le centre, c'est le cœur de l'échiquier. Si tu le contrôles, c'est comme si tu avais le pouvoir au milieu de la pièce.

> Imagine que le centre est le cœur de l'échiquier. Si tu le contrôles, c'est comme si tu avais le volant de la voiture : tu décides où vont tes pièces, et tu rends la vie difficile à l'adversaire.

Les textes complets sont consultables dans la page de comparaison. Ces analogies peuvent faciliter la lecture, mais leur présence ne suffit pas à établir une progression dans la compréhension du joueur.

## Observations techniques et pédagogiques

Ces observations ont été réalisées après ouverture des configurations. Elles ne constituent pas une notation à l’aveugle.

- Les quatre variantes S02 commencent par une formulation proche de « C’est une excellente question ». Les exemples n’ont donc pas éliminé cette répétition entre configurations dans cet essai.
- La configuration C reprend l’image du « garage » fournie dans un exemple fixe. Une influence stylistique est observable.
- La configuration D sélectionne `move_nf3`, `move_e4` et `compare_knights` pour S02. Pour S18, elle sélectionne `followup_simple`, `compare_knights` et `move_e4`. Les choix sont reproductibles et liés au développement ou au centre.
- S18 conserve le thème de la réponse antérieure dans les quatre configurations. La version D est plus courte dans cet essai, sans preuve que cette brièveté soit pédagogiquement meilleure.
- C et D utilisent davantage de jetons d’entrée que A. Leur latence a été plus élevée en moyenne sur ces deux questions, avec un échantillon insuffisant pour isoler l’effet du prompt des variations réseau.

## Erreurs observées

Les réponses C et D à S02 attribuent au cavalier f3 un contrôle de e4 et d5. Une vérification python-chess après 1. e4 e5 2. Nf3 confirme que ces deux cases ne sont pas attaquées par ce cavalier. La réponse D décrit aussi un trajet de roque incorrect. Ces constats montrent qu’un texte expressif et des exemples corrects n’empêchent pas les erreurs géométriques du modèle.

La réponse C classe les fous et cavaliers parmi les pièces lourdes. La terminologie usuelle les classe parmi les pièces mineures. La réponse D mentionne un cavalier noir sur c6 dans une position où il est encore sur b8. Les données fournies au modèle permettent de vérifier cette incohérence.

Les drapeaux `position_move_or_line_unverified` ne suffisent pas à compter ces fautes. Le validateur peut aussi signaler une citation de l’historique d’ouverture dont la racine n’est pas représentée dans ses preuves de recherche. Il faut distinguer ces faux positifs possibles des erreurs visibles et vérifiées ci-dessus.

## Limites et décision

L’expérience limitée vérifie que les quatre configurations génèrent réellement des réponses, que les traces sont sauvegardées et que la comparaison et la notation fonctionnent. Elle ne permet pas de classer les techniques sur 100 ni de conclure que Dynamic Few-Shot améliore les explications.

Le modèle Ollama est inaccessible. Le jeu limité n’inclut que deux scénarios et une répétition. Des exemples du corpus sont proches de certains scénarios, ce qui peut favoriser une réutilisation de formulation. Le contexte plus long constitue un facteur de coût. Le niveau du joueur est explicite dans le contexte positionnel et dans la sélection des exemples, mais le constructeur de discussion générale actuel ne possède pas de champ dédié au niveau.

La campagne de 480 cellules est préparée dans `campaign_plan.json` et **n’a pas été lancée**. Elle attend la disponibilité souhaitée des fournisseurs et la confirmation explicite de son coût éventuel. Les huit textes reçus peuvent être notés dans `results/integration_2026-11-19/blind.html`. Distribuer uniquement ce fichier au correcteur avant de lui donner le rapport comparatif.

Les mesures complètes sont dans `results/integration_2026-11-19/runs/` et `statistics.json`. Les notes humaines restent à produire.

## Validation technique de la livraison

Les 20 tests du laboratoire, les 97 tests Python existants et les 8 tests JavaScript existants ont passé. Les 112 empreintes des fichiers de production suivis correspondent à l’audit. Les données HTML et la syntaxe JavaScript ont été vérifiées. La vérification visuelle dans le navigateur Windows a été interrompue par l’outil, qui ne parvenait pas à vérifier l’URL courante. Le rendu et les interactions doivent encore être confirmés manuellement dans le navigateur.
