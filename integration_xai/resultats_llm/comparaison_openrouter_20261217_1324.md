# Comparaison sans/avec XAI (openrouter)

## T1 · sans_xai · repli local (fact_material_change)

**Question :** Compare Re8# et Re7 : lequel est le meilleur ?

**Réponse brute du LLM, essai 1** (rejetée : `position_tactical_claim_unverified`)

> **Réponse courte : Re8# est infiniment supérieur — c'est mat en 1. Re7 perd la tour et la partie.**
> 
> ---
> 
> ### Preuves serveur
> 
> | Coup | Évaluation (profondeur 17, point de vue Blancs) | Suite principale |
> |------|--------------------------------------------------|------------------|
> | **Re8#** | **Mat en 1** (`mate: 1`, `winner: "Blancs"`) | 1. Re8# — « Re8# donne échec et mat. » |
> | **Re7** | **–7,30** (`cp: -730`) | 1. Re7 Rxe7 2. Kh2 Re8 3. Kg3 f6 — « Après Re7, la pièce déplacée attaque tour en a7, pion en f7. » puis « Rxe7 capture une pièce (tour) en e7. » et « le bilan matériel a évolué de 5 point(s) en faveur des Noirs ». |
> 
> ---
> 
> ### Pourquoi la différence est abyssale
> 
> - **Re8#** : la tour va en e8, donne échec au roi noir en g8, et aucune case de fuite, aucune interception, aucune capture n'est possible. La partie s'arrête immédiatement — **victoire blanche**.
> - **Re7** : la tour va en e7, *attaque* bien la tour a7 et le pion f7, mais **elle est prise gratuitement** par `Rxe7` (la tour noire en a7). Après l'échange, les Blancs ont perdu une tour (5 points) et se retrouvent dans une finale de pions perdue (évaluation –7,30).
> 
> ---
> 
> ### En résumé
> 
> | Critère | Re8# | Re7 |
> |---------|------|-----|
> | Résultat | **Mat forcé (1 coup)** | Perte de matériel, position perdue |
> | Évaluation moteur | `mate: 1` | `cp: -730` |
> | Risque | Aucun | Perte immédiate de la tour |
> 
> **Conclusion : jouez Re8# et gagnez sur le champ. Re7 est une erreur grossière.**

**Réponse brute du LLM, essai 2** (rejetée : `fact_material_change`)

> **Comparaison factuelle (basée uniquement sur les preuves serveur fournies)**
> 
> | Coup | Évaluation (profondeur 17, point de vue des Blancs) | Suite principale (preuve) | Conséquences matérielles / tactiques |
> |------|---------------------------------------------------|---------------------------|--------------------------------------|
> | **Re8#** | **Mat en 1** (`mate: 1`, `winner: "Blancs"`) — [[e1]] | `1. Re8#` | Donne échec et mat immédiatement — [[e1]], [[e6]]. |
> | **Re7** | **-7,30** (`cp: -730`, pas de mat) — [[e2]] | `1. Re7 Rxe7 2. Kh2 Re8 3. Kg3 f6` | La tour en e7 est capturée (`Rxe7` prend une pièce en e7) — [[e2]], [[e5]]. Après 6 demi-coups, le bilan matériel a basculé de **5 points en faveur des Noirs** — [[e2]]. |
> 
> **Conclusion**  
> - **Re8#** est le seul coup gagnant : il termine la partie sur l’échiquier.  
> - **Re7** perd la tour, laisse les Noirs avec un avantage décisif (≈ 7 pions) et ne mène à aucun mat forcé dans la ligne analysée.
> 
> *Aucune autre variante n’a été fournie pour Re7 ; l’évaluation -7,30 reflète la continuation principale trouvée par le moteur à profondeur 17.*

**Réponse affichée :**

> Comparaison des coups candidats.
> 
> Re8# · mat en 1 pour les Blancs pour le point de vue des Blancs (profondeur 17).
> 
> Re7 · -7,30 pour le point de vue des Blancs (profondeur 17).
> 
> Les scores sont des estimations de recherches distinctes.
> 
> Re8# donne échec et mat.
> 
> Faits vérifiés
> • Rxe7 prend une pièce (tour) en e7.

