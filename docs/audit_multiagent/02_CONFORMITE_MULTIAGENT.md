# Conformité multi-agent — matrice d’audit

Audit du **21 novembre 2026**, périmètre `test`. Voir 01 pour les chemins réels et 03 pour le protocole, les résultats et leurs limites. Les statuts ci-dessous concernent la portée précise de chaque ligne, et non un succès global de l’application.

## Méthode de calcul

Les exigences A–G du cahier d’audit sont regroupées en **60 critères observables** ; chaque agent attendu a sa propre ligne. Chaque critère a un poids de **1**. Un critère **IMPLÉMENTÉ ET TESTÉ** vaut 1 ; **PARTIEL**, **ABSENT** et **DÉFAILLANT** valent 0 dans cette mesure stricte d’exigences entièrement satisfaites. **NON VÉRIFIABLE** et **IMPLÉMENTÉ NON TESTÉ** sont exclus du dénominateur. Aucun demi-point subjectif n’est accordé à PARTIEL.

**Calcul : 25 / 59 × 100 = 42,37 %, soit 42,4 % de conformité stricte sur les critères vérifiables.** Un critère est exclu : l’efficacité différentielle des analyses des spécialistes, faute de sorties réelles validées. Répartition : 25 IMPLÉMENTÉ ET TESTÉ, 19 PARTIEL, 8 DÉFAILLANT, 7 ABSENT, 1 NON VÉRIFIABLE, 0 IMPLÉMENTÉ NON TESTÉ.

Ce pourcentage est une mesure d’acceptation de la matrice, pas une estimation de la qualité globale ni de la quantité de code achevée. Les critères Stockfish et de transport pèsent autant chacun qu’un critère conversationnel ; cette pondération explicite explique que la présence d’une base technique solide coexiste avec un parcours multi-agent réel défaillant. Les vérifications mécaniques simulant uniquement l’auteur LLM sont signalées ; elles ne certifient pas la qualité de ses analyses.

## A. Conversation Manager

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| A01 | Conserver les échanges précédents | **IMPLÉMENTÉ ET TESTÉ** | hybrid_coach.respond:204,248 ; T03/T10 reçoivent 2/9 échanges ; 134 tests. | Douze échanges maximum ; ne garantit pas leur vérité. |
| A02 | Reconnaître les relances naturelles demandées | **DÉFAILLANT** | direct_followup:103 ; T04 ; continuité C2. | Les chaînes exactes « Explique-moi plus simplement » et « Je ne comprends pas » ne sont pas reconnues. |
| A03 | Retrouver des preuves compatibles déjà utilisées | **IMPLÉMENTÉ ET TESTÉ** | StateStore.load:74 ; EvidenceGateway.initial:135 ; tests cache et T10. | Démonstration mécanique ; une seule version active par conversation. |
| A04 | Conserver le FEN et le coup de référence | **PARTIEL** | identity:87, Workspace:50 ; preuves avec FEN. | Pas de coup de référence ou analyse immuable explicitement stocké. |
| A05 | Distinguer position actuelle et position discutée dans la réponse | **DÉFAILLANT** | main.checked_position ; HTTP historique ; T12. | Entrée correcte mais T12 affiche l’ancien FEN et invente un historique. |
| A06 | Éviter les analyses moteur inutiles | **PARTIEL** | C2–C5 : 0 appel moteur ; T04 : 2 appels analyse en repli. | Le cache fonctionne ; les replis et relances mal classées réintroduisent le calcul. |
| A07 | Éviter les spécialistes lors d’une simple clarification | **DÉFAILLANT** | C2 : 2 spécialistes, reused=false. | Test simulé côté auteur, réel côté Stockfish ; formulation exacte demandée. |
| A08 | Continuer avec l’agent actif | **PARTIEL** | findings repris sur direct_followup ; tests courts verts. | Échanges absents d’AgentInput ; pas de résolution générale des objections. |
| A09 | Changer de spécialiste en conservant les preuves | **IMPLÉMENTÉ ET TESTÉ** | C4 : Defense seul, mêmes 6 preuves, SF=0 ; test de commutation. | Chaîne validée avec auteur simulé ; aucun spécialiste réel certifié dans l’échantillon. |
| A10 | Restaurer le premier argument ou un ancien sujet structuré | **ABSENT** | Workspace.save remplace la même ligne ; C5 relance Fight/Defense. | L’historique texte peut aider le LLM ; aucun index d’arguments ou d’analyses. |

