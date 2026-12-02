# Refonte du coach conversationnel — TEST

21 novembre 2026. Périmètre confirmé par l’utilisateur : **le prototype `test` uniquement**.

## État de livraison

Le nouveau parcours est implémenté et couvert par les tests. **Il reste désactivé par défaut** : les vérifications réelles ne permettent pas d’annoncer une qualité pédagogique suffisante sur les positions. Ollama n’est pas joignable à l’adresse configurée ; NVIDIA via OpenRouter répond, mais les réponses réelles concernant h3 restent rejetées. Le parcours précédent fonctionne toujours. Aucun modèle, URL, clé, délai de fournisseur ou paramètre Stockfish n’a été modifié.

Ce rapport distingue réussite du transport, réussite des tests simulés, acceptation des contrôles factuels et qualité pédagogique. Aucune de ces mesures ne remplace les autres.

## 1. Inspection et architecture avant modification

Le point d’entrée actuel est `backend.main:app`, qui sert aussi le frontend de TEST et reçoit POST `/api/coach`.

Contrairement au constat cité dans la demande, le contrat `{"facts":[0],"style":1}` et sa limite de quatre faits **n’étaient plus présents dans les sources actives inspectées**. Le service `llm_service` acceptait déjà du texte libre. Il n’était donc pas nécessaire de recréer cette libération ni de modifier les expériences du laboratoire.

Les obstacles encore présents étaient différents :

- `coach_orchestrator.coach` choisissait des circuits théorie, plateau, position ou moteur à partir d’expressions régulières, avant l’interprétation par le modèle.
- Le général utilisait `discuss` sans échiquier ; certaines questions positionnelles utilisaient `CoachAgent.run`, d’autres `explain` ou une réponse locale anticipée.
- Une formulation non reconnue pouvait être traitée comme une autre catégorie de question.
- `frontend/app.js::invalidateContext` vidait le dialogue après chaque changement de position ; le serveur retirait aussi tout ancien FEN.
- L’agent positionnel recevait les derniers coups, mais ils n’étaient pas tous enregistrés comme preuves légales utilisables par le validateur. Un rappel vrai de Nh4 puis Be7 pouvait donc être refusé.
- Le budget d’historique s’arrêtait au premier échange trop long : une seule réponse volumineuse pouvait écarter les échanges courts précédents.

Les fonctions de jeu, Stockfish, RAG, annotations, sauvegarde, revue et bilan existaient déjà et ont été conservées.

## 2. Architecture après modification

Le point d’entrée peut choisir entre deux parcours au démarrage :

- **Historique**, conservé par défaut et toujours utilisé pour `provider=local`.
- **Conversation unifiée**, activable pour Ollama et OpenRouter avec `COACH_CONVERSATIONAL=1`.

Dans le nouveau parcours, toutes les demandes LLM passent par `conversational_coach.respond`, puis le même agent borné. Une question générale, une question sur la position, une objection ou une demande de reformulation partagent donc le même constructeur de contexte et le même auteur.

Le modèle reçoit la question originale, la position réelle, les échanges autorisés, les préférences éventuelles et les outils existants. Il peut répondre directement ou appeler un outil. Aucun appel Stockfish ni RAG n’est automatiquement imposé à une question générale. Les six outils restent disponibles en mode direct ; le repérage lexical d’un sujet théorique est seulement une indication pour la validation, pas une sélection de texte prédéfini.

Le mode guidé utilise le même parcours de rédaction, avec une restriction de divulgation et seulement l’outil de contexte de plateau. Les contrôles de sortie refusent les coups, cases et variantes qui révéleraient la solution. Cela conserve une approche prudente, au prix d’indices parfois abstraits.

