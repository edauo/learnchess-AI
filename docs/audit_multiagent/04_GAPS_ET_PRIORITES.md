# Écarts, priorités et conclusion

Audit du **21 novembre 2026**, projet actif `test`. Ce document propose un ordre de correction ; **aucune de ces corrections n’a été exécutée**.

## Verdict

Le projet contient **un squelette hybride multi-agent à deux rôles logiques**, avec orchestration conditionnelle, outils partagés, preuves Stockfish, persistance et synthèse. Il ne satisfait pas actuellement l’architecture cible opérationnelle à six spécialistes et à continuité générale.

La base technique Stockfish/RAG/transports fonctionne beaucoup mieux que la chaîne d’analyses spécialisées. Les tests de coordination simulés passent, mais les sorties réelles des deux spécialistes examinés sont rejetées. Le repli classique masque une grande partie de ces échecs et peut à son tour produire des explications fausses.

**Conformité stricte : 42,4 %**, soit **25 critères entièrement satisfaits sur 59 vérifiables**, dans une matrice de 60 critères à poids égal. Un critère est exclu comme NON VÉRIFIABLE. PARTIEL ne reçoit aucun point dans cette mesure stricte. La méthode et les limites de cette pondération sont explicites dans 02 ; ce n’est pas une estimation subjective d’avancement.

## Les trois écarts déterminants

1. **La validation ne garantit pas la cohérence échiquéenne des explications.** T05 interprète un score négatif blanc comme un avantage blanc ; T06 annonce trois points pour un pion ; T10 invente un cavalier en g1 ; T12 réemploie un ancien FEN. Des textes peuvent donc être acceptés ou affichés tout en étant faux. Ce risque touche directement l’apprentissage.
2. **Les spécialistes ne passent pas leurs contrats réels.** OpenRouter reçoit une contrainte JSON générique sans le schéma de Finding dans la requête ; les réponses recopient l’entrée ou inventent une structure. Ollama reçoit le schéma mais produit des demandes UCI non échiquéennes et des claims non fondés. Deux rôles sont câblés ; aucune chaîne spécialisée n’est certifiée opérationnelle dans les essais réels. Quatre rôles attendus sont absents.
3. **La continuité est trop limitée.** Les formulations exactes de l’audit ne sont pas reconnues comme relances ; les spécialistes sont relancés pour « Je ne comprends pas ». Les captures hypothétiques et le retour à un premier argument n’ont pas de résolution structurée. Un workspace par conversation est écrasé ; les changements de fournisseur/profil/mode invalident l’état.

## Ordre recommandé et critères d’acceptation

| Ordre | Priorité | Écart à corriger ultérieurement | Risque actuel | Preuve d’acceptation à exiger |
|---|---|---|---|---|
| 1 | P0 | Cohérence des assertions factuelles et de la position discutée | Mauvais apprentissage ; faits faux mémorisés et répétés | Les contre-exemples T03/T05/T06/T10/T12 doivent être refusés ou corrigés ; contrôle du signe blanc, du bilan matériel, des réponses réellement forcées et de la présence des pièces, y compris en Markdown |
| 2 | P1 | Contrats spécialisés effectivement transmis et respectés par chaque fournisseur | Multi-agent en apparence, repli en pratique | Fight et Defense produisent plusieurs findings valides et spécifiques sur des FEN distincts avec Ollama ET NVIDIA ; distinguer rejet de contrat, défaut de preuve et panne de transport |
| 3 | P1 | Gestionnaire de contexte et références implicites | Confusion de coup, de camp, de sujet et relance inutile | Réussir la conversation C1–C5 exacte ; zéro nouvel appel spécialiste/SF pour une simple reformulation ; branche légale ciblée ou clarification pour une capture ; rappel du premier argument |
| 4 | P1 | Filtrage serveur uniforme de l’historique par partie et position | Un message d’une autre partie peut arriver au synthétiseur lorsque le parcours conversationnel est désactivé | Le test HTTP_HISTORY doit refuser ou retirer le message étranger, indépendamment de COACH_CONVERSATIONAL |
| 5 | P1 | Intention théorie/position/mixte/clarification et supervision fondée sur les faits | Prophylaxie pure envoyée au moteur ; tactique envoyée en théorie ; demandes de plan sans agent | T01 sans SF ; T09 dans une branche tactique ; T11 avec preuves de plateau et documentation ; motifs de sélection traçables au-delà d’un mot-clé |
| 6 | P2 | Partage des preuves et budgets avec le repli, visibilité des erreurs | Calculs et générations ajoutés après échec ; diagnostic ambigu ; latence pouvant dépasser 35 s | Compteurs, raison de repli et provenance de l’analyse visibles ; budget total comprenant le repli ; ni doubles recherches ni état analytique dépendant seulement du fournisseur |
| 7 | P2 | Arbitrage des interprétations contradictoires | La synthèse reçoit une consigne mais pas de décision structurée | Un cas contradictoire contrôlé produit un arbitrage fondé sur la même position ou une incertitude explicite ; aucune opinion ne remplace la preuve |
| 8 | P2 | Spécialisation effective et extension aux quatre agents manquants | Pas de Build, Tactical, Positional ou Conversion Agent | Contrats et responsabilités distincts, activations pertinentes, findings spécifiques réellement validés et synthétisés ; éviter d’ajouter quatre prompts avant que les deux premiers fonctionnent |
| 9 | P2 | Évaluation pédagogique comparative | Les tests verts ne mesurent pas la justesse ou l’utilité | Comparaison classique/hybride avec mêmes positions, mêmes questions, annotations indépendantes, taux de faits faux, continuité, divulgations et latence ; évaluer la simplicité après demande explicite |

