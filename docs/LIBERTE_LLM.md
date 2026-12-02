# Liberté de rédaction du LLM

Rapport du 19 novembre 2026, projet `test`.

## 1. Restrictions identifiées

L’inspection a porté sur le circuit HTTP du coach, les deux adaptateurs LLM, la discussion générale, la génération positionnelle, l’agent avec outils, les validateurs, le contexte conservé par le navigateur et les tests.

| Emplacement avant intervention | Restriction constatée |
|---|---|
| `backend/llm_service.py::explain` | Objet JSON à une clé, réponse devant commencer par l’idée utile, citations par phrase et reprise littérale des scores, captures et attaques. La correction imposait une réponse brève et un seul fait par phrase. |
| `llm_service.py::discuss` | Long prompt prescrivant l’ordre des éléments, le traitement des ouvertures et la manière de relancer. Champ `kind` obligatoire. Certaines catégories imposaient une réponse vide puis un texte rédigé par le serveur. |
| `backend/coach_agent.py::run` | Instructions sur les lignes longues, les formulations et les citations. Format JSON pour la réponse finale. Obligation d’exécuter un certain parcours avant de pouvoir conclure, même pour reconnaître un manque d’informations. |
| `backend/response_validator.py` | Égalité du texte avec les phrases canoniques de preuve pour les scores et les captures. Rejet de paraphrases géométriques. Clés exactes et plafond de 4 200 caractères. |
| `backend/coach_orchestrator.py` | Similarité de 0,88 avec une réponse précédente suffisante pour provoquer un repli. Historique parfois transmis uniquement après reconnaissance d’une relance. Des vérifications simples et applications de concepts étaient rendues localement malgré le fournisseur sélectionné. |
| `backend/main.py`, `frontend/app.js` | Trois échanges seulement. Réponses conservées tronquées à 4 200 caractères. |
| Adaptateurs | Température 0, budget de 700 jetons Ollama et 1 200 jetons OpenRouter pour les explications. |

L’application possédait déjà un agent avec six outils contrôlés et un cache Stockfish. Ces services sont réutilisés.

## 2. Restrictions supprimées

- Le texte final peut être du texte ordinaire. Les schémas `format` Ollama et `response_format` OpenRouter sont absents des générations libres.
- Les instructions de plan rédactionnel, d’introduction, de conclusion, de nombre de phrases, de brièveté et de reprise littérale ont été retirées.
- Les citations `[[eN]]` sont facultatives. Une réponse sans marqueur peut s’appuyer sur les preuves disponibles et sur la position. Les marqueurs historiques restent compatibles et leurs identifiants sont contrôlés quand ils sont utilisés.
- Le validateur n’exige plus qu’un score ou une capture reprenne mot pour mot une phrase du serveur.
- Les explications stratégiques et les propositions de coups légaux peuvent être formulées librement. Une variante attribuée au moteur doit toujours correspondre à une ligne calculée.
- Le rejet automatique pour répétition ou similarité a été supprimé. La qualité d’une reformulation s’évalue lors des essais pédagogiques.
- L’agent peut reconnaître qu’il manque des données sans parcourir une liste obligatoire d’outils.
- Les échanges disponibles sont transmis aussi aux questions indépendantes. Jusqu’à douze échanges peuvent être conservés, avec le texte complet de la réponse.
- Lorsqu’un fournisseur fonctionne, il rédige aussi les explications des vérifications de règles, les applications de concepts à la position et les indices guidés. Le serveur transmet les faits ou une piste abstraite.

## 3. Contraintes conservées et justification

| Protection | Justification |
|---|---|
| Reconstitution du FEN, légalité des coups, historique de partie et révision | L’explication doit concerner l’échiquier consulté. |
| Liste d’outils autorisés et arguments typés | Les décisions du modèle ne permettent aucune exécution de code arbitraire. |
| Budgets de temps, outils et recherches moteur | Protection des ressources et de la réactivité. Les plafonds de l’agent restent configurables. |
| Validation des évaluations et variantes attribuées à Stockfish | La liberté d’explication ne permet pas de fabriquer un calcul. |
| Vérification des captures, échecs et relations géométriques reconnues | Vérification sur les positions et mouvements fournis par python-chess. |
| Mode guidé et masquage des variantes | Respect de la demande explicite de ne pas recevoir la solution. |
| Gestion des erreurs réseau et des réponses vides | Le fournisseur réellement utilisé et son échec doivent rester identifiables. |
| Clés et en-têtes confidentiels | Ils restent confinés aux appels API. Les traces d’essai masquent les secrets configurés. |
| Domaine échiquéen du prompt commun | Il couvre les règles, les positions, la culture, l’entraînement, l’histoire et les discussions stratégiques. |