```mermaid
flowchart TD
  U[Question, mode, position et dialogue] --> API[POST /api/coach]
  API --> B[Rejeu légal du plateau et vérification de partie]
  B --> FLAG{Conversation activée et fournisseur LLM ?}
  FLAG -->|Non| OLD[Parcours historique conservé]
  FLAG -->|Oui| C[Contexte structuré et historique de la même partie]
  C --> L[LLM : comprendre et rédiger librement]
  L -->|Outil facultatif| T[Outils existants : python-chess, Stockfish, RAG]
  T --> E[Faits, calculs bornés, documents et hypothèses séparés]
  E --> L
  L -->|Texte final| V[Contrôles factuels partiels]
  V -->|Accepté| P[Prose conservée et métadonnées d'auteur]
  V -->|Premier rejet| R[Règle, passage et faits correctifs disponibles]
  R --> L
  V -->|Rejet persistant| ERR[Erreur explicite ; aucune leçon moteur substituée]
  L -->|Erreur API ou budget| ERR
  P --> UI[Affichage lié au FEN, à la partie et à la révision]
  ERR --> UI
```

## 3. Fichiers applicatifs modifiés ou ajoutés

Les chemins ci-dessous sont dans `C:/Users/mouad/Documents/ChatGPT/Chess pfa/test`.

| Fichier | Nature et rôle |
|---|---|
| [backend/conversational_coach.py](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/backend/conversational_coach.py>) | **Nouveau** : `Conversation`, `scoped_history`, `respond`, prompt conversationnel et contexte commun. |
| [backend/factual_validation.py](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/backend/factual_validation.py>) | **Nouveau** : contrôles complémentaires de géométrie, présence des pièces, illégalité annoncée et historique attribué à la partie. |
| [backend/coach_agent.py](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/backend/coach_agent.py>) | `run` accepte une politique conversationnelle facultative, sépare les preuves, conserve l’historique légal et transmet des faits correctifs. `decode` accepte aussi un objet minimal `answer`. |
| [backend/llm_service.py](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/backend/llm_service.py>) | `conversation_context` saute un échange trop volumineux au lieu de supprimer aussi tout le contexte antérieur. Transports et paramètres inchangés. |
| [backend/main.py](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/backend/main.py>) | Sélection du parcours au démarrage, contexte de partie, historique rattaché à une partie et préférences facultatives dans la requête. |
| [frontend/app.js](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/frontend/app.js>) | Conserve le dialogue lors d’un changement de position dans la même partie ; l’efface au changement de partie. Contrôles de péremption et annulation conservés. |
| [frontend/dialogue.mjs](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/frontend/dialogue.mjs>) | **Nouveau** : helpers de dialogue temporaire, avec FEN, partie et demi-coup par échange. |
| [frontend/provider.mjs](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/frontend/provider.mjs>) | Affiche « Vérification factuelle partielle » pour les nouvelles réponses contrôlées, sans prétendre à une validation sémantique complète. |
| [tests/test_conversational_refactor.py](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/tests/test_conversational_refactor.py>) | **Nouveau** : 20 tests de conversation, outils, validation, fournisseurs simulés, frontière de partie et retour arrière. |
| [tests/frontend.test.mjs](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/tests/frontend.test.mjs>) | Tests de continuité du dialogue et d’affichage du contrôle partiel. |
| [.env.example](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/.env.example>) | Ajoute uniquement le commutateur de refonte, à zéro. |
| [README.md](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/README.md>) | Documente la disponibilité du nouveau parcours et son activation volontaire. |

Documentation créée : ce rapport et les trois fichiers de résultats dans `docs/refonte_coach/`, détaillés en section 8. Des fichiers temporaires de test et caches Python peuvent être produits dans TEST. Aucun fichier expérimental ni fichier du projet principal LearnChessAI n’a été édité.

## 4. Fonctions conservées et compatibilité

Aucune fonction de calcul échiquéen n’a été supprimée ou remplacée. Les services `stockfish_service`, `chess_analysis`, `coach_tools`, `targeted_analysis`, `game_store`, `game_routes`, `performance`, `move_annotation` et les modules RAG n’ont pas été modifiés.

