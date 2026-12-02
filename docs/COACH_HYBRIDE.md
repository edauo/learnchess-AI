# Coach hybride v1 — projet actif `test`

## Audit et intégration

Cette livraison concerne exclusivement `test`. Son application réelle est FastAPI (`backend/main.py`) avec une interface JavaScript native (`frontend/app.js`, `frontend/index.html`). Il ne s’agit pas du backend ni de l’interface React du projet voisin.

Le parcours existant `/api/coach` valide le FEN et rejoue les coups avec `checked_position`, puis vérifie la cohérence avec les parties sauvegardées. Le coach classique utilise `coach_orchestrator.coach`, ou `conversational_coach.respond` lorsque sa configuration existante l’active. `CoachAgent` possède déjà une boucle d’outils bornée. `CoachTools` conserve les preuves dans `PositionEvidence`, contrôle les variantes et partage les recherches. `Stockfish.analyse_multi` fournit des lignes légales, des scores du point de vue des Blancs, une limite de recherche et un cache protégé par verrou. Les contrôles de prose sont dans `response_validator` et `factual_validation`.

L’intégration réutilise ces composants : aucun moteur, client LLM, stockage de parties, parcours de jeu ou système RAG concurrent n’a été créé. Le nouveau module ajoute la coordination et les espaces de travail persistants. Le coach existant reste le comportement par défaut et le repli.

## Comportement

- **Conversation avant routage** : chargement SQLite d’un espace de travail associé à l’identifiant de conversation. Son identité comprend la partie, le demi-coup, la révision, le FEN initial, l’historique complet rejoué, le fournisseur, le mode, le camp et le profil. Un changement incompatible interdit la réutilisation.
- **Relance simple** : « Pourquoi ? », « Plus simplement », « Explain more » réutilisent preuves et conclusions. Seule la synthèse LLM est relancée ; la validation du contexte et la récupération documentaire restent actives.
- **Intention** : théorie, position ou mixte. La théorie passe par RAG et synthèse sans Stockfish ni spécialistes. Une nouvelle question théorique abandonne les preuves positionnelles du sujet précédent.
- **Supervision** : Fight pour attaque et initiative ; Defense pour menaces, sécurité et échec réel. Une ligne moteur donnant échec peut justifier l’examen des deux perspectives, sans déduire automatiquement une attaque durable de ce seul coup. Les catégories non couvertes restent expliquées par le coach avec les preuves disponibles.
- **Continuité** : le changement de spécialiste conserve les preuves compatibles et les conclusions précédentes. Un désaccord explicite provoque une nouvelle investigation ; sans spécialité mentionnée, les spécialistes actifs sont rappelés.
- **Contrats typés** : `Claim`, `Finding`, `AgentInput`, `Workspace` utilisent Pydantic avec champs supplémentaires interdits. Les preuves conservent la forme native de `PositionEvidence`, plutôt qu’une traduction qui perdrait ses références.
- **Passerelle partagée** : tous les spécialistes utilisent la même instance `EvidenceGateway` et ses `CoachTools`. Au maximum deux nouvelles recherches par requête, dont la recherche initiale MultiPV à deux lignes. Les demandes de candidats sont des UCI légaux vérifiés. Chaque spécialiste reçoit au plus une passe supplémentaire ; aucune récursion autonome.
- **Validation** : références inconnues et candidats illégaux rejetés. Un fait observé ou un score doit reprendre exactement une preuve fournie ; citer une preuve n’autorise pas une conclusion inventée. Les interprétations passent aussi dans les validations géométriques et factuelles existantes. Les affirmations reconnues de mat ou gain matériel ne peuvent pas se cacher sous le type « interprétation ».
- **Synthèse naturelle** : un seul texte libre est produit via `llm_service.explain`, avec RAG, historique et conclusions. Les divergences restent incertaines si les preuves ne permettent pas de trancher. `Conversation.validate` contrôle la réponse avant affichage.
- **Préservation** : « Analyse locale » reste déterministe. Le mode guidé et les demandes sans solution restent sur le parcours existant. Ollama et NVIDIA via OpenRouter utilisent exactement leurs transports et paramètres actuels. Jouer, historique, PGN, annotations et bilans ne sont pas modifiés.

## Fichiers

| Fichier dans `test` | Modification |
| --- | --- |
| `backend/hybrid_coach.py` | Contrats, stockage, routage, supervision, Fight/Defense, passerelle, validation et synthèse |
| `backend/main.py` | Champs optionnels `coach_mode`, `conversation_id` et branche d’intégration autour du coach existant |
| `frontend/index.html` | Sélecteur « Classique / Spécialisé (expérimental) » |
| `frontend/app.js` | Envoi du mode et identifiant de conversation conservé par partie dans la session du navigateur |
| `tests/test_hybrid_coach.py` | 17 tests, dont une vérification avec Stockfish réel |
| `README.md` | Lien vers ce document et activation |
| `docs/COACH_HYBRIDE.md` | Audit, commandes, résultats et limites |

