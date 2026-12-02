# Tests fonctionnels et qualité pédagogique

Audit du **21 novembre 2026**, exclusivement sur `test`. Aucun correctif appliqué.

## Protocole et limites

1. **Régression isolée** : `python -B -m unittest discover -s tests -q`, avec `GAMES_DB_PATH`, `PERFORMANCE_DB_PATH` et `HYBRID_DB_PATH` redirigés vers des bases temporaires ; pas de cache bytecode écrit. **134 tests réussis, 0 échec, 0 erreur, 0 ignoré**, en 8,609 s. Les suites existantes mêlent moteur réel et auteurs simulés : ce n’est pas une certification de qualité des modèles.
2. **Frontend** : `node --test tests/frontend.test.mjs tests/move-annotations.test.mjs`. **13 réussis, 0 échec, 0 ignoré**. Le fonctionnement de la session dans un navigateur intégré est couvert ; cela ne teste pas toutes les conversations réelles.
3. **Sondes réelles** : Ollama et NVIDIA/OpenRouter, question de prophylaxie sans donnée privée. Les deux transports répondent. Ollama configure `qwen3:0.6b` ; NVIDIA utilise le modèle par défaut `nvidia/nemotron-3.5-lightning:free`. Dense RAG désactivé par défaut ; récupération lexicale réelle utilisée.
4. **T01–T15** : appels successifs réels à `hybrid_coach.respond`, même `conversation_id=audit-live`, historique accumulé de douze échanges maximum, SQLite temporaire, python-chess et Stockfish réels. Seuls les compteurs sont instrumentés en mémoire ; les fournisseurs ne sont pas simulés. Stockfish est volontairement réglé sur profondeur 10 / 0,12 s pour cet audit, et non sur les limites de production. T12 joue Nf5 et change la révision/position ; T13 bascule vers Ollama ; T14 impose l’indice ; T15 revient à l’ancienne position. Les identifiants de partie sont synthétiques au niveau du cœur fonctionnel : ce bloc ne teste pas à lui seul la validation HTTP de GameStore.
5. **Repli de cette campagne** : fonction existante `coach_orchestrator.coach`, avec auteur réel mais `agent=None`, pour borner l’audit à la branche classique sans nouvelle boucle d’outils autonome. Le serveur normal peut avoir `CoachAgent` activé : les traces de repli ne prétendent pas reproduire tous ses réglages. Les défauts du routeur hybride, des contrats et de sa validation se produisent bien dans le code réel. Les erreurs finales en repli sont clairement attribuées à cette branche.
6. **HTTP séparé** : FastAPI/TestClient, deux parties et bases temporaires, moteur réel, auteur final simulé. Vérification des identifiants/FEN/préfixes et de l’historique transmis, pas de la qualité de la prose. Le serveur utilisateur et ses parties ne sont jamais modifiés.
7. **Continuité C1–C5** : Stockfish réel, auteurs spécialisés et synthèse explicitement simulés, même workspace et même FEN. Ce test mesure la coordination uniquement.

Les latences sont celles de cet échantillon, pas un benchmark statistique. Une erreur initiale du harnais HTTP (`revision` lu au mauvais niveau de réponse) a été corrigée uniquement dans l’instrumentation en mémoire, puis les scénarios ont été rejoués. Elle n’est pas comptée comme défaut de l’application. Aucun fichier applicatif ou de test n’a été modifié pour instrumenter ces appels.

## Positions vérifiables

**P1 — milieu de jeu légal, trait aux Blancs** :

```text
r1bqk2r/ppppbppp/2n2n2/4p3/4P2N/6P1/PPPP1P1P/RNBQKB1R w KQkq - 3 5
```

Historique rejoué : `1. e4 e5 2. Nf3 Nc6 3. g3 Nf6 4. Nh4 Be7`. Le cavalier blanc est en **h4**, pas en f3/g1 ; `Cf5 = h4f5` est légal. Le moteur de cet essai classe Nf5 puis Nc3 à sa profondeur commune. Cette préférence bornée n’est pas un théorème échiquéen.

**P2 — après Nf5, trait aux Noirs** :