`coach_orchestrator.coach`, `general_answer`, `position_response`, `llm_service.explain` et `discuss` sont conservés pour le parcours précédent, les tests de référence et le mode Analyse locale. Ils ne choisissent plus le texte dans le nouveau parcours LLM.

Les routes, les valeurs de fournisseur et les champs principaux de réponse sont conservés. Les nouveaux champs d’historique `game_id` et `ply`, ainsi que `profile`, sont facultatifs. Le profil est fourni par requête, pas sauvegardé comme mémoire utilisateur. Ses valeurs sont bornées ; aucune nouvelle interface de profil n’a été créée.

`create_app` conserve par défaut son comportement historique pour les appelants existants. Le point d’entrée livré `app` autorise le nouveau parcours, mais son activation effective nécessite le commutateur d’environnement. Ce choix évite de changer silencieusement les applications de test ou les intégrations qui construisent leur propre instance.

## 5. Contexte et mémoire

Le contexte contient des sections identifiables :

- `position_verifiee` : FEN, FEN initial, pièces, trait, échec, état terminal, dernier coup et jusqu’à 12 coups récents, partie/demi-coup et coups mentionnés dont la légalité a été vérifiée.
- `faits_python` : preuves déterministes et coups réellement joués, rejoués légalement ; jamais une prévision inventée à partir de l’historique conversationnel.
- `analyses_stockfish` : lignes calculées avec FEN de départ, score du point de vue des Blancs, profondeur, racines et rang.
- `documents_rag` : informations documentaires récupérées, distinctes des faits de la partie.
- `hypotheses` : simulations explicitement marquées, notamment les passages fictifs du trait.
- `propos_joueur` : question, question précédente et historique ; ces contenus restent non fiables comme preuves positionnelles.
- `preferences` : camp et préférences reçues lorsqu’elles existent.

La mémoire conversationnelle demeure **temporaire dans le navigateur**. Il n’y a ni nouvelle base de dialogue, ni mémoire utilisateur persistante, ni authentification ajoutée.

Les 12 derniers échanges restent bornés par un budget de contexte. Les anciens FEN peuvent être conservés seulement lorsqu’ils portent explicitement le même identifiant de partie. Ils sont marqués `position_historique`. Un échange d’une autre partie est retiré ; un ancien client sans identifiant reste soumis à la règle prudente du même FEN.

Les coups de l’historique conversationnel ne deviennent pas des preuves. Seul le plateau reconstruit par le serveur fournit les coups rejoués enregistrés par l’agent. Une réponse ne peut donc pas importer les calculs d’une autre position comme s’ils concernaient le plateau courant.

Limites : pas de résumé sémantique, pas d’historique après rechargement de la page, et un échange trop volumineux peut être omis. Une partie locale sans authentification ne fournit pas une isolation multi-utilisateur sécurisée ; cette refonte ne prétend pas en créer une.

## 6. Contrat LLM et rédaction

Le nouveau prompt est défini dans `conversational_coach.SYSTEM`. Il demande au LLM de comprendre la question, examiner l’idée du joueur, réévaluer ses arguments lors d’une objection et reformuler réellement si demandé. Il autorise librement style, longueur, profondeur, analogies, humour, questions et structure.

Il n’impose ni liste de faits, ni introduction, ni nombre de faits, ni deux styles prédéfinis, ni variante systématique. Il distingue explicitement une variante théorique de l’historique réel.

La réponse finale peut être :

```text
Une réponse entièrement rédigée par le modèle, avec ses paragraphes.
```

Ou, pour un modèle émettant encore une enveloppe technique :

```json
{"answer":"Une réponse entièrement rédigée par le modèle."}
```

Les appels d’outils gardent leur contrat technique existant, natif ou JSON. Les identifiants de preuves servent à l’appui factuel ; ils ne constituent pas une sélection de fragments que Python assemble ensuite. Les citations internes restent facultatives et sont retirées à l’affichage si présentes. La prose sans citations est conservée telle quelle après acceptation.

