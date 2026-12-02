# PROMPT CODEX — Audit complet du fonctionnement du coach LearnChess AI (`test`)

## 1. Contexte

Je développe **LearnChess AI**, une application de coaching échiquéen intelligent.

Le dossier `test` contient un prototype expérimental du coach, distinct du projet principal.

Ce prototype utilise potentiellement :
- Stockfish pour l'analyse échiquéenne.
- Ollama avec un modèle local (Qwen).
- NVIDIA via API.
- Un système d'analyse locale.
- Un historique conversationnel.
- Des mécanismes de validation et de repli.

**Je veux comprendre le fonctionnement réel du coach, pas son fonctionnement théorique.**

Ta mission consiste à réaliser un audit technique exhaustif du dossier `test`.

**IMPORTANT :**
- Ne modifie aucun fichier applicatif.
- Ne corrige aucun problème.
- N'ajoute aucune fonctionnalité.
- N'invente aucun comportement.
- Chaque affirmation technique doit être justifiée par le code existant.
- Si une fonctionnalité est absente, indique-le explicitement.

## 2. Architecture générale

Analyse l'ensemble du dossier `test` et identifie :

1. Les technologies utilisées.
2. Les fichiers responsables du coaching.
3. Les composants frontend et backend.
4. Les services externes et locaux.
5. Les dépendances entre les composants.

Produis un diagramme Mermaid représentant l'architecture réelle.

Pour chaque composant, précise :
- Son rôle.
- Son fichier source.
- Les fonctions principales.
- Les données reçues.
- Les données produites.

## 3. Parcours complet d'une question

Prends comme exemple :

**Utilisateur : « Pourquoi h3 est-il le meilleur coup dans cette position ? »**

Retrace exactement ce qui se produit :

1. Comment le frontend récupère la question.
2. Comment la position actuelle est récupérée.
3. Comment l'historique des coups est transmis.
4. Comment le backend reçoit les informations.
5. Comment l'intention de l'utilisateur est identifiée.
6. Quand et pourquoi Stockfish est appelé.
7. Quelles données Stockfish produit.
8. Comment ces données sont préparées pour le LLM.
9. Comment le modèle Ollama ou NVIDIA est sélectionné.
10. Quel prompt est réellement envoyé au modèle.
11. Comment la réponse est validée ou modifiée.
12. Dans quelles conditions un repli local intervient.
13. Comment la réponse finale est affichée.

Fournis un diagramme de séquence détaillé.

## 4. Analyse du rôle de Stockfish

Je veux comprendre précisément :

- Quand Stockfish est exécuté.
- S'il analyse automatiquement chaque position.
- Sa profondeur et ses paramètres de recherche.
- Le nombre de variantes calculées (MultiPV).
- Comment sont récupérés les meilleurs coups.
- Comment sont calculées les évaluations.
- Comment le CPL est calculé, si cette fonctionnalité existe.
- Comment sont identifiées les erreurs, imprécisions et gaffes.
- Si Stockfish explique les coups ou fournit seulement des données numériques et des variantes.
- Comment ses résultats sont transmis au coach.

Identifie les limites du moteur dans l'architecture actuelle.

## 5. Analyse des modèles Ollama et NVIDIA

C'est une partie prioritaire.

Pour chaque fournisseur, identifie :

- Le modèle exact configuré.
- Les variables d'environnement utilisées, sans exposer les clés secrètes.
- L'URL appelée.
- Le format des requêtes.
- Le prompt système.
- Le prompt utilisateur.
- Les informations échiquéennes transmises.
- Les paramètres de génération.
- Les délais d'attente.
- La gestion des erreurs.
- Les conditions de disponibilité.
- Les différences de traitement entre les fournisseurs.

Détermine surtout :

**Est-ce que le LLM génère réellement une explication échiquéenne ou est-ce que le backend construit déjà une réponse prédéfinie ?**