```text
r1bqk2r/ppppbppp/2n2n2/4pN2/4P3/6P1/PPPP1P1P/RNBQKB1R b KQkq - 4 5
```

**P3 — continuité, mat en un disponible** :

```text
7k/8/5KQ1/8/8/8/8/8 w - - 0 1
```

P3 garantit qu’une ligne donnant échec active les spécialistes sans mot-clé d’attaque. Les FEN et les variantes sont reconstruits légalement avec python-chess.

## T01–T15 : résultats observés

Une réussite exige le comportement attendu, pas seulement un texte. Un indice final sûr peut réussir par repli. T15 valide ici la restauration du **plateau de partie**, pas une bibliothèque d’arguments anciens.

| ID | Statut | Observation déterminante |
|---|---|---|
| T01 | **DÉFAILLANT** | « Explique-moi la prophylaxie. » classé mixed ; recherche MultiPV et Defense rejeté ; réponse théorique du repli classique. La branche théorique attendue n’est pas respectée. |
| T02 | **DÉFAILLANT** | « Quel est le meilleur coup ici ? » : sélection vide ; synthèse rejetée ; continuation locale après nouvelle analyse. Stockfish est présent, pas les spécialistes pertinents attendus. |
| T03 | **DÉFAILLANT** | « Pourquoi ce coup est-il meilleur ? » : synthèse hybride acceptée sans agent ; cibles réelles mais gains et obligations non démontrés. |
| T04 | **DÉFAILLANT** | « Explique-moi plus simplement. » non reconnu comme relance ; route=mixed ; deux analyses supplémentaires en repli ; réponse sur Be7 au lieu de simplifier le premier argument. |
| T05 | **DÉFAILLANT** | « Je ne suis pas convaincu. » non détecté comme challenge ; repli ; score négatif côté Blancs présenté comme avantage blanc. |
| T06 | **DÉFAILLANT** | « Et si je joue Cf5 ? » : Cf5 légal et déjà couvert par une PV ; pas de branche hybride spécifique ; repli ; gain annoncé de trois points au lieu d’un. |
| T07 | **DÉFAILLANT** | « Comment défendre mon roi ? » : Defense sélectionné puis sortie d’entrée recopiée invalide ; repli termine sur une demande de précision générique. |
| T08 | **DÉFAILLANT** | « Comment attaquer son roi ? » : Fight/Defense sélectionnés ; premier auteur renvoie une structure non conforme ; Defense jamais exécuté ; repli général. |
| T09 | **DÉFAILLANT** | « Existe-t-il une combinaison tactique ? » classé theory ; Tactical Agent absent ; repli réemploie les fausses conclusions matérielles du dialogue. |
| T10 | **DÉFAILLANT** | « Quel est mon plan à long terme ? » : réponse hybride sans agent ; cavalier g1 inventé ; aucun Positional Agent. |
| T11 | **DÉFAILLANT** | « Explique la prophylaxie dans cette position. » : mixed puis Defense invalide ; RAG hybride non atteint ; repli générique ; 44,49 s. |
| T12 | **DÉFAILLANT** | Après Nf5, « Pourquoi ? » : entrée et calculs sur P2 corrects, mais repli cite P1 et invente des coups de partie. |
| T13 | **DÉFAILLANT** | Ollama bien sélectionné ; Finding avec demandes UCI textuelles illégales ; appel général suivant expire à 25 s ; repli local. Changement complet de fournisseur non opérationnel dans cet essai. |
| T14 | **IMPLÉMENTÉ ET TESTÉ** | Indice final sans coup/case/variante/score ; auteurs rejetés pour guided_disclosure. La sécurité fonctionne par repli. |
| T15 | **IMPLÉMENTÉ ET TESTÉ** | FEN historique et préfixe corrects ; vérification HTTP indépendante : ply discuté 0, partie stockée au ply 1, préfixe inventé refusé 409. Ancien workspace analytique non garanti. |

