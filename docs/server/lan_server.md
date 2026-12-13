# Serveur LAN — état de l'implémentation V1

- **Statut :** première tranche implémentée ; étape 3 non terminée
- **Entrée :** `aiematour-serveur --config config/config_server.yaml`
- **Transport :** WebSocket avec `asyncio` et `websockets`

## Éléments disponibles

- Chargement strict de `config/serveur.yaml` (`host`, `port`, `triche_autorisee`).
- Démarrage du serveur WebSocket asyncio.
- Handshake `hello` / `welcome`, avec fermeture en cas de version incompatible.
- Identification `connexion` / `connecte`, jetons opaques et rotation du jeton lors d'une reprise.
- Compteur `seq` propre à chaque connexion, fourni par `GestionnaireConnexions`.
- Opérations métier de salon : création, liste, rejoindre, prêt et quitter.
- Limite de deux participants, un salon par joueur, aucun spectateur ; transfert de propriété et fermeture quand le salon est vide.
- Réponses `refus` pour les refus métier ; une opération refusée ne ferme pas la connexion.

## Limites explicites de cette tranche

Cette première livraison ne constitue pas encore un serveur de partie jouable :

- `pret` enregistre l'état mais ne déclenche pas encore la création de partie ni `debut_partie`.
- Les messages `action`, `resync_request` et `abandonner` sont refusés tant que la partie n'est pas démarrée.
- `BoucleServeur` à 20 Hz n'est pas encore démarrée par le point d'entrée réseau ; le pont thread-safe `loop.call_soon_threadsafe` et la diffusion des snapshots restent à intégrer.
- La suspension immédiate, le délai de reprise de 60 secondes et l'abandon à expiration ne sont pas encore reliés au cycle de vie des parties.
- Les deux camps ne sont pas encore raccordés aux actions et snapshots réseau.
- Le mode triche est lu depuis la configuration, mais ses règles ne sont pas encore appliquées au démarrage d'un salon/partie.
- Les notifications d'évolution du salon ne sont pas encore diffusées aux autres participants.

Le tag `lan-server-v1` ne doit donc pas être créé à ce stade. Il sera pertinent après l'intégration du cycle de vie des parties, du transport de jeu et des tests de reconnexion.
Il reste les étapes de: feat_duel_session, feat_reconnection, feat_ws_transport, feat_lobbies, feat_lan_server avant d'arriver à lan-server-v1 !

## Tests

Les tests ajoutés couvrent le gestionnaire de salons, la validation de configuration, le handshake, l'identification et le compteur `seq`. Ils ne prétendent pas couvrir les comportements listés comme non implémentés ci-dessus.
