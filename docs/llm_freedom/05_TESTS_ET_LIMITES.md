# Tests et limites

Validation automatisée sur Windows : 74 tests Python et 8 tests JavaScript. La suite couvre notamment la légalité et la racine des variantes, la séparation entre recherches indépendantes, les scores, les rejets et la seconde tentative, la SAN française en jeu, la relance liée à son référent, les modes guidés, les fournisseurs indisponibles et les contrôles de fraîcheur côté interface. Les tests de transport injectent des réponses HTTP pour distinguer formats, rejets et erreurs réseau. Ils ne mesurent pas la qualité d’un modèle.

```powershell
cd test
.venv\Scripts\python.exe -m unittest discover -s tests -q
node --test tests/frontend.test.mjs tests/move-annotations.test.mjs
```

Mesures réelles : dix scénarios par mode et par version, voir [les questions, réponses et causes](04_COMPARAISON_AVANT_APRES.md). Stockfish et l’analyse locale ont été utilisables. Sur le port configuré, Ollama a donné `ConnectError`. Aucun serveur n’a été détecté et aucun exécutable Ollama n’a été trouvé dans les emplacements usuels inspectés. Aucune génération réelle ne peut donc être attribuée à `qwen3:0.6b` dans ce chantier. NVIDIA a généré du texte lors des passes intermédiaires et a aussi produit des affirmations concrètes erronées, bloquées par le validateur. La série finale a donné HTTP 429 pour les dix demandes. La cause précise du quota en amont n’a pas été établie.

Limites et suites, par priorité :

1. **Rejouer le même comparatif dès que les fournisseurs répondent.** Démarrer Ollama sur le port prévu dans la configuration et attendre que le quota NVIDIA permette une nouvelle série. Tester les questions sensibles séparément avant une série pour éviter de confondre qualité et indisponibilité.
2. **Élargir les preuves structurées.** Le moteur décrit les lignes trouvées, pas la cause stratégique. Les observations stables sur le développement, les cases faibles et les ruptures sont trop peu nombreuses pour expliquer tous les plans. Il faut enrichir ces preuves avant d’exiger plus de précision du modèle.
3. **Mesurer les faux positifs et faux négatifs du validateur.** Il reconnaît des patrons de langue. Une bonne paraphrase peut être rejetée et une affirmation implicite non reconnue peut passer. Les scores, captures et relations tactiques nécessitent parfois la formulation canonique. Le filtre guidé bloque les notations et plusieurs formulations explicites, mais ne garantit pas la détection de toute paraphrase. Une génération acceptée ne constitue pas une preuve de vérité sémantique.
4. **Étendre le suivi de dialogue avec des cas concrets.** Le routage repose encore sur des règles et trois tours récents. Quand la dernière réponse a échoué, la relance hérite parfois d’un sujet plus ancien. La sélection d’une preuve ne remplace pas le jugement pédagogique sur la question.