Une réponse libre peut désormais dépasser 4 200 caractères. Le plafond technique de réception est de **32 768 caractères**, identique à celui des échanges acceptés par l’API. Les générations ont un plafond de jetons et les requêtes d’agent un plafond de contexte. Ces limites protègent la mémoire et le temps d’inférence. Elles ne prescrivent ni nombre de paragraphes ni longueur cible.

Le contexte transmis au modèle conserve les échanges récents entiers dans un budget de 16 000 caractères. Un échange qui ferait dépasser ce budget entraîne l’arrêt de la remontée dans l’historique. Le contexte d’agent accepte jusqu’à 28 000 caractères de messages sérialisés. Ces plafonds ne constituent pas un comptage exact des jetons.

## 4. Prompts après modification

Les deux fournisseurs utilisent la même constante `COACH_SYSTEM` dans `backend/llm_service.py`.

> Tu es un interlocuteur expert en échecs et un coach personnel. Tu peux discuter librement de tout sujet lié aux échecs, expliquer, analyser, comparer, argumenter, questionner et développer tes idées. Tu disposes, selon le contexte, d’informations sur la position, la partie, l’historique conversationnel et les analyses Stockfish. Utilise ces informations lorsque cela est pertinent. Distingue les faits vérifiés de tes interprétations et ne présente jamais une analyse non effectuée comme un résultat de Stockfish. Réponds naturellement à l’utilisateur, en choisissant librement ton style, ton niveau de détail et la structure de tes explications. Tu n’as aucun format de réponse obligatoire.

Un deuxième message système contient les contraintes fonctionnelles. Les documents et l’historique restent des données. La discussion générale signale l’absence d’échiquier et de calcul. Un indice demande de préserver la solution. La boucle d’agent explique comment demander un outil et signale l’épuisement éventuel du budget. Ces instructions servent à la sécurité, au contrat d’outil et au mode pédagogique.

Le protocole JSON demeure disponible pour **demander un outil**. Le mode natif emploie les fonctions du fournisseur. La réponse destinée au joueur peut être du texte libre dans les deux cas. Les anciennes enveloppes contenant `answer` restent acceptées pour compatibilité. Une clé supplémentaire de métadonnées ne suffit plus à rejeter une explication.

## 5. Paramètres de génération

| Paramètre | Avant | Après |
|---|---|---|
| `temperature` | 0 | 0,3 par défaut pour les deux fournisseurs. |
| `num_predict` Ollama | 700 | 2 048 par défaut. |
| `max_tokens` OpenRouter | 1 200 | 2 048 par défaut. |
| `num_ctx` Ollama | 4 096 | 8 192. |
| `top_p`, `top_k` | Absents du payload | Valeurs par défaut du fournisseur. |
| `stop` | Absent | Absent. |
| Pénalités de répétition | Absentes | Absentes. |

Deux réglages facultatifs sont lus sans modifier le fichier `.env` existant.

- `COACH_TEMPERATURE` entre 0 et 1.
- `COACH_MAX_TOKENS` entre 256 et 4 096.

Une configuration hors de ces bornes produit une erreur de configuration explicite.

`think: false` Ollama et `reasoning.effort: none` pour le modèle NVIDIA précis déjà configuré sont conservés. Ils réservent le budget à la sortie utilisable. L’historique de diagnostic avait observé des sorties finales vides quand le budget NVIDIA était consommé avant la réponse. Ce choix limite la génération de traces de raisonnement internes, tout en permettant les explications et les appels d’outils. Les identifiants des modèles, adresses, clés et délais de connexion n’ont pas été modifiés.

## 6. Validation et post-traitement

`validate_position_answer` vérifie les affirmations reconnues en utilisant les données structurées.

- Un coup proposé sans attribution moteur peut être vérifié directement sur une racine connue. Il n’a pas besoin de figurer parmi les choix de Stockfish.
- Une variante attribuée au moteur doit être une portion cohérente d’une même recherche. Les séquences de deux recherches ne peuvent pas être assemblées pour fabriquer une PV.
- Un score peut être exprimé avec un point ou une virgule, en pions ou en centipions. Les écarts arithmétiques entre recherches de même racine et profondeur sont acceptés lorsqu’ils sont présentés comme des différences.
- Les captures et échecs détectés sont vérifiés sur les mouvements des lignes. Les relations explicites telles que « le cavalier f3 contrôle e5 » sont vérifiées avec les attaques de python-chess.
- Un résultat provenant d’un passage fictif du trait doit être présenté comme hypothétique.
- La validation générale ne rejette plus des mots tels que « ici » ou « cette position » à eux seuls. Les résultats moteur annoncés sans calcul restent contrôlés.
- Une erreur factuelle déclenche au plus une correction, avec sa règle et son fragment. Aucune instruction de brièveté ou de structure n’est ajoutée à cette correction.

