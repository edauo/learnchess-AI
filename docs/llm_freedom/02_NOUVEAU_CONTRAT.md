# Contrat positionnel

Stockfish choisit et évalue des continuations au budget de recherche existant. Python-chess construit les positions, vérifie les variantes et calcule des événements. Le LLM rédige la réponse positionnelle. Une question théorique conserve son circuit sans moteur.

```json
{"answer":"Le calcul propose Nf3 [[e2]]. L’idée est de faire participer une pièce de plus avant d’ouvrir le centre."}
```

`e2` désigne une preuve de la demande en cours. Les marqueurs sont internes et disparaissent avant affichage. Ils accompagnent la phrase factuelle. Le modèle peut choisir l’ordre, la longueur, les comparaisons et les explications, sans politique de nombre de faits. Les hypothèses stratégiques s’annoncent comme des possibilités.

Le contexte direct inclut la question, le FEN d’analyse et le FEN affiché, le trait, le camp demandé, le camp du joueur si connu, les coups récents et demandés, le degré de détail, les derniers échanges et des références documentaires quand elles sont pertinentes. Chaque recherche comporte son FEN racine, sa SAN, sa profondeur, son évaluation du point de vue blanc et ses événements dérivés. Une recherche restreinte à un coup ne prouve pas qu’il est le premier choix parmi tous les coups. Pour un coup passé, les deux FEN peuvent différer. L’historique envoyé par le navigateur est un contexte de dialogue et ne prouve aucun fait.

Le validateur contrôle les clés, les citations, les coups reconnus, leur ordre et les numéros explicitement indiqués. Un score exact, une capture, un échec ou un lien tactique détecté doivent correspondre à une preuve. Pour certaines assertions concrètes, la formulation canonique du fait est requise. Le reste de l’explication est libre. Les termes et patrons détectés sont limités : il ne s’agit pas d’une validation sémantique exhaustive.

Le contexte guidé omet les lignes, scores, réponses antérieures, coups candidats et références documentaires. Le modèle reçoit une piste abstraite et doit produire un indice sans notation ni description précise du coup. Un refus explicite de divulgation est prioritaire. Le serveur contrôle aussi le texte généré. Les vérifications simples de règles ou d’état du plateau restent déterministes.

Un résultat rejeté entraîne au plus une nouvelle génération avec la règle et, si disponible, le fragment en cause. Une erreur de transport n’est pas répétée automatiquement. En cas d’échec final, le motif est conservé et la réponse locale reste une option explicite dans l’interface.
