# Comparaison avant/après

Les deux séries ont utilisé le même FEN :

`r1bqk2r/ppppbppp/2n2n2/4p3/4P2N/6P1/PPPP1P1P/RNBQKB1R w KQkq - 3 5`

Position reconstruite par `e2e4 e7e5 g1f3 b8c6 g2g3 g8f6 f3h4 f8e7`. Mode automatique. Dix questions enchaînées par fournisseur, avec les trois derniers échanges réussis. Si une réponse échoue, elle n’alimente pas l’historique. Les conversations divergent donc naturellement sur certaines relances. Les recherches sont plafonnées et leur résultat peut varier. Le texte cité est la réponse publique réelle, après validation, ou le message d’erreur affiché.

```powershell
cd test
.venv\Scripts\python.exe -m docs.llm_freedom.compare after
```

Le script utilise Stockfish et les adaptateurs réels. Les captures JSONL détaillées dans `.tmp/` contiennent le prompt, le texte brut, les FEN d’analyse et le résultat public, sans les en-têtes ni les secrets configurés. La capture précédente a été réalisée sur le code d’avant l’intervention. Ce banc appelle le même orchestrateur et le même rendu public que l’API. Les tests automatisés couvrent la route HTTP et l’interface.

| Fournisseur | Avant (10) | Après (10) |
|---|---|---|
| Analyse locale | local: 10 | local: 10 |
| Ollama | local: 2 / ConnectError: 8 | ConnectError: 10 |
| NVIDIA / OpenRouter | local: 2 / discussion_answer_length: 4 / openrouter: 3 / discussion_exact_keys: 1 | http_429: 10 |

## 1. Pourquoi ce coup ?

Le nouveau routage revient avant le dernier coup réel, 4… Be7. Il compare le coup joué à la recherche libre depuis ce FEN. Bien identifier Be7 ne suffit pas : une attaque contre h4 doit être prouvée et la comparaison à budget limité ne révèle pas à elle seule le motif du coup.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Que souhaitez-vous vérifier sur l’échiquier affiché ? Indiquez par exemple un coup, une case ou une menace précise.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nxe4 Bg2 d5 / f8e7, profondeur 17, Be7 d3 d5. Transport : aucun. 

> Coup joué · 4… Be7.
> 
> Stockfish place Nxe4 en tête à cette profondeur.
> 
> En imposant Be7 · 4… Be7 5. d3.
> 
> Écart calculé pour les Noirs · 1,11 pion(s) en faveur de la continuation de référence.
> 
> La réponse calculée illustre une conséquence possible du coup.
> 
> Faits vérifiés
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.

### Ollama

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Que souhaitez-vous vérifier sur l’échiquier affiché ? Indiquez par exemple un coup, une case ou une menace précise.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : tous les coups, profondeur 17, Nxe4 Bg2 d5 / f8e7, profondeur 17, Be7 d3 d5. Transport : prose positionnelle (sans réponse HTTP; RAG, FEN transmis). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Que souhaitez-vous vérifier sur l’échiquier affiché ? Indiquez par exemple un coup, une case ou une menace précise.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : tous les coups, profondeur 17, Nxe4 Bg2 d5 / f8e7, profondeur 17, Be7 d3 d5. Transport : prose positionnelle (429; RAG, FEN transmis). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 2. Pourquoi pas Cf5 ?

Cf5 est reconnu comme la SAN française de Nf5 et analysé comme coup candidat à partir du plateau. Le moteur peut comparer les options. Aucun affichage d’un texte valide ne doit être déduit d’un simple HTTP 200.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Le coach est dédié aux échecs et à leur apprentissage. Pour une question générale qui dépasse les règles et notions disponibles en mode local, sélectionnez Ollama ou NVIDIA.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nc3 d5 d3 / h4f5, profondeur 17, Nf5 Bf8 Bg2. Transport : aucun. 

