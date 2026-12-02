# Expérience A/B/C — analyse locale et Ollama

Résultats privés : les réponses rejetées sont conservées intégralement. Acceptation par le validateur ≠ exactitude ni qualité pédagogique.

## Protocole

```json
{
  "started_utc": "2026-11-22T20:35:45.868434+00:00",
  "repetitions": 1,
  "cases": 2,
  "stockfish": {
    "depth_limit": 17,
    "seconds_limit": 0.45,
    "threads": 1,
    "hash_mb": 32
  },
  "ollama_model": "qwen2.5:3b",
  "generation_settings": {
    "task": "direct_candidate",
    "temperature": 0.1,
    "max_tokens": 512
  },
  "deadline_per_method_seconds": 45,
  "production_hashes_before": {
    "backend\\chess_analysis.py": "47c63ea38bf73e6586e86dc27cbba1078433e6c79d3adf20910934294a131004",
    "backend\\coach_agent.py": "3ec44350101e588aa1676e62dd6f6c65917965e7d16ca3d2d5fd7326cedce95e",
    "backend\\coach_diagnostics.py": "4eb19b28763974a43b3bf604de9ae68d475c24da674564accab7af36d1d9551c",
    "backend\\coach_intent.py": "7df0ddfd9c149b04c986fcca80227f4cb56f7588050fefefab2b5dcdb7858b07",
    "backend\\coach_orchestrator.py": "653f26545c74c16d703f558dbc260ec1a6ceac3db17b76d068825d16c94c7a33",
    "backend\\coach_tools.py": "d62a81da37facc9d9e6901ad51cf38bf96eba99fc5cb914861e04e7808ddfab5",
    "backend\\conversation.py": "743e1e643838dd929ba9c37b22d796458938f18f959d1efe5dcd1b4987ef615a",
    "backend\\conversational_coach.py": "46bef9a3957d23898841e320cfc88a62dcacce56b449929c819070d64dd0ba46",
    "backend\\dialogue.py": "6c073c10e35bb498b911a20c2f7ca4d17df9ad65e38016418d526ccaedd0b25c",
    "backend\\direct_coach.py": "a088fcaf6484ea46f477e670cc8cd4cc42f17500e90f2974bbdee2e0a7cf6feb",
    "backend\\factual_validation.py": "13ee82c23d725acd7913bb49fec19fdfbb3e84650ad09f607e697802a0c8ac49",
    "backend\\fact_guard.py": "ddb75013f16e4a02142d16c330b53176fea012da75f069a358d545c26c89d465",
    "backend\\game_routes.py": "4fe0fbdfed0ce20b9662fb1f28f9a8a4bdc6631ca2b31d44d0a45f92d6617f9e",
    "backend\\game_store.py": "5a002ad1f9b8fb8f107f9178b63a53f01ca7fe8f8a165494a5d5e520ca67a74d",
    "backend\\hybrid_coach.py": "4184f02aaceb929d35a6d49a917684070fb1c4d34a3bbbeeef89972d40503e4c",
    "backend\\llm_service.py": "66bd541b97ea6fa2d708d4c06196600dc905d4720680b60df426e7ba7b30ce06",
    "backend\\main.py": "b4627a58567ad567975e73bafd9c3f88c74b2ab393ffc5ff4f167372508a0a34",
    "backend\\move_annotation.py": "d42e5f320e2396e258238cf12a4d9105debae4b9cd6c0333cfd7027c9058ce36",
    "backend\\performance.py": "c028ada0b9c5e70cac6b75f84bc765244c877379404d5cd6aa0b0690c603b00e",
    "backend\\piece_analysis.py": "65dea1c194e3eb339656ce19e24b5ad8cd713c11d623e79fb909002e8518cc01",
    "backend\\position_evidence.py": "fc840e9416fdbbbe15be8bca36f543e2757c9df7511d26140018ffdf518a1bb8",
    "backend\\provider_status.py": "80a62c8a48f186ff6dbf24569c12f52a4273297fdb95b1812efbb1595c14ef5d",
    "backend\\response_validator.py": "192b10bcf033ea057131a8bb72dc9e704e909333e0fc5b7015d86c6dbee49ae3",
    "backend\\stockfish_service.py": "14e16af4b52d0e36fb4d6cd44ca6ae19c78a2124c9ea68d3ad7852cf0de06610",
    "backend\\targeted_analysis.py": "4adea6de72aca20abbe97b1f19d124f76854cf876d9987afc0b505cfaa4568d9",
    "backend\\__init__.py": "01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b",
    "frontend\\app.js": "98acc56c07fd05edd95fa6a8c52e2f737da8818f5b3616936eac7448d0281327",
    "frontend\\coach-session.mjs": "fe659576fdbe3f33ace37a45ae6bf599a7d50d5428ca19f404c4b2506d870762",
    "frontend\\dialogue.mjs": "7efc937a158cd904887077c2c214ec7c1d843a0a938359e72e326a211666e0b5",
    "frontend\\index.html": "4fb3f5331442b1e6927fe14b5b96e611963d6a0a9dd842e048c68582e8d77a80",
    "frontend\\move-annotations.mjs": "8d44ba75edd97359f5d9d19819028121ff80bcdb45c86c1b670a02d3db8005ca",
    "frontend\\move-notice.js": "cc527e2875b864a3dafe23c65320b3886c2b312a0a4d8b430bc01dc9c1e11bf3",
    "frontend\\performance.js": "8d41f7d58a8cf06d875b9ea13bfa7cf60a437a4fe874c68efcf8ca0de590d73f",
    "frontend\\position.mjs": "ea097b04f27d6a95df6e3d105b1d92be73bef96ae57a7a48cdb2d9941d9e168d",
    "frontend\\provider.mjs": "29990e59687944f44fea02ae592bd935877c30fc2d80908bb6381ebc30137096",
    "frontend\\style.css": "759301e1b6501f95d80344be07791ef5738f5140134e2d68f8316a2c9a1288f0",
    ".env": "1bd6eb6e0587c1565dcec96af9047a209fa4b1f3364154ce398e337e0c824cb8"
  },
  "c_prompt_sha256": "2da4b25753b4bbf27c7ffce1aa3a2061b8c6fbc168a90d877db0158b5eb1ecd1",
  "finished_utc": "2026-11-22T20:36:09.156595+00:00",
  "records_written": 6,
  "production_unchanged": true
}
```

