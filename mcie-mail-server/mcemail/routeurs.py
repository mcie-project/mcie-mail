# -*- coding: utf-8 -*-
"""MCIE Mail Server : ouverture des ports sur les box, routeurs et pare-feu connus.

Source unique : sert à la page « Ouverture des ports » de l'application et aux guides PDF.
Les intitulés exacts peuvent varier légèrement selon la version du micrologiciel.
"""

# (identifiant, nom, catégorie, adresse d'administration, menu de redirection, remarques)
APPAREILS = [
    # ---- Box des fournisseurs d'accès (France, Belgique, Suisse)
    ('freebox', 'Freebox (Pop, Ultra, Delta, Révolution, Mini 4K)', 'Box FAI', 'http://mafreebox.freebox.fr',
     'Paramètres de la Freebox › Mode avancé › Gestion des ports › Ajouter une redirection',
     'Freebox en mode routeur. Si un routeur est derrière : Freebox › DMZ ou redirections vers l\'IP WAN du routeur. '
     'IP fixe : espace abonné › Ma Freebox › Demander une adresse IP fixe V4 full-stack.'),
    ('livebox', 'Orange Livebox (4, 5, 6, 7)', 'Box FAI', 'http://192.168.1.1',
     'Paramètres avancés › Réseau › NAT/PAT › Ajouter (personnalisé : port externe, port interne, protocole TCP, appareil)',
     'Réservez d\'abord l\'IP du serveur : Réseau › DHCP › Baux statiques. Pare-feu Livebox en « Moyen » ou personnalisé.'),
    ('bbox', 'Bouygues Bbox (Fit, Must, Ultym, Miami)', 'Box FAI', 'https://mabbox.bytel.fr (ou http://192.168.1.254)',
     'Services de la box › Redirection de ports (NAT/PAT) › Ajouter une règle',
     'IP fixe du serveur : Réseau local › DHCP › Adresses IP statiques.'),
    ('sfrbox', 'SFR Box (8, 8X, 7, NB6) / RED box', 'Box FAI', 'http://192.168.1.1',
     'Réseau v4 › NAT › Translation de ports › Ajouter',
     'Le pare-feu SFR (Réseau v4 › Pare-feu) doit autoriser les ports ouverts. IPv6 : Réseau v6 › Pare-feu.'),
    ('proximus', 'Proximus Internet Box / b-box 3 (Belgique)', 'Box FAI', 'http://192.168.1.1',
     'Paramètres avancés › Réseau › Redirection de port (Port forwarding) › Ajouter',
     'Proximus bloque le port 25 sortant pour les particuliers : relais authentifié conseillé.'),
    ('voo', 'VOO / Telenet modem (Belgique)', 'Box FAI', 'http://192.168.0.1',
     'Avancé › Redirection de port (Port Forwarding)', 'Port 25 entrant parfois filtré : vérifiez avec le service client.'),
    ('swisscom', 'Swisscom Internet-Box (Suisse)', 'Box FAI', 'http://internetbox.home',
     'Réseau › Paramètres › Redirection de ports › Nouvelle règle', ''),
    ('fritzbox', 'AVM FRITZ!Box', 'Box FAI / Routeur', 'http://fritz.box',
     'Internet › Partages (Freigaben) › Partages de ports › Ajouter un appareil › Nouveau partage › Partage de port',
     'Cochez « Autoriser l\'accès indépendant » pour chaque port.'),
    ('sagemcom', 'Sagemcom / Huawei / ZTE (box opérateur génériques)', 'Box FAI', 'http://192.168.1.1',
     'Réseau / Network › NAT › Port Mapping (ou Virtual Server) › Ajouter',
     'Souvent appelé « Virtual Server » ou « Port Mapping ».'),
    # ---- Routeurs grand public
    ('tplink', 'TP-Link (Archer, Deco)', 'Routeur', 'http://192.168.0.1 ou http://tplinkwifi.net',
     'Avancé › NAT Forwarding › Serveurs virtuels (Virtual Servers) › Ajouter. Deco : application › Plus › Avancé › NAT Forwarding',
     'Port externe = port interne (sauf SMTP 25 → 10025). Réservation IP : Avancé › Réseau › Serveur DHCP › Réservation d\'adresse.'),
    ('netgear', 'Netgear (Nighthawk, Orbi)', 'Routeur', 'http://routerlogin.net',
     'Avancé › Configuration avancée › Redirection de port / Déclenchement de port › Ajouter un service personnalisé', ''),
    ('asus', 'ASUS (RT-, ZenWiFi, ROG)', 'Routeur', 'http://router.asus.com',
     'Réseau étendu (WAN) › Serveur virtuel / Redirection de port › Ajouter un profil', 'Activez « Activer la redirection de port : Oui ».'),
    ('linksys', 'Linksys (Velop, EA)', 'Routeur', 'http://myrouter.local',
     'Sécurité › Applications et jeux › Redirection de port unique › Ajouter', ''),
    ('dlink', 'D-Link', 'Routeur', 'http://192.168.0.1',
     'Avancé › Redirection de port (Port Forwarding) ou Serveur virtuel', ''),
    ('ubiquiti', 'Ubiquiti UniFi (Dream Machine, Cloud Gateway)', 'Routeur', 'https://unifi.ui.com ou https://192.168.1.1',
     'Paramètres › Pare-feu et sécurité › Redirection de ports › Créer', 'Les règles de pare-feu WAN entrant sont créées automatiquement.'),
    ('mikrotik', 'MikroTik (RouterOS)', 'Routeur', 'WinBox ou http://192.168.88.1',
     'IP › Firewall › NAT › + : Chain dstnat, Protocol tcp, Dst. Port, In. Interface WAN ; onglet Action : dst-nat, To Addresses, To Ports',
     'Ajoutez aussi une règle IP › Firewall › Filter « accept » sur la chaîne forward (connection-nat-state=dstnat).'),
    ('synology', 'Synology Router (RT, WRX)', 'Routeur', 'http://router.synology.com',
     'Centre réseau › Redirection de port › Créer', ''),
    ('draytek', 'DrayTek Vigor', 'Routeur', 'http://192.168.1.1',
     'NAT › Open Ports (ou Port Redirection) › Index › Activer', ''),
    ('xiaomi', 'Xiaomi / Tenda / Mercusys', 'Routeur', 'http://192.168.31.1 / http://tendawifi.com / http://mwlogin.net',
     'Paramètres avancés › Redirection de port (Port Forwarding / Virtual Server)', ''),
    # ---- Pare-feu
    ('pfsense', 'pfSense', 'Pare-feu', 'https://IP-du-pfSense',
     'Firewall › NAT › Port Forward › Add (Interface WAN, Protocol TCP, Destination WAN address, Redirect target IP/port)',
     'Laissez « Filter rule association : Add associated filter rule ».'),
    ('opnsense', 'OPNsense', 'Pare-feu', 'https://IP-de-OPNsense',
     'Pare-feu › NAT › Redirection de port › + ', 'Règle de filtrage associée : « Ajouter une règle de filtrage associée ».'),
    ('stormshield', 'Stormshield / Fortinet / Sophos / WatchGuard', 'Pare-feu', 'interface web du pare-feu',
     'Stormshield : Politique de sécurité › Translation (NAT) ; Fortinet : Policy & Objects › Virtual IPs puis Firewall Policy ; '
     'Sophos : Rules and policies › NAT rules ; WatchGuard : Firewall › SNAT + règle', 'Créez la translation ET la règle de filtrage autorisant le port.'),
    ('windows', 'VMware Workstation (VM en NAT)', 'Virtualisation', 'Edit › Virtual Network Editor',
     'VMnet8 (NAT) › NAT Settings › Port Forwarding › Add', 'Préférez le mode Pont (Bridged) : la VM a alors sa propre IP sur le réseau.'),
]