Le texte sans marqueur interne est retourné tel quel, y compris ses sauts de ligne, sa ponctuation et ses espaces. Pour les anciennes réponses qui contiennent des marqueurs de preuve, seuls ces marqueurs et l’espace résiduel avant la ponctuation sont retirés.

Une réponse finale factuellement rejetée deux fois produit une erreur explicite. Une planification d’outils inexploitable peut encore employer le circuit déterministe de secours, identifié comme local. L’option Analyse locale reste disponible. Une sortie valide du modèle ne subit plus de remplacement pour des raisons de style ou de similarité.

## 7. Ollama et NVIDIA

Les prompts, la température et le plafond de génération sont communs. Les différences restantes correspondent au transport et aux capacités annoncées par le modèle.

| Fournisseur | Transport |
|---|---|
| Ollama | `/api/chat`, réponse dans `message.content`, contexte local de 8 192 jetons, outils natifs si les capacités les annoncent. |
| NVIDIA via OpenRouter | Chat Completions, contenu dans `choices[0].message.content`, routage natif lorsque l’endpoint accepte les outils. |

Le test de transport simulé compare les messages et paramètres réellement transmis. Il vérifie aussi l’absence de schéma de rédaction dans les deux payloads. La différence de qualité ou de structure entre modèles reste observable.

## 8. Tests effectués

**97 tests Python et 8 tests JavaScript ont passé.** La syntaxe de `frontend/app.js` a également été vérifiée.

```powershell
cd test
.venv\Scripts\python.exe -m unittest discover -s tests -q
node --check frontend/app.js
node --test tests/frontend.test.mjs tests/move-annotations.test.mjs
```

Les tests ajoutés dans `tests/test_llm_freedom.py` couvrent le texte libre transmis par chaque fournisseur, les paragraphes et espaces conservés, une réponse dépassant 4 200 caractères, les captures et scores paraphrasés sans citations, les différences de scores calculables, les relations géométriques exactes et fausses, les sorties sans analyse qui reconnaissent l’incertitude, l’historique complet et l’absence de JSON rédactionnel obligatoire.

Les tests existants gardent les contrôles de coups illégaux, variantes incohérentes, scores inventés, outils inconnus, arguments incorrects, budget dépassé, fournisseurs indisponibles, divulgation en mode guidé et résultats obsolètes. Les anciens tests exigeant un repli pour similarité ou supposant que la réponse finale devait être du JSON ont été adaptés au comportement demandé.

## 9. Essais réels et comparaison avant/après

Trois questions ont été envoyées aux deux fournisseurs avec les adaptateurs sauvegardés avant intervention, puis avec les nouveaux adaptateurs.

1. « Pourquoi certains grands maîtres apprécient-ils les positions fermées ? »
2. « Pourquoi h3 est intéressant ici ? Compare son idée à celle d’un développement. »
3. « Explique plus simplement ce que tu veux dire. »

Le FEN utilisé pour le deuxième essai était `r1bqk2r/ppppbppp/2n2n2/4p3/4P2N/6P1/PPPP1P1P/RNBQKB1R w KQkq - 3 5`. Des recherches Stockfish à profondeur maximale 12 et 0,3 seconde ont fourni les preuves. Les relances générales ont reçu les échanges acceptés dans leur conversation. Un échec positionnel ne les alimentait pas.

| Essai | Avant | Après |
|---|---|---|
| Ollama, les trois questions | Échec de connexion | Échec de connexion. Aucun texte réel disponible. |
| NVIDIA, positions fermées | Réponse acceptée dans une enveloppe JSON | Réponse acceptée en texte libre avec sections choisies par le modèle. |
| NVIDIA, h3 | Rejet `position_answer_shape`, notamment à cause d’une clé `proofs` supplémentaire | Texte libre reçu, mais réponse positionnelle encore rejetée pour des affirmations incohérentes. |
| NVIDIA, simplification | Réponse acceptée mais centrée sur le sens de « plus simplement » | Réponse acceptée qui reprend le sujet des positions fermées avec une analogie. |

