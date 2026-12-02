# Orchestration et budgets

L’agent lit la question, le FEN affiché et le FEN d’analyse, les coups cités, les derniers coups joués et jusqu’à trois échanges. Il décide à chaque tour quel outil autorisé utiliser ou s’il dispose de preuves suffisantes. Le backend exécute une demande à la fois et renvoie son résultat. Les erreurs d’arguments et de nom d’outil comptent dans le budget. Une répétition identique récupère le même résultat. Le moteur partage un cache de 128 entrées entre demandes pour les recherches du coach. La clé inclut le FEN de départ, l’historique, les racines, MultiPV, la profondeur et la durée. Les résultats renvoyés sont copiés.

| Limite | Par défaut |
|---|---|
| `COACH_AGENT_TOOLS` | 4 appels, réglable de 1 à 6. |
| `COACH_AGENT_SEARCHES` | 4 recherches distinctes, réglable de 1 à 6. Le secours partage le budget. |
| `COACH_AGENT_SECONDS` | 35 secondes, réglable de 2 à 90. Une partie du délai reste disponible pour le secours. |
| Budget Stockfish du coach | 18 demi-coups de profondeur et 0,75 seconde au plus par recherche. Un réglage moteur plus bas s’applique. |
| Appels au fournisseur | Au plus le budget d’outils plus trois tentatives de génération. Une consultation de capacités peut s’ajouter sur défaut de cache et un appel RAG peut utiliser des embeddings selon la configuration. |
| Contexte | 18 000 caractères sérialisés de messages, hors définitions natives fixes. Trois échanges raccourcis, jusqu’à six demi-coups pertinents par preuve, deux extraits documentaires courts. |
| Validation | Une correction de la réponse finale. En cas d’échec du transport, erreur du fournisseur affichée. |

Nature des capacités [Ollama](https://docs.ollama.com/capabilities/tool-calling) et [OpenRouter](https://openrouter.ai/blog/tutorials/tool-calling/). Le backend demande les capacités à l’installation Ollama ou aux endpoints publics du modèle OpenRouter. OpenRouter ne route le mode natif que vers les fournisseurs qui acceptent les paramètres transmis. Une incompatibilité de génération permet le passage au JSON dans le budget du tour. Si la planification demeure inutilisable, l’analyse déterministe se présente comme locale.

En mode guidé positionnel, le backend construit l’indice localement. Le frontend masque la variante et demande à l’API d’analyse de vider la ligne. La barre d’évaluation reste disponible. Les résultats obsolètes sont annulés à la déconnexion et ignorés à l’affichage si la position ou la révision a changé.