> Stockfish place Nc3 en tête à cette profondeur.
> 
> À examiner · 5. Nf5.
> 
> En imposant Nf5 · 5. Nf5 5… Bf8.
> 
> Les scores des deux recherches restent proches ou leur ordre varie avec le budget.
> 
> La réponse calculée illustre une conséquence possible du coup.
> 
> Après Nf5, la pièce déplacée attaque fou en e7, pion en g7.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : tous les coups, profondeur 17, Nc3 d5 d3 / h4f5, profondeur 17, Nf5 Bf8 Bg2. Transport : prose positionnelle (sans réponse HTTP; FEN transmis). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `discussion_answer_length`. Moteur : non appelé. Transport : discussion (200). 

> NVIDIA via OpenRouter · La génération a échoué ou la réponse n’a pas passé la validation du coach.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : tous les coups, profondeur 17, Nc3 d5 d3 / h4f5, profondeur 17, Nf5 Bf8 Bg2. Transport : prose positionnelle (429; FEN transmis). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 3. Quel est le plan ?

Le plan reçoit des observations structurelles et ne force pas de PV. Le choix d’un plan précis reste faible sans preuves sur le développement et les ruptures : lire les hypothèses du modèle comme des propositions.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Un plan d’attaque coordonne des pièces contre une cible en créant des menaces successives. Évaluez l’accès à la cible, amenez des renforts et calculez les échanges que l’adversaire peut proposer. Avant une poussée de pion contre le roi, identifiez les pièces qui profiteront de la colonne ouverte.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Pour les Blancs, je n’ai pas établi de cible centrale immédiate à partir des pions. Comparez l’activité des pièces avant de choisir un plan plus précis.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP; RAG). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : prose positionnelle (sans réponse HTTP; RAG, FEN transmis). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `openrouter`. Moteur : non appelé. Transport : discussion (200; RAG). 

> Un plan d’échecs est une suite d’objectifs qui relie une caractéristique de la position (un pion faible, un roi exposé, un fichier ouvert) à une série de coups coordonnés. Il se construit en trois étapes :
> 1. **Identifier la caractéristique clé** – quel est le point faible ou la cible privilégiée ?
> 2. **Amener les pièces** – placer les tours, fous ou cavaliers sur des cases actives qui profitent de cette cible.
> 3. **Créer des menaces successives** – forcer l’adversaire à réagir, gagner du temps et, si possible, ouvrir des lignes avant d’attaquer.
> 
> Les plans varient selon la phase : en ouverture, on suit des idées de développement (contrôle du centre, castling) ; en milieu de partie, on exploite une structure de pions ou un roi mal roqué ; en fin de partie, on vise la promotion ou la suppression de la résistance adverse.
> 
> Erreur fréquente : lancer une attaque sans avoir d’abord sécurisé l’accès aux cases clés ou sans tenir compte d’un contre-jeu central qui pourrait forcer l’abandon de l’attaque sur l’aile.
> 
> Si vous avez une position précise en tête, n’hésitez pas à la décrire ; je pourrai alors vous donner un plan adapté au contexte.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : non appelé. Transport : prose positionnelle (429; RAG, FEN transmis). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 4. Quelle est la menace ?

La nouvelle route calcule une ressource pour le camp qui menace. Le passage fictif du trait est une hypothèse ; présenter la ressource comme une tactique jouable immédiatement serait trompeur.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Une attaque double crée deux menaces simultanées. Un réseau de mat répartit les tâches entre la pièce qui donne échec et celles qui contrôlent les fuites. Vérifiez séparément les réponses à chaque menace, puis cherchez un coup qui neutralise les deux. Pour le mat, vérifiez les fuites, les prises et les interpositions après le dernier échec. Dans l’exemple Lichess 00sHx, après Be6+ Kd8, Qf8# termine la ligne publiée.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, d5 exd5 Nxd5. Transport : aucun. 

> Test de menace · on donne fictivement le trait à l’adversaire. Les possibilités changent après votre vrai coup.
> 
> Ressource calculée pour les Noirs · 5… d5 6. exd5.
> 
> Évaluation · -2,74 (point de vue des Blancs, profondeur 17).
> 
> Principe général · une pièce attaquée peut encore être défendue, déplacée ou échangée.
> 
> Faits vérifiés
> • Après d5, la pièce déplacée attaque pion en e4.
> • d5 avance le pion de d7 à d5. Depuis d5, ce pion contrôle c4, e4.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP; RAG). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : tous les coups, profondeur 17, d5 exd5 Nxd5. Transport : prose positionnelle (sans réponse HTTP; RAG, FEN transmis). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `discussion_answer_length`. Moteur : non appelé. Transport : discussion (200; RAG). 