Les corrections futures doivent être incrémentales, avec préservation des tests existants de jeu, PGN, historique, moteur, RAG, annotations et indice. Cet audit ne les applique pas et ne propose pas de changement de framework comme substitut à leur validation.

## Réponses obligatoires

### 1. Le projet possède-t-il réellement une architecture multi-agent ?

**PARTIEL.** Il existe une orchestration qui peut appeler séparément Fight et Defense puis transmettre leurs findings à une synthèse. Ce câblage est exécuté avec auteurs simulés. L’architecture cible ne peut cependant pas être déclarée opérationnelle : les spécialistes réels échouent et les quatre autres n’existent pas dans la chaîne.

### 2. Combien d’agents spécialisés sont opérationnels ?

**Deux rôles implémentés, zéro spécialiste certifié opérationnel avec les fournisseurs réels dans cet échantillon, quatre rôles absents.** Les cinq sorties spécialisées de T01–T15 et les deux essais Ollama spécialisés complémentaires sont rejetés. Cela ne prouve pas qu’aucune requête imaginable ne puisse réussir ; cela interdit de revendiquer deux spécialistes opérationnels sur la seule base des tests simulés.

### 3. Le superviseur choisit-il dynamiquement les agents ?

**PARTIEL.** Il choisit conditionnellement zéro, un ou deux rôles avec des regex et un signal de vérification d’échec dans une PV. Ce n’est ni une analyse stratégique générale, ni un arbitre, ni un routeur sémantique couvrant les six dimensions.

### 4. Les agents analysent-ils réellement les données de Stockfish ?

**PARTIEL.** Les données exactes sont réellement envoyées aux appels spécialisés. Les réponses reçues montrent qu’elles sont exposées au modèle. Mais aucune sortie spécialisée réelle n’est validée : une compréhension correcte ou une analyse utile ne peut pas être affirmée. Les observations géométriques préalables sont principalement calculées par les outils déterministes.

### 5. Le RAG est-il intégré correctement ?

**PARTIEL.** La récupération lexicale réelle fonctionne et des fiches pertinentes sont transmises/attribuées. Le RAG hybride est situé après les spécialistes et peut ne pas être atteint lorsqu’ils échouent. Les sources retournées ne constituent pas une validation phrase par phrase ; plusieurs réponses déforment ou mélangent théorie et position. Le dense n’est pas validé en service réel dans cette configuration désactivée.

### 6. Peut-on poursuivre avec un agent sans recommencer le processus ?

**PARTIEL.** Oui pour quelques relances strictes déjà testées, par exemple « Plus simplement ». Non pour la continuité générale attendue : C2 relance les deux spécialistes ; C3 n’a pas de capture résolue ; C5 n’a pas de restauration du premier argument. Le dialogue texte est conservé, ce qui est utile mais insuffisant.

### 7. Le système réutilise-t-il les analyses précédentes ?