## Utilisation

Depuis `test`, avec son environnement installé :

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Ouvrir http://127.0.0.1:8765, sélectionner **Coaching → Spécialisé (expérimental)**, puis **Ollama** ou **NVIDIA · OpenRouter** et **Mode → Direct**. Aucune modification de clé ou de modèle n’est nécessaire. Exemple : « Comment préparer une attaque ? », puis « Plus simplement », puis « Comment défendre mon roi ? ».

Le nouveau mode ne dépend pas de `COACH_CONVERSATIONAL`. Ce drapeau conserve son sens pour le parcours classique et le repli. « Classique » permet de comparer les deux parcours sur la même position.

API : `/api/coach`, avec les champs existants de partie et de position, plus :

```json
{
  "question": "Comment préparer une attaque ?",
  "mode": "direct",
  "provider": "ollama",
  "coach_mode": "hybrid",
  "conversation_id": "session-1"
}
```

Conserver l’identifiant lors des relances. Sans nouveau champ, le comportement reste classique. Un mode hybride sans identifiant utilise également le parcours classique. Le champ de réponse additionnel `coaching` décrit l’intention, les spécialistes, les références de preuve, la réutilisation et la réussite de sauvegarde. Les anciens clients continuent à lire `text`, `source` et les métadonnées fournisseur existantes.

## Persistance et budgets

Base SQLite séparée `test/data/hybrid.sqlite3`, configurable avec `HYBRID_DB_PATH`. Au maximum 128 espaces de travail et 12 échanges par espace. Aucun secret fournisseur n’est enregistré. La session navigateur conserve un identifiant par partie, réutilisable après rechargement du même onglet. Les anciens espaces sont supprimés par rétention ; il n’existe pas encore d’interface de suppression de leur contenu.

Deux spécialistes maximum. Deux recherches nouvelles maximum par requête hybride, au plus quatre appels de spécialistes puis la synthèse. Les limites moteur et le verrou existants restent applicables. Un budget asynchrone de 35 secondes encadre le parcours hybride ; le repli classique peut ensuite ajouter sa propre durée. L’annulation moteur suit la gestion existante, qui attend la fin du travail protégé avant libération.

## Validation réalisée

Depuis `test` :

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
node --test tests/frontend.test.mjs tests/move-annotations.test.mjs
node --check frontend/app.js
```

Résultats : **134 tests Python réussis**, dont **17 tests hybrides** ; **10 tests JavaScript réussis** ; vérification de syntaxe JavaScript réussie. Stockfish réel vérifie la légalité des variantes et les scores blancs. Les tests hybrides couvrent relances sans recalcul, changement de spécialiste, désaccord, changement de contexte, théorie, fournisseurs, indices, références inventées, réponse finale invalide, budget partagé, panne moteur et persistance/repli. Les tests HTTP Windows ont été exécutés avec connexions locales autorisées.

## Limites

Version expérimentale incrémentale : seuls Fight et Defense sont implémentés. Build, Tactics, Positional et Conversion restent à ajouter après comparaison pédagogique avec le coach classique. Le routage est heuristique français/anglais, sans classificateur stratégique entraîné. Les références complexes, l’historique de plusieurs sujets et toutes les formulations de désaccord ne sont pas résolus universellement. Changer de position remplace l’espace actif ; cela n’implémente pas une bibliothèque de tous les sujets historiques.

La validation du langage naturel reste partielle, comme dans le parcours conversationnel existant. Elle ne prouve pas toutes les interprétations stratégiques. Les preuves moteur restent limitées en temps et profondeur. Les appels de modèles sont simulés dans les tests de coordination : aucune amélioration mesurée de qualité ni latence réelle Ollama/NVIDIA n’est revendiquée.

La persistance suppose l’application locale et son utilisateur habituel. Deux requêtes concurrentes avec le même identifiant suivent la dernière sauvegarde terminée ; il n’y a pas de verrou distribué ni d’isolation multi-utilisateur. Les messages de l’utilisateur demeurent des données non vérifiées. Une erreur de validation, d’inférence, de moteur ou de chargement entraîne le repli classique ; une erreur de sauvegarde conserve la réponse validée et indique `state_saved=false`.

## Correctif d’envoi depuis les aperçus intégrés

L’identifiant de conversation ne dépend plus de la présence de `crypto.randomUUID` ni d’un accès autorisé à `sessionStorage`. Le module `frontend/coach-session.mjs` conserve une session en mémoire lorsque ces fonctions sont absentes ou bloquées. Un ancien document sans sélecteur de coaching utilise le mode classique. Le chargement de `app.js` est versionné pour renouveler le cache après rechargement.

Validation : 13 tests JavaScript réussis, dont absence de randomUUID, stockage interdit et restauration de session. Envoi et réponse du coach local vérifiés dans le navigateur sur le serveur actif du projet `test`. Ce correctif n’a pas nécessité de redémarrage du backend. Les modèles distants ne sont pas inclus dans cette vérification visuelle.
