# 04 — Localisation des dérives

## Scénarios actuels

| Scénario | Première divergence démontrée | Preuve / effet | État |
|---|---|---|---|
| S01 | Aucune erreur moteur/Python observée à profondeur 8. La route sélectionne `position`, puis une intention `best`. | PV légale et conversion production identique. Aucun texte LLM actuel à inspecter; la qualité de la réponse ne peut pas être attribuée au prompt ou au modèle dans ce run. | Non déterminée après le routage. |
| S02 | Recherche documentaire autonome, avant toute génération, retourne `time_postgame`. | Le sujet est « pourquoi Qg7# est mat »; le passage choisi parle de temps/post-partie. C’est une récupération lexicale hors sujet. On ne peut pas prouver qu’il a influencé une génération actuelle, car l’appel modèle n’a pas eu lieu. | RAG non pertinent confirmé; impact aval non déterminé. |
| S03 | Aucune dérive dans les vérifications accessibles. | Qf7 est légal; le moteur place Qg7# en tête et les propriétés check/mat de Qf7 ont été vérifiées séparément. | Réponse LLM non déterminée. |
| S04 | Aucune dérive de PV/score/rejeu observée. | Route « engine/threat »; PV légale. L’interprétation d’une menace dans le coach n’a pas été générée ici. | Non déterminée après le routage. |
| S05 | **Routage.** Le texte français « meilleur plan stratégique » ne satisfait ni le motif `PLAN_REQUEST` ni le motif `PLAN` de `conversation.py`; `scope()` le classe `general`. | `coach()` ne force une analyse moteur que si ces motifs ou un contexte de position sont détectés. Le traitement de théorie générale n’a donc pas de preuve Stockfish courante; une demande visant le plan de la position peut recevoir une explication de théorie. | Cause de routage démontrée. |
| S06 | Ambiguïté de contexte, avant génération. | Sans tour antérieur, la question ne nomme aucun sujet. Dans le parcours classique, cette formulation ne correspond pas au motif de continuation documenté. Le mode conversationnel peut enrichir les questions qui commencent par `explique`, mais son activation effective dépend du drapeau. | Risque confirmé par code; échec réel non mesuré. |
| S07 | Aucune dérive conversationnelle directement mesurée. | Un historique avec question/réponse/FEN est fourni dans le scénario. Le scope autonome du dernier texte vaut `general`; le parcours classique peut récupérer le sujet via `CONTINUATION` et l’historique. | À vérifier par intégration réelle; non déterminé. |
| S08 | Détection du mode guidé passe; la génération n’est pas atteinte. | `guided_mode()` retourne vrai; validateurs et restrictions sont présents. Les tests mockés ciblés couvrent le masquage, pas la capacité du modèle à formuler un bon indice. | Détection confirmée, pédagogie non déterminée. |
| S09 | Aucune erreur de récupération observée. | RAG sélectionne la fiche `sicilian_defense`; une règle locale correspond exactement à cette question. La question demeure théorique, sans besoin moteur. | Réponse du modèle non déterminée. |
| S10 | Le coup de référence est correctement parsé pour le scénario; l’intégration conversationnelle n’a pas été exécutée. | Qf7 est légal et l’historique contient Qg7#; la logique de relance est dans `coach_orchestrator.py` / `conversational_coach.py`. | Non déterminé après préparation. |

## Dérives observées dans les générations historiques, code identique

La campagne Ollama du 22 novembre est rattachée au même code par les 37 empreintes vérifiées. Elle documente l’entrée de preuve et la réponse brute, donc permet de localiser plusieurs échecs :

- Sur « Pourquoi e5 est le meilleur coup… », la première erreur est dans **le texte généré** : Qwen 2.5 3B attribue au roi blanc en e1 le contrôle de d6/f6, alors que ces cases sont contrôlées par le pion après e5. Le validateur de géométrie rejette cette première tentative; la réparation invente ensuite une perte/capture non prouvée et est rejetée par le contrôle tactique. Le repli local est alors affiché. Le moteur et la PV enregistrés étaient cohérents.
- Sur « Pourquoi pas Kd6 ? », des brouillons confondent score au point de vue blanc, bilan matériel et suite hypothétique; les rejets `fact_score_perspective` et `fact_material_change` localisent l’erreur au texte LLM avant le garde-fou.
- Plusieurs sorties **acceptées** de C comportent cependant de fausses affirmations d’illégalité, d’évaluation ou de menace décrites dans `campaign_20261122/revue.md`. La première étape fautive y est aussi le LLM, mais la validation n’intercepte pas toutes les formulations sémantiquement fausses.
- Le même rapport identifie un cas où la question sur le contrôle de f6 a été mal interprétée comme le coup `f6` par la méthode A; l’erreur initiale précède le LLM, dans la détection des coups/intention. Le LLM expérimental amplifie ensuite cette interprétation.

## Limites de la preuve

Les analyses directes à profondeur fixe 8 ne reproduisent pas le budget de production (limite profondeur 17 / 0,45 s, pouvant ne pas atteindre la profondeur limite). Elles servent à valider les positions et transformations, pas à conclure que le classement est identique au moteur de production. Aucune erreur moteur n’a été confirmée sur l’échantillon direct; aucune absence générale d’erreur moteur n’est démontrée.