Vérifie également si les réponses du LLM sont remplacées, filtrées, raccourcies ou rejetées après génération.

## 6. Analyse du repli local

J'ai observé que les réponses affichent parfois :

- « Ollama · Échec »
- « Repli local »
- « Analyse locale »

Je veux connaître précisément la signification de chaque statut.

Pour chaque statut, explique :

1. La condition exacte qui le déclenche.
2. La fonction responsable.
3. Si un appel LLM a réellement été tenté.
4. Si le modèle a répondu ou échoué.
5. Si une réponse valide a été rejetée.
6. Comment la réponse de remplacement est construite.
7. Si Stockfish intervient dans cette réponse.

Détermine pourquoi des questions différentes peuvent produire des réponses presque identiques.

## 7. Mémoire et contexte conversationnel

Je veux savoir si mon coach possède une véritable mémoire.

Vérifie séparément :

**A. Mémoire conversationnelle**
- Les messages précédents sont-ils conservés ?
- Sont-ils transmis au LLM ?
- Combien de messages sont conservés ?
- Le coach comprend-il les références comme « ce coup », « pourquoi ? » ou « je ne suis pas convaincu » ?

**B. Mémoire utilisateur**
- Le coach connaît-il l'Elo de l'utilisateur ?
- Connaît-il ses parties précédentes ?
- Conserve-t-il ses erreurs récurrentes ?
- Adapte-t-il ses explications au niveau du joueur ?
- Ces informations sont-elles persistées entre les sessions ?

**C. Mémoire échiquéenne**
- Le coach conserve-t-il les positions analysées ?
- Peut-il comparer une position actuelle à une position précédente ?
- Peut-il exploiter les analyses de parties sauvegardées ?

Distingue clairement ce qui est implémenté, partiellement implémenté et absent.

## 8. RAG et connaissances échiquéennes

Détermine si le prototype `test` possède un véritable système RAG.

Vérifie :
- L'existence d'une base documentaire.
- La présence éventuelle d'embeddings.
- L'utilisation éventuelle d'une base vectorielle.
- La méthode de recherche documentaire.
- Les documents réellement accessibles.
- Le processus d'injection des connaissances dans le prompt.
- Les éventuelles citations ou validations.

Ne confonds pas un prompt contenant des connaissances statiques avec un système RAG.

## 9. Intelligence et autonomie du coach

Je veux déterminer si mon coach est :

- Un chatbot classique connecté à Stockfish.
- Un assistant LLM enrichi par des outils.
- Un système RAG.
- Un agent utilisant des outils.
- Un agent autonome capable de planifier plusieurs actions.

Analyse les capacités réelles :

- Peut-il décider d'effectuer une nouvelle analyse Stockfish ?
- Peut-il demander une analyse plus profonde ?
- Peut-il comparer plusieurs coups candidats ?
- Peut-il vérifier ses propres affirmations ?
- Peut-il adapter sa stratégie pédagogique ?
- Peut-il enchaîner plusieurs opérations selon la question ?

Justifie précisément sa classification architecturale.

## 10. Tests diagnostiques

Si l'environnement le permet, réalise des tests non destructifs.

Utilise une position fixe et pose ces questions :

1. « Quel est le meilleur coup ? »
2. « Pourquoi ce coup est-il meilleur ? »
3. « Quelle est la faiblesse des Noirs ? »
4. « Et si je joue Cf5 ? »
5. « Je ne suis pas convaincu. »
6. « Explique-moi le plan stratégique sans me donner le meilleur coup. »
7. « Pourquoi cette position est-elle dangereuse ? »

Compare les résultats avec Ollama, NVIDIA et l'analyse locale.

Pour chaque test, relève :
- Le fournisseur demandé.
- Le fournisseur réellement exécuté.
- La présence ou l'absence d'un appel LLM.
- Les données transmises.
- La réponse brute du modèle, si elle est observable.
- La réponse finale.
- Les éventuelles validations et causes de rejet.
- Le temps de réponse, si mesurable.

