# Comparaison exploratoire — Gemini et Qwen 2.5 3B

## État du benchmark initial

- 15 essais uniques (cinq formats de contexte × trois répétitions) : les 15 réponses Gemini sont maintenant complètes.
- E/1 a réussi lors de la dernière relance après plusieurs erreurs temporaires de service/réseau.
- Le JSONL conserve les tentatives et leurs reprises : 20 lignes au total, dont 15 réponses complètes et 5 tentatives échouées. Les erreurs de transport ne sont pas comptées comme erreurs échiquéennes.
- Les 15 réponses complètes sont annotées dans `03_GEMINI_EVALUATION.csv`.

## Résultats sur la question d’ouverture testée

| Critère | Gemini (15 réponses) | Qwen 2.5 3B (15 réponses) |
|---|---:|---:|
| Pièce identifiée correctement | 15/15 (100 %) | 12/15 (80 %) |
| Déplacement compris | 15/15 (100 %) | 6/15 (40 %) |
| Cases contrôlées d4/e5 | 15/15 (100 %) | 12/15 (80 %) |
| Occupation des cases décrite correctement | 9/15 (60 %), 6 omissions | 8/15 (53 %), avec des erreurs |
| Aucune pièce ou menace inventée | 15/15 (100 %) | 2/15 (13 %) |
| Développement compris | 15/15 (100 %) | 14/15 (93 %) |
| Préparation du roque correcte | 9/15 (60 %) | 0/15 (0 %) |
| Préparation du roque incorrecte | 5/15 (33 %) | 11/15 (73 %) |
| Préparation du roque omise | 1/15 (7 %) | 4/15 (27 %) |
| Pédagogie moyenne (note humaine sur 5) | 4,0/5 | 1,87/5 |
| Naturel moyen (note humaine sur 5) | 4,0/5 | 2,33/5 |

Les chiffres Qwen viennent de `diagnostic_context_formats/03_COMPARATIVE_RESULTS.csv`. Les notes de pédagogie et de naturel sont des jugements humains.

## Interprétation

Sur cette question et cette position de départ, Gemini donne des réponses plus claires et plus fiables que Qwen 2.5 3B pour les faits échiquéens élémentaires. Les 15 réponses identifient le cavalier, le déplacement et les cases d4/e5 sans inventer de pièce ni de menace concrète.

Gemini n’est toutefois pas sans erreur : cinq réponses sur quinze décrivent incorrectement la préparation du petit roque, et une ne l’explique pas. Le cavalier en f3 libère g1; le fou en f1 doit également bouger avant que le roque soit légal. Une rédaction fluide ne garantit donc pas une explication exacte.

## Limites

Ce résultat mesure une seule question et une seule position initiale, avec cinq formats de contexte de longueurs différentes. Il soutient l’idée que Gemini est prometteur pour la rédaction pédagogique, mais ne suffit pas pour conclure qu’il est meilleur sur les tactiques, les parties en cours ou les analyses appuyées par moteur.

Un pilote séparé à cinq types de questions est en cours. Il teste l’ouverture, un clouage, une menace immédiate, la comparaison de coups candidats et la correction d’une affirmation erronée. Il faut examiner ces réponses avant de choisir un fournisseur pour le coach.