> NVIDIA via OpenRouter · La génération a échoué ou la réponse n’a pas passé la validation du coach.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : tous les coups, profondeur 17, d5 exd5 Nxd5. Transport : prose positionnelle (429; RAG, FEN transmis). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 5. Que se passe-t-il si je joue h3 ?

La simulation part du plateau après h3. Une réponse doit expliquer ce qui change ou quelle réponse adverse importe, pas seulement rappeler le contrôle de g4.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nd6. Transport : aucun. 

> Après 5. h3, Stockfish envisage d’abord Nxe4 pour les Noirs.
> 
> Nxe4 prend une pièce (pion) en e4.
> 
> Exemple de réponse et de suite · 5… Nxe4 6. d3.
> 
> Évaluation · -2,66 (point de vue des Blancs, profondeur 17).
> 
> h3 avance le pion de h2 à h3. Depuis h3, ce pion contrôle g4.
> 
> Faits vérifiés
> • Après d3, la pièce déplacée attaque cavalier en e4.
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nc5. Transport : aucun. 

> Après 5. h3, Stockfish envisage d’abord Nxe4 pour les Noirs.
> 
> Nxe4 prend une pièce (pion) en e4.
> 
> Exemple de réponse et de suite · 5… Nxe4 6. d3.
> 
> Évaluation · -2,94 (point de vue des Blancs, profondeur 17).
> 
> h3 avance le pion de h2 à h3. Depuis h3, ce pion contrôle g4.
> 
> Faits vérifiés
> • Après d3, la pièce déplacée attaque cavalier en e4.
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nd6. Transport : sélection de faits (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nf6. Transport : prose positionnelle (sans réponse HTTP; RAG, FEN transmis). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `openrouter`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nd6. Transport : sélection de faits (200). 

> Après 5. h3, Stockfish envisage d’abord Nxe4 pour les Noirs.
> 
> Nxe4 prend une pièce (pion) en e4.
> 
> Exemple de réponse et de suite · 5… Nxe4 6. d3.
> 
> Évaluation · -2,66 (point de vue des Blancs, profondeur 17).
> 
> h3 avance le pion de h2 à h3. Depuis h3, ce pion contrôle g4.
> 
> Faits vérifiés
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.
> • Après d3, la pièce déplacée attaque cavalier en e4.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nc5. Transport : prose positionnelle (429; RAG, FEN transmis). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 6. Je ne suis pas convaincu.

La contestation hérite du dernier sujet disponible. La pertinence se mesure à l’explication nouvelle et à son ancrage, pas au nombre de phrases. Si le fournisseur précédent a échoué, le thème retenu peut remonter à un échange antérieur.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Le coach est dédié aux échecs et à leur apprentissage. Pour une question générale qui dépasse les règles et notions disponibles en mode local, sélectionnez Ollama ou NVIDIA.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nf6. Transport : aucun. 

> Après 5. h3, Stockfish envisage d’abord Nxe4 pour les Noirs.
> 
> Nxe4 prend une pièce (pion) en e4.
> 
> Exemple de réponse et de suite · 5… Nxe4 6. d3.
> 
> Évaluation · -2,56 (point de vue des Blancs, profondeur 17).
> 
> h3 avance le pion de h2 à h3. Depuis h3, ce pion contrôle g4.
> 
> Faits vérifiés
> • Après d3, la pièce déplacée attaque cavalier en e4.
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `discussion_answer_length`. Moteur : non appelé. Transport : discussion (200). 

> NVIDIA via OpenRouter · La génération a échoué ou la réponse n’a pas passé la validation du coach.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : non appelé. Transport : discussion (429). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 7. Explique plus simplement.

La relance passe un niveau de détail simple et reprend le sujet disponible. Vérifier que l’explication est plus claire, sans perdre le fait principal.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Le coach est dédié aux échecs et à leur apprentissage. Pour une question générale qui dépasse les règles et notions disponibles en mode local, sélectionnez Ollama ou NVIDIA.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nf6. Transport : aucun. 

> Après 5. h3, Stockfish envisage d’abord Nxe4 pour les Noirs.
> 
> Nxe4 prend une pièce (pion) en e4.
> 
> Exemple de réponse et de suite · 5… Nxe4 6. d3.
> 
> Évaluation · -2,72 (point de vue des Blancs, profondeur 17).
> 
> h3 avance le pion de h2 à h3. Depuis h3, ce pion contrôle g4.
> 
> Faits vérifiés
> • Après d3, la pièce déplacée attaque cavalier en e4.
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `discussion_answer_length`. Moteur : non appelé. Transport : discussion (200). 

> NVIDIA via OpenRouter · La génération a échoué ou la réponse n’a pas passé la validation du coach.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : non appelé. Transport : discussion (429). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 8. Explique plus profondément.

La relance passe le niveau approfondi. Une réponse plus longue sans cause supplémentaire ou avec des détails inventés est un échec pédagogique.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> Le coach est dédié aux échecs et à leur apprentissage. Pour une question générale qui dépasse les règles et notions disponibles en mode local, sélectionnez Ollama ou NVIDIA.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nxe4 d3 Nf6. Transport : aucun. 

> Après 5. h3, Stockfish envisage d’abord Nxe4 pour les Noirs.
> 
> Nxe4 prend une pièce (pion) en e4.
> 
> Exemple de réponse et de suite · 5… Nxe4 6. d3.
> 
> Évaluation · -2,80 (point de vue des Blancs, profondeur 17).
> 
> h3 avance le pion de h2 à h3. Depuis h3, ce pion contrôle g4.
> 
> Faits vérifiés
> • Après d3, la pièce déplacée attaque cavalier en e4.
> • d3 avance le pion de d2 à d3. Depuis d3, ce pion contrôle c4, e4.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `discussion_exact_keys`. Moteur : non appelé. Transport : discussion (200). 

> NVIDIA via OpenRouter · La génération a échoué ou la réponse n’a pas passé la validation du coach.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : non appelé. Transport : discussion (429). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 9. Donne-moi un indice.

L’indice ne doit pas donner la SAN, une case ou une ligne. Vérifier qu’il indique un geste mental concret sans répondre à la place du joueur.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nf5 Bf8 d3. Transport : aucun. 

> Comparez les coups calmes. Après chacun, quelle serait la réponse adverse la plus gênante ?

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, d3 d5 Nc3. Transport : aucun. 

> Comparez les coups calmes. Après chacun, quelle serait la réponse adverse la plus gênante ?

### Ollama

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nf5 Bf8 d3. Transport : aucun. 

> Comparez les coups calmes. Après chacun, quelle serait la réponse adverse la plus gênante ?

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : tous les coups, profondeur 15, Nf5 Bf8 Bg2. Transport : prose positionnelle (sans réponse HTTP; FEN transmis). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : tous les coups, profondeur 17, Nf5 Bf8 d3. Transport : aucun. 

> Comparez les coups calmes. Après chacun, quelle serait la réponse adverse la plus gênante ?

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : tous les coups, profondeur 16, d3 d5 Nc3. Transport : prose positionnelle (429; FEN transmis). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## 10. Pourquoi certains grands maîtres privilégient-ils les positions fermées ?

La question générale demeure indépendante du FEN et de Stockfish. Nuancer la prémisse est préférable à une généralisation sur tous les grands maîtres.

### Analyse locale

**Avant.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> La gestion du temps réserve l’effort aux décisions qui changent la nature de la position. L’analyse post-partie identifie pourquoi une décision a échoué. Consacrez plus de temps aux positions forcées et aux décisions irréversibles. Après la partie, notez d’abord les candidats et votre raison de les écarter. Consultez ensuite le moteur pour vérifier le premier point de divergence. Si une reprise semblait forcée, recherchez quel autre coup légal l’adversaire avait et ce qui aurait permis de le remarquer.

**Après.** Fournisseur appelé : `aucun`. Issue : `local`. Moteur : non appelé. Transport : aucun. 

> La gestion du temps réserve l’effort aux décisions qui changent la nature de la position. L’analyse post-partie identifie pourquoi une décision a échoué. Consacrez plus de temps aux positions forcées et aux décisions irréversibles. Après la partie, notez d’abord les candidats et votre raison de les écarter. Consultez ensuite le moteur pour vérifier le premier point de divergence. Si une reprise semblait forcée, recherchez quel autre coup légal l’adversaire avait et ce qui aurait permis de le remarquer.

### Ollama

**Avant.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP; RAG). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