**Bilan des scénarios obligatoires : 2 réussis, 13 échoués, 0 non exécuté.** Pour T06, Cf5 figure déjà dans une PV légale : l’absence de recherche supplémentaire ne constituerait pas à elle seule un échec. Le verdict tient aux conséquences fausses et à la rupture du parcours spécialisé. Les transports sont disponibles ; le T13 échoue sur la chaîne spécialisée puis le délai réel, pas parce qu’aucun essai Ollama n’aurait été possible.

## Compteurs par message réel

Route = appels au routeur hybride ; Sup = superviseur ; Agents = appels spécialisés commencés, pas validés ; LLM = appels applicatifs à complete, replis inclus ; Multi = demandes analyse_multi ; Batch = calculs MultiPV effectifs hors cache ; Single = demandes analyse du repli. Ce ne sont ni des tokens ni des nœuds moteur. La source finale du tableau est celle retournée par le cœur testé ; le serveur HTTP normal applique ensuite public_answer, qui peut transformer un repli local en message d’erreur fournisseur. Les textes de repli cités ici ne sont donc pas systématiquement ceux affichés par l’interface.

| ID | Route | Sup | Agents | LLM | Multi | Batch | Single | Repli | Durée s | Source finale |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| T01 | 1 | 1 | 1 | 2 | 1 | 1 | 0 | 1 | 19.03 | openrouter |
| T02 | 1 | 1 | 0 | 3 | 1 | 0 | 1 | 1 | 24.12 | repli local |
| T03 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 9.60 | openrouter ; hybride accepté, agents=[] |
| T04 | 1 | 1 | 0 | 3 | 0 | 0 | 2 | 1 | 13.25 | repli local |
| T05 | 1 | 1 | 0 | 2 | 0 | 0 | 2 | 1 | 9.69 | openrouter |
| T06 | 1 | 1 | 0 | 2 | 0 | 0 | 1 | 1 | 18.50 | openrouter |
| T07 | 1 | 1 | 1 | 3 | 0 | 0 | 0 | 1 | 32.75 | repli local |
| T08 | 1 | 1 | 1 | 2 | 0 | 0 | 0 | 1 | 24.58 | openrouter |
| T09 | 1 | 0 | 0 | 2 | 0 | 0 | 0 | 1 | 9.68 | openrouter |
| T10 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 10.07 | openrouter ; hybride accepté, agents=[] |
| T11 | 1 | 1 | 1 | 3 | 0 | 0 | 0 | 1 | 44.49 | repli local |
| T12 | 1 | 1 | 0 | 2 | 1 | 1 | 0 | 1 | 12.97 | openrouter |
| T13 | 1 | 1 | 1 | 2 | 1 | 0 | 0 | 1 | 33.38 | repli local |
| T14 | 0 | 0 | 0 | 2 | 0 | 0 | 1 | 1 | 8.07 | repli local |
| T15 | 1 | 1 | 0 | 3 | 0 | 0 | 2 | 1 | 37.65 | repli local |

Totaux : **14 routages, 13 supervisions, 5 appels spécialisés réels, 33 appels LLM, 5 demandes MultiPV dont 2 calculs de batch hors cache, 9 demandes analyse en repli, 13 passages par le coach classique**. Seuls T03 et T10 portent les métadonnées d’une synthèse hybride acceptée ; leurs listes d’agents sont vides. **Zéro sortie spécialisée réelle validée** dans cette série. Trois demandes MultiPV ont été servies par le cache moteur. Le réemploi de preuves évite parfois même l’appel à MultiPV : ce sont deux niveaux de cache distincts.

Durées : minimum **8,07 s**, médiane **18,50 s**, maximum **44,49 s** ; somme séquentielle **307,83 s**. Le maximum dépasse 35 s parce que le repli classique ajoute sa durée après la sortie du bloc hybride.

## Contrats des auteurs réels

| Essai | Sortie observée | Validation |
|---|---|---|
| T01/T07/T11, NVIDIA/Defense | Champs d’entrée recopiés : agent, question, fen, player, evidence, previous_findings ; ni claims ni uncertainty conformes | Rejet puis repli |
| T08, NVIDIA/Fight | Champs libres preparation, initiative, coordination, adversary_defenses, scores, interpretations… | Rejet ; Defense prévu en soutien non exécuté |
| T13, Ollama/Defense | Finding structuré mais investigate_uci contient « defense » et « sécurité du roi » ; une définition est classée engine | UCI invalide puis repli ; appel général suivant ReadTimeout |
| Essai isolé Ollama/Fight | Appel réel sur P1 et preuves réelles | InvalidMoveError |
| Essai isolé Ollama/Defense | Appel réel sur P1 et preuves réelles | ValueError |