## B. Intent Router

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| B01 | Distinguer correctement la théorie pure | **DÉFAILLANT** | route:94 ; T01 classe mixed, appelle Stockfish et Defense. | Le repli donne une réponse théorique, ce qui ne valide pas le routeur hybride. |
| B02 | Reconnaître une demande liée à la position | **PARTIEL** | T02/T03 game ; T09 theory. | Les demandes de tactique peuvent être envoyées à la branche théorique. |
| B03 | Combiner théorie et position pour une question mixte | **PARTIEL** | T11 mixed ; entrée preuves ; sortie après repli sans conclusions spécialisées. | Séparation logique présente ; résultat contextualisé non obtenu pour T11. |
| B04 | Router une demande de clarification avec sa référence | **ABSENT** | Aucune intention clarification dans Workspace/route ; C2. | Les capacités du coach classique ne constituent pas ce routage hybride. |
| B05 | Routage dynamique au-delà des mots-clés | **PARTIEL** | Conversation.general + route + supervise + test d’échec. | Heuristiques fixes avec un signal d’échiquier ; aucun routeur sémantique général. |

## C. Strategic Supervisor

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| C01 | Sélection selon la question et le contexte | **IMPLÉMENTÉ ET TESTÉ** | supervise:107 ; T07 Defense, T08 Fight/Defense ; C4. | La pertinence stratégique profonde est évaluée séparément. |
| C02 | Exploiter les données de Stockfish pour la sélection | **PARTIEL** | supervise examine un premier coup donnant échec ; C1. | Pas d’analyse de changement d’évaluation, d’activité ou de structure. |
| C03 | Identifier plusieurs dimensions stratégiques | **PARTIEL** | ROLES et regex défense/attaque ; C1/C4. | Les autres dimensions n’ont pas de classification fonctionnelle dans le superviseur. |
| C04 | Limiter le sous-ensemble d’agents activés | **IMPLÉMENTÉ ET TESTÉ** | Tuples de 0,1,2 agents ; T02=0, T07=1, T08 sélectionne 2. | Éviter tout agent peut aussi manquer une analyse pertinente. |
| C05 | Encadrer les investigations supplémentaires | **IMPLÉMENTÉ ET TESTÉ** | respond:221 et EvidenceGateway.candidate:142 ; tests budget/illégalité. | Appels UCI légaux et budget commun ; fonctionnement réel LLM demandeur non confirmé. |
| C06 | Arbitrer des conclusions contradictoires | **ABSENT** | Pas de mécanisme de comparaison, priorité ou demande d’arbitrage ; consigne de synthèse uniquement. | Un prompt demandant de conserver l’incertitude ne démontre pas un arbitrage. |
| C07 | Réexaminer une objection avec l’agent précédent | **PARTIEL** | Regex challenge/supervise ; test I disagree ; T05 ne suit pas cette branche. | « Je ne suis pas convaincu » n’active pas le mécanisme. |

## D. Agents spécialisés

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| D01 | Build Agent opérationnel | **ABSENT** | Absent de ROLES, de Finding.agent et de supervise. | Développement traité éventuellement par le coach général, pas par ce spécialiste. |
| D02 | Fight Agent opérationnel avec les fournisseurs réels | **DÉFAILLANT** | T08 : sortie structurée arbitraire rejetée ; essai Ollama Fight : InvalidMoveError. | Appels logiques présents et testables avec auteur simulé. |
| D03 | Defense Agent opérationnel avec les fournisseurs réels | **DÉFAILLANT** | T07/T11 : entrée recopiée rejetée ; essai Ollama Defense : ValueError. | Même limite ; le transport du fournisseur fonctionne séparément. |
| D04 | Tactical Agent opérationnel | **ABSENT** | Aucun rôle tactical ; T09 aucun agent. | CoachAgent général et vérificateurs tactiques ne sont pas un Tactical Agent. |
| D05 | Positional Agent opérationnel | **ABSENT** | Aucun rôle positional ; T10 aucun agent. | Une réponse générale sur le plan existe, mais contient des pièces absentes. |
| D06 | Conversion Agent opérationnel | **ABSENT** | Aucun rôle conversion dans la chaîne hybride. | Les fiches de finales RAG ne constituent pas un agent. |
| D07 | Contrats d’entrée/sortie exécutables sur les fournisseurs | **PARTIEL** | AgentInput/Finding ; schéma Ollama, json_object OpenRouter ; T01/T13. | Schéma non communiqué à OpenRouter ; dictionnaires de preuves non typés en profondeur. |
| D08 | Analyses réellement distinctes et utiles entre spécialistes | **NON VÉRIFIABLE** | Deux phrases ROLES et même fonction specialist ; aucune paire réelle validée. | On peut constater la différence de consigne, pas démontrer une spécialisation efficace. |
| D09 | Demander une investigation ciblée légale | **IMPLÉMENTÉ ET TESTÉ** | Finding.investigate_uci ; validate_finding ; 17 tests hybrides. | Preuve fonctionnelle avec décisions simulées ; sorties réelles examinées invalides. |
| D10 | Recevoir les preuves échiquéennes effectives | **IMPLÉMENTÉ ET TESTÉ** | AgentInput.evidence ; sorties réelles recopiées T01/T07 montrent lignes et scores. | Recevoir les données ne garantit pas les comprendre ; T08 invente le placement. |
| D11 | Intégrer les findings acceptés dans la synthèse | **PARTIEL** | respond context.specialistes ; C1/C4 et tests instrumentés. | Zéro finding validé dans la campagne réelle ; rôle LLM simulé pour la preuve mécanique. |