**Après.** Fournisseur appelé : `ollama`. Issue : `ConnectError`. Moteur : non appelé. Transport : discussion (sans réponse HTTP; RAG). 

> Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL.

### NVIDIA / OpenRouter

**Avant.** Fournisseur appelé : `openrouter`. Issue : `openrouter`. Moteur : non appelé. Transport : discussion (200; RAG). 

> Les grands maîtres privilégient souvent les positions fermées car elles offrent un terrain propice à la stratégie à long terme et au jeu positionnel. Dans une position fermée, les pions sont entrelacés, ce qui limite les attaques tactiques immédiates et les combinaisons tactiques. Cela force les joueurs à planifier sur le long terme, à trouver des plans stratégiques et à manœuvrer leurs pièces pour créer des faiblesses dans la structure de pions adverse. Les positions fermées permettent également un meilleur contrôle de l'espace et des cases clés, favorisant la création de plans complexes et la recherche d'avantages subtils qui peuvent se manifester progressivement. En résumé, les positions fermées permettent aux grands maîtres d'exploiter leur compréhension profonde du jeu, leur capacité à planifier et leur sens du positionnel, plutôt que de se reposer sur le calcul tactique immédiat.

**Après.** Fournisseur appelé : `openrouter`. Issue : `http_429`. Moteur : non appelé. Transport : discussion (429; RAG). 