## T1 · avec_xai · repli local (position_tactical_claim_unverified)

**Question :** Compare Re8# et Re7 : lequel est le meilleur ?

**Réponse brute du LLM, essai 1** (rejetée : `position_tactical_claim_unverified`)

> **Réponse courte**  
> **Re8# est infiniment supérieur : c’est mat en 1.**  
> Re7 perd la tour et mène à une position perdue (≈ –7 pions).
> 
> ---
> 
> ### Ce que disent les faits vérifiés
> 
> | Coup | Résultat immédiat | Suite principale (Stockfish, profondeur 17) | Évaluation (point de vue Blancs) |
> |------|-------------------|---------------------------------------------|----------------------------------|
> | **Re8#** | **Échec et mat** — 0 coup légal pour les Noirs. | Partie terminée (1–0). | **Mat en 1** (score `mate: 1`). |
> | **Re7** | Pas d’échec. Les Noirs ont 19 réponses légales. | 1… **Rxe7** (la tour a7 capture la tour en e7) → les Blancs restent avec un pion de moins et une position sans compensation. | **–7,06** (≈ tour + pion de retard). |
> 
> Les observations techniques confirment :
> - **Re8#** : « donne échec et mat » (preuves `e6`, `e1`, `e7`).
> - **Re7** : « la pièce déplacée attaque tour en a7, pion en f7 » (fourchette géométrique), mais **Rxe7 prend une pièce (tour) en e7** (preuves `e5`, `e2`, `e8`). La fourchette est illusoire car la tour noire sur a7 protège e7.
> 
> ---
> 
> ### Pourquoi Re7 est un leurre
> 
> 1. **La tour noire sur a7 contrôle e7** — dès que la tour blanche va en e7, elle est capturée.  
> 2. **Perte nette de matériel** : après 1. Re7 Rxe7, les Blancs n’ont plus de compensation (le roi noir reste en sécurité, les pions noirs sont intacts).  
> 3. **L’évaluation –7,06** reflète un avantage décisif pour les Noirs (tour + pion), sans contre-jeu blanc.
> 
> ---
> 
> ### Ce qu’il reste à vérifier (si tu veux creuser)
> 
> - **Autres réponses noires après Re7** : Stockfish n’a donné que la ligne principale (Rxe7). D’autres coups (ex. …Rf8, …h6, …g6) existent mais ne changent pas le verdict : la tour blanche reste en prise ou mal placée.  
> - **Lignes de mat alternatives** : ici, Re8# est l’unique mat en 1 ; aucun autre coup ne mate immédiatement.
> 
> ---
> 
> ### En résumé
> 
> - **Re8#** = **coup gagnant immédiat** (mat).  
> - **Re7** = **erreur grossière** (perte de la tour, position perdue).  
> 
> Joue **Re8#** et la partie est finie.

**Réponse brute du LLM, essai 2** (rejetée : `position_tactical_claim_unverified`)

> **Comparaison directe**
> 
> | Coup | Résultat vérifié | Évaluation moteur (prof. 17) | Suite principale |
> |------|------------------|------------------------------|------------------|
> | **Re8#** | **Échec et mat** (0 réponse légale pour les Noirs) | **Mat en 1 pour les Blancs** (score : `mate 1`, gagnant : Blancs) | La partie s’arrête immédiatement. |
> | **Re7** | Pas d’échec ; les Noirs ont 19 coups légaux. La tour en e7 est attaquée par la tour a7. | **−7,06** (point de vue des Blancs) → avantage décisif aux Noirs | 1. Re7 **Rxe7** (capture de la tour) 2. Kh2 h6 3. Kh3 Kf8… Les Blancs restent avec un pion de moins et sans compensation. |
> 
> **Pourquoi Re8# est infiniment supérieur**
> 
> 1. **Re8# termine la partie** : c’est un mat légal, confirmé par le moteur et les faits vérifiés (`e1`, `e6`, `e7`).  
> 2. **Re7 perd la tour** : après 1. Re7, la tour noire en a7 capture en e7 (`e5`, `e2`). Le bilan matériel bascule de ~5 points en faveur des Noirs dans la ligne principale, et l’évaluation chute à −7,06.  
> 3. **Aucun avantage positionnel ne compense la perte de la tour** : la fourchette géométrique depuis e7 (attaque sur a7 et f7) ne crée pas de menace immédiate ; les Noirs capturent simplement la tour et conservent un avantage matériel décisif.
> 
> **Conclusion**  
> **Re8# est le seul coup gagnant** (mat forcé). **Re7 est une gaffe qui perd la tour et la partie**. Il n’y a pas de dilemme : jouez Re8#.

