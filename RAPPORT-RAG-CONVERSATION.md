# RAG conversationnel

## Diagnostic

Le navigateur envoyait seulement la dernière question et remplaçait ce champ à chaque relance. Le serveur recherchait « Comment ? » sans ajouter le sujet précédent. En Analyse locale, il affichait les deux premières sections de la fiche. Les parcours Ollama et OpenRouter transmettaient bien les passages au modèle lorsqu’il était appelé, mais certaines définitions locales court-circuitaient cet appel. Avant correction, « cases centrales » retrouvait Cases faibles et Principes d’ouverture. La question sur d4 et e4 était traitée comme une suite de coups et échouait à la validation.

## Modifications

- `frontend/app.js` et `backend/main.py` transmettent jusqu’à trois paires question-réponse de la session. Le navigateur conserve le sujet d’une relance et efface ce contexte au changement de position.
- `backend/dialogue.py` et `backend/coach_orchestrator.py` retrouvent le sujet dans les échanges et adaptent la recherche. Le LLM reçoit la question originale, les échanges utiles, l’objectif pédagogique et les passages à synthétiser. Les réponses explicites peuvent être traitées sans envoyer l’historique précédent. Analyse locale utilise des explications déterministes pour le centre et le clouage.
- `rag/retriever.py` rapproche les formulations autour du centre et des cases centrales. Les index et le corpus existants restent utilisables. Le moteur d’embeddings demeure facultatif.
- Une demande d’application à l’échiquier vérifie les clouages absolus ou les attaques géométriques sur les cases centrales avec `python-chess`. La preuve d’un gain tactique reste distincte.
- Les traces indiquent le fournisseur, les identifiants des documents, la quantité d’historique transmis et les rejets. `COACH_TRACE_MODEL_TEXT=1` permet d’inspecter temporairement le texte généré par un Ollama sur la boucle locale, avec masquage des secrets configurés et des formats de jetons reconnus. Laissez-le désactivé pour une conversation privée. Les journaux ordinaires ne contiennent pas le texte des échanges.

## Essais

Les huit demandes ont été rejouées en Analyse locale puis avec Ollama réel, modèle `qwen3:0.6b`, avec le FEN `4k3/4n3/8/8/8/8/8/K3R3 w - - 0 1`. OpenRouter a été testé par simulation. L’environnement ne contenait pas de clé pour un appel authentifié.

| Question | Analyse locale | Ollama, dernier essai |
| --- | --- | --- |
| Comment contrôler le centre ? | Choisir une case, développer une pièce, vérifier la poussée. | Repli ciblé. |
| Comment ? | Méthode concrète autour de d4 et du cavalier f3. | Repli ciblé. |
| Donne-moi un exemple. | `1. e4 e5 2. Nf3`, puis explication des cases visées. | Exemple du fou g2 vers d5, avec une formulation imprécise. |
| Pourquoi est-ce important ? | Plus de choix pour ses pièces, moins de cases pour l’adversaire. | Réponse générée sur le contrôle à distance, encore répétitive. |
| Comment dominer les cases centrales ? | Même sujet et même fiche que la première demande. | Repli ciblé. |
| Qu’est-ce qu’un clouage ? | Définition du clouage et cas du roi. | Réponse générée qui distingue le cas du roi et de la dame, mais commence par assimiler à tort le clouage à une pièce. |
| Comment exploiter un clouage ? | Ajouter un attaquant et vérifier les défenses adverses. | Repli ciblé. |
| Et dans ma position actuelle ? | Le cavalier noir e7 est cloué à son roi. | Même vérification locale sur le FEN réel. |

Lors d’un essai intermédiaire, les répétitions quasi identiques ont été rejetées avec `repeated_discussion_answer`. Une suggestion de capture du roi observée pendant le développement a donné lieu à un contrôle ciblé. Ces contrôles ne constituent pas un évaluateur général de la qualité pédagogique. Le petit modèle a affiché trois réponses sur les sept appels de théorie du dernier essai. La fiabilité du dialogue local a progressé, tandis que la génération reste dépendante du modèle.

La suite finale comporte 39 tests Python et 3 tests JavaScript réussis. Elle vérifie la transmission du contexte et la conservation des réponses acceptées pour les deux fournisseurs simulés. Les trois formulations du contrôle du centre retrouvent `center_control` en première position et ne déclenchent pas Stockfish.
