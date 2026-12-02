# Modifications

| Fichier | Changement |
|---|---|
| `backend/coach_orchestrator.py` | Remplace la sélection de faits par la génération du texte. Prépare le contexte, réutilise les analyses déjà demandées et conserve des réponses locales. Reconnaît la SAN française dans Jouer et Revoir, les relances, le dernier coup, les demandes de plan, de bilan et de menace. |
| `backend/position_evidence.py` | Construit des preuves liées à chaque racine, avec les événements de la ligne et les observations déjà calculées. |
| `backend/llm_service.py` | Prompt direct et guidé, contrat de prose commun aux deux adaptateurs, budgets inchangés pour la théorie et alignés pour la prose positionnelle. Aucun changement de modèle, de clé, d’hôte ou de délai configuré. |
| `backend/response_validator.py` | Légalité et continuité des lignes citées, contrôle des scores, des événements, du classement et de la non-divulgation. Les marqueurs de preuve sont retirés. |
| `backend/conversation.py`, `backend/main.py` | Corrige le repérage du mot « ici » et transmet le camp enregistré pour les demandes d’une partie. |
| `tests/` | Adapte les simulations de fournisseurs et ajoute des scénarios de prose, de rejet, de correction et de suivi. |
| `docs/llm_freedom/compare.py` | Exercices fixes avant/après avec les vrais fournisseurs disponibles, observation des requêtes sans enregistrer les en-têtes, des réponses, des recherches Stockfish et du résultat d’API. |

Le format de réponse public, la vue du coach, la logique de fraîcheur de position, l’analyse continue, la sauvegarde des parties et les adaptateurs de jeu n’ont pas été remplacés.
