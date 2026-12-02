# Correction des outils positionnels — 22 novembre 2026

Périmètre : test uniquement. Fichiers applicatifs modifiés : backend/coach_agent.py et backend/coach_tools.py. Tests : tests/test_coach_agent.py.

## Reproduction réelle

Position après 1.e4 c6 : rnbqkbnr/pp1ppppp/2p5/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2.
Question identique avant/après : « Que penses-tu de la position actuelle ? ». Fournisseur Ollama qwen2.5:3b, Stockfish réel.

Avant : appel natif analyze_position avec reference=current, count=1 et after=[FEN courant complet]. La validation Pydantic accepte une liste de chaînes, puis resolve rejette le FEN comme invalid_move_token (longueur incompatible avec un coup). L’agent transmet cet échec au modèle. La cause est donc un appel réellement invalide, pas une panne d’accès à la position. La formulation exacte du message utilisateur n’a pas été reproduite à chaque essai : le modèle varie et peut aussi inventer une analyse malgré cet échec.

Après : le même modèle appelle analyze_position avec count=1 et reference=current, sans FEN dans after. Stockfish s’exécute ; les résultats sont transmis au modèle ; sa rédaction finale est retournée. Une répétition de la requête outil est servie par le cache. L’intégration HTTP réelle /api/coach avec la même question et les mêmes coups retourne provider_used=ollama, model=qwen2.5:3b, status=ok et le FEN exact.

## Chemin et correction

/api/coach valide et rejoue la partie. Le parcours conversationnel (COACH_CONVERSATIONAL=1) construit Conversation.context avec le FEN et les pièces serveur puis appelle CoachAgent.run. Celui-ci choisit les outils natifs selon les capacités d’Ollama, ou le protocole JSON. decode normalise l’appel ; CoachTools.call valide le schéma ; resolve rejoue after ; analyze_position appelle search, puis Stockfish.analyse_multi. PositionEvidence conserve les lignes, scores et FEN. native_feedback transmet le résultat au LLM ; la rédaction finale reste celle du modèle et passe les validations existantes.

- after est documenté explicitement comme une liste de coups, jamais un FEN. Le protocole JSON reçoit les schémas complets, pas seulement les noms des champs.
- Si et seulement si after contient exactement le FEN courant vérifié et reference=current, cette représentation redondante est convertie en after=[]. La récupération est journalisée : current_fen_in_after / use_verified_current_position.
- Autres FEN, variantes illégales, champs inconnus et références différentes restent rejetés. Aucune suppression silencieuse d’une variante non vérifiée.
- Les erreurs d’outils sont journalisées avec le nom, le code et, pour Pydantic, les champs concernés. Le résultat d’erreur retourné au modèle inclut le schéma attendu et le FEN déjà connu pour une reprise contrôlée.
- Si le modèle prétend que les données sont inaccessibles après une exécution réussie, une correction est demandée dans la boucle existante. Aucun texte final Python de remplacement n’est ajouté.

## Validation

16 tests du module coach_agent réussis, dont trois nouveaux : FEN courant exact récupéré et cache réutilisé ; autre FEN/variante illégale/champ inconnu toujours rejetés ; affirmation erronée d’inaccessibilité réparée par une nouvelle rédaction du modèle simulé.

Régression complète : 153 tests découverts, 150 réussis, 3 tests réels optionnels ignorés, aucun échec. Test réel supplémentaire via FastAPI /api/coach : Ollama et Stockfish réels, bases de jeu temporaires, aucune simulation de génération.

## Limites constatées

La correction des outils est vérifiée ; elle ne certifie pas la fiabilité pédagogique complète. Les réponses réelles ne prétendent plus manquer d’accès aux informations dans les essais après correction, mais comportent encore des affirmations échiquéennes fausses (par exemple une tour en e2 inexistante dans un essai HTTP). Les protections n’ont pas été désactivées ; leurs reconnaisseurs restent partiels. Aucun changement de jeu, sauvegarde, historique, fournisseur ou réponse finale prédéfinie.

Un backend déjà lancé sans rechargement automatique doit être redémarré pour charger ces deux modules corrigés. Les tests d’intégration ont chargé directement les fichiers corrigés ; ils ne prouvent pas qu’un ancien processus Uvicorn les a rechargés.
