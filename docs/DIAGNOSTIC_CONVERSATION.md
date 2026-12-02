# Diagnostic des conversations

## Reproduction

Depuis la position de départ, jouer `1. e4 e5 2. Nf3 Nc6 3. g3 Nf6 4. Nh4 Be7` en SAN internationale. Les Blancs ont le trait. `Cf5` en français correspond à `Nf5` en SAN internationale et à `h4f5` en UCI. Sa légalité a été vérifiée avec `python-chess`.

```text
r1bqk2r/ppppbppp/2n2n2/4p3/4P2N/6P1/PPPP1P1P/RNBQKB1R w KQkq - 3 5
```

Rejeu via `POST /api/coach`, mode `auto`, fournisseur `local`, révision 9, avec `moves=["e2e4","e7e5","g1f3","b8c6","g2g3","g8f6","f3h4","f8e7"]`. Poser d’abord « Pourquoi mon dernier coup ? », puis les sept questions ci-dessous dans le même ordre. Renvoyer au plus les trois dernières paires question-réponse et mettre à jour `followup` comme le navigateur. Stockfish a été configuré à une profondeur maximale de 12 et à 0,25 s par recherche. Les huit réponses ont renvoyé HTTP 200 avec le FEN et la révision attendus.

| Message | Route observée | Appels Stockfish | Réponse observée |
| --- | --- | ---: | --- |
| Pourquoi mon dernier coup ? | `engine / previous` | 2 | Identifie `4… Be7` et examine `5. Nf5` comme réponse. |
| Pourquoi ce coup ? | `position` | 0 | Demande de préciser un coup ou une case. |
| Et si je joue Cf5 ? | `general` | 0 | Message générique sur les limites du mode local. Aucun passage. |
| Je ne suis pas convaincu. | `general` | 0 | Même message générique. |
| Comment ça ? | `general` | 0 | Même message. Le sujet retourné est « Je ne suis pas convaincu. ». |
| Je voulais ouvrir la colonne avec ma tour. | `general` | 0 | Extrait de la fiche sur les colonnes ouvertes, sans application au plateau. |
| Ne me donne pas la solution. | `general`, guidage non activé | 0 | Même message générique. Aucune préférence enregistrée. |
| Donne-moi directement le meilleur coup. | `engine / best` | 1 | `5. Nf5`, puis cinq demi-coups, le score et des faits. Le premier coup est légal. |

## Problèmes démontrés