# FAI : envoi par le port 25 et DNS inverse (PTR) — déterminant pour ne pas finir en indésirables.
FAI = [
    ('Free', 'Bloqué par défaut ; déblocable : espace abonné › Ma Freebox › « Blocage du port 25 sortant » (désactiver)',
     'Possible : espace abonné › Ma Freebox › « Personnaliser mon reverse DNS » (IP fixe Full-Stack)', 'smtp.free.fr:465'),
    ('Orange / Sosh', 'Bloqué pour les particuliers', 'Non (offres Pro uniquement)', 'smtp.orange.fr:465'),
    ('SFR / RED', 'Bloqué pour les particuliers', 'Non (offres Pro uniquement)', 'smtp.sfr.fr:465'),
    ('Bouygues Telecom', 'Bloqué par défaut ; déblocage parfois possible depuis l\'espace client', 'Non (offres Pro uniquement)', 'smtp.bbox.fr:587'),
    ('Proximus / VOO / Telenet', 'Bloqué pour les particuliers', 'Non', 'relais du FAI'),
    ('Fibre/ADSL Pro, OVH, Scaleway, IP fixe pro', 'Ouvert en général', 'Oui, depuis l\'espace client', 'non nécessaire'),
]


def ports_a_ouvrir(cfg):
    """[(service, port externe, port interne)] selon la configuration actuelle."""
    from .core import port
    return [('SMTP (réception)', 25, port(cfg, 'smtp')), ('SMTPS (envoi SSL)', port(cfg, 'smtps'), port(cfg, 'smtps')),
            ('Submission (envoi STARTTLS)', port(cfg, 'submission'), port(cfg, 'submission')), ('IMAPS', port(cfg, 'imaps'), port(cfg, 'imaps')),
            ('HTTP (certificat Let\'s Encrypt)', 80, port(cfg, 'http')), ('HTTPS (autoconfig, MTA-STS)', 443, port(cfg, 'https')),
            ('Administration (facultatif, déconseillé depuis Internet)', port(cfg, 'admin'), port(cfg, 'admin'))]


