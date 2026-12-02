# Jalon 2 — Expérience pédagogique en deux passes

Rapport du 19 novembre 2026. Le travail est limité à `test/experiments/prompt_engineering/`.

## 1. Diagnostic et changements

La lecture intégrale du rapport précédent et des huit textes sources est décrite dans [DIAGNOSTIC_TWO_PASS.md](DIAGNOSTIC_TWO_PASS.md). Les erreurs géométriques de S02 sont démontrées. Leur causalité par le Few-Shot ne l’est pas. Les bonnes réponses sources décrivent correctement le cavalier f3 et ne contiennent pas les fausses cases e4 et d5. L’image du cœur de l’échiquier existe aussi dans la baseline.

E ajoute une préparation factuelle structurée, une rédaction libre avec des exemples dynamiques contrastifs et un contrôle final expérimental. La première passe ne produit pas une réponse pour le joueur. Elle identifie le besoin, sélectionne des identifiants du catalogue vérifié, propose des liens pédagogiques et signale les incertitudes.

Le catalogue est dérivé des FEN, candidats et preuves déjà figés. Il donne notamment la position des pièces, les conséquences du candidat et ses cases attaquées, ainsi que les recherches Stockfish. Les connaissances générales peuvent utiliser les connaissances du modèle sans analyse du plateau. Le mode guidé n’expose pas les lignes ou coups solutions au modèle.

La deuxième passe reçoit les faits sélectionnés et les exemples, dont les faits de position, le raisonnement pédagogique, le style, la narration et les défauts de communication sont explicitement distingués. La sélection E évite de cumuler plusieurs exemples de même catégorie ou style. A, B, C et D continuent d’utiliser leur bibliothèque et leurs prompts antérieurs.

Le modèle rédige librement. Le contrôle final peut refuser une affirmation reconnue et demander une correction. Une seule correction est autorisée pour l’ensemble des deux passes, soit au maximum trois appels au fournisseur pour une cellule E. Le délai global est de 85 secondes. Les paramètres de génération, modèles et connexions restent ceux des services existants.

## 2. Fichiers expérimentaux

| Création ou modification | Rôle |
|---|---|
| `DIAGNOSTIC_TWO_PASS.md` | Analyse préalable des textes et limites du premier laboratoire. |
| `examples_two_pass.py` | Annotations des douze exemples et sélection E moins redondante. |
| `facts_two_pass.py` | Catalogue de faits calculés et preuves d’historique complémentaires. |
| `two_pass.py` | Contrat de contenu, deux générations et correction bornée. |
| `experimental_verifier.py` | Contrôles sur les pièces, listes de cases, captures, variantes, roque et causalités reconnues. |
| `ollama_lab.py` | Diagnostic en lecture seule et substitution d’URL limitée au processus du laboratoire. |
| `analysis_two_pass.py` | Recontrôle hors ligne et copie de comparaison sans altérer les sources. |
| `tests/test_two_pass.py` | Tests déterministes et tests du pipeline avec fournisseurs simulés. |
| `prompts.py`, `runner.py` | Ajout de E, traces par passe, usages cumulés et empreinte du pipeline pour les reprises. |
| `evaluation.py`, `viewer.py` | Métriques de E, comparaison à A et D et accès aux traces hors notation aveugle. |
| `__main__.py`, `README.md` | Commandes de diagnostic et d’essai ciblé, choix des scénarios et configurations. |
| `two_pass_previous_manifest.json` | Empreintes des résultats et données antérieurs conservés. |

Les nouvelles mesures sont dans `results/two_pass_2026-11-19/`, `two_pass_v2_2026-11-19/` et `two_pass_targeted_2026-11-19/`. Une copie pour comparer A/D/E sur S02/S18 et noter à l’aveugle est dans `results/two_pass_comparison_2026-11-19/`.

## 3. Déroulement réel et tests

Trois petits lots ont été exécutés, sans campagne massive.

