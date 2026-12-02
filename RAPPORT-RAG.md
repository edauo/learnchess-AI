# RAG échiquéen de LearnChess AI Mini

## Corpus et provenance

Le corpus contient **36 fiches originales** en français et **6 positions annotées**. Les fiches couvrent les fondamentaux (5), la tactique (6), la stratégie (6), les structures de pions (5), les ouvertures (5), le milieu de partie (4) et les finales (5). Chaque fiche sépare la définition, l’application, les limites, les erreurs fréquentes et un exemple. Le catalogue des fichiers se trouve dans `knowledge/` et le registre des sources dans `knowledge/metadata/sources.json`.

- **Wikibooks Chess** a servi à repérer les thèmes. Le corpus contient des fiches rédigées pour le prototype. Le texte sous CC BY-SA du site n’a pas été importé. [Wikibooks Chess](https://en.wikibooks.org/wiki/Chess)
- **Chess Programming Wiki** est cité comme référence technique pour l’évaluation, la mobilité et la sécurité du roi. Le corpus ne redistribue aucun texte ni média du wiki. [Évaluation](https://www.chessprogramming.org/Evaluation) · [Mobilité](https://www.chessprogramming.org/Mobility) · [Sécurité du roi](https://www.chessprogramming.org/King_Safety)
- **Lichess Open Database** fournit quatre puzzles et un exemple d’évaluation, issus des échantillons publics CC0. L’import applique le premier coup de préparation avant de rejouer la solution, conserve les identifiants et vérifie la SAN. Le score de +311 centipions à profondeur 36 correspond à l’exemple publié. La sixième position est un exemple original de promotion avec mat. [Lichess Open Database](https://database.lichess.org/)

## Intégration et fichiers

- `rag/ingestion.py` et `rag/chunking.py` nettoient et découpent par concept, valident FEN, coups et mats, puis remplacent l’index local de façon atomique.
- `rag/embeddings.py` utilise Ollama et Nomic Embed v2, un modèle multilingue gratuit testé sur CPU. `rag/retriever.py` classe les résultats par pertinence lexicale et, si activé, par similarité vectorielle. Il retient jusqu’à deux passages. Les deux index sont persistés dans `rag/vector_store/`. [Nomic Embed v2](https://ollama.com/library/nomic-embed-text-v2-moe)
- `backend/coach_orchestrator.py` et `backend/llm_service.py` envoient les passages utiles à Ollama ou OpenRouter. Sur une question de position, les documents guident la sélection de faits déjà vérifiés. Les réponses simples sur l’échiquier peuvent se passer de recherche. `backend/conversation.py` répond également aux questions sur les pièces attaquées à partir de l’échiquier.
- `backend/response_validator.py` vérifie les exemples d’ouverture numérotés à partir de la position initiale lorsqu’une fiche d’ouverture accompagne la réponse. En cas de variante illégale, le coach peut rendre la définition et l’application de la fiche citée. Les variantes du moteur gardent leur validation existante.
- `frontend/app.js` affiche les références consultées. `.env.example` et `README.md` documentent la désactivation et l’activation du mode vectoriel. `tests/test_rag.py` couvre la récupération, l’index manquant ou illisible, le passage au lexical, l’injection, l’attribution et la séparation entre théorie et position.

## Mesures

Suite de référence avant intégration (24 tests Python et 3 JavaScript). La suite finale a réussi avec 31 tests Python et 3 JavaScript. Les tests couvrent la non-régression avec Stockfish et comparent le contenu envoyé au fournisseur avec et sans RAG. La recherche vectorielle a également été testée avec de vrais embeddings Ollama sur CPU.

| Question | Résultat lexical et vectoriel lors de l’essai |
| --- | --- |
| How do I play against an isolated pawn? | Pion isolé |
| Quelles sont les idées de la sicilienne ? | Défense sicilienne |
| Pourquoi h3 est-il bon ici ? | Sécurité du roi et prophylaxie |
| What is a skewer? | Enfilade |
| Quel temps fait-il ? | Aucun passage |

Sur ces cinq requêtes, index et modèle déjà chargés, la recherche a pris **0,76 ms** en moyenne en lexical et **77 ms** avec le modèle vectoriel local. Cet échantillon court ne mesure pas le gain de rappel sur des formulations éloignées des mots-clés.

Avec Ollama `qwen3:0.6b`, le test sans RAG du pion isolé a pris 2,06 s et a produit un conseil répétitif centré sur une poussée de pion. Lors d’un premier essai avec RAG (6,55 s), le modèle a proposé le blocage et la pression, mais a repris une erreur fréquente comme conseil. Après ajout des libellés de sections et d’une consigne explicite, l’essai lexical a pris 5,51 s et a correctement présenté cette action comme une erreur à éviter. Le modèle a répondu en français à une question en anglais.

Pour la Sicilienne, l’essai en anglais a donné une réponse vague sans RAG (6,19 s) et un repli avec RAG (9,19 s). Un essai lexical en français (2,73 s) a donné le bon début `1. e4 c5`, suivi d’un coup illégal inventé. Ce cas a motivé le contrôle des lignes numérotées et le test de repli sur la fiche. Les temps de génération incluent le chargement éventuel du modèle et ne constituent pas une comparaison contrôlée du surcoût.

OpenRouter a été testé par simulation du fournisseur. Un appel authentifié reste à vérifier avec une clé. Les fichiers du projet principal n’ont pas été modifiés.
