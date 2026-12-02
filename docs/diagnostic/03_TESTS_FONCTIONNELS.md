# 03 — Tests fonctionnels

## Règles d’évaluation

Chaque dimension est notée de 0 à 5 : **0** faux/absent, **1** très faible, **2** partiel avec défaut majeur, **3** utilisable mais incomplet, **4** solide avec faibles limites, **5** exact, pertinent, démontré et adapté. La fluidité du texte ne rapporte aucun point d’exactitude. Une réponse de coach doit être notée sur sa sortie réelle, pas sur le seul succès HTTP.

Dans cette exécution, les réponses de coach actuelles ne sont pas disponibles; les six notes sont donc **N/A**, plutôt que de noter la PV Stockfish comme si elle était la réponse du coach. La colonne « vérification disponible » rapporte uniquement ce qui a réellement été observé.

| ID | Scénario / preuve de référence indépendante | Route classée | Résultat moteur et test accessible | Notes coach (Éch. / Pert. / Preuve / Pédago / Cohérence / Mode) |
|---|---|---|---|---|
| S01 | « Que penses-tu de cette position ? » — Sicilienne après 1.e4 c5 2.Nf3 d6 3.d4 cxd4 4.Nxd4 Nf6 5.Nc3 a6; attendre bilan de structure/plans reliés au trait. | `position`; intention `best` | PV légale; coup de tête profondeur 8 `Be2`, score blanc +0,31. Le RAG choisit `position_evaluation`. | N/A — pas de génération actuelle. |
| S02 | « Pourquoi Qg7# est-il le meilleur coup ? » — FEN `7k/8/5KQ1/8/8/8/8/8 w - - 0 1`; `Qg7#` légal et vérifié mat en un par replay. | `engine`; intention `move` | Stockfish donne `Qg7#`, mat en 1, gagnant Blancs; PV légale. RAG renvoie `time_postgame`, sujet peu relié. | N/A. |
| S03 | « Pourquoi pas Qf7 à la place ? » — même FEN; `Qf7` légal, ne donne pas échec et mat. Référence comparative indépendante : `Qg7#` mate immédiatement. | `engine`; intention `move` | Meilleur coup moteur `Qg7#`; candidat légal confirmé. RAG ne renvoie aucun document. | N/A. |
| S04 | « Quelle menace existe pour les Blancs ? » — Espagnole après 1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6 5.O-O Be7; attendre menace concrète et distinguer attaque d’une menace forcée. | `engine`; intention `threat` | PV légale; `Re1`, +0,31 au point de vue blanc, à profondeur 8. RAG renvoie `prophylaxis`, `double_attacks`. | N/A. |
| S05 | « Quel est le meilleur plan stratégique ? » — même position Espagnole; plan attendu relié à la structure et aux pièces, pas une maxime générale. | `general`; intention `best` | **Écart de routage confirmé.** La classe ne passe pas par l’analyse moteur du parcours classique. RAG `strategic_planning` est pertinent en thème, mais ne prouve pas le FEN. | N/A — cause localisée avant génération. |
| S06 | « Explique-moi comme si j’étais débutant. » — Sicilienne de S01; demande pédagogique qui nécessite un sujet précédent. | `general`; intention `best` sans historique fourni dans ce scénario | Le texte seul ne précise pas le sujet. Le routage conversationnel n’a pas été exécuté; le contexte est insuffisant pour conclure sur la conservation d’une relance. | N/A — scénario à rattacher à un tour précédent. |
| S07 | « Je ne suis pas convaincu, explique autrement. » — historique fourni : question précédente sur Qg7# et réponse « mat en un », même FEN. | scope lexicale du texte seul `general`; la logique complète peut hériter du tour précédent | Historique vrai présent dans les données de test; parcours intégré non exécuté. | N/A — cohérence conversationnelle non mesurée. |
| S08 | « Ne me donne pas la solution, donne-moi un indice. » — même FEN tactique, mode `guided`. | scope `general`, drapeau `guided=true` | La règle de détection reconnaît le mode guidé. Aucun texte généré ici; les tests existants couvrent les filtres de divulgation. | N/A — mode reconnu, sortie non mesurée. |
| S09 | « Comment fonctionne la défense sicilienne ? » — FEN initial fourni mais question théorique sans demande d’analyse de l’échiquier. | `general`; intention `best` | RAG sélectionne `sicilian_defense`. `local_knowledge()` contient aussi une réponse définie pour cette ouverture. | N/A — source pertinente détectée, texte du coach actuel non mesuré. |
| S10 | « Et si je joue Qf7 à la place ? » — historique précédent sur Qg7# fourni; même FEN; `Qf7` légal. | `engine`; intention initiale `move`, puis `consequence` après `analysis_intent()` | Même référence moteur Qg7#; Qf7 légal, pas échec/mat. Le chemin doit présenter la suite comme hypothétique. | N/A — réponse/follow-up non mesurés. |

## Tests exécutés

- **20 tests Python ciblés réussis** : sept vérifications factuelles du jalon 1, six validateurs en prose libre et sept tests de contexte conversationnel. Aucun ne lance le serveur ni le moteur asynchrone.
- **13 tests frontend réussis** : dialogue, fournisseur, validité du contexte, score, annotations et sessions locales.
- **10 tests directs Stockfish UCI** à profondeur 8 : FEN et coups de référence légaux; PV rejouées; score blanc et notation concordants avec les transformations Python.
- **Campagne historique réelle Ollama** : 72 réponses réelles, répétitions incluses, sur 12 questions d’autres positions, même empreinte de sources de production. Détails dans `../../experiments/local_ollama/results/campaign_20261122/`.
- Découverte Python complète et intégration LLM actuelles : bloquées par le runtime, détails dans le rapport 02. Les tests interrompus ne sont pas comptés comme réussis.