Pour OpenRouter, complete reçoit un schéma mais n’envoie que response_format=json_object ; les propriétés de Finding ne sont pas décrites au modèle. Ce défaut de contrat est étayé par le code et les sorties, sans exclure toute autre cause de non-conformité. Pour Ollama, le schéma est transmis mais ne garantit pas le sens ou la légalité des valeurs.

Les sondes générales sont distinctes : NVIDIA répond en **0,69 s** avec une définition appropriée ; Ollama répond en **2,85 s**, mais évoque « les processus ou les décisions », déjà une faiblesse pédagogique pour une question d’échecs. Les deux transports fonctionnent donc sans démontrer des agents spécialisés fonctionnels.

## Continuité prioritaire C1–C5

Auteurs et réponse finale simulés ; Stockfish réel sur P3. Une même session conserve ses échanges. Les findings génériques simulés ne constituent aucune preuve de qualité d’analyse.

| Étape et message exact | SF | Spécialistes | Synthèses | Agents retenus | reused | Verdict |
|---|---:|---:|---:|---|---|---|
| C1 Pourquoi Stockfish recommande ce coup ? | 1 | 2 | 1 | Fight, Defense | false | Réussi : analyse initiale câblée |
| C2 Je ne comprends pas. | 0 | 2 | 1 | Fight, Defense | false | Échoué : clarification relance les spécialistes |
| C3 Mais si mon adversaire capture ? | 0 | 2 | 1 | Fight, Defense | false | Échoué : aucune branche/capture ciblée résolue |
| C4 Et concernant la sécurité de mon roi ? | 0 | 1 | 1 | Defense | false | Réussi : changement d’agent, preuves conservées |
| C5 Revenons à ton premier argument. | 0 | 2 | 1 | Fight, Defense | false | Échoué : pas de restauration d’argument structuré |

**2 étapes réussies, 3 échouées, 0 non exécutée**, dans cette portée mécanique. Les six mêmes références restent disponibles en C2–C5 : le cache fonctionne, même quand la continuité d’agent échoue. Les tests réussis pour « Plus simplement » ne couvrent pas « Explique-moi plus simplement ».

## Vérifications HTTP supplémentaires

- **Historique étranger : DÉFAILLANT.** Avec COACH_CONVERSATIONAL=0, deux parties de même FEN, une requête hybride pour A contenant un échange étiqueté B passe HTTP 200. Le synthétiseur reçoit cet échange ; les métadonnées de propriétaire ont été retirées. Auteur simulé, serveur et bases temporaires réels. Ce n’est pas une preuve que l’interface habituelle mélange spontanément les parties ; c’est un défaut de filtrage serveur accessible par API.
- **Restauration historique : IMPLÉMENTÉ ET TESTÉ.** Après e2e4, partie stockée au ply 1, une revue au ply 0 renvoie le FEN initial et le demi-coup 0. Le préfixe inventé d2d4 est refusé 409. Auteur simulé : identité échiquéenne HTTP vérifiée, pas commentaire LLM ni restauration d’un ancien argument.

Bilan complémentaire HTTP : **1 réussi, 1 échoué**. Les deux sondes de transport réussissent ; les deux essais spécialisés Ollama isolés échouent. Ces sondes exploratoires ne sont pas additionnées aux T01–T15 pour gonfler le score fonctionnel.

## Contre-exemples pédagogiques contrôlés

