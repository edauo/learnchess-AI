# 06 — Priorités de correction recommandées

Ces actions sont des recommandations uniquement. Aucune correction de production n’a été appliquée dans ce diagnostic.

| Priorité | Zone | Action recommandée | Vérification d’acceptation |
|---|---|---|---|
| P0 | Environnement de test | Réexécuter l’intégration dans un environnement où asyncio Windows, FastAPI TestClient et `python-chess` peuvent ouvrir leur self-pipe; fixer versions Python/runtime et capturer la pile si le blocage persiste. | Une requête `/api/coach` et une recherche via `Stockfish` terminent avec les mêmes FEN et PV; aucune substitution silencieuse de fournisseur.
| P1 | Routage | Ajouter des formulations françaises pour les plans liés à la position et les objections; conserver une route théorie générale explicite. | Rejouer S01–S10 : S05 déclenche `kind=plan` et une preuve positionnelle; S09 reste `general`; tests de non-régression contre faux routage théorie→position.
| P1 | Trace multi-étapes | Instrumenter de façon contrôlée un identifiant par requête, FEN/trait, route, outils, UCI brut et analyse convertie, passages RAG, messages réellement envoyés, réponse brute, chaque validation/retry et sortie finale; masquer clés et en-têtes. | Une ligne de trace relie toutes les étapes et permet de distinguer brouillon initial, réparation et texte affiché; aucune clé ou donnée d’authentification n’est présente.
| P1 | Validation | Conserver les contrôles stricts, puis élargir les tests sémantiques sur pièces, couleurs, cases, classement des coups et explications d’illégalité; mesurer séparément faux rejets et erreurs acceptées par revue indépendante. | Jeu adversarial inclut les contre-exemples de `campaign_20261122/revue.md`; toute phrase acceptée est vérifiable contre position et preuves, sans bloquer une prose naturelle correcte.
| P1 | Génération | Comparer plusieurs générations réelles pour prompts identiques, modèles disponibles et preuves identiques; séparer la qualité du modèle du fallback et du routage. Ne pas interpréter « validation passée » comme une note de pédagogie. | Répétitions avec prompts, paramètres, sortie, motifs de rejet, contrôle humain aveugle et variance par scénario.
| P2 | RAG | Ajouter des négatifs difficiles tactiques/finales et mesurer pertinence; empêcher les fiches post-partie de primer sur des questions de mat en un; tracer texte/score/documents réellement injectés. | S02 ne sélectionne pas `time_postgame`; S09 sélectionne une fiche sicilienne; le test vérifie l’influence réelle dans le prompt.
| P2 | Conversations | Rejouer S06–S10 avec historique réel, même partie/FEN puis changement de FEN/partie; comparer parcours classique, conversationnel activé et indices. | La relance hérite du thème voulu, n’importe pas des preuves d’un ancien FEN et ne révèle aucun coup en mode guidé.
| P3 | Explication locale | Revoir le texte de secours pour relier question → fait → conséquence et signaler quand les preuves insuffisent, sans répéter automatiquement une continuation moteur. | Évaluation pédagogique indépendante des réponses de secours, distincte de la correction factuelle.

## Ordre conseillé

Commencer par lever le blocage d’exécution pour obtenir des traces live. Ensuite, traiter le routage S05 et mesurer de nouveau le RAG. N’ajuster les prompts ou validateurs qu’après avoir capturé des entrées/sorties exactes et étiqueté les erreurs acceptées et rejetées.
