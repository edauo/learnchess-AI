# Audit des restrictions avant modification

Code inspecté dans la version qui a servi au comparatif « avant », dans `test`.

| Chemin | Restriction observée |
|---|---|
| `backend/llm_service.py`, `choose` | Le prompt interdisait explicitement le texte libre. Il demandait un objet avec un à quatre identifiants et un style parmi deux. Ollama recevait un schéma JSON, OpenRouter une demande d’objet JSON. Budget respectif pour la sélection : 160 et 512 jetons. |
| `backend/response_validator.py`, `validate_selection` | Les clés exactes, le nombre d’identifiants, les doublons et leurs types étaient contrôlés. Ajouter sa propre explication faisait échouer cette validation. |
| `backend/coach_orchestrator.py`, `coach` et `explain_activity` | Le texte principal était assemblé côté serveur. La sélection ne changeait que la liste de faits et sa présentation. Une liste de faits vide évitait tout appel. Les indices et plusieurs réponses positionnelles étaient locaux, même avec un fournisseur sélectionné. |
| `backend/coach_orchestrator.py`, `coach` | Le contexte de sélection ne contenait ni les échanges complets ni une liste structurée des recherches, avec leurs positions et leurs limites. L’entrée en SAN française était réservée à Revoir. La détection du mot « meilleur » pouvait outrepasser un refus explicite de solution. |
| `backend/llm_service.py`, `discuss` | Les questions générales permettaient déjà du texte libre, avec `kind` et `answer`. Stockfish n’était pas nécessaire pour ces demandes. Une relance hors des formes reconnues pouvait perdre les réponses précédentes. |
| `backend/provider_status.py`, `public_answer` | Une demande locale et une erreur de fournisseur sont distinctes. Après une erreur, l’interface propose de réessayer ou de demander explicitement l’analyse locale. |
| `tests/test_diagnostics.py`, `test_prototype.py`, `test_targeted_coach.py`, `test_rag.py` | Plusieurs tests prescrivaient explicitement le format de sélection, les règles de rejet, la transmission du RAG et le rendu des faits. Ils ont été remplacés là où le contrat change. |

Le comparatif reproductible confirme ces distinctions. Les réponses locales à « Pourquoi ce coup ? », au plan, à la menace et aux relances ne vérifiaient pas de variante. La relance « Cf5 » et le plan étaient envoyés à la discussion générale, hors contexte d’échiquier. Voir [les mesures](04_COMPARAISON_AVANT_APRES.md).
