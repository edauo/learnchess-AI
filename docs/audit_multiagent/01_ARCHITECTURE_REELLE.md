# Architecture réelle du coach — audit du 21 novembre 2026

## Périmètre et méthode

Le projet audité est **`test`**, conformément aux dernières instructions utilisateur. Le projet voisin n’est ni audité ni modifié. Audit en lecture seule du code ; les seules créations persistantes autorisées sont ces quatre rapports. Aucune installation, correction, restructuration, modification de configuration ou relance du serveur utilisateur. Les tests Python utilisent `-B` et des bases temporaires séparées. Les appels réels aux fournisseurs contiennent uniquement les questions échiquéennes d’audit. Aucun secret n’est reproduit.

Les résultats séparent : lecture du code, tests de régression, instrumentation avec auteurs simulés, appels LLM réels et vérifications HTTP sur bases temporaires. Une réponse HTTP 200 ou un nom de classe ne vaut pas validation de l’exigence. La matrice de conformité est dans le rapport 02 ; les traces et limites de protocole dans le rapport 03.

## Entrée et activation réelles

`frontend/index.html:133` propose Classique et Spécialisé ; Classique est sélectionné par défaut. Le fournisseur par défaut est Analyse locale. Dans `frontend/app.js:562`, le formulaire prépare le FEN initial, les coups réellement rejoués, la révision, la partie, le demi-coup, le camp au trait, le dernier coup, l’historique et le niveau d’indice. `coach-session.mjs:4` fournit un identifiant par partie pour le cache. L’envoi se fait vers **POST `/api/coach`**.

`backend/main.py:282`, `CoachRequest`, accepte `coach_mode=baseline|hybrid`, `conversation_id`, `provider=local|ollama|openrouter`, `mode=auto|guided|direct`. Le nouveau parcours ne s’active que si `coach_mode=hybrid` ET l’identifiant existe. Même alors, `hybrid_coach.respond:195` délègue immédiatement au parcours classique si le fournisseur est local ou si `guided_mode` exige un indice. Le drapeau `COACH_CONVERSATIONAL` détermine le type de coach classique utilisé en repli ; il ne conditionne pas l’entrée hybride.

```mermaid
flowchart TD
    A[Formulaire et historique navigateur] --> B[POST /api/coach]
    B --> C[checked_position et GameStore.context]
    C --> D{Mode hybride et identifiant ?}
    D -- Non --> E[Coach classique ou conversationnel selon configuration]
    D -- Oui --> F{Local ou indice ?}
    F -- Oui --> E
    F -- Non --> G[Chargement StateStore et contrôle identité]
    G --> H{Relance exacte reconnue ?}
    H -- Oui --> I[Réemploi des preuves et findings]
    H -- Non --> J[route : theory / game / mixed]
    J -- theory --> K[RAG]
    J -- game ou mixed --> L[EvidenceGateway et CoachTools]
    L --> M[Stockfish MultiPV ou cache]
    M --> N[supervise : mots clés et échec dans une ligne]
    N --> O[Zéro, un ou deux spécialistes Fight / Defense]
    O --> P[validate_finding et investigations UCI bornées]
    P --> K
    I --> K
    K --> Q[llm_service.explain : texte libre]
    Q --> R[Conversation.validate]
    R --> S[Sauvegarde Workspace et public_answer]
    S --> T[Affichage si contexte encore courant]
    O -. sortie invalide .-> E
    R -. échec .-> E
```

## Validation et positions

`main.checked_position:299` reconstruit la position avec python-chess. `main.ask:195` compare le camp et le dernier coup au plateau ; pour une partie sauvegardée, `GameStore.context:194` impose le FEN initial et le préfixe de coups de cette partie. Une revue historique peut donc avoir un plateau différent de la position finale enregistrée. Le frontend rejette une réponse devenue incompatible via `isCurrent`.

**Limite observée** : le parcours hybride ne transmet pas au synthétiseur la structure complète `Conversation.context` : pas de `coups_mentionnes`, dernier coup, position initiale, camp joueur ou référence de coup explicitement résolue. Il transmet essentiellement `fen`, `preuves`, `echanges_recents`, `preferences` et `specialistes`. Le FEN discuté est fiable à l’entrée ; cela ne garantit pas que la prose finale le respecte. T12 produit effectivement un ancien FEN dans le texte après un changement de position et un repli.

Le filtrage d’historique à l’entrée dépend de `COACH_CONVERSATIONAL` : si ce parcours est inactif, `main.py:215` filtre par FEN mais ne contrôle pas le propriétaire de partie. Le test HTTP d’audit a transmis au synthétiseur un échange d’une autre partie ayant le même FEN. L’interface habituelle limite déjà ce mélange ; la frontière serveur hybride n’est cependant pas uniforme.

## Mémoire réellement conservée

`StateStore:58` stocke un JSON dans `data/hybrid.sqlite3` ou `HYBRID_DB_PATH`, au maximum 128 espaces. `Workspace:50` contient un hash d’identité, une intention, un dictionnaire de preuves, au plus deux findings et douze échanges. Les preuves portent leurs FEN ; les échanges enregistrés par `respond` ne portent que question/réponse. Il n’existe ni index de sujets, ni bibliothèque d’analyses immuables, ni référence structurée au premier argument.

`identity:87` comprend partie, demi-coup, révision, FEN initial, historique rejoué, fournisseur, mode, camp et profil. Cela évite des réemplois incompatibles mais invalide aussi le workspace en changeant seulement de fournisseur ou de préférence. Une seule ligne SQLite par identifiant est remplacée à chaque sauvegarde : revenir à une ancienne position ne restaure pas automatiquement son ancien workspace.