1. Première comparaison A/D/E, S02/S18, deux fournisseurs et une répétition. Douze cellules. E-NVIDIA a inventé des identifiants du catalogue et a été arrêté lors de la première passe, après sa tentative de correction.
2. Deuxième comparaison dans un dossier distinct, avec les identifiants autorisés explicités dans le prompt et le schéma. Douze cellules. E a livré S18. S02 a été refusé à cause d’un faux positif de négation, ensuite corrigé et testé.
3. Six scénarios E ciblés sur NVIDIA, S02 (géométrie), S06 (mat), S12 (alternative), S15 (objection), S19 (concept général en suivi) et S20 (indice). Quatre réponses ont été livrées. S12 et S15 ont été arrêtés après les contrôles de la première passe.

Le total représente **30 cellules et 41 tentatives de génération**. Les réponses et erreurs de chaque appel restent enregistrées. Le coût déclaré cumulé des appels NVIDIA est de **0 USD**. Il n’y a aucune substitution de fournisseur ni réponse locale de secours.

**37 tests du laboratoire, 97 tests Python existants et 8 tests JavaScript existants passent.** Les empreintes des 112 fichiers de production suivis correspondent à l’audit. Les tests vérifient également les empreintes des résultats antérieurs et les hashes des prompts A à D.

Les nouveaux cas couvrent les fausses cases e4/d5 attribuées au cavalier f3, les bonnes cases d4/e5, l’absence d’une pièce en c6, les captures et variantes illégales, la trajectoire du roque, ses conditions immédiates, les pièces mineures, la libération réelle d’une diagonale, la négation et l’usage nominal du mot « attaque ». Les tests du pipeline vérifient les rejets, la correction partagée, les erreurs fournisseur, les usages cumulés et le mode guidé.

Les données HTML et la syntaxe JavaScript sont contrôlées. Aucun parcours visuel complet dans un navigateur n’est annoncé comme validé dans ce jalon.

## 4. Diagnostic Ollama

Le laboratoire demande `qwen3:0.6b` à l’URL configurée sur `127.0.0.1:11435`. Les ports 11435 et 11434 ont été testés sans proxy d’environnement. Les sondes ont expiré. `Get-NetTCPConnection` n’a trouvé aucun processus en écoute sur ces deux ports. `Get-Command ollama` n’a renvoyé aucun exécutable et les emplacements usuels inspectés ne contiennent pas le binaire.

Ces observations démontrent l’absence de service repéré sur les adresses testées. Elles ne prouvent pas qu’aucune installation portable n’existe ailleurs. Elles ne permettent pas de confirmer l’installation du modèle ou la compatibilité réelle de ses requêtes.

Le délai de génération configuré reste de 25 secondes. Le modifier ne rétablit pas un serveur absent des ports inspectés. Les 12 cellules Ollama de ces comparaisons ont échoué avant toute génération.

L’option `--lab-ollama-url http://127.0.0.1:11434` est disponible pour un serveur déjà démarré. Elle ne modifie que l’environnement du processus expérimental et restaure sa valeur à la sortie. Dans l’état constaté, il faut retrouver, installer ou démarrer Ollama puis vérifier `qwen3:0.6b`. Une installation ou une intervention sur la configuration de production reste à valider. Aucun téléchargement ou changement de modèle n’a été effectué.

Le relevé est dans `results/ollama_two_pass_diagnostic.json`.

## 5. Vérification finale et erreurs persistantes

Le contrôle expérimental réutilise le validateur existant sans le modifier, puis ajoute des reconnaisseurs déterministes. Il distingue un défaut de preuve d’une contradiction géométrique établie. Les réponses initialement refusées et les sorties de correction restent visibles dans les traces, sans devenir des réponses finales notables.

Un faux positif a été démontré sur « Le cavalier en f3 ne sort pas juste pour occuper une case ; il attaque le pion e5 ». La négation du premier verbe était appliquée à l’attaque qui suit. Le correctif rattache la négation à son verbe et dispose d’un test. Le mot « attaque » employé comme nom dans « une logique d’attaque » a aussi été distingué d’une déclaration de cases attaquées.

La relecture des sorties ciblées a montré deux erreurs que le premier contrôle expérimental avait laissées passer.

- S02-E dit que Nf3 « libère le fou de f1 ». Les cases accessibles à ce fou étaient déjà libérées par e4 et ne changent pas avec Nf3. Un contrôle de la variation des cases accessibles a été ajouté et testé.
- S06-E qualifie la position d’italienne, alors que les coups sont f3, e5, g4. Le développement caractéristique du fou en c4 n’a pas eu lieu. Cette qualification du contexte est désormais signalée.