## E. Stockfish Evidence Layer

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| E01 | Utiliser le FEN exact et l’historique légal | **IMPLÉMENTÉ ET TESTÉ** | checked_position ; identity ; legal PV ; test HTTP préfixe=409. | La prose finale reste un contrôle distinct. |
| E02 | Récupérer les meilleurs coups/MultiPV | **IMPLÉMENTÉ ET TESTÉ** | EvidenceGateway.initial count=2 ; Stockfish.analyse_multi ; T01. | Meilleurs choix de la recherche bornée, pas une preuve absolue. |
| E03 | Normaliser les évaluations côté Blancs | **IMPLÉMENTÉ ET TESTÉ** | stockfish_service.score_data et _result ; score_white réel -64/-114. | Interprétation du signe erronée par le LLM en T05 malgré données correctes. |
| E04 | Fournir les variantes principales et événements | **IMPLÉMENTÉ ET TESTÉ** | PositionEvidence.engine/line ; traces réelles e1/e2. | Extrait de six demi-coups dans les preuves. |
| E05 | Comparer des candidats | **IMPLÉMENTÉ ET TESTÉ** | CoachTools.compare_moves et candidate ; tests ciblés existants. | Les écarts de scores ne prouvent pas à eux seuls un mécanisme stratégique. |
| E06 | Partager les données entre les spécialistes | **IMPLÉMENTÉ ET TESTÉ** | Une instance EvidenceGateway ; mêmes dictionnaires d’entrée ; C1–C4. | La compréhension effective est non certifiée. |
| E07 | Vérifier les coups et variantes légaux | **IMPLÉMENTÉ ET TESTÉ** | parse_line, validated_line, candidate ; Stockfish réel et tests illégalité. | Une proposition légale peut passer sans être la continuation moteur. |
| E08 | Borner les recherches, le temps et la profondeur | **IMPLÉMENTÉ ET TESTÉ** | CoachTools.search budget=2 ; Stockfish limites MultiPV ; tests budget. | Le repli peut dépasser les 35 secondes globales apparentes ; T11=44,49 s. |
| E09 | Permettre une réanalyse ciblée contrôlée | **IMPLÉMENTÉ ET TESTÉ** | EvidenceGateway.candidate ; tests ciblés et budget partagé. | Fonction outil vérifiée ; résolution autonome des références reste partielle. |
| E10 | Réutiliser cache Stockfish et preuves de workspace | **IMPLÉMENTÉ ET TESTÉ** | T02/T03/T13 : appels MultiPV servis par cache ; C2–C5 sans appel SF. | Un changement fournisseur/mode/révision invalide le workspace. |