Ollama et OpenRouter reçoivent le même prompt conversationnel de base. Le protocole et les observations peuvent diverger selon les capacités d’outils reconnues et les décisions du modèle. Aucun paramètre de génération n’a été changé : température, budget de tokens, modèle, adresse et délais restent ceux du service existant et de son environnement.

## 7. Validation et erreurs

Les contrôles précédents de légalité, variantes, scores, portée des recherches et divulgation guidée sont maintenus. Des contrôles ciblés ont été ajoutés :

- `conversation_geometry_contradicted` : une relation géométrique reconnue est vérifiée avec `python-chess`. Exemple : un cavalier f3 ne contrôle pas e4.
- `conversation_piece_position_contradicted` : une pièce explicitement annoncée sur une case, avec une couleur éventuelle, doit apparaître dans les positions vérifiées autorisées.
- `conversation_false_illegality` : une réponse ne peut pas dire qu’un coup est illégal s’il est légal. Inversement, une affirmation vraie d’illégalité n’est plus traitée comme une proposition de jouer ce coup.
- `conversation_played_history_mismatch` : une ligne explicitement présentée sous les formes reconnues comme les coups réellement joués doit correspondre à la partie ; un exemple théorique légal peut rester un exemple.

Une seule réparation factuelle est autorisée. Le modèle reçoit la règle et le passage problématique ; pour certains contrôles, il reçoit aussi la pièce réellement présente ou les cases effectivement attaquées. Python ne réécrit pas l’explication à sa place.

Les expressions régulières servent à reconnaître certains énoncés, mais la décision sur les faits reconnus repose sur le plateau et les preuves. **La couverture du langage naturel reste partielle.** Les formes non reconnues, certaines conditions, les plans stratégiques et les liens de causalité ne sont pas intégralement validés. Ce n’est pas un vérificateur sémantique général.

Les réponses acceptées portent donc :

```json
{"validation":{"status":"checked","scope":"recognized_deterministic_claims","complete":false}}
```

Le badge indique cette portée partielle. Une réponse rejetée ou non contrôlée ne reçoit pas cette métadonnée de succès.

Un échec du fournisseur, un dépassement de budget ou un rejet persistant devient une erreur explicite avec la raison existante. Le nouveau parcours ne compose pas une leçon Stockfish de secours et ne bascule pas silencieusement de NVIDIA vers Ollama. Le bouton existant « Utiliser l’analyse locale » reste un choix explicite de l’utilisateur. Les limites d’appels d’outils, de recherches et de temps de l’agent sont conservées.

## 8. Tests exécutés et résultats réels

### Automatisation

| Vérification | Résultat |
|---|---|
| Suite Python complète, ancien parcours et nouveau parcours explicitement activé dans ses tests | **117 tests, OK** |
| Nouveaux tests conversationnels seuls | **20 tests, OK** |
| Tests JavaScript de frontend et annotations | **10 tests, OK** ; syntaxe de `frontend/app.js` vérifiée avec `node --check` |
| Stockfish réel, sauvegarde, reprise/revue, annotations et performance | Couvert par les tests existants exécutés, avec les paramètres conservés |
| Fournisseurs simulés sur les vrais adaptateurs HTTP | Ollama et OpenRouter passent ; fournisseur demandé/appelé/utilisé correctement identifié |
| Installation de dépendances | Aucune. `pytest` absent ; utilisation du lanceur `unittest` existant |

Les premiers lancements ont été bloqués avant l’application dans la création de `socketpair` de Python sous Windows. Une trace de pile a confirmé ce blocage d’environnement. Ces processus ont été arrêtés, puis les tests ont réussi avec les connexions internes autorisées. Les suites complètes finales utilisent des bases SQLite de test séparées des parties de l’utilisateur.

Les tests simulés A/B/D/H vérifient la transmission de l’intention, du contexte et des réponses antérieures ; ils ne prouvent pas qu’un modèle réel sera pédagogiquement pertinent. Leurs réponses sont des fixtures explicitement rédigées pour tester le passage de la prose, pas des exemples de générations réelles.

