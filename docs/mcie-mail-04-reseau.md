> **MCIE Mail 2.5.2** · Guide 4 · 16 décembre 2026 · [PDF](pdf/mcie-mail-04-reseau.pdf) · [HTML](html/mcie-mail-04-reseau.html)

# Guide réseau : ports, box, routeurs et pare-feu

Un serveur de messagerie doit être **joignable depuis Internet** sur le port 25 (réception) et, pour vos utilisateurs nomades, sur les ports IMAPS et SMTP de soumission. Ce guide explique, appareil par appareil, comment rendre le serveur joignable sans exposer le reste du réseau.

> **Raccourci** : sur le serveur, `sudo mcie-routeur` affiche le tableau exact des redirections pour MCIE Mail Server et MCIE Webmail et les configurations prêtes à copier (Cisco IOS, MikroTik, nftables, pfSense / OPNsense, box). Voir l'**annexe B — Configuration du routeur physique**.

## 1. Les ports de MCIE Mail Server

![Ports](images/04-ports.svg)

MCIE écoute sur des **ports non standard** (10025, 10465, 10587, 10993…). Ce choix évite les conflits avec un NAS, un autre serveur ou les services de la box, et permet de faire cohabiter plusieurs serveurs. Il impose une **traduction de port** pour les deux seuls ports que les autres serveurs ne peuvent pas choisir :

- **25** : les autres serveurs de messagerie livrent toujours sur le port 25 → à traduire vers **10025** ;
- **80** : Let's Encrypt valide toujours sur le port 80 → à traduire vers **10080** ;
- **443** (facultatif) : autoconfiguration des clients et MTA-STS → vers **10443**.

Les autres ports (10465, 10587, 10993, 4190) sont redirigés **à l'identique**. Si vous préférez que vos utilisateurs utilisent les ports standard depuis Internet, ajoutez aussi 465→10465, 587→10587 et 993→10993.

Tous les ports se modifient dans **Serveur › Réglages et TLS** ; la page **Serveur › Ports, box, DNS public et local** affiche le tableau exact pour **votre** configuration :

![Page « Ports, box, DNS public et local »](images/captures/ports.png)

| Port public | Port serveur | Protocole | Ouvrir sur Internet ? |
|---|---|---|---|
| 25 | 10025 | TCP | **Oui, obligatoire** pour recevoir |
| 80 | 10080 | TCP | Oui pour Let's Encrypt (sinon certificat fourni à la main) |
| 443 | 10443 | TCP | Facultatif (autoconfiguration, MTA-STS) |
| 10465 (ou 465) | 10465 | TCP | Oui si des utilisateurs envoient depuis l'extérieur |
| 10587 (ou 587) | 10587 | TCP | Idem (variante STARTTLS) |
| 10993 (ou 993) | 10993 | TCP | Oui si des utilisateurs lisent depuis l'extérieur |
| 4190 | 4190 | TCP | Facultatif (filtres Sieve depuis Thunderbird) |
| 10445 | 10445 | TCP | Oui si les utilisateurs ouvrent le **webmail** depuis l'extérieur (guide 10) |
| — | 10999 | TCP | **Non** : administration, réseau local uniquement |

> **Aucun port UDP** n'est nécessaire. N'utilisez **jamais la DMZ de la box vers le serveur** : elle exposerait tous ses ports, y compris l'administration.

## 2. Avant les redirections : une adresse IP fixe pour le serveur

Une redirection pointe vers une adresse IP locale : si le serveur change d'adresse, plus rien n'arrive. Deux solutions :

1. **Bail DHCP statique (réservation)** dans la box ou le routeur : l'adresse MAC du serveur reçoit toujours la même IP. Simple et pratique (TP, maquette).
2. **Adresse statique** sur le serveur, **hors de la plage DHCP** de la box — conseillée en production, car elle ne dépend pas de la box : toutes les commandes (ifupdown ou NetworkManager, DNS, nom complet, vérifications) sont dans le **guide 2, § 4 à § 7 et § 12**.