**Réponse affichée :**

> Comparaison des coups candidats.
> 
> Re8# · mat en 1 pour les Blancs pour le point de vue des Blancs (profondeur 17).
> 
> Re7 · -7,06 pour le point de vue des Blancs (profondeur 17).
> 
> Les scores sont des estimations de recherches distinctes.
> 
> Re8# donne échec et mat.
> 
> Faits vérifiés
> • Rxe7 prend une pièce (tour) en e7.

## T3 · sans_xai · repli local (position_move_or_line_unverified)

**Question :** Puis-je jouer Nc6 ?

**Réponse brute du LLM, essai 1** (rejetée : `position_move_or_line_unverified`)

> Non, **Nc6 n'est pas un coup légal** dans cette position.
> 
> **Pourquoi ?**  
> Le seul cavalier noir se trouve sur **f7** (la notation `4n3` au 7e rang place la pièce sur la colonne f). Depuis f7, les cases accessibles au cavalier sont : d6, d8, e5, g5, h6 et h8. La case **c6** n'en fait pas partie.
> 
> **Preuve serveur** : [[e1]] « Nc6 est illégal ou ambigu dans la position affichée. »
> 
> Si tu souhaites bouger ce cavalier, les coups légaux sont **Nd6, Nd8, Ne5, Ng5, Nh6, Nh8**. Veux-tu que j'examine l'un d'eux ou que l'on regarde d'autres candidats pour les Noirs ?

**Réponse brute du LLM, essai 2** (rejetée : `position_move_or_line_unverified`)

> Non, **Nc6 est illégal** dans la position actuelle.
> 
> Le cavalier noir se trouve sur **f7** (la case « n » dans `4n3` du 7ᵉ rang correspond à la colonne f). Depuis f7, les coups légaux de ce cavalier sont :
> 
> - **Nd6**
> - **Nd8**
> - **Ne5**
> - **Ng5**
> - **Nh6**
> - **Nh8**
> 
> Si tu souhaites développer ce cavalier, tu devras choisir parmi ces six cases.

**Réponse affichée :**

> Nc6 est illégal ou ambigu dans la position affichée.

## T3 · avec_xai · repli local (position_move_or_line_unverified)

**Question :** Puis-je jouer Nc6 ?

**Réponse brute du LLM, essai 1** (rejetée : `position_move_or_line_unverified`)