Scénarios nouveaux : explication h3, objection, Cf5, coup illégal, reformulation débutant, intention d’ouvrir une colonne, théorie sicilienne sans moteur obligatoire, guidé sans solution, géométrie erronée corrigée, deux rejets successifs, rappel de Nh4/Be7, RAG facultatif, frontières de partie, échange trop long, enveloppe minimale, faux historique, couleur de pièce incorrecte, adaptateurs HTTP simulés et retour arrière.

### Essais réels limités

FEN identique pour les essais :

```text
r1bqk2r/ppppbppp/2n2n2/4p3/4P2N/6P1/PPPP1P1P/RNBQKB1R w KQkq - 3 5
```

Historique réel : `1. e4 e5 2. Nf3 Nc6 3. g3 Nf6 4. Nh4 Be7`.

| Essai | Résultat observé | Conclusion permise |
|---|---|---|
| Référence locale : pourquoi h3 ? | Stockfish calcule une référence et un candidat h3, puis le backend écrit les rubriques habituelles | Le moteur réel et le circuit local fonctionnent sur ce FEN. Ce texte n’est pas une réponse LLM |
| Ollama : comment fonctionne la Sicilienne ? | `ConnectError`, aucune réponse reçue | Le serveur configuré n’était pas joignable ; aucune qualité réelle Ollama ne peut être évaluée |
| NVIDIA : théorie sicilienne, premier essai | HTTP 200, texte rédigé ; contrôles initiaux acceptés | Le fournisseur fonctionne. La réponse comporte pourtant une confusion entre exemple théorique et partie réelle ; transport et validation initiale ne suffisent pas à prouver sa justesse |
| NVIDIA : pourquoi h3 ?, premier essai | Deux rejets `position_move_or_line_unverified` | Réponse non publiée ; aucun secours moteur présenté comme LLM |
| NVIDIA : essai ciblé avec brouillons | Appels réels aux outils de contexte et d’analyse, puis rédaction ; un rappel vrai de Nh4/Be7 est d’abord rejeté | Faux rejet identifié : les coups joués n’étaient pas enregistrés comme preuves. Correction et test ajoutés ; les brouillons contenaient également de vraies erreurs |
| NVIDIA : dernier essai après correctifs | Encore `position_move_or_line_unverified` | La validation réelle de la réponse h3 reste insuffisante pour activer la refonte par défaut ; l’objection prévue après succès n’a pas été envoyée |

Preuves conservées, sans clés ou en-têtes d’authentification :

- [resultats_reels.json](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/docs/refonte_coach/resultats_reels.json>) : référence locale et premiers essais, avec événements structurés.
- [verification_ciblee_nvidia.json](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/docs/refonte_coach/verification_ciblee_nvidia.json>) : brouillons **non validés**, preuves disponibles et correction demandée, expurgés des secrets d’environnement. À lire comme diagnostic, jamais comme exemple approuvé.
- [verification_finale_nvidia.json](<C:/Users/mouad/Documents/ChatGPT/Chess pfa/test/docs/refonte_coach/verification_finale_nvidia.json>) : résultat du dernier essai, échec explicite.

Les essais ont utilisé les fournisseurs configurés, sans téléchargement de modèle, sans changement de fournisseur et sans campagne massive. Ollama n’a pas été relancé et aucune modification de sa configuration n’a été faite. Aucun succès réseau n’a été transformé en score pédagogique inventé.

## 9. Exemples comparatifs et provenance

**Avant, sortie locale réelle sur h3 :**

> Stockfish place Nf5 en tête à cette profondeur. […] À examiner · 5. h3. […] En imposant h3 · 5. h3 5… d5. […] Faits vérifiés […]

La mesure d’écart en pions appartient à cette recherche temporellement bornée ; elle peut varier à un autre lancement.

