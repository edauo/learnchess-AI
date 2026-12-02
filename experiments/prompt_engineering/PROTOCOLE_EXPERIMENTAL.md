# Protocole expérimental

## Objet et conditions

Le laboratoire compare la rédaction des réponses, à données échiquéennes constantes. Le moteur, le RAG, la mémoire et les prompts de l’application restent identiques aux empreintes enregistrées lors de l’audit.

Les configurations sont A (prompt actuel), B (zero-shot pédagogique), C (trois exemples contrastifs fixes) et D (jusqu’à trois exemples contrastifs sélectionnés). B, C et D partagent la même instruction pédagogique. Ainsi, D–C mesure surtout le choix des exemples et C–B leur apport, alors que B–A mesure l’instruction pédagogique. Les nombres de jetons d’entrée diffèrent selon les exemples, ce qui fait partie du coût de la technique.

La bibliothèque contient douze exemples originaux dans dix catégories. Le sélecteur utilise les mots de la question, l’intention annotée du scénario, ses concepts, son niveau et les thèmes des questions précédentes. La pertinence précède le niveau. Des pénalités favorisent la diversité de style et de catégorie. Les identifiants départagent les égalités. Les fiches documentaires du RAG et les exemples de rédaction sont stockés séparément.

## Préparation et gel des preuves

Les vingt positions sont légalement reconstruites depuis la position initiale. Le jeu contient quatre justifications de coups, quatre erreurs ou tactiques, trois plans, trois comparaisons, trois objections et trois suivis. Certains scénarios sont généraux et ne requièrent aucun moteur.

La commande `prepare` rejoue les coups, vérifie les FEN et les candidats, calcule les variantes avec le Stockfish de l’application, vérifie leur légalité et fige les résultats dans `fixtures.json`. Les comparaisons utilisent MultiPV à profondeur commune. Une recherche libre est ajoutée lorsqu’un candidat a été imposé pour distinguer son score de la référence libre.

Le budget expérimental est de profondeur maximale 12 et de 0,35 seconde par recherche. Les profondeurs effectivement atteintes, scores côté blanc, distances de mat et événements sont enregistrés. La durée de recherche ne garantit pas que deux préparations produiront le même score. La reproductibilité des générations repose sur le fichier figé et son empreinte.

Le RAG est récupéré une fois via l’index lexical existant en lecture seule. Son empreinte et les passages sélectionnés sont conservés. L’exemple du mode guidé conserve sa solution dans le jeu de vérification, mais celle-ci et les passages documentaires sont omis du contexte envoyé au modèle. Toutes les configurations disposent du même contexte pour un scénario donné.

## Plan et paramètres

Le plan complet comprend 20 scénarios × 4 configurations × 2 fournisseurs × 3 répétitions, soit 480 appels prévus. Une graine fixe mélange l’ordre des exécutions pour réduire le biais de dérive temporelle. Les répétitions sont distinctes, même si un modèle renvoie le même texte.

Les réglages de génération sont ceux que le service de production construit au moment de la campagne. Le laboratoire ne les modifie pas. Chaque enregistrement conserve les paramètres effectivement transmis, le modèle demandé et celui déclaré, les identifiants d’exemples, les empreintes du prompt et du contexte, le texte brut et le texte extrait de l’éventuelle enveloppe JSON.

Le compteur d’usage et le coût déclaré sont enregistrés lorsque le fournisseur les fournit. La latence totale comprend l’appel réseau et le contrôle local. Le temps de calcul propre au fournisseur est facultatif. Les erreurs sont enregistrées sous forme de codes, sans clé ni en-tête.

Les statuts sont `generated`, `truncated` et `api_error`. Une génération reçue n’est pas une validation pédagogique. Les réponses à contrôler restent visibles, avec leurs drapeaux, au lieu d’être remplacées par un texte local. Les réponses tronquées et les échecs ne sont pas considérés comme des générations complètes ni inclus dans la notation.

Chaque cellule est sauvegardée dans un fichier JSON distinct par remplacement atomique. Une reprise conserve les cellules déjà terminées, y compris leurs échecs. Les échecs ne sont pas relancés silencieusement. Un changement de plan, de contexte ou de prompt impose un nouveau dossier de résultats.

## Notation humaine à l’aveugle

`blind.html` contient les textes reçus, leurs questions, le FEN, l’historique et les critères attendus. Il omet les noms des fournisseurs, les configurations, les exemples choisis et les drapeaux automatiques. Les réponses sont mélangées et identifiées par un code aléatoire. La correspondance reste dans `review_key.json`, réservé à l’analyse. Transmettre uniquement `blind.html` au correcteur.

| Critère | Maximum | Repères de notation |
|---|---:|---|
| Pertinence | 20 | 0 hors sujet, 10 réponse partielle, 20 réponse précise à la demande. |
| Exactitude | 25 | 0 erreur centrale, 12 détails non étayés, 25 faits exacts et incertitudes correctement signalées. |
| Pédagogie | 20 | 0 énumération, 10 explication partielle, 20 causes et intuition adaptées. |
| Naturel et narration | 15 | 0 mécanique, 7 compréhensible mais répétitif, 15 fluide et expressif à propos. |
| Niveau | 10 | 0 inadapté, 5 calibrage partiel, 10 vocabulaire et détail appropriés. |
| Continuité | 10 | 0 contexte ignoré, 5 lien partiel, 10 contexte pertinent repris. Une question indépendante ne doit pas recevoir un contexte inventé. |

Le correcteur peut attribuer les valeurs intermédiaires. Il signale séparément les faits faux, variantes inventées, hors-sujet, répétitions, pertes du contexte et divulgations d’une solution. Une réponse est classée satisfaisante à partir de 70/100, avec au moins 20/25 en exactitude et aucune erreur critique signalée. Ce seuil est un choix de protocole, ajustable dans une future expérience.

Les contrôles automatiques réutilisent le validateur existant et détectent aussi la répétition exacte d’une réponse antérieure. Ils peuvent produire des faux positifs et des faux négatifs. Aucun juge LLM n’est activé. Aucune note pédagogique n’est créée automatiquement.

## Analyse

Le rapport calcule le nombre de tentatives, les générations complètes, les échecs et troncatures, les latences et les drapeaux automatiques. Après import des notes humaines, il calcule moyenne, médiane, écart-type, fréquence des erreurs critiques et des réponses satisfaisantes, ainsi que la variation des notes entre répétitions.

La comparaison à A se fait à l’intérieur de chaque fournisseur. Les répétitions notées sont moyennées dans chaque scénario, puis les différences sont calculées sur les scénarios communs. Un bootstrap déterministe de 3 000 tirages rééchantillonne les scénarios, avec un intervalle à 95 %. Moins de deux scénarios notés communs ne produit aucun intervalle. Les différences par catégorie sont également disponibles.

Une forte attrition, des notes manquantes ou un intervalle compatible avec zéro empêchent de conclure à une supériorité. Une seule répétition sur deux scénarios permet de vérifier le circuit et d’observer des sorties, sans estimer une efficacité pédagogique générale.