## F. Response Synthesizer et pédagogie

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| F01 | Utiliser effectivement les conclusions des agents | **PARTIEL** | context.specialistes envoyé dans les tests simulés ; vide dans T03/T10. | Présence dans le prompt prouve le câblage, pas le bénéfice pédagogique réel. |
| F02 | Réconcilier les contradictions dans la réponse | **PARTIEL** | Consigne respond:239 ; pas d’arbitre déterministe. | T05/T06 contredisent les preuves ; pas de résolution établie. |
| F03 | Répondre à la question précise sans inventer le contexte | **DÉFAILLANT** | T04 change de référence ; T10 cavalier g1 absent ; T12 ancien FEN. | Pas une défaillance HTTP : texte acceptant des faits faux. |
| F04 | Conserver une liberté rédactionnelle | **IMPLÉMENTÉ ET TESTÉ** | llm_service.explain ; sortie texte libre ; T03/T10 sections variées. | La longueur réelle est souvent excessive ; pas de template applicatif imposé. |
| F05 | Valider variantes et revendications de la prose | **PARTIEL** | response_validator + factual_validation ; tests illégalité verts ; T03/T05/T06 faux résultats. | Contrôles reconnus partiels ; signes, montants et formulations passent encore. |
| F06 | Expliquer et approfondir les raisons stratégiques | **PARTIEL** | T03 relie Nf5 aux cibles e7/g7 mais ajoute des conclusions non démontrées. | Pas de preuve d’un progrès de qualité par rapport au coach classique. |
| F07 | Comparer correctement les alternatives | **PARTIEL** | T03 compare Nf5/Nc3 et leurs scores. | Mélange d’une meilleure option relative et d’un avantage absolu. |
| F08 | Débattre des objections sans répéter les erreurs | **DÉFAILLANT** | T05 reconnaît l’objection puis affirme qu’un score négatif favorise les Blancs. | L’historique reproduit ensuite ces erreurs en T06/T09. |
| F09 | Ne pas divulguer les solutions en mode indice | **IMPLÉMENTÉ ET TESTÉ** | T14 final sans case/coup/variante ; guided_disclosure rejette les auteurs ; tests. | La protection fonctionne via repli ; les auteurs réels avaient tenté une divulgation. |

## G. RAG et fournisseurs

| ID | Exigence | Statut | Preuve et localisation | Limite |
|---|---|---|---|---|
| G01 | Récupération RAG réelle | **IMPLÉMENTÉ ET TESTÉ** | retrieve('prophylaxie') retourne prophylaxis ; T10 deux fiches. | Validation réelle du lexical ; mode dense laissé désactivé. |
| G02 | RAG branché en théorie et mixte | **PARTIEL** | references appelé après spécialistes ; T11 avorte avant ce point, RAG classique en repli. | La théorie T01 est mal routée ; intégration effective mais pas fiable bout en bout. |
| G03 | Transport Ollama opérationnel | **IMPLÉMENTÉ ET TESTÉ** | Sonde réelle : 2,85 s, contenu reçu ; modèle configuré qwen3:0.6b. | Réponse faible et T13 ReadTimeout ; ne valide pas ses agents. |
| G04 | Transport NVIDIA/OpenRouter opérationnel | **IMPLÉMENTÉ ET TESTÉ** | Sonde réelle : 0,69 s ; campagne réelle sur modèle par défaut NVIDIA. | Schéma spécialisé non transmis ; conformité des contrats non acquise. |
| G05 | Sélection du fournisseur respectée | **IMPLÉMENTÉ ET TESTÉ** | Frontend provider ; llm_service.complete ; T13 appelle Ollama exclusivement. | Aucune bascule automatique de transport OpenRouter vers Ollama dans cette implémentation. |
| G06 | Gérer indisponibilité et repli local/classique | **IMPLÉMENTÉ ET TESTÉ** | T13 ReadTimeout ; T14 guided_disclosure ; tests erreurs moteur/stockage. | Raison hybride silencieuse ; public_answer peut étiqueter fournisseur une erreur de validation. |
| G07 | Conserver la mémoire lors du changement de fournisseur | **PARTIEL** | identity inclut provider ; T13 relit le moteur/cache et n’a pas le workspace précédent. | Historique client conservé, mais pas l’état analytique indépendant du fournisseur. |
| G08 | Garantir l’attribution documentaire et l’ancrage RAG | **PARTIEL** | attribution retourne toutes les fiches ; T03 time_postgame peu pertinent ; sorties contaminées. | Aucun contrôle démontré de soutien de chaque phrase par la source. |

## Lecture du résultat

Les **deux rôles logiques** présents sont bien appelés par une orchestration conditionnelle. Cela satisfait l’existence d’un squelette multi-agent et son câblage mécanique ; cela ne prouve pas des agents opérationnels avec les modèles configurés. **Aucune sortie spécialisée réelle n’a passé la chaîne complète dans les essais de cet audit** : cinq sorties spécialisées pendant T01–T15, puis deux essais spécialisés Ollama isolés, ont été rejetés. Les autres quatre spécialistes sont absents.

Le fonctionnement positivement démontré concerne surtout le moteur, le cache, les outils légaux, la conservation de certains échanges, les transports, la liberté de rédaction, le contrôle d’indice et les replis. Les principaux échecs concernent la continuité générale, les contrats réels des spécialistes et la véracité sémantique des explications.