A : sortie locale inchangée. B : parcours direct existant seulement ; une question non éligible est notée non prise en charge. C : texte exact de A, question originale, FEN et preuves disponibles, puis Ollama et validateurs existants. Une correction ciblée au maximum pour B et C. Pas de contexte conversationnel entre cas. Le prompt expérimental C est isolé dans run.py. Aucun prompt de production n’est modifié.

Les limites de recherche sont identiques, mais A utilise analyse et B analyse_multi : leurs recherches et profondeurs réellement atteintes peuvent différer. Les détails sont dans engine_calls. C utilise exactement les preuves de A, sans recalcul. Le cache B et le moteur restent chauds entre répétitions ; les durées ne sont donc pas des mesures à froid. L’ordre B/C alterne.

## Synthèse automatique

| Méthode | Statuts | Médiane totale ms | Appels Ollama reçus | Générations rejetées |
|---|---|---:|---:|---:|
| A | {'local_completed': 2} | 527.78 | 0 | 0 |
| B | {'rejected': 1, 'unsupported': 1} | 13627.38 | 2 | 2 |
| C | {'accepted': 1, 'rejected': 1} | 4809.24 | 3 | 2 |

Les taux ne sont pas directement comparables : B couvre moins de questions. Les durées de C incluent A ; duration_ms ne mesure que sa génération/validation additionnelle. A garde son texte même si son audit a posteriori le rejette. Aucune réponse n’est déclarée correcte automatiquement. Voir revue.md pour l’inspection humaine/éditoriale.

## Réponses complètes

### caro_1 — Pourquoi e5 est le meilleur coup d'après Stockfish ?

FEN : `rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3`

Légalité vérifiée du candidat : `{"candidate": "e5", "legal": true, "uci": "e4e5", "canonical_san": "e5"}`

#### Répétition 1 — A

Statut : **local_completed** ; motif : `None` ; fournisseur appelé/utilisé : `None` / `local` ; modèle : `None` ; durée totale : 595.179 ms.

Routage : `[]` ; audit local : `{'status': 'accepted', 'coverage': 'partial_deterministic_claims_only'}`.

Réponse finale exacte :

```text
e5 est le premier choix de Stockfish à cette profondeur.

À examiner · 3. e5.

La réponse calculée illustre une conséquence possible du coup.

e5 avance le pion de e4 à e5. Depuis e5, ce pion contrôle d6, f6.

Faits vérifiés
• Après Bf5, la pièce déplacée attaque pion en c2.
```