> Non, vous ne pouvez pas jouer **Nc6** dans cette position.
> 
> **Pourquoi ?**  
> Le cavalier noir se trouve sur **e7** et il est **cloué absolument** sur le roi noir (e8) par la tour blanche sur e1. Déplacer ce cavalier (vers c6 ou n'importe quelle autre case) exposerait le roi noir à un échec direct de la tour, ce qui est illégal.
> 
> **Faits vérifiés**  
> - Trait aux Noirs.  
> - Pièces : dame noire a8, roi noir e8, cavalier noir e7, tour blanche e1, roi blanc g1.  
> - Aucun échec en cours.  
> - Clouage absolu du cavalier e7 sur le roi e8 par la tour e1.
> 
> Donc **Nc6 est un coup illégal** tant que le clouage persiste.

**Réponse brute du LLM, essai 2** (rejetée : `position_move_or_line_unverified`)

> Non, vous ne pouvez pas jouer **Nc6** dans cette position.
> 
> **Raison :** Le cavalier noir en **e7** est **cloué absolument** sur le roi en **e8** par la tour blanche en **e1** (même colonne « e »). S'il bouge, le roi se retrouverait en échec direct de la tour — ce qui est illégal.
> 
> **Coups légaux pour les Noirs** (donnée la position) : seulement les coups de roi (ex. Rd8, Rf8, Re7 si la case n'est pas contrôlée) ou des interpositions sur la colonne e (impossible ici), car le cavalier ne peut pas quitter e7.

**Réponse affichée :**

> Nc6 est illégal ou ambigu dans la position affichée.

## T4 · sans_xai · repli local (position_move_or_line_unverified)

**Question :** Explique-moi le coup Re8+.

**Réponse brute du LLM, essai 1** (rejetée : `position_move_or_line_unverified`)

> **Le coup `Re8+` est un sacrifice de tour qui force le mat en deux coups.**
> 
> ### Ce qui se passe concrètement
> 1. **`1. Re8+`** – La tour de **e2** va en **e8** et donne **échec** au roi noir sur g8 (contrôle de la 8ᵉ rangée).  
>    En même temps, cette tour attaque la tour noire sur **a8** le long de la rangée.
> 
> 2. **`1… Rxe8` (forcé)** – Le roi noir n’a aucune case de fuite (f7, h7 occupés par des pions ; f8, h8 contrôlés par la tour en e8). La seule parade est de capturer la tour qui donne l’échec avec la tour de a8.
> 
> 3. **`2. Rxe8#`** – La deuxième tour blanche (celle de **e1**) capture à son tour la tour noire sur **e8** et donne **échec et mat**.  
>    Le roi noir est à nouveau en échec sur la 8ᵉ rangée, sans case de fuite, sans pièce pour interposer et sans possibilité de capturer la tour qui vient de jouer.
> 
> ### Pourquoi ça fonctionne (le mécanisme)
> - **Déviation** : Le premier sacrifice (`Re8+`) attire la tour noire loin de sa colonne (la colonne a) vers la case **e8**, où elle devient une cible.
> - **Double menace** : Après `Rxe8`, la tour noire qui a capturé se trouve sur **e8** et attaque la tour blanche sur **e1** (observation [[e3]]). Mais cette capture laisse la 8ᵉ rangée ouverte pour la deuxième tour blanche, qui donne le mat final.
> - **Mat forcé** : L’évaluation moteur confirme un **mat en 2 pour les Blancs** (profondeur 17, score « mate: 2 » [[e1]]).
> 
> ### En résumé
> `Re8+` n’est pas un simple échec : c’est le coup qui déclenche une combinaison forcée où les deux tours blanches collaborent pour mater le roi noir, la première se sacrifiant pour dévier la tour adverse, la seconde portant le coup fatal.

**Réponse brute du LLM, essai 2** (rejetée : `position_move_or_line_unverified`)

> **Le coup `Re8+` (Tour e2 → e8) est un sacrifice de mat forcé en 2 coups.**
> 
> Voici ce que les analyses serveur confirment factuellement :
> 
> ### 1. Effet immédiat (vérifié par [[e2]], [[e4]], [[e5]])
> *   **Échec au roi noir** sur g8.
> *   **Attaque simultanée de la tour noire en a8** : la tour qui vient d'arriver en e8 « tire » horizontalement sur la tour adverse.
> 
> ### 2. La réponse forcée des Noirs (ligne principale [[e1]])
> Le roi ne peut pas bouger (cases contrôlées ou occupées). La seule capture légale de la pièce qui donne l'échec est **`Rxe8`** (tour a8 × e8).
> 
> ### 3. Conséquence de la capture `Rxe8` (observation [[e3]])
> *   La tour noire se retrouve **en e8**.
> *   Depuis e8, cette tour **attaque la tour blanche restée en e1** (même colonne).
> 
> ### 4. Le coup final : `Rxe8#` (mat [[e1]])
> La tour blanche en e1 capture la tour noire en e8. Ce coup :
> *   capture la dernière pièce qui pouvait interposer ou capturer,
> *   laisse le roi noir sans case de fuite ni pièce de protection,
> *   **constitue un mat** (le roi est en échec par la tour en e8, sans parade possible).
> 
> ---
> 
> ### Évaluation globale ([[e1]])
> **Mat en 2 pour les Blancs** (profondeur 17, point de vue des Blancs). La séquence complète est :
> `1. Re8+ Rxe8 2. Rxe8#`
> 
> ---
> 
> ### En résumé
> `Re8+` fonctionne comme un **leurre (decoy)** : il force la tour noire à venir s'installer sur la case **e8**, case fatale car elle la place sur la ligne de mire de la seconde tour blanche. La capture `Rxe8` est obligatoire (seule parade à l'échec), mais elle livre le mat au coup suivant.

**Réponse affichée :**

> Re8+ est le premier choix de Stockfish à cette profondeur.
> 
> À examiner · 1. Re8+.
> 
> La réponse calculée illustre une conséquence possible du coup.
> 
> Re8+ donne échec.
> 
> Après Re8+, la pièce déplacée attaque tour en a8.
> 
> Faits vérifiés
> • Rxe8 prend une pièce (tour) en e8. La pièce qui prend attaque aussi e1, créant une seconde cible.

## T4 · avec_xai · repli local (budget_epuise)

**Question :** Explique-moi le coup Re8+.

**Réponse affichée :**

> Re8+ est le premier choix de Stockfish à cette profondeur.
> 
> À examiner · 1. Re8+.
> 
> La réponse calculée illustre une conséquence possible du coup.
> 
> Re8+ donne échec.
> 
> Après Re8+, la pièce déplacée attaque tour en a8.
> 
> Faits vérifiés
> • Rxe8 prend une pièce (tour) en e8. La pièce qui prend attaque aussi e1, créant une seconde cible.

## T6 · sans_xai · repli local (budget_epuise)

**Question :** Compare c8=Q et c8=R : lequel est le meilleur ?

**Réponse affichée :**

> Comparaison des coups candidats.
> 
> c8=Q · +0,00 pour le point de vue des Blancs (profondeur 17).
> 
> c8=R · mat en 2 pour les Blancs pour le point de vue des Blancs (profondeur 17).
> 
> Les scores sont des estimations de recherches distinctes.
> 
> c8=Q promeut le pion en dame.

## T6 · avec_xai · repli local (budget_epuise)

**Question :** Compare c8=Q et c8=R : lequel est le meilleur ?

**Réponse affichée :**

> Comparaison des coups candidats.
> 
> c8=Q · +0,00 pour le point de vue des Blancs (profondeur 17).
> 
> c8=R · mat en 2 pour les Blancs pour le point de vue des Blancs (profondeur 17).
> 
> Les scores sont des estimations de recherches distinctes.
> 
> c8=Q promeut le pion en dame.

## S1 · sans_xai · repli local (budget_epuise)

**Question :** Quel est le meilleur coup pour les Blancs ?

**Réponse affichée :**

> Continuation de référence au budget choisi · 1. Ne7+ 1… Kh8 2. Nxc8 2… a5 3. Rc1 3… h5.
> 
> Évaluation · +8,66 (point de vue des Blancs, profondeur 17).
> 
> Faits vérifiés
> • Ne7+ donne échec.
> • Après Ne7+, la pièce déplacée attaque dame en c8.
> • Nxc8 capture une pièce (dame) en c8.
> • Après Nxc8, la pièce déplacée attaque pion en a7.

## S1 · avec_xai · repli local (budget_epuise)

**Question :** Quel est le meilleur coup pour les Blancs ?

**Réponse affichée :**

> Continuation de référence au budget choisi · 1. Ne7+ 1… Kh8 2. Nxc8 2… a5 3. Re1 3… h5.
> 
> Évaluation · +8,90 (point de vue des Blancs, profondeur 17).
> 
> Faits vérifiés
> • Ne7+ donne échec.
> • Après Ne7+, la pièce déplacée attaque dame en c8.
> • Nxc8 capture une pièce (dame) en c8.
> • Après Nxc8, la pièce déplacée attaque pion en a7.
