# Lecture critique de l'expérience A/B/C

## Conclusion

Cette campagne ne démontre pas que « analyse locale → Ollama » améliore la fiabilité échiquéenne ou la pédagogie avec `qwen2.5:3b` et le prompt expérimental testé. C peut reprendre les faits locaux utiles, mais il peut aussi les déformer, amplifier une erreur de routage ou ajouter une justification fausse. Des réponses de B et de C acceptées par les validateurs contiennent des erreurs identifiables dans les preuves enregistrées. Aucun résultat ne justifie une intégration de C à ce stade.

Cette lecture a été faite par l'assistant à partir des réponses et des preuves, sans notation aveugle par des joueurs ni évaluation indépendante exhaustive. Elle fournit des contre-exemples vérifiables, pas un taux de « réponses correctes ». Les statuts bruts des validateurs restent inchangés dans le JSONL.

## Résultats mesurés

Campagne complète : **12 cas, 3 positions légales, 3 répétitions par cas et méthode, 108 enregistrements**. **72 générations réelles** ont été reçues d'Ollama, toutes déclarées par le fournisseur comme `qwen2.5:3b` ; aucun échec technique final n'a été observé. Les rejets sont des rejets de validation, distincts d'un défaut de connexion.

| Méthode | Réponses obtenues | Médiane totale | Étendue totale | Générations rejetées, corrections comprises |
|---|---|---:|---:|---:|
| A | 36 sorties locales exactes | 253 ms | 0,48–763 ms | Sans génération LLM |
| B | 4 acceptées, 5 rejetées ; 27 non prises en charge | 6,92 s, sur les 9 cas éligibles | 4,96–14,88 s | 11 sur 15 générations |
| C | 17 acceptées, 19 rejetées | 10,25 s, coût local inclus | 1,45–40,53 s | 40 sur 57 générations |

Sur le sous-ensemble identique éligible à B, B a 4 acceptations et 5 rejets ; C a 2 acceptations et 7 rejets. Cela ne constitue pas un classement de correction : les quatre acceptations B comprennent les contre-exemples ci-dessous. Les 36 textes A passent leur audit partiel a posteriori, y compris la mauvaise réponse sur f6 : ce résultat confirme les limites de cet indicateur.

Pour la question principale sur e5 dans la Caro-Kann, B a 3 rejets sur 3 ; C a 2 acceptations et 1 rejet. Ces deux textes C acceptés ne suffisent pas à démontrer un bénéfice pédagogique stable. Le tableau min–médiane–max de chaque cas et toutes les réponses sont dans `report.md` ; les statistiques exploitables sont également dans `summary.json`.

Deux générations C ont atteint la limite de tokens et ont néanmoins été acceptées. Les motifs finaux C les plus fréquents sont `position_best_move_unverified` (6) et `position_move_or_line_unverified` (5), puis les motifs de tactique, score, historique/FEN, matérialité et légalité. Les textes rejetés et fragments précis sont tous accessibles dans le JSONL et le rapport complet.

## Contre-exemples acceptés

| Enregistrement | Observation | Preuve disponible |
|---|---|---|
| `caro_3.r1.C` | « Le coup 3. g4 est un coup illégal. […] il y a déjà un pion sur la case g4 (e5). » | g4 est vide ; g2–g4 est légal. `legality.legal=true`. A analyse ce coup et sa réponse `dxe4`. Le validateur a pourtant accepté la deuxième génération. |
| `caro_3.r2.C` | Présente g4 comme une bonne décision et lui attribue +0,45 ; ajoute une menace sur la dame noire. | A compare g4 à e5 avec un écart d'environ un pion en faveur de la référence. La présence de plusieurs scores dans les preuves ne permet pas d'attribuer celui de la référence au candidat. La menace sur la dame n'est pas démontrée. |
| `caro_5.r1.C` et `caro_5.r3.C` | « […] f6 […] est également interprété comme un symbole de fin de coup. Donc, il n'est pas possible de contrôler la case f6. » | La question demande l'intérêt de contrôler une case, pas de jouer f6. A a déjà mal routé la demande ; C invente une explication de cette erreur et confond contrôle et légalité d'un déplacement de pion. |
| `italienne_1.r3.B` | « Le coup d4 est le meilleur choix d'après les analyses de Stockfish. » | Dans ses propres preuves B : recherche libre `O-O`, +0,14 côté Blancs ; candidat d4, −0,41. Le coup demandé n'est pas le premier choix de cette recherche. |
| `italienne_3.r2.C` | Qh5 est illégal « car [la dame] ne peut pas se déplacer sur une case qui contient une de ses propres pièces ». | h5 est vide. La dame d1 est bloquée sur sa diagonale par son cavalier f3. Le verdict d'illégalité est correct, mais la raison ajoutée est fausse. |
| `italienne_3.r3.C` | Qh5 est impossible « car elle serait alors sur un pion adverse ». | h5 est vide. Être sur la case d'une pièce adverse capturable n'est d'ailleurs pas, en soi, un motif d'illégalité pour une dame. |
| `finale_1.r1.B` | Une évaluation de −9,38 « indique que ce coup est préférable parmi les coups légaux ». | Les preuves B classent Ke4 à −6,14 devant f5 à −9,38, côté Blancs. Un score négatif seul n'établit pas la préférence ; ici le classement enregistré la contredit. |
| `finale_3.r2.C` | Kf6 serait illégal « sans passer par une case occupée ». | Le roi fait un pas de e5 à f6 ; il n'y a pas de case intermédiaire et f6 est vide. Le véritable obstacle est le contrôle de f6 par le roi noir g7. Le verdict est juste, la justification inventée. |

