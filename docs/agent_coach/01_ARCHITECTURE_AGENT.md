# Architecture du coach avec outils

L’audit initial décrivait une sélection de faits par le modèle. En relisant le code avant ce jalon, cette restriction avait déjà été levée. `llm_service.explain` faisait rédiger le texte, puis `validate_position_answer` contrôlait les preuves. L’orchestrateur choisissait toutefois toutes les recherches avant l’appel au modèle. Les questions générales empruntaient déjà un circuit séparé. Voir [l’audit historique](../AUDIT_FONCTIONNEMENT_COACH.md) et [le contrat en vigueur avant ce jalon](../llm_freedom/02_NOUVEAU_CONTRAT.md).

```mermaid
flowchart LR
  A[Question et position vérifiée] --> B{Type de demande}
  B -->|Théorie| C[Discussion]
  B -->|Indice| D[Indice local]
  B -->|Position et fournisseur LLM| E[Planification du modèle]
  E --> F[Un outil validé]
  F -->|Retour des preuves| E
  E --> G[Validation indépendante]
  G --> H[Réponse au joueur]
  E -->|Planification inutilisable| I[Analyse déterministe]
  G -->|Rejet final| I
  I --> H
```

- `backend/main.py` transmet l’état de la partie et lie la réponse à sa révision. Il annule la demande si le navigateur se déconnecte.
- `backend/coach_orchestrator.py` garde le routage des demandes courtes, du mode local et des règles. Il transmet la position d’analyse et les candidats légaux à l’agent lorsque la question le permet.
- `backend/coach_agent.py` choisit le protocole et déroule la conversation outillée sous budget.
- `backend/coach_tools.py`, `stockfish_service.py` et `position_evidence.py` exécutent et structurent les preuves. `rag/retriever.py` fournit le score de recherche sur demande.
- `backend/llm_service.py` transporte les appels et les réponses. `response_validator.py` contrôle le texte. `frontend/app.js` adapte l’affichage en mode guidé et associe les échanges à leur FEN.