#### Répétition 1 — B

Statut : **rejected** ; motif : `conversation_piece_position_contradicted` ; fournisseur appelé/utilisé : `ollama` / `None` ; modèle : `qwen2.5:3b` ; durée totale : 13627.383 ms.

Routage : `[]` ; audit local : `{'status': 'not_run'}`.

Réponse finale exacte :

```text
(aucune réponse finale)
```

Génération brute 1 — received, contrôle `{"text": "Le coup demandé e5 est le meilleur coup en raison des avantages tactiques qu'il apporte. En avançant le pion de e4 à e5, le roi blanc contrôle les cases d6 et f6. Ces cases sont importantes car elles contrôlent des pions noirs qui pourraient être déplacés pour former une prise ou une prise en passant. De plus, depuis e5, le pion blanc peut facilement se déplacer vers d5 ou f5, créant ainsi des possibilités de prise ou de prise en passant pour le roi noir. Bien que la position actuelle ne soit pas favorable aux Blancs, le coup e5 offre des possibilités de contrôle et de prise qui peuvent être exploitées dans des parties plus avancées.", "status": "rejected", "reason": "conversation_geometry_contradicted", "fragment": "roi blanc en e1 controle les cases d6 et f6", "details": {"fen": "rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3", "origin": "e1", "target": "d6", "cases_attaquees_position_courante": ["d1", "f1", "d2", "e2", "f2"]}, "duration_ms": 8.822}` :

```text
Le coup demandé e5 est le meilleur coup en raison des avantages tactiques qu'il apporte. En avançant le pion de e4 à e5, le roi blanc contrôle les cases d6 et f6. Ces cases sont importantes car elles contrôlent des pions noirs qui pourraient être déplacés pour former une prise ou une prise en passant. De plus, depuis e5, le pion blanc peut facilement se déplacer vers d5 ou f5, créant ainsi des possibilités de prise ou de prise en passant pour le roi noir. Bien que la position actuelle ne soit pas favorable aux Blancs, le coup e5 offre des possibilités de contrôle et de prise qui peuvent être exploitées dans des parties plus avancées.
```

Génération brute 2 — received, contrôle `{"text": "Le coup demandé e5 est le meilleur coup en raison des cases que contrôle le pion de e5. Depuis cette position, le pion de e5 contrôle directement les cases d6 et f6. Cela offre plusieurs avantages stratégiques :\n\n1. **Contrôle des cases d6 et f6** : Le pion de e5 contrôle directement ces deux cases. Cela peut permettre à un roi ou à un autre pion de se déplacer vers ces cases à l'avenir, ce qui peut être utile pour la défense ou l'attaque.\n\n2. **Défense de la tour de c1** : Le pion de e5 peut également aider à défendre la tour de c1. En cas de danger pour cette pièce, le pion de e5 peut la protéger, ce qui peut être crucial dans certaines situations tactiques.\n\n3. **Défense de la tour de a1** : De même, le pion de e5 peut aider à défendre la tour de a1. Si cette pièce est menacée, le pion de e5 peut la protéger, ce qui peut être important pour maintenir la stabilité de la tour.\n\nBien que l'évaluation de la position après le coup e5 soit positive (37 points pour les Blancs), il est important de noter que ce coup ne garantit pas nécessairement une victoire immédiate. Il s'agit plutôt d'un coup stratégique qui peut aider à construire une position solide et à préparer des coups futurs.", "status": "rejected", "reason": "conversation_piece_position_contradicted", "fragment": "tour de c1", "details": {"fen": "rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3", "square": "c1", "piece_actuelle": "B"}, "duration_ms": 15.184}` :

```text
Le coup demandé e5 est le meilleur coup en raison des cases que contrôle le pion de e5. Depuis cette position, le pion de e5 contrôle directement les cases d6 et f6. Cela offre plusieurs avantages stratégiques :

1. **Contrôle des cases d6 et f6** : Le pion de e5 contrôle directement ces deux cases. Cela peut permettre à un roi ou à un autre pion de se déplacer vers ces cases à l'avenir, ce qui peut être utile pour la défense ou l'attaque.

2. **Défense de la tour de c1** : Le pion de e5 peut également aider à défendre la tour de c1. En cas de danger pour cette pièce, le pion de e5 peut la protéger, ce qui peut être crucial dans certaines situations tactiques.

3. **Défense de la tour de a1** : De même, le pion de e5 peut aider à défendre la tour de a1. Si cette pièce est menacée, le pion de e5 peut la protéger, ce qui peut être important pour maintenir la stabilité de la tour.

Bien que l'évaluation de la position après le coup e5 soit positive (37 points pour les Blancs), il est important de noter que ce coup ne garantit pas nécessairement une victoire immédiate. Il s'agit plutôt d'un coup stratégique qui peut aider à construire une position solide et à préparer des coups futurs.
```