Les réponses intégrales et toutes leurs tentatives se trouvent dans `report.md` et `results.jsonl`. Les citations ci-dessus ne remplacent pas ces sources complètes.

## Ce que C conserve, et ce qu'il n'améliore pas

- Sur e5, `caro_1.r2.C` conserve correctement le déplacement e4–e5 et le contrôle de d6/f6. Il évoque aussi la réponse noire c5. L'explication reste peu développée et ne démontre pas une compréhension pédagogique supérieure à A.
- `caro_1.r1.C` conserve des faits, mais la phrase sur l'attaque du pion c2 perd son rattachement clair à la réponse noire Bf5. Elle risque de faire croire que c'est un effet immédiat favorable du pion e5.
- Sur b4 dans l'Italienne, C sait parfois expliquer l'attaque du fou c5 et les cases contrôlées a5/c5. Il ajoute des formulations vagues ; une réponse parle de « profondeur de recherche de 17 coups », ce qui confond l'unité de profondeur avec des coups complets.
- Pour Qh5, A s'en tient à une illégalité vérifiable. C ajoute des raisons variables, dont certaines sont fausses. Une réponse plus naturelle est donc ici moins fiable.
- Pour Kd6 dans la finale, A reconnaît parfois que les faits extraits ne suffisent pas à expliquer le choix. Les tentatives C accessibles ajoutent notamment des confusions roi/dame, de couleur et d'ordre des coups ; les contrôles en rejettent plusieurs. Ces rejets restent utiles, sans constituer une réponse pédagogique utilisable.

## Routage et notation

`caro_5` expose une erreur préexistante : la question sur le contrôle de f6 est traitée par A comme une proposition de coup f6. Les trois réponses locales sont donc hors sujet. Aucun routage n'a été corrigé dans cette expérience ; C reçoit exactement cette base, avec le diagnostic enregistré.

`caro_4` distingue deux choses : le déplacement Qg4 est légal, mais la notation Qxg4 annonce une capture alors que g4 est vide. `python-chess.parse_san` tolère ce marqueur et produit Qg4. A analyse donc le déplacement canonique et sa réfutation par Bxg4. Le banc enregistre `capture_marker_without_capture`, sans modifier le parseur. Une phrase « Qxg4 est illégal » peut ensuite être rejetée par `conversation_false_illegality` à cause de cette même tolérance. Il faut lire le texte complet pour distinguer la correction de notation d'autres erreurs présentes dans la réponse.

B est non pris en charge pour les questions qui ne satisfont pas son filtre direct actuel. Cela ne signifie pas que tous les autres parcours de l'application sont incapables d'y répondre : ils ne sont simplement pas la méthode B demandée dans cette expérience.

## Variabilité et limites de comparaison

Les trois réponses C sur g4 illustrent une forte variabilité malgré leur acceptation : fausse illégalité, appréciation favorable non étayée, puis répétition d'une phrase sur la capture en e4 jusqu'à la limite de tokens. `caro_2.r3.C` présente aussi une boucle de répétitions et une fin tronquée. Le motif de fin du fournisseur est conservé dans les événements `llm.call` ; une sortie tronquée peut passer les contrôles factuels partiels.

Le texte A et ses preuves sont rigoureusement identiques à l'entrée de C dans chaque paire. En revanche, A est recalculé entre répétitions : certaines profondeurs atteintes, scores et variantes varient. La variabilité observée de C ne peut donc pas être attribuée au seul échantillonnage du LLM.

A et B reçoivent les mêmes limites de base, mais utilisent les méthodes existantes `analyse` et `analyse_multi`. De plus, l'analyse locale peut fixer une recherche de candidat à la profondeur effectivement atteinte par sa référence. Les paramètres de chaque appel sont enregistrés : on ne peut pas assimiler toutes ces recherches à une preuve identique. La comparaison la mieux contrôlée est A contre C, qui partage exactement les faits.

Les temps incluent des caches et un moteur chaud, avec alternance partielle de B/C. L'échantillon comprend seulement trois positions et un modèle. Les questions illégales ou mal routées sont plus rapides mais ne constituent pas nécessairement des réponses utiles. Les taux d'acceptation et les médianes globales ne sont ni une note pédagogique, ni une mesure universelle de fiabilité.

## Vérification de l'isolation

Seuls des fichiers sous `test/experiments/local_ollama/` ont été créés pour ce travail. Les réponses rejetées sont privées au banc ; elles ne sont pas renvoyées au frontend. C reste entièrement expérimental. Les empreintes des sources backend/frontend et de `.env` sont comparées avant/après dans `metadata.json` ; aucun secret de configuration n'est exporté.

La campagne donne `production_unchanged=true`. L'intégrité des 108 objets JSONL a aussi été vérifiée : identifiants uniques, trois répétitions pour chaque cellule, égalité exacte du texte et des preuves A/C, et absence d'appel fournisseur pour les 27 cellules B non prises en charge. Les six tests du banc passent ; ils utilisent des doubles et ne remplacent pas les 72 appels réels enregistrés.

Régression existante exécutée après les mesures, avec des bases isolées sous le dossier expérimental : **160 tests exécutés en 10,194 s ; 157 réussis, 3 ignorés, aucun échec**. Les six tests du banc ont ensuite été rejoués et ont tous réussi. Les empreintes des sources de production ont encore été comparées après cette vérification : elles correspondent à celles du début de campagne.