> NVIDIA via OpenRouter · Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.

## Essais NVIDIA avant le quota

Deux passes intermédiaires, au cours de la mise au point, ont permis de lire les réponses brutes du nouveau contrat. Une réponse positionnelle acceptée au plan proposait de préparer le fianchetto du fou vers g2 et reconnaissait qu’aucune cible centrale immédiate n’avait été établie. Elle ne réclamait pas de variante. La piste était pertinente mais insuffisamment développée : elle n’expliquait ni quelle rupture préparer ni comment vérifier que le développement résout le problème.

Une version ultérieure du prompt guidé a donné cet indice accepté : « Quelle pièce adverse pourrait punir votre idée si vous jouez un coup calme ? » Aucun coup n’a été révélé. Une sortie précédente qui nommait des cases et des coups a été rejetée par `guided_disclosure`.

Exemples de refus observés sur des réponses HTTP 200 :

| Demande | Contenu brut observé | Conclusion |
|---|---|---|
| Pourquoi ce coup ? | Le modèle affirme que le fou joué en e7 attaque ou protège le cavalier en h4. | Le fou en e7 n’attaque pas h4 et le cavalier est blanc. Les règles de variante ou de relation positionnelle ont bloqué la réponse. |
| Pourquoi pas Cf5 ? | Le modèle combine Nf5 et des captures, ou cite une preuve qui ne contient pas le coup. | `position_move_or_line_unverified`. Cf5 est légal au FEN affiché, mais cela ne valide pas l’enchaînement annoncé. |
| Que se passe-t-il si je joue h3 ? | Le modèle dit qu’un fou noir placé en g7 serait neutralisé. | La justification n’est pas étayée et aucun fou noir n’occupe g7. La réponse a été bloquée. |
| Explique plus simplement. | Le modèle reproduit presque mot pour mot la réponse précédente. | `repeated_position_answer` dans une passe où le thème était disponible. |
| Donne-moi un indice. | Le modèle nomme d’abord des coups ou des cases. | `guided_disclosure`. Une autre passe a produit l’indice accepté cité ci-dessus. |

Ces réponses ne permettent pas de calculer un taux de succès stable. Les dix appels NVIDIA de la dernière série ont été refusés par OpenRouter avant génération (`http_429`). Les dix appels Ollama n’ont pas atteint un serveur sur le port configuré. Les sorties intermédiaires documentent les comportements observés lorsque le fournisseur répond, pas un résultat attribuable à la série finale.
