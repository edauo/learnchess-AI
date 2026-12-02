# Recommandations pour le coach

Les mesures limitées ne justifient pas le déploiement d’une configuration expérimentale. Aucune note à l’aveugle n’a été importée et le fournisseur Ollama n’a pas répondu.

1. Faire noter les huit textes disponibles avec `blind.html`, puis importer les notes. L’amélioration doit porter sur les causes expliquées, la pertinence et la continuité, avec une exigence d’exactitude. Le style et la longueur ne doivent pas compenser une faute échiquéenne.
2. Rendre Ollama disponible sur l’adresse configurée et vérifier le modèle installé. Le laboratoire utilisera ensuite les mêmes paramètres et consignera le modèle réellement déclaré. Les échecs actuels sont des erreurs de connexion, indépendantes de la technique de prompting.
3. Lancer les trois répétitions sur les vingt scénarios lorsque les conditions et le coût sont confirmés. Comparer D à A à l’intérieur de chaque fournisseur et examiner aussi D–C et C–B. Une moyenne légèrement supérieure sur quelques scénarios ne permet pas une conclusion générale.
4. Examiner les erreurs factuelles avant de choisir une technique. Dans cet essai, des réponses C et D décrivent mal les cases contrôlées par le cavalier f3. Les bonnes démonstrations n’ont pas suffi à empêcher cette erreur. Cette observation invite à évaluer la fidélité aux données séparément de la qualité narrative.
5. Pour une prochaine expérience, réserver des scénarios d’évaluation plus éloignés des exemples pédagogiques et comparer plusieurs tailles de sélection. D a choisi des exemples très proches de S02, ce qui peut favoriser une reprise des formulations. L’augmentation de contexte entraîne également un coût en jetons.
6. Prévoir plusieurs correcteurs indépendants pour estimer l’accord de notation. La version actuelle importe un jeu de notes par réponse et permet de conserver un dossier séparé par évaluation. Les intervalles de bootstrap portent sur les scénarios, sans mesurer un désaccord entre correcteurs.

La baseline a fourni des explications lisibles mais parfois génériques. Le zero-shot pédagogique conserve un contexte plus court que les méthodes à exemples. Le few-shot fixe peut transmettre une image utile, comme le « garage » du cavalier, et inclure des exemples peu liés à la demande. Le few-shot dynamique choisit des références plus proches du sujet, avec un mécanisme reproductible. Son avantage pédagogique reste à mesurer par catégorie de question et par fournisseur.

Le coach de production conserve ses réglages et ses prompts. Une adoption éventuelle nécessitera une décision explicite fondée sur les résultats de la campagne.