Ne présente jamais une simulation comme un test réellement exécuté.

Si les services ne sont pas disponibles, explique les vérifications impossibles et les conditions nécessaires pour les réaliser.

## 11. Diagnostic indépendant des problèmes

Réalise un diagnostic technique indépendant et objectif du coach dans le dossier `test`.

**Important : aucun problème n'est présupposé.**

Tu dois identifier toi-même les éventuels dysfonctionnements, incohérences, limitations ou faiblesses architecturales à partir de l'inspection du code et des tests réellement exécutés.

### Méthodologie

1. Examine les différentes étapes du fonctionnement du coach.
2. Vérifie que chaque composant remplit correctement son rôle.
3. Recherche les comportements inattendus ou incohérents.
4. Évalue la qualité du traitement des questions et des réponses.
5. Vérifie la cohérence entre les fonctionnalités annoncées et leur implémentation réelle.
6. Identifie les éventuelles limitations techniques ou architecturales.

### Pour chaque problème découvert

Documente :
- **Identifiant et titre du problème.**
- **Description :** quel comportement a été constaté ?
- **Preuve :** quel code, test ou journal démontre son existence ?
- **Cause racine :** pourquoi ce comportement se produit-il ?
- **Impact :** quelles conséquences pour le fonctionnement du coach ?
- **Gravité :** critique, élevée, moyenne ou faible.
- **Recommandation :** quelle amélioration pourrait résoudre le problème ?

### Règles d'objectivité

- Ne cherche pas à confirmer des problèmes préalablement supposés.
- Ne considère pas une limitation volontaire comme un bug sans justification.
- Distingue les problèmes confirmés des hypothèses.
- Ne déduis pas un dysfonctionnement uniquement de l'absence d'une fonctionnalité.
- Ne fabrique aucun résultat de test.
- Si aucun problème n'est détecté dans un composant, indique-le clairement.
- N'impose pas un nombre minimal de problèmes à identifier.

### Résultat attendu

Produis un tableau récapitulatif de tous les problèmes réellement identifiés, classés par gravité.

Termine par une analyse des causes racines et de leurs éventuelles dépendances.

**Ne modifie aucun code. Le diagnostic doit être entièrement fondé sur les preuves recueillies pendant l'audit.**
## 12. Rapport final

Crée uniquement un document :

`test/docs/AUDIT_FONCTIONNEMENT_COACH.md`

Structure obligatoire :

1. Résumé exécutif.
2. Architecture réelle.
3. Diagramme de séquence.
4. Fonctionnement détaillé de Stockfish.
5. Fonctionnement d'Ollama.
6. Fonctionnement de NVIDIA.
7. Fonctionnement du repli local.
8. Gestion de la mémoire.
9. Présence ou absence de RAG.
10. Classification du coach.
11. Résultats des tests.
12. Problèmes identifiés et causes.
13. Limites techniques.
14. Tableau des fonctionnalités existantes, partielles et absentes.
15. Recommandations d'amélioration, sans les implémenter.

Pour chaque comportement important, cite le chemin du fichier, la fonction et les lignes concernées.

Termine par une section intitulée :

**« Ce que fait réellement mon coach aujourd'hui »**

Explique en langage simple, étape par étape, ce qui se passe lorsqu'un utilisateur pose une question.

Puis réponds explicitement à ces cinq questions :

1. Qui réfléchit réellement aux échecs : Stockfish, le LLM ou le backend ?
2. Qui décide du contenu de la réponse ?
3. Pourquoi le coach n'explique-t-il pas toujours correctement les positions ?
4. Que change réellement le passage d'Ollama à NVIDIA ?
5. Quelles sont les trois principales limitations architecturales du coach actuel ?

**Règle finale : je veux un audit factuel et traçable, pas une présentation marketing du projet. Ne modifie aucun code.**