`direct_followup:103` reconnaît seulement des chaînes complètes telles que « Pourquoi ? » ou « Plus simplement ». « Explique-moi plus simplement. », « Je ne comprends pas. », « Je ne suis pas convaincu. » ne passent pas ce test. La synthèse reçoit encore l’historique disponible ; cela n’équivaut pas à un maintien de l’agent actif.

## Supervision et agents

`supervise:107` utilise des expressions régulières de défense/attaque et `board.is_check()`. À défaut, il inspecte si le premier coup de n’importe quelle ligne moteur disponible donne échec. Il retourne un tuple vide, Defense seul, ou Fight et Defense ; il n’y a pas de décision stratégique apprise, de classification riche de structure/activité/sécurité, ni de poids de confiance.

`ROLES:152` contient **deux rôles**. `specialist:183` réalise pour chaque rôle un appel LLM distinct ; les fonctions, schémas, preuves et règles sont communs. Seule une courte consigne de domaine change. Les quatre autres agents demandés ne sont pas présents dans la chaîne hybride. `CoachAgent` est l’agent d’outillage général du parcours antérieur, pas un Tactical, Build, Positional ou Conversion Agent.

`AgentInput` contient agent, question, FEN, camp, preuves et anciens findings. Il ne contient pas le dialogue complet, le niveau pédagogique ni une tâche d’enquête détaillée. `Finding` exige agent, claims et uncertainty ; les demandes complémentaires sont des UCI dans `investigate_uci`. Les tests simulés démontrent des appels et des findings transmis à la synthèse. Les essais réels ne démontrent aucune exécution spécialisée validée de bout en bout dans la configuration examinée.

## Preuves Stockfish réutilisées

`EvidenceGateway:128` crée des `CoachTools(searches=2)` et peut restaurer leurs lignes de preuve. `initial` demande deux lignes MultiPV et des observations. `candidate` vérifie une UCI légale puis recherche ce candidat depuis la même racine. Les deux recherches autorisées incluent l’initiale ; le cache ne consomme pas de nouvelle recherche. Chaque spécialiste peut avoir une seconde passe ; les demandes de cette seconde passe ne bouclent pas.

`CoachTools.search:129` réserve le budget même sur erreur et associe les résultats à `PositionEvidence.engine`. `PositionEvidence` relie lignes, racines, rang, profondeur, événements, FEN et `score_white`. `Stockfish.analyse_multi:115` utilise un cache de 128 entrées indexé sur le FEN initial, l’historique complet, les racines, le nombre de lignes et les limites. Un verrou sérialise le moteur. Les scores sont normalisés par `.white()` ; les variantes sont légalement rejouées. Les limites réelles de MultiPV sont plafonnées à profondeur 18 et 0,75 seconde, sous réserve des limites de l’instance ; les preuves exposées sont limitées aux six premiers demi-coups.

La passerelle ne partage pas explicitement ses preuves avec le repli classique. Un échec hybride peut donc déclencher des analyses et inférences supplémentaires dans le parcours antérieur. Le budget de 35 secondes de `respond` ne couvre pas ensuite toute la durée du repli ; T11 a duré 44,49 secondes.

## Synthèse, RAG et transports

`llm_service.explain:56` envoie preuves, historique, références RAG et consignes de rédaction au fournisseur. La réponse est libre ; aucune liste de sections n’est exigée. `Conversation.validate:108` appelle `factual_validation.validate_conversation:95` et les contrôles de `response_validator.validate_position_answer:155`. Ils vérifient certaines légalité, géométrie, évaluations numériques, citations et annonces tactiques. Ils ne prouvent pas le sens de toutes les interprétations. Les contre-exemples réels sont documentés en 03.

`rag.retriever.retrieve:39` recherche les fiches avec un classement lexical ; un index dense peut être utilisé si activé et disponible. La configuration observée laisse le dense désactivé. L’appel réel retrouve la fiche `prophylaxis`. `attribution` affiche les documents récupérés ; ce n’est pas une preuve que chaque phrase finale est soutenue par une source. La récupération intervient après les spécialistes : une sortie spécialisée invalide empêche ce RAG hybride et renvoie au RAG éventuel du coach classique.

`llm_service.complete:110` utilise Ollama ou OpenRouter. Configuration observée : Ollama `qwen3:0.6b` ; modèle OpenRouter par défaut `nvidia/nemotron-3.5-lightning:free`. Les deux fournisseurs répondent réellement à une sonde générale.

**Défaut de contrat observé** : pour Ollama, le schéma Pydantic est envoyé dans `format`. Pour OpenRouter, seule la contrainte générique `json_object` est envoyée ; le schéma et ses propriétés ne figurent pas dans le message spécialisé. Les sorties réelles ont reproduit l’entrée ou inventé d’autres structures, puis ont été rejetées par `Finding.model_validate`. L’existence de l’appel LLM ne prouve donc pas un agent opérationnel.

## Erreurs et visibilité

Toute erreur de schéma, de validation, de moteur ou de chargement attrapée par `respond` appelle le coach classique. Une erreur de sauvegarde conserve la réponse avec `state_saved=false`. La raison précise du rejet hybride n’est pas remontée en métadonnée ; une réponse du repli classique peut encore avoir `source=openrouter`, sans `coaching`. `public_answer` transforme un `source=repli local` en erreur fournisseur affichable, ce qui peut masquer une erreur factuelle derrière une étiquette fournisseur.

Les preuves de conformité doivent donc compter les sorties spécialisées validées, les appels et les replis ; lire seulement `source`, le HTTP 200 ou les tests verts donne une image excessivement favorable.