**IMPLÉMENTÉ ET TESTÉ**, pour le cache moteur et des preuves de workspace compatibles. Le test C2–C5 n’appelle plus le moteur, et le cache MultiPV sert trois demandes de la série réelle. Limites : un état actif remplacé, identité couplée au fournisseur/mode/profil, cache non explicitement partagé avec le repli et absence d’archive analytique par sujet.

### 8. Les explications stratégiques sont-elles réellement contextualisées ?

**PARTIEL**, avec des cas **DÉFAILLANT**. Elles citent parfois des cibles exactes et des variantes pertinentes. Mais la cohérence n’est pas garantie : signe de score inversé, gain matériel faux, pièce absente, ancien FEN et faux historique. Le contexte existe dans l’entrée ; son respect par la sortie n’est pas assuré.

### 9. Quelles fonctions du coach antérieur risquent d’être affectées ?

- Résolution du coup joué ou de la variante : le parcours hybride contourne des traitements explicites de coach_orchestrator et n’utilise pas tout Conversation.context.
- Analyse historique et comparaison avant/après : références implicites et données de partie moins riches dans la synthèse hybride ; T12/T15 montrent des changements de référence et des replis.
- Continuité et identité fournisseur : un changement peut invalider le workspace alors que les preuves échiquéennes n’ont pas changé.
- Qualité de l’historique : des réponses fausses acceptées sont réinjectées comme matière de conversation.
- Latence et visibilité : les erreurs spécialisées peuvent être silencieusement remplacées par le coach classique ; de nouvelles recherches/générations s’ajoutent.
- Isolation entre parties : filtrage serveur dépendant du drapeau conversationnel.

Le mode local, les indices, les parties sauvegardées, les PGN et le jeu restent sur leurs mécanismes existants, et la régression isolée est verte. Ce constat réduit le risque de rupture technique générale ; il n’annule pas les régressions sémantiques du parcours hybride. Le contrôle final d’indice a effectivement bloqué les divulgations de l’auteur réel.

### 10. Que manque-t-il pour atteindre la cible ?

Des contrats réellement opérants pour les deux fournisseurs, une validation factuelle plus robuste, un gestionnaire de sujets/références et d’analyses réutilisables, un routeur plus fiable, une supervision s’appuyant sur les dimensions de la position, un arbitrage vérifiable, quatre spécialistes supplémentaires et des tests pédagogiques réels comparatifs. Ajouter seulement des fichiers ou des noms d’agents ne suffirait pas.

## Bilan chiffré

- **Conformité stricte : 25/59 = 42,4 %**, méthode détaillée en 02.
- **Régression : 147 réussis, 0 échoué, 0 ignoré** — 134 Python et 13 JavaScript.
- **Scénarios obligatoires T01–T15 : 2 réussis, 13 échoués, 0 non exécuté**, avec la portée de chaque réussite précisée en 03.
- **Continuité C1–C5 instrumentée avec auteurs simulés : 2 réussis, 3 échoués, 0 non exécuté**.
- **Campagne réelle : 13 replis classiques sur 15 requêtes**, 33 appels LLM, zéro finding spécialisé réel accepté. Les deux synthèses hybrides acceptées ont agents=[].
- **Sondes supplémentaires** : transports 2/2 réussis ; contrats spécialisés Ollama 0/2 ; contrôles HTTP 1/2. Non agrégés au taux des quinze scénarios.

L’ordre recommandé est : **fiabilité factuelle → contrats réels Fight/Defense → continuité et isolation → routage/supervision → budgets/arbitrage → extension des agents → comparaison pédagogique**.

## Intégrité du périmètre

Les rapports 01–04 sont les seuls livrables persistants créés pour cet audit. Les bases d’instrumentation sont temporaires. Aucun fichier applicatif, test, corpus, configuration ou dépendance n’a été volontairement modifié. La vérification des empreintes des 116 fichiers surveillés est consignée ci-dessous après contrôle final.

**Contrôle final : les empreintes SHA-256 des 116 fichiers surveillés dans backend, frontend, rag, tests et knowledge sont identiques avant et après l’audit ; zéro fichier modifié ou ajouté dans ces cinq arborescences.** Le dossier d’audit contient exactement les quatre rapports demandés. Les contrôles n’ont pas installé de dépendances ni appliqué de correction.