| Box / routeur | Où réserver l'adresse |
|---|---|
| Freebox | Paramètres de la Freebox › Mode avancé › DHCP › Baux statiques › Ajouter un bail DHCP statique |
| Livebox | Paramètres avancés › Réseau › DHCP › Baux statiques |
| Bbox | Réseau local › DHCP › Adresses IP statiques |
| SFR Box | Réseau v4 › DHCP › Ajouter une adresse statique |
| TP-Link | Avancé › Réseau › Serveur DHCP › Réservation d'adresse |
| pfSense | Services › DHCP Server › LAN › DHCP Static Mappings › Add |
| OPNsense | Services › ISC DHCPv4 › LAN › DHCP Static Mappings (ou Dnsmasq › Hôtes) |

## 3. Trois architectures de référence

### 3.1 Cas 1 — la box seule

![Box seule](images/05-freebox-seule.svg)

Le serveur est branché sur la box (ou sur un commutateur relié à la box). Toutes les redirections se font sur la box, avec la traduction 25→10025 et 80→10080.

### 3.2 Cas 2 — une box et un routeur (double NAT)

![Box + routeur](images/06-box-routeur.svg)

**Règle d'or : une seule traduction de port, sur le dernier appareil avant le serveur.** La box renvoie chaque port public vers le **même** port de l'adresse WAN du routeur (25→25) ; le routeur, lui, traduit vers le serveur (25→10025). Variante plus simple : mettre l'adresse WAN du routeur en **DMZ** sur la box (la DMZ vise alors le routeur, qui a son propre pare-feu, pas le serveur).

### 3.3 Cas 3 — un pare-feu avec DMZ (entreprise, laboratoire, BTS SISR)

![Pare-feu et DMZ](images/07-parefeu-dmz.svg)

Le serveur de messagerie est placé dans un **réseau isolé (DMZ)**. S'il était compromis, l'attaquant n'atteindrait pas directement les postes ni l'Active Directory. Matrice de flux de référence :

| Source | Destination | Ports | Action |
|---|---|---|---|
| Internet (WAN) | serveur (DMZ) | 25→10025, 80→10080, 443→10443, 10465, 10587, 10993 | autoriser (NAT) |
| LAN | serveur (DMZ) | 10993, 10465, 10587, 4190, 10445, **10999** | autoriser |
| serveur (DMZ) | contrôleur AD / NAS (LAN) | 389, 636 (LDAP, LDAPS) | autoriser (si annuaire) |
| serveur (DMZ) | Internet | 25, 465/587 (relais), 53, 80, 443, 123 | autoriser |
| serveur (DMZ) | LAN | tout le reste | **bloquer** |
| Internet | serveur | 10999 (administration) | **bloquer** |

## 4. Modèle de référence d'une redirection

Toutes les box et tous les routeurs demandent les mêmes informations, sous des noms différents (« NAT/PAT », « Redirection de ports », « Serveur virtuel », « Port forwarding », « Partages », « Translation »…).

![Modèle de redirection](images/21-modele-redirection.svg)

| Champ (ce guide) | Autres noms rencontrés |
|---|---|
| Port externe | port public, port WAN, External port, Port de début/fin, Service port |
| Adresse IP de destination | IP interne, appareil, Internal IP, Server IP, Redirect target IP |
| Port interne | port de destination, port local, Internal port, Redirect target port |
| Protocole | TCP, UDP, TCP/UDP (choisir **TCP**) |
| IP source | IP distante, Remote host, Source (laisser **toutes**) |

## 5. Appareil par appareil

Le tableau ci-dessous est la **référence complète** de l'application (page « Ports, box, DNS public et local »). Les intitulés peuvent varier légèrement selon la version du micrologiciel.