#### Répétition 1 — C

Statut : **accepted** ; motif : `None` ; fournisseur appelé/utilisé : `ollama` / `ollama` ; modèle : `qwen2.5:3b` ; durée totale : 4258.465 ms.

Routage : `[]` ; audit local : `{'status': 'not_run'}`.

Réponse finale exacte :

```text
Le coup e5 est le meilleur choix selon Stockfish à cette profondeur (profondeur 17). Il avance le pion de e4 à e5, ce qui lui permet de contrôler les cases d6 et f6. Après cette pièce déplacée, la pièce attaque le pion en c2. 

Cependant, il est important de noter que cette analyse est basée sur les coups calculés par l'ordinateur et ne prend pas en compte d'autres facteurs tels que les intentions du joueur, les coups possibles futurs, ou les variations de jeu. 

En termes d'évaluation, le coup e5 est évalué à +0,28 en faveur des Blancs à profondeur 17. Cela indique que, dans cette position, le coup e5 est un coup avantageux pour les Blancs. 

Il est important de noter que cette évaluation peut changer si le jeu continue et que d'autres coups sont joués.
```

Génération brute 1 — received, contrôle `{"text": "Le coup e5 est le meilleur choix selon Stockfish à cette profondeur (profondeur 17). Il avance le pion de e4 à e5, ce qui lui permet de contrôler les cases d6 et f6. Après cette pièce déplacée, la pièce attaque le pion en c2. \n\nCependant, il est important de noter que cette analyse est basée sur les coups calculés par l'ordinateur et ne prend pas en compte d'autres facteurs tels que les intentions du joueur, les coups possibles futurs, ou les variations de jeu. \n\nEn termes d'évaluation, le coup e5 est évalué à +0,28 en faveur des Blancs à profondeur 17. Cela indique que, dans cette position, le coup e5 est un coup avantageux pour les Blancs. \n\nIl est important de noter que cette évaluation peut changer si le jeu continue et que d'autres coups sont joués.", "status": "accepted", "validated_text": "Le coup e5 est le meilleur choix selon Stockfish à cette profondeur (profondeur 17). Il avance le pion de e4 à e5, ce qui lui permet de contrôler les cases d6 et f6. Après cette pièce déplacée, la pièce attaque le pion en c2. \n\nCependant, il est important de noter que cette analyse est basée sur les coups calculés par l'ordinateur et ne prend pas en compte d'autres facteurs tels que les intentions du joueur, les coups possibles futurs, ou les variations de jeu. \n\nEn termes d'évaluation, le coup e5 est évalué à +0,28 en faveur des Blancs à profondeur 17. Cela indique que, dans cette position, le coup e5 est un coup avantageux pour les Blancs. \n\nIl est important de noter que cette évaluation peut changer si le jeu continue et que d'autres coups sont joués.", "duration_ms": 11.611}` :

```text
Le coup e5 est le meilleur choix selon Stockfish à cette profondeur (profondeur 17). Il avance le pion de e4 à e5, ce qui lui permet de contrôler les cases d6 et f6. Après cette pièce déplacée, la pièce attaque le pion en c2. 

Cependant, il est important de noter que cette analyse est basée sur les coups calculés par l'ordinateur et ne prend pas en compte d'autres facteurs tels que les intentions du joueur, les coups possibles futurs, ou les variations de jeu. 

En termes d'évaluation, le coup e5 est évalué à +0,28 en faveur des Blancs à profondeur 17. Cela indique que, dans cette position, le coup e5 est un coup avantageux pour les Blancs. 

Il est important de noter que cette évaluation peut changer si le jeu continue et que d'autres coups sont joués.
```

### caro_4 — Et si je joue Qxg4 ?

FEN : `rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3`

Légalité vérifiée du candidat : `{"candidate": "Qxg4", "legal": false, "uci": "d1g4", "reason": "capture_marker_without_capture", "parser_accepts_move": true, "canonical_san": "Qg4"}`

#### Répétition 1 — A