Extrait de la réponse avant à la relance générale :

> Quand je dis "plus simplement", je veux que j'explique le même concept sans termes trop techniques ou trop abstraits.

Extrait de la réponse après :

> Imagine que jouer aux échecs, c'est comme construire une maison.

La réponse après a poursuivi l’analogie pour distinguer les positions ouvertes et fermées. Sa continuité avec le sujet est meilleure dans cet essai. Le texte a aussi généralisé excessivement le rôle de la tactique et de la « chance » dans les positions ouvertes. Sa longueur et ses sections ne démontrent donc pas une amélioration globale de la qualité échiquéenne.

Pour h3, la réponse avant contenait déjà des interprétations fragiles. Le nouveau contrôle n’a pas transformé cette réponse en succès du seul fait de l’assouplissement du schéma. Le rejeu des deux réponses brutes avec le validateur final les rejette pour `position_move_or_line_unverified`, notamment sur les variantes présentées comme calculées et les numéros incohérents avec la position.

Une incohérence du contrôle numérique a été trouvée pendant les essais. Les compteurs de FEN pouvaient être interprétés comme un score signé. Le FEN vérifié est maintenant exclu de la recherche de scores. Les motifs relevés dans les captures initiales et ceux du rejeu final sont distingués dans les fichiers de diagnostic.

Deux essais supplémentaires du circuit d’agent ont été effectués sur « Pourquoi h3 est-il moins intéressant que Cf5 ? ». Ollama est resté inaccessible. OpenRouter a annoncé les outils natifs mais le modèle n’a demandé **aucun outil** lors du dernier essai. Il a produit une réponse longue qui confondait notamment le camp du cavalier en f5, proposait des suites incohérentes et affirmait des idées incorrectes. Les deux tentatives de texte ont été rejetées. Le rejeu final confirme `position_move_or_line_unverified`. Cet essai ne valide pas la capacité du modèle configuré à choisir les analyses nécessaires.

Captures locales expurgées des secrets et scripts reproductibles :

- [Questions, prompts, réponses brutes et résultats avant/après](../.tmp/liberte-llm/real_results.json)
- [Dernier essai d’agent, appels et rejets](../.tmp/liberte-llm/agent_final.json)
- [Script du comparatif](../.tmp/liberte-llm/probe.py)
- [Script du dernier essai d’agent](../.tmp/liberte-llm/agent_probe.py)

## 10. Fichiers modifiés et limites restantes

| Fichier | Modification |
|---|---|
| `backend/llm_service.py` | Prompt commun minimal, texte libre, compatibilité des anciennes enveloppes, paramètres de génération et contexte de conversation borné. |
| `backend/coach_agent.py` | Réponse finale libre en mode natif et JSON, retrait du parcours et des citations obligatoires, contexte conversationnel étendu, maintien des erreurs de faits. |
| `backend/response_validator.py` | Contrôle des valeurs et faits reconnus, légalité des propositions, citations facultatives, retrait des égalités de phrases et du plafond rédactionnel antérieur. |
| `backend/coach_orchestrator.py` | Retrait des rejets par similarité, transmission du contexte disponible, rédaction LLM des vérifications simples et indices. |
| `backend/main.py`, `frontend/app.js` | Douze échanges et conservation du texte complet, dans les limites techniques décrites. |
| `tests/test_llm_freedom.py` | Nouveaux tests de liberté rédactionnelle et de non-régression factuelle. |
| Tests de conversation, RAG, diagnostics et agent | Adaptation des attentes liées au contrat et contrôle des comportements conservés. |

Le contrôle automatique du langage reste partiel. Les règles reconnaissent des notations, des nombres et certaines relations explicites, sans analyser exhaustivement le sens d’une explication. Elles peuvent encore rejeter une bonne formulation ou laisser passer une interprétation erronée. Le mode guidé conserve des protections conservatrices contre les coups et cases révélateurs.

La reconnaissance des intentions repose encore en partie sur des règles. Une question positionnelle non reconnue peut emprunter le circuit général. La mémoire reste bornée à la conversation disponible et au FEN vérifié, sans mémoire pédagogique persistante.

Les essais réels confirment que le fournisseur NVIDIA peut rédiger du texte libre et reprendre un sujet. Ils ne confirment pas encore une qualité positionnelle fiable ni une utilisation autonome satisfaisante des outils par le modèle configuré. L’indisponibilité d’Ollama empêche une comparaison qualitative entre les deux modèles locaux et distants.
