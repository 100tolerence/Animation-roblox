# Patounes Pop

Tape un pseudo ou un ID Roblox, clique Apply : la tenue actuelle de la personne est chargée,
découpée en R15 (même si elle joue en R6) et joue l'emote.

## Déployer sur Render
1. Mets ces fichiers à la racine d'un dépôt GitHub.
2. Sur Render : New > Web Service, choisis le dépôt.
3. Language : Python 3
4. Build Command : `pip install -r requirements.txt`
5. Start Command : `python Server.py` (majuscule à Server)

En local : `python Server.py` puis http://localhost:10000

## Erreur 403
Si Roblox refuse le serveur, il repasse par le relais public RoProxy (service tiers, non officiel).
Seuls le pseudo ou l'ID y passent. Pour le désactiver : variable d'environnement `RELAIS=0`.