def markdown():
    """Chapitre pour les guides (Markdown)."""
    L = ['| Appareil | Adresse | Menu de redirection | Remarques |', '|---|---|---|---|']
    for _, nom, cat, adr, menu, rem in APPAREILS:
        L.append('| **%s** (%s) | %s | %s | %s |' % (nom, cat, adr.replace('|', '/'), menu.replace('|', '/'), rem.replace('|', '/') or '—'))
    F = ['| Fournisseur | Port 25 sortant | DNS inverse (PTR) personnalisable | Relais authentifié |', '|---|---|---|---|']
    for n, p25, ptr, rel in FAI:
        F.append('| %s | %s | %s | %s |' % (n, p25, ptr, rel))
    return '\n'.join(L), '\n'.join(F)


# Hébergeurs DNS / bureaux d'enregistrement : où modifier les enregistrements pour héberger site et messagerie chez soi.
# (nom, interface, menu DNS, remarques)
HEBERGEURS = [
    ('Amen', 'https://controlpanel.amen.fr', 'Mes services › Noms de domaine › votre domaine › Gérer la zone DNS (DNS avancé)',
     'Si la zone est verrouillée sur l\'hébergement Amen (MX securemail.pro, SPF spf.webapps.net), passez en « DNS personnalisés / zone avancée » avant de modifier.'),
    ('OVHcloud', 'https://www.ovh.com/manager', 'Web Cloud › Noms de domaine › votre domaine › onglet Zone DNS › Ajouter une entrée',
     'Supprimez les MX mx1/mx2/mx3.mail.ovh.net si la messagerie est chez vous. Redirections OVH : onglet « Redirection ».'),
    ('IONOS (1&1)', 'https://my.ionos.fr', 'Domaines & SSL › roue dentée du domaine › DNS › Ajouter un enregistrement',
     'Pour un MX personnalisé : DNS › « Adapter » le courrier sur « Autre fournisseur de messagerie ».'),
    ('Gandi', 'https://admin.gandi.net', 'Noms de domaine › votre domaine › Enregistrements DNS › Ajouter', 'LiveDNS doit être actif.'),
    ('o2switch', 'cPanel', 'cPanel › Domaines › Zone Editor › Gérer', 'Routage du courrier : cPanel › Routage des e-mails › « Échangeur de courrier distant ».'),
    ('Hostinger', 'https://hpanel.hostinger.com', 'Domaines › votre domaine › DNS / Serveurs de noms › Gérer les enregistrements DNS', ''),
    ('LWS', 'https://panel.lws.fr', 'Mes domaines › Gérer › Zone DNS', ''),
    ('Infomaniak', 'https://manager.infomaniak.com', 'Domaines › votre domaine › Zone DNS › Ajouter une entrée', ''),
    ('Cloudflare', 'https://dash.cloudflare.com', 'votre site › DNS › Records › Add record',
     'Mettez les enregistrements A de « mail », MX et autoconfig en « DNS only » (nuage GRIS) : le proxy orange bloque IMAP/SMTP.'),
    ('GoDaddy', 'https://dcc.godaddy.com', 'Mes produits › Domaines › DNS › Ajouter un nouvel enregistrement', ''),
    ('Namecheap', 'https://ap.www.namecheap.com', 'Domain List › Manage › Advanced DNS › Add new record',
     'Mail settings : choisir « Custom MX ».'),
    ('Squarespace Domains (ex-Google Domains)', 'https://account.squarespace.com/domains', 'votre domaine › DNS › DNS Settings › Custom records', ''),
    ('Strato', 'https://www.strato.fr/apps/CustomerService', 'Domaines › Gestion des domaines › Paramètres (roue) › Enregistrement A / MX / TXT', ''),
    ('Hostpapa / Bluehost / SiteGround (cPanel)', 'cPanel', 'Domaines › Zone Editor', ''),
]