1. **Signe d’évaluation — T05, accepté après repli.** Le texte affirme : « -0,92 (point de vue des Blancs). Cela signifie que les Blancs ont un avantage non négligeable ». La convention réelle de score_white est l’inverse : un score négatif favorise les Noirs. Le nombre peut correspondre à une preuve tout en ayant une interprétation fausse.
2. **Gain matériel — T06 et T09.** Le coach annonce « 3 points en faveur des Blancs » après Nf5 d5 Nxg7+ Kf8 Nf5 et associe cela à un pion. Rejeu indépendant : bilan initial 0, bilan final +1 côté Blancs. Il s’agit d’un pion, pas de trois points.
3. **Réponse forcée inventée — T06.** « Le Roi noir doit se déplacer sur f8 ». Après Nf5 d5 Nxg7+, python-chess trouve **Kf8 et Kd7** comme réponses légales. Kf8 dans la PV ne prouve pas qu’il soit obligatoire.
4. **Pièce absente — T10, accepté par le parcours hybride.** « Le Cavalier sur g1 est bloqué par ses propres pions ». Le FEN P1 place ce cavalier en h4 ; g1 est vide. Des formulations Markdown échappent aux reconnaisseurs de présence de pièces, qui sont partiels.
5. **Ancien FEN et fausse partie — T12.** Après Nf5 et le passage du trait aux Noirs, le texte cite P1 au lieu de P2 et invente « 1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 », puis appelle cela une ouverture italienne. Ce n’est pas l’historique fourni ; la ligne citée est de famille espagnole. L’ancien sujet a pris le pas sur le plateau courant.
6. **Contamination du dialogue.** Les fausses conclusions de T03/T05 sont réutilisées dans T06/T09. L’historique est annoncé comme non vérifié dans les consignes, mais la validation ne bloque pas toutes ces propagations.

Les faits positifs sont conservés : Nf5 attaque réellement e7 et g7, les PV fournies sont légales, les comparaisons chiffrées existent, le coach rédige librement et l’indice final protège la solution. Cela ne compense pas les erreurs de signe, de matériel et de référence observées.

## Évaluation pédagogique et comparaison

| Dimension | Verdict | Preuve |
|---|---|---|
| Raisons derrière les coups | PARTIEL | T03 donne des cibles exactes puis surinterprète leurs conséquences |
| Objectifs stratégiques | PARTIEL | Prophylaxie évoquée mais divers coups simplement rebaptisés préventifs |
| Alternatives | PARTIEL | Nf5/Nc3 comparés ; avantage relatif confondu avec avantage absolu |
| Menaces adverses | PARTIEL | Pion e4 attaqué bien décrit ; gains pas toujours vérifiés |
| Conséquences | DÉFAILLANT | +3 annoncé pour +1, déplacement royal présenté comme forcé |
| Objections | DÉFAILLANT | T05 renforce des conclusions fausses |
| Spécificité au plateau | DÉFAILLANT | T10 g1 vide, T12 ancien FEN |
| Conversation naturelle | PARTIEL | Historique et style libres, mais répétitions et changements de référence |
| Adaptation au détail | PARTIEL | Profil à la synthèse, absent des spécialistes ; très longue réponse après demande de simplicité |
| Au-delà de la récitation de PV | PARTIEL | Interprétations non fiables ; replis parfois limités aux listes de faits |

Le coach classique accessible dans le même arbre a réellement été exécuté en repli. Il conserve des analyses ciblées et des réponses théoriques, mais produit lui aussi des erreurs sur cette série contaminée par le dialogue. Pas de comparaison A/B contrôlée avec une version antérieure immuable et des annotations humaines indépendantes. **Un gain de qualité du multi-agent sur le classique est NON VÉRIFIABLE ; aucune amélioration chiffrée n’est revendiquée.**

## Comptage à retenir

- Régression : **147 réussis, 0 échoué, 0 ignoré** — 134 Python et 13 JavaScript.
- T01–T15 : **2 réussis, 13 échoués, 0 non exécuté** sur les attentes cibles de la table.
- Continuité C1–C5, auteurs simulés : **2 réussis, 3 échoués, 0 non exécuté**.
- Probes supplémentaires séparées : transports 2/2, contrats Ollama 0/2, HTTP 1/2. Deux vérifications échiquéennes indépendantes étayent les contre-exemples de matériel et de réponse royale.

Ces catégories répondent à des questions différentes ; elles ne sont pas agrégées en un faux taux général de réussite.