Le recontrôle ne réécrit pas les enregistrements historiques. Il est sauvegardé dans `results/two_pass_revalidation.json`, avec l’empreinte du vérificateur. Les sorties initialement livrées mais ensuite signalées restent des erreurs observées. Elles ne sont pas présentées comme entièrement validées.

La réponse générale S19 contient une confusion entre sécurité du roi propre et du roi adverse. Cette erreur de raisonnement verbal n’est pas reconnue par les contrôles géométriques. Son absence de drapeau ne constitue pas une confirmation d’exactitude.

Les sorties S12/S15 échouent encore en préparation. Elles contiennent des affirmations de gain insuffisamment étayées et des incompréhensions de la demande ou de la notation française Cf5. La correspondance entre SAN française et internationale est maintenant explicitée pour les futures exécutions.

## 6. Latence, jetons et répétitions

Le tableau compare des mesures réelles de S02 et S18, une réponse par configuration et scénario sur NVIDIA. Pour E-S02, la mesure ciblée remplace uniquement dans la copie comparative le texte refusé pour faux positif de négation. Les deux sources brutes sont conservées. E-S18 vient du second lot. Les faits et paramètres sont identiques, mais les cellules n’ont pas toutes été exécutées au même instant.

| Configuration | Cellules | Appels moyens par cellule | Jetons totaux moyens | Latence moyenne | « Excellente question » |
|---|---:|---:|---:|---:|---:|
| A | 2 | 1.0 | 1357.0 | 3.69 s | 1 |
| D | 2 | 1.0 | 1926.0 | 3.19 s | 1 |
| E | 2 | 2.0 | 3799.0 | 3.54 s | 0 |

E consomme en moyenne **2 442 jetons supplémentaires par rapport à A** et **1 873 par rapport à D** sur ces deux paires. Les latences observées ne suivent pas strictement le nombre d’appels. Une mesure aussi petite peut être dominée par la variance réseau, le cache du fournisseur et la longueur de sortie. Elle ne démontre pas que deux passes sont plus rapides ou acceptables dans tous les cas.

Dans la copie comparative, les sorties E omettent la formule de félicitation observée en A/D sur S02. Aucun doublon exact interne n’a été compté. L’image du cœur de l’échiquier et des déplacements reste présente en E-S18. Ces observations ne constituent pas une estimation fiable de la diversité à long terme.

Sur les six cellules ciblées E, le taux de livraison initial est de **4/6** et le taux de rejet de préparation de **2/6**. Le recontrôle final signale deux des quatre textes livrés. La réponse générale sans déclaration géométrique reconnue demeure hors validation déterministe complète. Le scénario guidé livre un indice sans SAN ni case solution.

Les métriques JSON séparent donc livraison, erreurs API, refus de validation, contrôles reconnus, erreurs factuelles détectées, corrections, répétitions et coût. Le taux de réussite des contrôles reconnus ne prétend pas mesurer toute la vérité d’une explication.

Aucune note humaine sur 100 n’a été importée. La pertinence, la profondeur pédagogique et le naturel restent à noter dans `blind.html`. Les moyennes pédagogiques, médianes, dispersions et différences bootstrap restent absentes. Les comparaisons de scores E–A et E–D seront calculées après import des notes.

## 7. Réponses comparatives complètes

Les textes suivants sont des sorties réelles complètes. Les erreurs et réserves sont discutées ci-dessus. Les jugements de cette relecture ne sont pas une notation à l’aveugle.

### S02 — D avant les deux passes