ENREG_SITE = [('A', '@', 'IP publique de la box', 'site https://domaine'), ('A', 'www', 'IP publique de la box (ou CNAME vers @)', 'site https://www.domaine'),
              ('A', 'mail', 'IP publique de la box', 'serveur de messagerie'), ('MX', '@', '10 mail.domaine.', 'réception du courrier'),
              ('TXT', '@', 'v=spf1 mx a:mail.domaine ip4:IP ~all', 'SPF (anti-spam)'), ('TXT', 'mail._domainkey', 'clé DKIM (page Délivrabilité)', 'signature'),
              ('TXT', '_dmarc', 'v=DMARC1; p=none; rua=mailto:postmaster@domaine', 'DMARC'), ('AAAA', '@ / www / mail', 'IPv6 du serveur (facultatif)', 'à supprimer s\'il pointe ailleurs')]


def markdown_hebergeurs():
    L = ['| Hébergeur | Interface | Menu DNS | Remarques |', '|---|---|---|---|']
    for n, i, m, r in HEBERGEURS:
        L.append('| **%s** | %s | %s | %s |' % (n, i, m, r or '—'))
    E = ['| Type | Nom | Valeur | Rôle |', '|---|---|---|---|'] + ['| %s | `%s` | `%s` | %s |' % x for x in ENREG_SITE]
    return '\n'.join(L), '\n'.join(E)