| Appareil | Adresse | Menu de redirection | Remarques |
|---|---|---|---|
| **Freebox (Pop, Ultra, Delta, Révolution, Mini 4K)** (Box FAI) | http://mafreebox.freebox.fr | Paramètres de la Freebox › Mode avancé › Gestion des ports › Ajouter une redirection | Freebox en mode routeur. Si un routeur est derrière : Freebox › DMZ ou redirections vers l'IP WAN du routeur. IP fixe : espace abonné › Ma Freebox › Demander une adresse IP fixe V4 full-stack. |
| **Orange Livebox (4, 5, 6, 7)** (Box FAI) | http://192.168.1.1 | Paramètres avancés › Réseau › NAT/PAT › Ajouter (personnalisé : port externe, port interne, protocole TCP, appareil) | Réservez d'abord l'IP du serveur : Réseau › DHCP › Baux statiques. Pare-feu Livebox en « Moyen » ou personnalisé. |
| **Bouygues Bbox (Fit, Must, Ultym, Miami)** (Box FAI) | https://mabbox.bytel.fr (ou http://192.168.1.254) | Services de la box › Redirection de ports (NAT/PAT) › Ajouter une règle | IP fixe du serveur : Réseau local › DHCP › Adresses IP statiques. |
| **SFR Box (8, 8X, 7, NB6) / RED box** (Box FAI) | http://192.168.1.1 | Réseau v4 › NAT › Translation de ports › Ajouter | Le pare-feu SFR (Réseau v4 › Pare-feu) doit autoriser les ports ouverts. IPv6 : Réseau v6 › Pare-feu. |
| **Proximus Internet Box / b-box 3 (Belgique)** (Box FAI) | http://192.168.1.1 | Paramètres avancés › Réseau › Redirection de port (Port forwarding) › Ajouter | Proximus bloque le port 25 sortant pour les particuliers : relais authentifié conseillé. |
| **VOO / Telenet modem (Belgique)** (Box FAI) | http://192.168.0.1 | Avancé › Redirection de port (Port Forwarding) | Port 25 entrant parfois filtré : vérifiez avec le service client. |
| **Swisscom Internet-Box (Suisse)** (Box FAI) | http://internetbox.home | Réseau › Paramètres › Redirection de ports › Nouvelle règle | — |
| **AVM FRITZ!Box** (Box FAI / Routeur) | http://fritz.box | Internet › Partages (Freigaben) › Partages de ports › Ajouter un appareil › Nouveau partage › Partage de port | Cochez « Autoriser l'accès indépendant » pour chaque port. |
| **Sagemcom / Huawei / ZTE (box opérateur génériques)** (Box FAI) | http://192.168.1.1 | Réseau / Network › NAT › Port Mapping (ou Virtual Server) › Ajouter | Souvent appelé « Virtual Server » ou « Port Mapping ». |
| **TP-Link (Archer, Deco)** (Routeur) | http://192.168.0.1 ou http://tplinkwifi.net | Avancé › NAT Forwarding › Serveurs virtuels (Virtual Servers) › Ajouter. Deco : application › Plus › Avancé › NAT Forwarding | Port externe = port interne (sauf SMTP 25 → 10025). Réservation IP : Avancé › Réseau › Serveur DHCP › Réservation d'adresse. |
| **Netgear (Nighthawk, Orbi)** (Routeur) | http://routerlogin.net | Avancé › Configuration avancée › Redirection de port / Déclenchement de port › Ajouter un service personnalisé | — |
| **ASUS (RT-, ZenWiFi, ROG)** (Routeur) | http://router.asus.com | Réseau étendu (WAN) › Serveur virtuel / Redirection de port › Ajouter un profil | Activez « Activer la redirection de port : Oui ». |
| **Linksys (Velop, EA)** (Routeur) | http://myrouter.local | Sécurité › Applications et jeux › Redirection de port unique › Ajouter | — |
| **D-Link** (Routeur) | http://192.168.0.1 | Avancé › Redirection de port (Port Forwarding) ou Serveur virtuel | — |
| **Ubiquiti UniFi (Dream Machine, Cloud Gateway)** (Routeur) | https://unifi.ui.com ou https://192.168.1.1 | Paramètres › Pare-feu et sécurité › Redirection de ports › Créer | Les règles de pare-feu WAN entrant sont créées automatiquement. |
| **MikroTik (RouterOS)** (Routeur) | WinBox ou http://192.168.88.1 | IP › Firewall › NAT › + : Chain dstnat, Protocol tcp, Dst. Port, In. Interface WAN ; onglet Action : dst-nat, To Addresses, To Ports | Ajoutez aussi une règle IP › Firewall › Filter « accept » sur la chaîne forward (connection-nat-state=dstnat). |
| **Synology Router (RT, WRX)** (Routeur) | http://router.synology.com | Centre réseau › Redirection de port › Créer | — |
| **DrayTek Vigor** (Routeur) | http://192.168.1.1 | NAT › Open Ports (ou Port Redirection) › Index › Activer | — |
| **Xiaomi / Tenda / Mercusys** (Routeur) | http://192.168.31.1 / http://tendawifi.com / http://mwlogin.net | Paramètres avancés › Redirection de port (Port Forwarding / Virtual Server) | — |
| **pfSense** (Pare-feu) | https://IP-du-pfSense | Firewall › NAT › Port Forward › Add (Interface WAN, Protocol TCP, Destination WAN address, Redirect target IP/port) | Laissez « Filter rule association : Add associated filter rule ». |
| **OPNsense** (Pare-feu) | https://IP-de-OPNsense | Pare-feu › NAT › Redirection de port › +  | Règle de filtrage associée : « Ajouter une règle de filtrage associée ». |
| **Stormshield / Fortinet / Sophos / WatchGuard** (Pare-feu) | interface web du pare-feu | Stormshield : Politique de sécurité › Translation (NAT) ; Fortinet : Policy & Objects › Virtual IPs puis Firewall Policy ; Sophos : Rules and policies › NAT rules ; WatchGuard : Firewall › SNAT + règle | Créez la translation ET la règle de filtrage autorisant le port. |
| **VMware Workstation (VM en NAT)** (Virtualisation) | Edit › Virtual Network Editor | VMnet8 (NAT) › NAT Settings › Port Forwarding › Add | Préférez le mode Pont (Bridged) : la VM a alors sa propre IP sur le réseau. |

