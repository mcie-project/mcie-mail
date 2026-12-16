> **MCIE Mail 2.5.2** · Guide 5 · 16 décembre 2026 · [PDF](pdf/mcie-mail-05-dns.pdf) · [HTML](html/mcie-mail-05-dns.html)

# Guide DNS et délivrabilité

Le DNS dit au monde **où** livrer le courrier de votre domaine (MX) et **qui** a le droit d'envoyer en son nom (SPF, DKIM, DMARC). Un DNS incomplet a deux conséquences : vous ne recevez rien, ou vos messages arrivent dans les **indésirables** de vos correspondants. Ce guide donne les enregistrements exacts, la méthode chez chaque hébergeur connu et la configuration du DNS local.

![Réception d'un message](images/02-flux-entrant.svg)

## 1. Vocabulaire

| Terme | Signification |
|---|---|
| **Bureau d'enregistrement** (registrar) | société où vous avez acheté le domaine (OVHcloud, Gandi, IONOS…) |
| **Hébergeur DNS** | serveurs qui publient la **zone** du domaine (souvent le registrar, parfois Cloudflare…) |
| **Zone DNS** | liste des enregistrements du domaine |
| **A / AAAA** | nom → adresse IPv4 / IPv6 |
| **MX** | serveur qui reçoit le courrier du domaine, avec une priorité (plus petit = prioritaire) |
| **TXT** | texte libre : SPF, DKIM, DMARC, MTA-STS, TLS-RPT, vérifications |
| **CNAME** | alias d'un nom vers un autre nom (jamais sur `@`, jamais vers une IP) |
| **SRV** | découverte automatique d'un service (port + nom) |
| **PTR** (DNS inverse) | adresse IP → nom ; publié par le **propriétaire de l'adresse IP** (votre FAI), pas dans votre zone |
| **TTL** | durée de mise en cache, en secondes (3600 = 1 heure) |
| **@** | le domaine lui-même (`exemple.fr`) ; certains hébergeurs veulent un champ vide |

## 2. Les enregistrements à publier

![Zone DNS de référence](images/08-zone-dns.svg)

La page **Serveur › DNS** de l'application affiche les valeurs exactes pour **chacun de vos domaines** (avec votre clé DKIM) et vérifie ce qui est réellement publié :

![Page DNS : les valeurs à publier](images/captures/dns.png)
 La page **Délivrabilité** donne la correction à faire point par point. Tableau de référence :

| Type | Nom | Valeur | Rôle |
|---|---|---|---|
| A | `@` | `IP publique de la box` | site https://domaine |
| A | `www` | `IP publique de la box (ou CNAME vers @)` | site https://www.domaine |
| A | `mail` | `IP publique de la box` | serveur de messagerie |
| MX | `@` | `10 mail.domaine.` | réception du courrier |
| TXT | `@` | `v=spf1 mx a:mail.domaine ip4:IP ~all` | SPF (anti-spam) |
| TXT | `mail._domainkey` | `clé DKIM (page Délivrabilité)` | signature |
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:postmaster@domaine` | DMARC |
| AAAA | `@ / www / mail` | `IPv6 du serveur (facultatif)` | à supprimer s'il pointe ailleurs |

Enregistrements complémentaires générés par l'application :

| Type | Nom | Valeur | Rôle |
|---|---|---|---|
| TXT | `_mta-sts` | `v=STSv1; id=AAAAMMJJ` | annonce une politique MTA-STS (à changer à chaque modification) |
| TXT | `_smtp._tls` | `v=TLSRPTv1; rua=mailto:postmaster@exemple.fr` | rapports TLS (TLS-RPT) |
| SRV | `_imaps._tcp` | `0 1 10993 mail.exemple.fr.` | découverte IMAPS (RFC 6186, RFC 8314) |
| SRV | `_submissions._tcp` | `0 1 10465 mail.exemple.fr.` | découverte de l'envoi SSL/TLS |
| SRV | `_imap._tcp` et `_submission._tcp` | `0 0 0 .` | « service absent » : interdit l'IMAP et l'envoi non chiffrés |
| CNAME | `autoconfig` | `mail.exemple.fr.` | configuration automatique de Thunderbird (port 443 → 10443) |
| CNAME | `mta-sts` | `mail.exemple.fr.` | page de politique MTA-STS (port 443 → 10443, certificat couvrant ce nom) |

**Règles de saisie** :

- Un nom finissant par un **point** (`mail.exemple.fr.`) est absolu. Certains hébergeurs ajoutent le point eux-mêmes, d'autres ajoutent le domaine : en cas de doute, saisissez seulement `mail` dans le champ « Nom » et vérifiez le résultat avec `dig`.
- Un **seul** enregistrement SPF par nom : fusionnez au lieu d'en ajouter un second (deux SPF = SPF invalide).
- La clé **DKIM** est longue : collez-la d'un seul tenant. Les interfaces qui limitent un TXT à 255 caractères le découpent elles-mêmes en plusieurs chaînes `"…" "…"`, c'est normal.
- Supprimez les **anciens MX** (ceux de l'hébergeur : `mx1.mail.ovh.net`, `mx00.ionos.fr`, `securemail.pro`, etc.) si toute la messagerie passe par votre serveur.
- Pendant la mise en service, baissez le **TTL** à 300 ; remontez-le à 3600 quand tout fonctionne.

## 3. Où modifier la zone : hébergeurs et registrars

| Hébergeur | Interface | Menu DNS | Remarques |
|---|---|---|---|
| **Amen** | https://controlpanel.amen.fr | Mes services › Noms de domaine › votre domaine › Gérer la zone DNS (DNS avancé) | Si la zone est verrouillée sur l'hébergement Amen (MX securemail.pro, SPF spf.webapps.net), passez en « DNS personnalisés / zone avancée » avant de modifier. |
| **OVHcloud** | https://www.ovh.com/manager | Web Cloud › Noms de domaine › votre domaine › onglet Zone DNS › Ajouter une entrée | Supprimez les MX mx1/mx2/mx3.mail.ovh.net si la messagerie est chez vous. Redirections OVH : onglet « Redirection ». |
| **IONOS (1&1)** | https://my.ionos.fr | Domaines & SSL › roue dentée du domaine › DNS › Ajouter un enregistrement | Pour un MX personnalisé : DNS › « Adapter » le courrier sur « Autre fournisseur de messagerie ». |
| **Gandi** | https://admin.gandi.net | Noms de domaine › votre domaine › Enregistrements DNS › Ajouter | LiveDNS doit être actif. |
| **o2switch** | cPanel | cPanel › Domaines › Zone Editor › Gérer | Routage du courrier : cPanel › Routage des e-mails › « Échangeur de courrier distant ». |
| **Hostinger** | https://hpanel.hostinger.com | Domaines › votre domaine › DNS / Serveurs de noms › Gérer les enregistrements DNS | — |
| **LWS** | https://panel.lws.fr | Mes domaines › Gérer › Zone DNS | — |
| **Infomaniak** | https://manager.infomaniak.com | Domaines › votre domaine › Zone DNS › Ajouter une entrée | — |
| **Cloudflare** | https://dash.cloudflare.com | votre site › DNS › Records › Add record | Mettez les enregistrements A de « mail », MX et autoconfig en « DNS only » (nuage GRIS) : le proxy orange bloque IMAP/SMTP. |
| **GoDaddy** | https://dcc.godaddy.com | Mes produits › Domaines › DNS › Ajouter un nouvel enregistrement | — |
| **Namecheap** | https://ap.www.namecheap.com | Domain List › Manage › Advanced DNS › Add new record | Mail settings : choisir « Custom MX ». |
| **Squarespace Domains (ex-Google Domains)** | https://account.squarespace.com/domains | votre domaine › DNS › DNS Settings › Custom records | — |
| **Strato** | https://www.strato.fr/apps/CustomerService | Domaines › Gestion des domaines › Paramètres (roue) › Enregistrement A / MX / TXT | — |
| **Hostpapa / Bluehost / SiteGround (cPanel)** | cPanel | Domaines › Zone Editor | — |

### 3.1 OVHcloud pas à pas

1. **Web Cloud › Noms de domaine › exemple.fr › Zone DNS**.
2. **Ajouter une entrée** › **A** : sous-domaine `mail`, cible = votre IP publique.
3. **Ajouter une entrée** › **MX** : sous-domaine vide, priorité 10, cible `mail.exemple.fr.`. **Supprimez** les MX `mx1/mx2/mx3.mail.ovh.net`.
4. **SPF** : bouton « Ajouter une entrée » › **TXT** (ou l'assistant SPF, sans cocher « autoriser OVH »), sous-domaine vide, valeur de la page Délivrabilité.
5. **DKIM** : TXT, sous-domaine `mail._domainkey`, valeur `v=DKIM1; k=rsa; p=…` (l'assistant DKIM d'OVH concerne ses propres serveurs : ne l'utilisez pas).
6. **DMARC** : TXT (ou l'assistant DMARC), sous-domaine `_dmarc`.
7. La propagation prend de quelques minutes à quelques heures.

### 3.2 Cloudflare : attention au nuage orange

Les enregistrements A de `mail`, `autoconfig` et `mta-sts` doivent être en **« DNS only » (nuage gris)** : le proxy Cloudflare ne transporte que HTTP/HTTPS, il bloque SMTP et IMAP et cache votre vraie IP (Let's Encrypt et les MX échouent). Les MX et les TXT ne sont jamais proxifiés.

### 3.3 Amen, IONOS, Hostinger, o2switch

Ces hébergeurs **verrouillent** souvent la zone sur leurs propres services de messagerie. Passez d'abord la messagerie en « autre fournisseur » / « MX personnalisé » / « zone avancée » (voir la colonne Remarques), sinon vos MX sont remplacés automatiquement.

## 4. Le DNS inverse (PTR)

Le PTR associe votre **adresse IP publique** au nom `mail.exemple.fr`. Il est publié par **le propriétaire de l'adresse** — votre FAI ou votre hébergeur de serveur — et jamais dans votre zone :

| Fournisseur | Où |
|---|---|
| **Free** (IPv4 full-stack) | espace abonné › Ma Freebox › Personnaliser mon reverse DNS |
| **OVHcloud** (serveur, VPS, IP) | Bare Metal Cloud › IP › « … » › Modifier le reverse |
| **Scaleway, Hetzner, Infomaniak, IONOS** (serveurs) | espace client › IP › Reverse DNS / PTR |
| **Orange, SFR, Bouygues** grand public | non disponible (offres Pro, IP fixe) → **relais SMTP** |

Contrôle : `dig -x 82.64.12.34 +short` doit répondre `mail.exemple.fr.`, et `dig mail.exemple.fr +short` doit répondre la même IP (« forward-confirmed reverse DNS »). Le nom annoncé par Postfix (HELO) est le nom du serveur réglé dans l'application.

## 5. SPF, DKIM, DMARC : comment les destinataires décident

![SPF DKIM DMARC](images/10-spf-dkim-dmarc.svg)

- **SPF** liste les serveurs autorisés à envoyer pour le domaine. `mx` autorise les serveurs MX, `a:mail.exemple.fr` le serveur par son nom, `ip4:` une adresse, `include:` les serveurs d'un prestataire (relais, hébergeur du site, newsletter). Terminaison : `~all` (échec « doux », conseillé au début) ou `-all` (refus strict).
- **DKIM** : Rspamd **signe** chaque message sortant avec une clé RSA 2048 bits (sélecteur `mail` par défaut, page **Domaines**). La clé publique est publiée en TXT sur `mail._domainkey`. Si vous réinstallez sans restaurer `/var/lib/rspamd/dkim`, une nouvelle clé est créée : **republiez-la**.
- **DMARC** demande au destinataire de vérifier qu'**au moins un** des deux (SPF ou DKIM) est valide **et aligné** sur le domaine de l'adresse « De : ». Progression conseillée : `p=none` (observation, rapports sur `rua`) → `p=quarantine` après quelques semaines sans erreur → `p=reject`.

![Page Délivrabilité](images/captures/delivrabilite.png)

**Exemples de SPF selon votre situation**

| Situation | SPF |
|---|---|
| envoi direct uniquement | `v=spf1 mx a:mail.exemple.fr ip4:82.64.12.34 ~all` |
| envoi via le relais Free | `v=spf1 mx a:smtp.free.fr ~all` |
| envoi via le relais Orange | `v=spf1 mx include:spf.orange.fr ~all` *(à vérifier : `dig TXT orange.fr`)* |
| site web chez OVHcloud qui envoie aussi | `v=spf1 mx a:mail.exemple.fr include:mx.ovh.com ~all` |
| Brevo / Mailjet / Amazon SES en plus | ajouter `include:spf.brevo.com`, `include:spf.mailjet.com`, `include:amazonses.com` |

> La limite est de **10 recherches DNS** par SPF (`include`, `a`, `mx` comptent) : au-delà, le SPF est invalide.

**Les exigences de Gmail, Yahoo et Microsoft (2024-2025)** pour les expéditeurs : SPF **et** DKIM valides, DMARC publié (au moins `p=none`), PTR cohérent, connexions TLS, taux de plainte faible, désinscription en un clic pour les envois en nombre. MCIE couvre la partie serveur ; le PTR et la réputation de l'IP dépendent de votre accès Internet.

## 6. Listes noires et réputation

La page **Délivrabilité** interroge les principales listes (Spamhaus ZEN, Barracuda, SpamCop…). Les IP **résidentielles** figurent souvent dans la liste **PBL** de Spamhaus (« politique » : adresse de particulier) : ce n'est pas une sanction, mais beaucoup de serveurs refusent alors l'envoi direct. Solutions : retrait sur le site de Spamhaus si votre IP est fixe et que vous avez un PTR, sinon **relais**. Testez avec **mail-tester.com** (envoyez un message à l'adresse indiquée, objectif 10/10) et le bouton « message de test » de la page Délivrabilité.

## 7. Le DNS local (« split DNS »)

![Split DNS](images/09-split-dns.svg)

Depuis votre réseau, `mail.exemple.fr` doit désigner l'**adresse locale** du serveur. Sinon, le PC tente de passer par l'IP publique et la box, qui souvent ne sait pas « revenir » vers le réseau local :

![NAT loopback](images/17-hairpin.svg)

**Bonne pratique** : créez une zone qui porte **uniquement le nom du serveur** (`mail.exemple.fr`), pas tout le domaine. Une zone `exemple.fr` complète dans le DNS local masquerait le site web, les MX publics et tout autre nom que vous n'auriez pas recopié.

| Serveur DNS local | Où | Que faire | Remarques |
|---|---|---|---|
| **Windows Server — Active Directory (contrôleur de domaine)** | Gestionnaire DNS (dnsmgmt.msc) | Zones de recherche directes › clic droit › Nouvelle zone › Zone principale, stockée dans Active Directory › nom « mail.domaine » ; dans la zone : Nouvel hôte (A) avec le nom VIDE → IP locale du serveur | PowerShell : Add-DnsServerPrimaryZone -Name mail.domaine -ReplicationScope Forest ; Add-DnsServerResourceRecordA -ZoneName mail.domaine -Name "@" -IPv4Address 192.168.0.2 |
| **Synology — paquet DNS Server** | DSM › Centre de paquets › DNS Server | Zones › Créer › Zone maître › Domaine « mail.domaine », IP du serveur maître = IP du NAS ; ouvrir la zone › Enregistrement de ressource › Créer › A : nom « mail.domaine. » → IP locale du serveur | Résolution › cochez « Activer les redirecteurs » (box ou 1.1.1.1) pour tout le reste. |
| **Pi-hole** | http://pi.hole/admin | Local DNS › DNS Records › Domain « mail.domaine » / IP → Add | — |
| **AdGuard Home** | http://IP:3000 | Filtres › Réécritures DNS › Ajouter : « mail.domaine » → IP locale | — |
| **pfSense / OPNsense (Unbound)** | interface web | Services › DNS Resolver (Unbound) › Host Overrides › Add : Host « mail », Domain « domaine », IP | — |
| **MikroTik** | WinBox | IP › DNS › Static › + : Name « mail.domaine », Address IP locale ; cochez « Allow Remote Requests » | — |
| **Debian / Ubuntu (dnsmasq)** | fichier | /etc/dnsmasq.d/mcie.conf : « address=/mail.domaine/192.168.0.2 » puis systemctl restart dnsmasq | — |
| **Debian (BIND 9)** | fichier | zone « mail.domaine » de type master avec « @ IN A 192.168.0.2 » | — |
| **Freebox, Livebox, Bbox, TP-Link…** | — | Pas de DNS local configurable : utilisez un des serveurs ci-dessus, ou le fichier hosts de chaque PC | Windows : C:\Windows\System32\drivers\etc\hosts (Bloc-notes en administrateur) : « 192.168.0.2 mail.domaine » |

### 7.1 Windows Server (Active Directory) en PowerShell

```powershell
Add-DnsServerPrimaryZone -Name "mail.exemple.fr" -ReplicationScope "Forest"
Add-DnsServerResourceRecordA -ZoneName "mail.exemple.fr" -Name "@" -IPv4Address "192.168.1.20"
Resolve-DnsName mail.exemple.fr        # doit répondre 192.168.1.20 depuis un poste du domaine
```

### 7.2 Fichier hosts (dépannage d'un seul PC)

| Système | Fichier | Ligne à ajouter |
|---|---|---|
| Windows | `C:\Windows\System32\drivers\etc\hosts` (Bloc-notes **en administrateur**) | `192.168.1.20 mail.exemple.fr` |
| macOS / Linux | `/etc/hosts` (`sudo nano /etc/hosts`) | `192.168.1.20 mail.exemple.fr` |

Puis `ipconfig /flushdns` (Windows) ou `sudo dscacheutil -flushcache` (macOS).

## 8. Le certificat TLS

![Let's Encrypt](images/13-letsencrypt.svg)

Page **Serveur › Réglages et TLS**, trois choix :

![Réglages et TLS](images/captures/reglages-tls.png)


| Type | Quand l'utiliser |
|---|---|
| **Auto-signé** (snakeoil) | essais uniquement : les clients affichent un avertissement, MTA-STS impossible |
| **Let's Encrypt** | cas général : gratuit, renouvelé automatiquement ; nécessite le port 80 → 10080 et l'enregistrement A |
| **Vos fichiers** | certificat d'une autorité commerciale, d'un NAS, d'une PKI interne ou obtenu par validation DNS : boutons « Parcourir… » pour le certificat, la clé privée et la chaîne (PEM ou DER), vérifiés puis installés dans `/etc/ssl/mc-email` |

Le certificat doit couvrir `mail.exemple.fr` (et `mta-sts.exemple.fr`, `autoconfig.exemple.fr` si vous les utilisez). Une option permet de l'utiliser aussi pour l'interface d'administration.

**En ligne de commande** : `sudo mcie-configurer-domaine --email-le vous@gmail.com` demande le certificat Let's Encrypt de `mail.inframcie.fr` (validation par le port 80 → 10080), bascule Postfix et Dovecot dessus, le donne au webmail et installe le script de renouvellement (`/etc/letsencrypt/renewal-hooks/deploy/mc-email`, qui recharge aussi `mcie-webmail`). Il affiche ensuite la zone DNS complète à publier, avec la clé DKIM réelle (guide 9, § 12.1).

## 9. MTA-STS et TLS-RPT (facultatif, recommandé)

MTA-STS oblige les serveurs expéditeurs à utiliser TLS avec un certificat valide pour vous livrer. Il faut : le TXT `_mta-sts`, le nom `mta-sts.exemple.fr` vers le serveur, le port **443 → 10443** et un certificat valide pour ce nom. L'application publie la politique en mode `testing` ; passez en `enforce` quand les rapports TLS-RPT sont propres.

## 10. Vérifier

```bash
dig MX exemple.fr +short                       # 10 mail.exemple.fr.
dig A mail.exemple.fr +short                   # votre IP publique
dig TXT exemple.fr +short | grep spf1          # un seul SPF
dig TXT mail._domainkey.exemple.fr +short      # v=DKIM1; k=rsa; p=…
dig TXT _dmarc.exemple.fr +short               # v=DMARC1; …
dig -x 82.64.12.34 +short                      # mail.exemple.fr.
nslookup -type=mx exemple.fr 1.1.1.1           # depuis Windows
```

Interrogez un résolveur **public** (`@1.1.1.1`, `@8.8.8.8`) pour voir ce que voit Internet, et votre DNS local pour vérifier le split DNS. Outils en ligne : MXToolbox, internet.nl, DMARCian, Google Admin Toolbox (« Check MX »), mail-tester.com.