> C'est une excellente question, surtout au début d'une partie. Après 1. e4 e5, jouer **2. Nf3** n'est pas juste un déplacement de pièce ; c'est un choix stratégique qui pose les bases de votre développement.
> 
> Voici pourquoi on le joue, en lien avec votre niveau de débutant et le contexte de la position actuelle :
> 
> ### 1. Le principe du "développement" (sortir les pièces)
> L'objectif premier au début d'une partie est de sortir vos pièces (cavaliers, fous) de leurs cases de départ pour qu'elles puissent agir. Le cavalier en g1 est un peu "enfermé". En jouant **Nf3**, vous le sortez pour qu'il puisse :
> *   **Attaquer le pion e5** adverse. C'est sa première mission immédiate.
> *   **Se préparer à roquer** (le roque court, O-O, amène souvent le cavalier sur f3).
> 
> ### 2. Le contrôle du centre
> Même sans pions, les pièces contrôlent l'espace. Le cavalier sur f3 contrôle les cases **e5** (déjà occupée par votre pion, mais c'est la case clé), **d4** et **g4**. En le sortant, vous menacez l'adversaire et vous l'obligez à réagir.
> 
> ### 3. Le "tempo" et l'initiative
> C'est un concept crucial à votre niveau. Quand vous jouez **Nf3**, vous "gagnez un tempo" (un temps de déplacement). Les Noirs doivent maintenant décider quoi faire face à cette menace. Doivent-ils déplacer le cavalier en c6 ? Le pion en d7 ? Cette pression vous donne l'initiative.
> 
> ### 4. Une sécurité temporaire
> Contrairement à une poussée de pion comme 2. d4 (qui ouvre des lignes mais crée aussi des failles potentielles), le cavalier en f3 est une pièce "propre". Il ne crée pas de failles dans votre structure de pions pour l'instant. Il prépare simplement le terrain.
> 
> ### En résumé (pour un débutant) :
> Imaginez que vos pièces sont des outils rangés dans un atelier. **1. e4** a dégagé la voie. **2. Nf3** consiste simplement à prendre votre marteau (le cavalier) et à l'installer à côté de vous, prêt à frapper si l'occasion se présente, tout en vous assurant que vous êtes prêt à roquer votre roi en sécurité.
> 
> C'est un coup "sûr" et harmonieux qui s'inscrit dans la logique du développement standard des Blancs.

### S02 — E après deux passes

> Le cavalier en f3 ne sort pas juste pour occuper une case ; il a une mission immédiate. Après 1. e4 e5, ce coup attaque directement le pion e5 adverse. C'est un moyen simple de presser Noirs sans perdre de temps. En même temps, il prépare le roque court et libère le fou de f1. C'est un coup "tout-en-un" : il développe une pièce, contrôle le centre et pose un problème immédiat au pion adverse.

### S18 — A

> Imagine que le centre est la place du village au milieu du plateau.
> 
> Contrôler ce centre, c'est comme avoir le contrôle de la place du village. Si tu tiens la place, tes soldats (tes pièces) peuvent aller n'importe où dans le village rapidement. Si l'adversaire la contrôle, c'est lui qui peut déplacer ses pièces partout, et toi tu te retrouves coincé aux bords.
> 
> En résumé : **Contrôler le centre, c'est avoir les meilleures routes pour déplacer ses pièces.**

### S18 — D

> Imagine que le centre (les cases d4, e4, d5, e5) est le cœur de l'échiquier. Si tu le contrôles, c'est comme si tu avais les clés de la ville : tes pièces peuvent aller et venir plus facilement d'un côté à l'autre, tandis que l'adversaire doit faire un détour.
> 
> Prenons l'exemple du cavalier en f3. En se plaçant là, il ne "pose pas de drapeau" sur une case du centre, mais il surveille d4 et e5. Pour l'adversaire, c'est plus difficile d'y installer ses propres pièces sans se faire gêner. C'est une façon de contrôler l'espace sans forcément y être.
> 
> L'idée simple à retenir : contrôler le centre, c'est rendre le terrain difficile à utiliser pour l'adversaire tout en gardant ses propres options ouvertes.

### S18 — E

> Imagine le centre comme le cœur de l’échiquier. Si tu places tes pièces là, elles peuvent aller vite d’un côté à l’autre, comme des voitures sur une autoroute. Si tu laisses le centre vide, l’adversaire y installera ses pièces tranquillement, comme s’il avait une route toute faite. En contrôlant ces cases clés, tu forces l’adversaire à faire des détours, ce qui te donne l’avantage du temps et de l’espace.

### S06 — E, qualification d’ouverture erronée