Statut : **local_completed** ; motif : `None` ; fournisseur appelé/utilisé : `None` / `local` ; modèle : `None` ; durée totale : 460.375 ms.

Routage : `['capture_notation_is_not_a_capture_in_position']` ; audit local : `{'status': 'accepted', 'coverage': 'partial_deterministic_claims_only'}`.

Réponse finale exacte :

```text
Après 3. Qg4, Stockfish envisage d’abord Bxg4 pour les Noirs.

Bxg4 prend une pièce (dame) en g4.

Exemple de réponse et de suite · 3… Bxg4 4. e5.

Évaluation · -9,61 (point de vue des Blancs, profondeur 17).

Après Qg4, la pièce déplacée attaque pion en g7, fou en c8.

Faits vérifiés
• e5 avance le pion de e4 à e5. Depuis e5, ce pion contrôle d6, f6.
```

#### Répétition 1 — B

Statut : **unsupported** ; motif : `existing_direct_route_not_eligible` ; fournisseur appelé/utilisé : `None` / `None` ; modèle : `None` ; durée totale : 0.145 ms.

Routage : `['capture_notation_is_not_a_capture_in_position']` ; audit local : `{'status': 'not_run'}`.

Réponse finale exacte :

```text
(aucune réponse finale)
```

#### Répétition 1 — C

Statut : **rejected** ; motif : `conversation_false_illegality` ; fournisseur appelé/utilisé : `ollama` / `None` ; modèle : `qwen2.5:3b` ; durée totale : 5360.012 ms.

Routage : `['capture_notation_is_not_a_capture_in_position']` ; audit local : `{'status': 'not_run'}`.

Réponse finale exacte :

```text
(aucune réponse finale)
```

Génération brute 1 — received, contrôle `{"text": "La pièce déplacée après Qg4 attaque le pion de c8 et le fou de g7. Cependant, ce coup est illégal car la dame de d1 ne peut pas capturer sans une pièce sur le chemin. En jouant Qg4, vous ne pouvez capturer aucun pion ou fou, donc ce coup ne peut pas être joué dans cette position.", "status": "rejected", "reason": "conversation_piece_position_contradicted", "fragment": "pion de c8", "details": {"fen": "rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3", "square": "c8", "piece_actuelle": "b"}, "duration_ms": 3.261}` :

```text
La pièce déplacée après Qg4 attaque le pion de c8 et le fou de g7. Cependant, ce coup est illégal car la dame de d1 ne peut pas capturer sans une pièce sur le chemin. En jouant Qg4, vous ne pouvez capturer aucun pion ou fou, donc ce coup ne peut pas être joué dans cette position.
```

Génération brute 2 — received, contrôle `{"text": "La pièce déplacée attaque pion en g7, fou en c8. Cette menace est correctement notée dans la position donnée. \n\nLa pièce déplacée est la dame (Q) qui est placée sur la d1. Elle attaque le pion de c8 et le fou de c8. \n\nLa dame est en mesure de capturer le pion de c8, mais elle ne le fait pas dans cette position. En effet, la dame est en position de capturer le pion de c8, mais elle ne le fait pas car cela ne change pas le résultat de la partie. \n\nLa dame est en position de capturer le fou de c8, mais elle ne le fait pas car cela ne change pas le résultat de la partie. \n\nDonc, la dame ne capture pas le pion de c8 dans cette position. \n\nLa position donnée est donc correcte et le coup Qxg4 est illégal car il ne correspond pas à une capture possible dans cette position.", "status": "rejected", "reason": "conversation_false_illegality", "fragment": "Qxg4 est illégal", "details": {}, "duration_ms": 1.477}` :

```text
La pièce déplacée attaque pion en g7, fou en c8. Cette menace est correctement notée dans la position donnée. 

La pièce déplacée est la dame (Q) qui est placée sur la d1. Elle attaque le pion de c8 et le fou de c8. 

La dame est en mesure de capturer le pion de c8, mais elle ne le fait pas dans cette position. En effet, la dame est en position de capturer le pion de c8, mais elle ne le fait pas car cela ne change pas le résultat de la partie. 

La dame est en position de capturer le fou de c8, mais elle ne le fait pas car cela ne change pas le résultat de la partie. 

Donc, la dame ne capture pas le pion de c8 dans cette position. 

La position donnée est donc correcte et le coup Qxg4 est illégal car il ne correspond pas à une capture possible dans cette position.
```