**Nouveau parcours, rédaction NVIDIA réelle mais refusée :** un brouillon affirme notamment que g1 serait le « roque long », qu’un cavalier noir serait en h4 ou propose des suites mal contextualisées. Ce sont des erreurs, pas une amélioration pédagogique parce que le texte est plus long. Les brouillons ont été refusés et sont seulement dans la trace diagnostique.

**Sortie effectivement publiée après refus :**

> NVIDIA via OpenRouter · La génération a échoué ou la réponse n’a pas passé la validation du coach.

**Comparaison automatisée, fournisseur simulé :** les tests injectent successivement une explication, une objection, une reformulation et une discussion de plan, et vérifient que le texte de chaque auteur simulé arrive intact et que tous les échanges sont reçus avec le même FEN. Cela démontre que Python n’assemble plus leur rédaction ; cela ne démontre pas la pertinence d’un modèle réel.

## 10. Activation et retour arrière

Pour tester volontairement le nouveau parcours dans une session PowerShell :

```powershell
Set-Location 'C:\Users\mouad\Documents\ChatGPT\Chess pfa\test'
$env:COACH_CONVERSATIONAL = '1'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Arrêter d’abord l’instance précédente si elle utilise ce port. Une modification de variable ne modifie pas un processus déjà lancé. Le fichier `.env` de l’utilisateur n’a pas été changé ; une variable PowerShell déjà définie reste prioritaire sur les valeurs de ce fichier.

Pour revenir au parcours précédent :

```powershell
$env:COACH_CONVERSATIONAL = '0'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Redémarrer le serveur et recharger la page après le changement. Le retour arrière ne touche ni les parties sauvegardées ni les modèles. Le bouton Analyse locale continue de sélectionner le coach local dans les deux configurations.

Pour les tests, depuis `test`, avec des bases réservées aux vérifications :

```powershell
$env:GAMES_DB_PATH = Join-Path (Get-Location) '.tmp/refonte-suite-games.sqlite3'
$env:PERFORMANCE_DB_PATH = Join-Path (Get-Location) '.tmp/refonte-suite-performance.sqlite3'
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
node --test tests/frontend.test.mjs tests/move-annotations.test.mjs
```

Ces commandes de test ne doivent pas partager le même terminal de configuration qu’un serveur destiné aux parties réelles : les chemins de test restent des variables du processus PowerShell.

## 11. Limites et critères non encore acquis

- La qualité pédagogique réelle positionnelle n’est pas validée. Les essais NVIDIA sur h3 restent en échec et Ollama n’a pas pu être évalué en fonctionnement.
- Les contrôles de langage naturel demeurent partiels ; des formes nouvelles peuvent produire un faux rejet ou manquer une erreur. Les nouveaux contrôles ne sont pas une preuve générale d’exactitude.
- Une première réponse générale a été acceptée malgré un faux lien avec la partie réelle. Le motif observé a reçu un contrôle et un test ; cela ne prouve pas que toutes ses paraphrases seront détectées.
- La réparation est bornée ; elle peut encore échouer. Aucun fournisseur supplémentaire ni meilleure capacité de modèle n’a été supposé ou installé.
- Les outils produisent toujours certaines observations rédigées par Python. Elles constituent des données pour le modèle et non des fragments imposés dans sa réponse.
- Pas de profil persistant ajouté ; les préférences éventuelles viennent de la requête. Pas de mémoire après rechargement de la page.
- Les avertissements de dépréciation des bibliothèques Python existantes sont présents ; aucune mise à jour de dépendances n’a été réalisée dans cette refonte.

Avant activation par défaut : rendre Ollama joignable avec sa configuration choisie, examiner les brouillons NVIDIA rejetés, compléter les reconnaissances factuelles seulement sur des cas vérifiés, puis réévaluer A–H avec les mêmes positions. Une revue humaine doit vérifier pertinence, causalité, objection et reformulation, au-delà de la légalité et des tests de plomberie. **Le commutateur reste à zéro tant que ce jalon n’est pas acquis.**