### 5.1 Freebox (Pop, Ultra, Delta, Révolution, Mini 4K)

1. **IPv4 full-stack obligatoire** : beaucoup d'abonnements Free récents sont en **IPv4 partagée** (seule une plage de ports est disponible, sans le port 25). Espace abonné › Ma Freebox › **Demander une adresse IP fixe V4 full-stack**. L'adresse change, la Freebox redémarre.
2. Ouvrez **Freebox OS** : `http://mafreebox.freebox.fr`.
3. **Paramètres de la Freebox › Mode avancé › Gestion des ports › Ajouter une redirection** : IP de destination = serveur, IP source = Toutes, Protocole = TCP, Port de début = Port de fin = 25, Port de destination = 10025. Recommencez pour chaque port.
4. **Port 25 sortant** (pour l'envoi direct) : espace abonné › Ma Freebox › **Blocage du port 25 sortant** › désactiver.
5. **DNS inverse** : espace abonné › Ma Freebox › **Personnaliser mon reverse DNS** › `mail.exemple.fr` (nécessite l'IPv4 full-stack).
6. Freebox suivie d'un routeur : redirigez vers l'IP WAN du routeur, ou **DMZ** vers ce routeur, ou Freebox en **mode bridge** (Paramètres › Mode réseau).

### 5.2 Orange Livebox (4, 5, 6, 7)

1. `http://192.168.1.1` (mot de passe : 8 premiers caractères de la clé Wi-Fi, au départ).
2. Réservez l'IP du serveur : **Paramètres avancés › Réseau › DHCP › Baux statiques**.
3. **Paramètres avancés › Réseau › NAT/PAT › Personnalisé** : nom, port externe 25, port interne 10025, protocole TCP, appareil = le serveur. Enregistrez chaque règle.
4. **Pare-feu** de la Livebox : niveau « Moyen » ou « Personnalisé » (le niveau « Élevé » bloque des ports sortants utiles).
5. Orange bloque le port 25 sortant et ne propose pas de DNS inverse aux particuliers : configurez le **relais SMTP** `smtp.orange.fr:465` avec un compte Orange (guide 5).

### 5.3 Bouygues Bbox (Fit, Must, Ultym, Wi-Fi 7)

1. `https://mabbox.bytel.fr` (ou `http://192.168.1.254`).
2. **Réseau local › DHCP › Adresses IP statiques** pour le serveur.
3. **Services de la box › Redirection de ports (NAT/PAT) › Ajouter une règle** : protocole TCP, port externe, IP et port interne.
4. Port 25 sortant : selon les offres, une règle du **pare-feu de la Bbox** permet de l'autoriser ; sinon relais `smtp.bbox.fr`.

### 5.4 SFR Box (8, 8X, 7) et RED

1. `http://192.168.1.1`, onglet **Réseau v4 › NAT › Translation de ports › Ajouter** : nom, protocole TCP, type « Port », ports externes, IP de destination, ports de destination.
2. **Réseau v4 › Pare-feu** : vérifiez que les ports ouverts ne sont pas bloqués. IPv6 : **Réseau v6 › Pare-feu**.
3. Envoi : relais `smtp.sfr.fr:465` avec un compte SFR si le port 25 sortant est bloqué.

### 5.5 Box et routeurs grand public

| Marque | Chemin exact | Astuce |
|---|---|---|
| **TP-Link Archer** | Avancé › NAT Forwarding › Serveurs virtuels › Ajouter : Port externe 25, IP interne, Port interne 10025, TCP | Deco : application › Plus › Avancé › NAT Forwarding |
| **ASUS** | Réseau étendu (WAN) › Serveur virtuel / Redirection de port › Ajouter un profil | « Activer la redirection de port : Oui » |
| **Netgear** | Avancé › Configuration avancée › Redirection de port › Ajouter un service personnalisé | |
| **FRITZ!Box** | Internet › Partages › Partages de ports › Ajouter un appareil › Nouveau partage | cocher « autoriser l'accès indépendant » |
| **Ubiquiti UniFi** | Paramètres › Pare-feu et sécurité › Redirection de ports › Créer | règle WAN entrante créée automatiquement |
| **Synology RT/WRX** | Centre réseau › Redirection de port › Créer | |
| **Linksys** | Sécurité › Applications et jeux › Redirection de port unique | |
| **D-Link, Tenda, Mercusys, Xiaomi** | Avancé › Serveur virtuel / Port Forwarding | |

### 5.6 pfSense

1. **Firewall › NAT › Port Forward › Add** :
   - Interface : **WAN** ; Address Family : IPv4 ; Protocol : **TCP**
   - Destination : **WAN address** ; Destination port range : **SMTP (25)**
   - Redirect target IP : **172.16.10.20** (alias conseillé : `SRV_MAIL`) ; Redirect target port : **10025**
   - Description : `MCIE SMTP` ; Filter rule association : **Add associated filter rule**
2. Recommencez pour 80→10080, 443→10443, 10465, 10587, 10993. Astuce : un **alias de ports** `PORTS_MAIL_PUBLICS` (10465, 10587, 10993) permet une seule règle sans traduction.
3. **Save › Apply Changes**. Vérifiez **Firewall › Rules › WAN** : les règles associées apparaissent.
4. Accès par le nom depuis le LAN : **System › Advanced › Firewall & NAT › NAT Reflection mode = Pure NAT**, ou mieux, **Services › DNS Resolver › Host Overrides** (guide 5).
5. Si la DMZ est une interface séparée (OPT1), créez les règles DMZ → LAN (LDAP uniquement) et DMZ → any (ports sortants) **au-dessus** d'une règle finale de blocage.

### 5.7 OPNsense

1. **Pare-feu › NAT › Redirection de port › +** : Interface WAN, Protocole TCP, Destination « Adresse WAN », Plage de ports de destination 25, IP cible de redirection 172.16.10.20, Port cible 10025, Règle de filtre associée : **Ajouter une règle de filtrage associée**.
2. **Appliquer les modifications** ; contrôlez **Pare-feu › Règles › WAN**.
3. Réflexion NAT : **Pare-feu › Paramètres › Avancé › Réflexion pour les redirections de port**, ou Unbound › **Remplacements** (Overrides).

### 5.8 MikroTik (RouterOS)

```text
/ip firewall nat
add chain=dstnat in-interface-list=WAN protocol=tcp dst-port=25  action=dst-nat to-addresses=192.168.88.20 to-ports=10025 comment="MCIE SMTP"
add chain=dstnat in-interface-list=WAN protocol=tcp dst-port=80  action=dst-nat to-addresses=192.168.88.20 to-ports=10080 comment="MCIE ACME"
add chain=dstnat in-interface-list=WAN protocol=tcp dst-port=443 action=dst-nat to-addresses=192.168.88.20 to-ports=10443 comment="MCIE HTTPS"
add chain=dstnat in-interface-list=WAN protocol=tcp dst-port=10465,10587,10993 action=dst-nat to-addresses=192.168.88.20 comment="MCIE clients"
/ip firewall filter
add chain=forward connection-nat-state=dstnat action=accept comment="redirections" place-before=0
```

### 5.9 Routeur Linux (nftables)

```text
table ip nat {
  chain prerouting {
    type nat hook prerouting priority dstnat;
    iif "wan0" tcp dport 25  dnat to 192.168.1.20:10025
    iif "wan0" tcp dport 80  dnat to 192.168.1.20:10080
    iif "wan0" tcp dport 443 dnat to 192.168.1.20:10443
    iif "wan0" tcp dport { 10465, 10587, 10993 } dnat to 192.168.1.20
  }
  chain postrouting { type nat hook postrouting priority srcnat; oif "wan0" masquerade }
}
```

Sans oublier une règle `forward` qui accepte `ct status dnat` et `net.ipv4.ip_forward=1`.

### 5.10 Pare-feu d'entreprise

| Produit | Translation | Règle de filtrage |
|---|---|---|
| **Stormshield** | Politique de sécurité › Translation (NAT) : trafic original « Internet → Firewall_out:smtp », après translation « SRV_MAIL:10025 » | Politique de sécurité › Filtrage : autoriser Internet → SRV_MAIL port 10025 |
| **Fortinet FortiGate** | Policy & Objects › Virtual IPs : External IP = WAN, Port forwarding 25 → 10025 | Firewall Policy : WAN → DMZ, destination = la VIP |
| **Sophos Firewall** | Rules and policies › NAT rules (ou assistant « Server access ») | règle de pare-feu associée |
| **WatchGuard** | SNAT 1-to-1 ou « Port Forwarding » dans la stratégie | stratégie SMTP-proxy ou TCP-UDP |
| **Cisco ASA / FTD** | `object network SRV_MAIL` + `nat (dmz,outside) static interface service tcp 10025 smtp` | `access-list OUTSIDE_IN permit tcp any object SRV_MAIL eq 10025` |
| **Windows Server (RRAS)** | Routage et accès distant › NAT › interface publique › Services et ports | — |

## 6. Le pare-feu du serveur (nftables) et fail2ban

L'application configure elle-même `nftables` (page **Protection › Pare-feu**) : seuls les ports configurés sont ouverts, l'administration 10999 peut être limitée à une **liste d'adresses ou de réseaux** (page **Sécurité**). `fail2ban` (page **Protection › fail2ban**) bannit les adresses qui multiplient les échecs (SMTP, IMAP, administration) ; depuis la version 2.1.5, il ne bannit **jamais** le réseau local.

![Couches de sécurité](images/19-securite.svg)

## 7. Fournisseurs d'accès : port 25 et DNS inverse

La **réception** (port 25 entrant) fonctionne chez la plupart des FAI. C'est l'**envoi direct** vers les autres serveurs qui pose problème : beaucoup de FAI bloquent le port 25 **sortant** pour lutter contre les PC infectés qui envoient du spam, et sans **DNS inverse (PTR)** au nom de votre serveur, Outlook.com, Gmail ou Orange classent vos messages en indésirables, voire les refusent.

![FAI et port 25](images/22-fai-port25.svg)

| Fournisseur | Port 25 sortant | DNS inverse (PTR) personnalisable | Relais authentifié |
|---|---|---|---|
| Free | Bloqué par défaut ; déblocable : espace abonné › Ma Freebox › « Blocage du port 25 sortant » (désactiver) | Possible : espace abonné › Ma Freebox › « Personnaliser mon reverse DNS » (IP fixe Full-Stack) | smtp.free.fr:465 |
| Orange / Sosh | Bloqué pour les particuliers | Non (offres Pro uniquement) | smtp.orange.fr:465 |
| SFR / RED | Bloqué pour les particuliers | Non (offres Pro uniquement) | smtp.sfr.fr:465 |
| Bouygues Telecom | Bloqué par défaut ; déblocage parfois possible depuis l'espace client | Non (offres Pro uniquement) | smtp.bbox.fr:587 |
| Proximus / VOO / Telenet | Bloqué pour les particuliers | Non | relais du FAI |
| Fibre/ADSL Pro, OVH, Scaleway, IP fixe pro | Ouvert en général | Oui, depuis l'espace client | non nécessaire |

**Que choisir ?**

- **Port 25 sortant ouvert + PTR personnalisable** (Free full-stack, offres professionnelles, serveur dédié) : envoi **direct**, la meilleure délivrabilité.
- **Sinon** : **relais authentifié** (« smarthost »). Postfix remet les messages au serveur SMTP de votre FAI ou d'un service spécialisé (Brevo, Mailjet, Amazon SES, SMTP2GO, OVHcloud…). Réglage dans **Serveur › Réglages et TLS › Relais SMTP** : serveur, port **465** (SSL/TLS) ou 587, identifiant, mot de passe. N'oubliez pas d'ajouter le relais à votre **SPF** (guide 5).
- La commande `sudo mc-email-admin --reparer` **teste réellement** le port 25 sortant et le relais.

![Envoi direct ou relais](images/03-flux-sortant.svg)

## 8. Adresse IP publique : fixe, dynamique, partagée (CGNAT)

| Situation | Comment le savoir | Que faire |
|---|---|---|
| **IP fixe** | l'adresse ne change jamais (`curl -4 ifconfig.me` à quelques jours d'intervalle) | idéal : enregistrement A fixe et PTR |
| **IP dynamique** | l'adresse change au redémarrage de la box | DNS dynamique (DynDNS) : la box ou un script met à jour l'enregistrement A ; pas de PTR possible → relais |
| **IP partagée / CGNAT** | l'adresse WAN de la box est en 100.64.x.x ou 10.x, ou différente de `ifconfig.me` ; plage de ports limitée (Free) | **impossible de recevoir sur le port 25** : demander une IPv4 dédiée (Free : full-stack ; 4G/5G box : souvent impossible) |

**DNS dynamique** : la plupart des hébergeurs DNS proposent une API (OVHcloud DynHost, Gandi LiveDNS, Cloudflare API, Infomaniak, IONOS, Hostinger…) ; les box Livebox, Bbox, FRITZ!Box et les routeurs ASUS, TP-Link, Synology, pfSense, OPNsense ont un client DynDNS intégré.

## 9. IPv6

Si votre box distribue de l'IPv6, le serveur reçoit une adresse **publique** (pas de NAT en IPv6). Deux règles :

1. Soit vous publiez un enregistrement **AAAA** `mail` et vous ouvrez les ports dans le **pare-feu IPv6** de la box (Freebox : Paramètres › Mode avancé › IPv6 ; Livebox : pare-feu IPv6 ; SFR : Réseau v6 › Pare-feu) — avec un **PTR IPv6**, rarement possible chez les FAI grand public ;
2. Soit vous **n'en publiez pas** : supprimez tout AAAA `@`, `www` ou `mail` qui pointerait ailleurs. Gmail envoie en IPv6 si un AAAA existe, et un AAAA erroné fait échouer la réception.

> Sans PTR IPv6, Gmail refuse souvent les messages **envoyés** en IPv6. L'application génère Postfix en double pile (`inet_protocols = all`) et réécrit `main.cf` à chaque application : une modification manuelle serait perdue. Si votre FAI ne permet pas de PTR IPv6, désactivez l'IPv6 sur le serveur (`/etc/sysctl.d/90-ipv6.conf` : `net.ipv6.conf.all.disable_ipv6 = 1`, puis `sudo sysctl --system`) ou utilisez un relais.

## 10. Vérifier depuis l'extérieur

Les tests depuis le réseau local ne prouvent rien (la box peut ne pas faire de NAT loopback). Testez **depuis un téléphone en 4G/5G** (Wi-Fi coupé) ou depuis un serveur extérieur :

```bash
nc -vz mail.exemple.fr 25      # doit afficher « succeeded » / « open »
openssl s_client -connect mail.exemple.fr:10993 -servername mail.exemple.fr </dev/null | head
openssl s_client -starttls smtp -connect mail.exemple.fr:25 -servername mail.exemple.fr </dev/null | head
```

Outils en ligne : MXToolbox (SMTP Test), CheckTLS, internet.nl (test e-mail), le testeur de ports de votre box. Sur le serveur : `sudo mc-email-admin --diagnostic` explique chaque port fermé (paquet absent, service arrêté, configuration non appliquée, port déjà pris).