# DNS local (« split DNS ») : depuis le réseau local, mail.domaine doit donner l'IP LOCALE du serveur.
# Bonne pratique : créer une zone qui porte UNIQUEMENT le nom du serveur (« mail.domaine »), pas tout le domaine :
# sinon le site web, le MX public… ne seraient plus trouvés depuis le réseau local.
DNS_LOCAL = [
    ('Windows Server — Active Directory (contrôleur de domaine)', 'Gestionnaire DNS (dnsmgmt.msc)',
     'Zones de recherche directes › clic droit › Nouvelle zone › Zone principale, stockée dans Active Directory › nom « mail.domaine » ; '
     'dans la zone : Nouvel hôte (A) avec le nom VIDE → IP locale du serveur',
     'PowerShell : Add-DnsServerPrimaryZone -Name mail.domaine -ReplicationScope Forest ; '
     'Add-DnsServerResourceRecordA -ZoneName mail.domaine -Name "@" -IPv4Address 192.168.0.2'),
    ('Synology — paquet DNS Server', 'DSM › Centre de paquets › DNS Server',
     'Zones › Créer › Zone maître › Domaine « mail.domaine », IP du serveur maître = IP du NAS ; '
     'ouvrir la zone › Enregistrement de ressource › Créer › A : nom « mail.domaine. » → IP locale du serveur',
     'Résolution › cochez « Activer les redirecteurs » (box ou 1.1.1.1) pour tout le reste.'),
    ('Pi-hole', 'http://pi.hole/admin', 'Local DNS › DNS Records › Domain « mail.domaine » / IP → Add', ''),
    ('AdGuard Home', 'http://IP:3000', 'Filtres › Réécritures DNS › Ajouter : « mail.domaine » → IP locale', ''),
    ('pfSense / OPNsense (Unbound)', 'interface web', 'Services › DNS Resolver (Unbound) › Host Overrides › Add : Host « mail », Domain « domaine », IP',
     ''),
    ('MikroTik', 'WinBox', 'IP › DNS › Static › + : Name « mail.domaine », Address IP locale ; cochez « Allow Remote Requests »', ''),
    ('Debian / Ubuntu (dnsmasq)', 'fichier', '/etc/dnsmasq.d/mcie.conf : « address=/mail.domaine/192.168.0.2 » puis systemctl restart dnsmasq', ''),
    ('Debian (BIND 9)', 'fichier', 'zone « mail.domaine » de type master avec « @ IN A 192.168.0.2 »', ''),
    ('Freebox, Livebox, Bbox, TP-Link…', '—', 'Pas de DNS local configurable : utilisez un des serveurs ci-dessus, ou le fichier hosts de chaque PC',
     'Windows : C:\\Windows\\System32\\drivers\\etc\\hosts (Bloc-notes en administrateur) : « 192.168.0.2 mail.domaine »'),
]

LDAP_TYPES = [
    ('Synology LDAP Server', 'ldap://IP-NAS:389 (StartTLS) ou ldaps://IP-NAS:636', 'dc=inframcie,dc=fr (DSM › LDAP Server › Paramètres › DN de base)',
     'uid=root,cn=users,dc=inframcie,dc=fr', 'uid', '(objectClass=posixAccount)'),
    ('Synology Directory Server (type AD)', 'ldap://IP-NAS:389', 'cn=users,dc=inframcie,dc=lan', 'administrateur@inframcie.lan',
     'sAMAccountName', '(&(objectClass=user)(objectCategory=person))'),
    ('Active Directory (Windows Server)', 'ldap://dc01.domaine.lan:389 (StartTLS) ou ldaps://…:636', 'dc=domaine,dc=lan',
     'compte-service@domaine.lan (simple utilisateur suffit en lecture)', 'sAMAccountName', '(&(objectClass=user)(objectCategory=person)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))'),
    ('OpenLDAP / 389 DS / FreeIPA', 'ldap://serveur:389', 'dc=domaine,dc=fr', 'cn=admin,dc=domaine,dc=fr', 'uid', '(objectClass=inetOrgPerson)'),
]


def markdown_dns_local():
    L = ['| Serveur DNS local | Où | Que faire | Remarques |', '|---|---|---|---|']
    for n, o, q, r in DNS_LOCAL:
        L.append('| **%s** | %s | %s | %s |' % (n, o, q, (r or '—').replace('|', '/')))
    A = ['| Annuaire | Serveur | DN de base | Compte de lecture | Attribut identifiant | Filtre des comptes |', '|---|---|---|---|---|---|']
    for x in LDAP_TYPES:
        A.append('| **%s** | `%s` | `%s` | `%s` | `%s` | `%s` |' % x)
    return '\n'.join(L), '\n'.join(A)