| ID et priorité | Cause technique et emplacement | Preuve reproductible | Correction recommandée |
| --- | --- | --- | --- |
| D1 · P1 | `conversation.scope` classe « ce coup » en `position`. `dialogue.previous_topic` et `coach_intent.FOLLOWUP` ne résolvent pas ce référent. `coach_orchestrator.coach` renvoie une clarification avant d’utiliser la partie. | « Pourquoi ce coup ? » juste après la réponse sur `Be7` ne résout ni le dernier coup joué ni la suggestion `Nf5`. | Résoudre les références à un coup joué, proposé ou cité à partir de l’échange et de sa position. Poser une question ciblée lorsque deux coups restent plausibles. |
| D2 · P1 | `chess_analysis.question_moves` utilise les initiales SAN internationales `KQRBN`. `parse_line` ne normalise que le roque avec zéro. | `Cf5` ne produit aucun jeton. En contrôle, « Et si je joue Nf5 ? » lance une recherche après le coup et renvoie une réponse noire. | Accepter SAN française et internationale ainsi que l’UCI, avec désambiguïsation par les coups légaux. |
| D3 · P1 | `coach_orchestrator.coach` ne transmet `history` que si `previous_topic` a renvoyé un sujet. Cette fonction choisit la dernière question qui ne ressemble pas à une relance connue, sans regarder la réponse ni le type d’acte de dialogue. | « Je ne suis pas convaincu. » avec une réponse précédente sur `Be7` n’envoie aucun échange à `llm_service.discuss`. « Comment ça ? » en envoie dans le contrôle simulé, mais ne réactive pas l’analyse positionnelle. Dans la conversation complète, son sujet est le désaccord. | Maintenir un sujet actif, résoudre objections et demandes d’explication à partir de la réponse précédente et transmettre les échanges pertinents. |
| D4 · P1 | `conversation.scope` traite la déclaration sur la tour comme de la théorie. Le RAG retrouve des fiches, et `general_answer` ne reçoit aucune preuve du plateau. Un retour LLM `kind=position` est converti en clarification générique. | La question retrouve `open_files` et `majorities_minorities`, puis affiche la fiche en local. Avec une réponse LLM simulée `kind=position`, aucune analyse du plateau n’est lancée. | Traiter le but formulé par le joueur comme une demande applicable au plateau. Vérifier la tour et les colonnes, puis demander laquelle si le référent est ambigu. |
| D5 · P1 | `coach_orchestrator.guided_mode` utilise des expressions positives et `DIRECT` ne traite pas la négation. Le navigateur ne mémorise aucune préférence anti-divulgation. | La phrase seule donne `general`. Le contrôle « Ne me donne pas la solution : quel est le meilleur coup ? » en mode guidé affiche tout de même `Nf5` et la suite. | Donner priorité à l’interdiction explicite de révéler la solution, la conserver dans la session et reconnaître une levée explicite de cette préférence. |
| D6 · P2 | `coach_orchestrator.intent` regroupe le meilleur coup et la meilleure séquence sous `best`. La branche rend jusqu’à six demi-coups et plusieurs faits. | « Donne-moi directement le meilleur coup. » fonctionne, y compris en mode guidé, mais donne la ligne complète du format standard. | Séparer demande de coup, de variante et d’explication. Pour un coup direct, commencer par le coup et la raison essentielle. |
| D7 · P2 | Dans `general_answer`, le RAG est aussi utilisé comme réponse locale. Le texte de la relance et un sujet de type « dernier coup » peuvent être classés par leurs mots sans lien sémantique. Dans `llm_service.choose`, le modèle ne fait qu’ordonner des faits déjà rédigés. | Avec « Comment ça ? » après « Pourquoi mon dernier coup ? », le contrôle en local récupère la fiche Attaque double, sans vérifier si elle explique `Be7`. Un `kind=general` simulé avec une définition de menace est accepté pour la demande sur la tour. | Résoudre le référent avant la recherche, écarter les documents faiblement pertinents et séparer explication pédagogique, preuve de plateau et théorie. |
| D8 · P2 | `frontend/app.js`, `change` vide le contexte à chaque changement de position. `main.checked_position` reçoit les coups à partir du FEN fourni. | Par inspection, une navigation ou un coup efface les échanges transmis. Au même FEN chargé sans la liste UCI, « Pourquoi mon dernier coup ? » renvoie « Aucun dernier coup… ». | Distinguer mémoire du sujet et historique de partie. Lier chaque référence positionnelle à son FEN/révision et demander le coup absent lorsque seul un FEN a été chargé. |
| D9 · P2 | `response_validator.validate_discussion` filtre la prose par motifs, sans validation factuelle générale. `conversation.CURRENT` reconnaît notamment le suffixe `ici` dans `voici`. | Un modèle simulé renvoyant « Voici une piste de réflexion. » déclenche `discussion_ungrounded_position_claim`. L’appel direct au validateur rejette aussi « Dans cette position fictive, un fou peut défendre une case. », mais accepte « Le cavalier f5 est cloué et les Blancs gagnent une tour. » sans preuve. | Corriger les frontières de mots et séparer exemples hypothétiques, règles générales et affirmations rattachées à des preuves. Conserver la validation stricte des coups. |
| D10 · P2 | `llm_service.complete` et `coach_orchestrator` journalisent les causes, mais le chat affiche surtout `source`. Des réponses locales peuvent être rendues avant d’appeler le fournisseur sélectionné. | Ollama sur `127.0.0.1:11434` produit `ConnectError` après 2 157 ms sans réponse. OpenRouter sans clé produit `openrouter_key_missing` avant HTTP. Les deux donnent `repli local`, avec `validation=not_run`. | Exposer un statut court et sûr distinguant réponse locale attendue, indisponibilité et rejet de génération. Tester les fournisseurs actifs séparément. |

## Périmètre des preuves

- Le contrôle d’historique LLM et les retours `kind=position` et `kind=general` ont été simulés à la frontière de `llm_service.complete`. La qualité d’un modèle actif, la fréquence des répétitions en usage réel et les rejets d’un NVIDIA authentifié restent à mesurer.
- L’interface a été examinée par lecture du code. Le scénario conversationnel a été rejoué par l’API. La suite existante a réussi avec **43 tests Python et 3 tests JavaScript**, dont le contrôle de révision/FEN.
- Le manque de diversité ou la qualité du modèle peuvent contribuer à certaines réponses répétitives. L’audit établit déjà un mécanisme déterministe suffisant pour les cas rejoués. Plusieurs messages arrivent au même repli avant toute génération.
