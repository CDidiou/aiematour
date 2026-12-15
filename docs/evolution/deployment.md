# Serveur dédié, empaquetage Windows et pistes d'évolution

- **Statut :** Piste (non planifiée dans `development/roadmap.md`)
- **Domaine :** Déploiement
- **Dernière vérification :** 2026-12-12
- **Documents associés :** `architecture/client_server.md` §2.6, `evolution/server_evolution.md`, `evolution/android_deployment.md`
- **Origine :** repris de `archive/client_server_v1.md` (§10 et §12). Le Raspberry Pi n'est plus l'hôte de la V1 : c'est un exemple de déploiement d'un serveur dédié, une fois le duel hébergé par un joueur validé.

## 1. Serveur dédié sur un Raspberry Pi

- Raspberry Pi 4 ou 5, **en filaire**, avec SSD ou carte SD de qualité (les écritures de journaux usent les cartes). Adresse IP fixe (réservation DHCP dans la box) et nom réseau stable (par exemple `aiematour.local`).
- Python (version cible du projet) dans un environnement virtuel, le paquet installé.
- Service `systemd` dédié, avec un utilisateur sans droits particuliers :

  ```ini
  [Unit]
  Description=Serveur AieMaTour
  After=network-online.target

  [Service]
  User=aiematour
  WorkingDirectory=/opt/aiematour
  ExecStart=/opt/aiematour/venv/bin/python -m aiematour.server --config /opt/aiematour/config/serveur.yaml
  Restart=always

  [Install]
  WantedBy=multi-user.target
  ```

- Un script `deploiement/deployer.sh` (à écrire) copie la nouvelle version, met à jour l'environnement et redémarre le service.
- Aucun port n'est ouvert sur la box : le serveur n'est joignable que depuis la maison.

## 2. Client Windows : empaquetage

- Empaquetage avec **PyInstaller** (`--onedir` d'abord, plus simple à diagnostiquer ; `--onefile` ensuite si souhaité). Le mode « Héberger » lance le serveur depuis le même exécutable.
- Les ressources (images, sons, configuration par défaut) sont retrouvées par un chemin résolu relativement à l'exécutable.
- **SmartScreen / antivirus** : un exécutable non signé déclenche l'avertissement « Windows a protégé votre ordinateur » et parfois des faux positifs. Pour des amis, la procédure « Informations complémentaires » puis « Exécuter quand même » suffit ; elle est décrite dans un petit guide d'installation. Aucune signature de code n'est nécessaire à ce stade.
- **Mises à jour** : le client envoie sa version au handshake. Si elle est trop ancienne, le serveur répond `refus` avec la version attendue. Les clients doivent être à jour quand le protocole change.

## 3. Évolutions possibles

L'architecture est construite pour que ces évolutions ajoutent du code sans modifier le moteur ni les messages existants.

| Évolution | Ce qui est déjà prêt | Ce qu'il faudra ajouter |
|---|---|---|
| **Serveur distant (VPS)** | même programme serveur ; adresse configurable côté client | installer sur le VPS, service `systemd` |
| **TLS (`wss://`)** | le client peut déduire le schéma de l'adresse saisie | reverse proxy (Caddy) devant le serveur, nom de domaine |
| **Comptes** | message `connexion` et jeton de session | mot de passe haché, stockage (SQLite), invitations, limitation des tentatives |
| **Découverte automatique sur le LAN** | liste de salons côté serveur | annonce UDP en broadcast du serveur dédié ou d'un hôte |
| **Mise à jour automatique du client** | version au handshake | téléchargement et remplacement de l'exécutable |
| **Pause et spectateurs** | états de partie explicites | messages et règles dédiés |

Le passage au VPS ne change ni le moteur, ni le protocole, ni le client Pygame : il change l'adresse saisie dans les réglages et ajoute TLS et comptes côté serveur.