> La position actuelle est celle d'une ouverture classique italienne, mais la question porte sur un motif tactique précis. La reine noire sur d8 peut donner échec et mat en un coup en allant sur h4 (Qh4#). Ce mat est possible car le roi blanc est piégé et ses cases de fuite sont bloquées ou attaquées. Après Qh4, la reine attaque les pions blancs en h2 et g4, ce qui contribue à la maturité du coup. Vérifier les cases g1, f1, g2, f2, g3, h3 confirme qu'aucune sortie légale n'existe pour le roi adverse.

### S20 — E, indice guidé

> Imagine que tu es un détective qui examine une scène de crime. Tu as repéré une empreinte digitale suspecte (un échec ou une prise potentielle), mais tu ne peux pas encore crier « Coup de maître ! » avant d’avoir vérifié s’il y a des témoins (les réponses adverses).
> 
> Avant de te lancer, pose-toi cette question : **Quelles sont les réponses légales de l’adversaire qui t’obligeraient à reconsidérer ton plan ?** Commence par regarder les échecs, les captures et les menaces immédiates. C’est en explorant ces avenues que tu découvriras si ton idée tient la route ou si elle s’effondre face à une défense inattendue.

## 8. Évaluation à l’aveugle

La même grille sur 100 est conservée, avec 20 points de pertinence, 25 d’exactitude, 20 de pédagogie, 15 de naturel, 10 d’adaptation et 10 de continuité. Les erreurs critiques sont notées séparément. Une réponse factuellement fausse ne devient pas satisfaisante par son seul style.

Le paquet `results/two_pass_comparison_2026-11-19/blind.html` masque le fournisseur, la configuration, les exemples et les traces. Seuls les textes effectivement livrés y sont inclus. Les brouillons rejetés sont disponibles dans la page non aveugle. Le paquet ciblé offre les autres textes E livrés. La correspondance privée reste dans `review_key.json`.

Les fichiers sources ont des identifiants de contenu et restent inchangés. Les nouvelles exécutions E incluent l’empreinte de son pipeline, afin qu’une modification de vérification ne soit pas confondue avec une reprise identique.

## 9. Limites méthodologiques

Une seule répétition par cellule a été utilisée. Ollama reste indisponible. Les essais de protocole et de vérification ont évolué pendant ce jalon, avec des dossiers séparés et un recontrôle explicite. Les taux issus des premières versions ne peuvent pas être assimilés à la performance future du dernier vérificateur.

L’annotation des exemples et la séparation en deux passes ont été modifiées ensemble. Cette expérience ne permet pas d’attribuer isolément un éventuel effet à l’une de ces composantes.

Le catalogue protège les faits sélectionnés, mais le modèle peut encore transformer leur sens, mal identifier la question ou ajouter une causalité inexacte dans la rédaction. Les reconnaisseurs de texte sont partiels et peuvent sur-refuser des variantes avancées ou manquer une erreur exprimée autrement.

Le concept de réponse entièrement validée serait trop fort pour ces contrôles. Les faits géométriques reconnus sont vérifiés, tandis que les explications stratégiques et générales nécessitent une revue. La différence entre état avant le candidat, état après le candidat et position plus lointaine d’une PV demeure un point sensible.

La baisse de fréquence d’une formule sur deux réponses et une longueur plus concise ne démontrent pas une meilleure pédagogie. Aucune inférence statistique de supériorité n’est justifiée sans notes humaines et davantage de répétitions.

## 10. Recommandation

**Ne pas adopter E en production à ce stade.** Les deux passes fonctionnent et leurs traces rendent les erreurs plus faciles à diagnostiquer. Certains textes sont plus courts et moins cérémonieux. Les sorties observées restent toutefois imparfaites et des erreurs ont traversé le premier vérificateur.

La suite utile consiste à faire noter les réponses disponibles à l’aveugle, rétablir un serveur Ollama pour comparer les fournisseurs et répéter les scénarios ciblés avec une version figée du vérificateur. Le budget doit tenir compte des deux appels et d’une éventuelle correction. Une campagne massive reste soumise à validation de coût.

Les preuves, les résultats A à D et le coach de production sont conservés. Aucune amélioration expérimentale n’a été déployée.
