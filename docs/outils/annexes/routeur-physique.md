---
titre: Configuration du routeur physique pour le serveur MCIE Mail
sous_titre: Box, routeur et pare-feu devant la machine qui héberge MCIE Mail Server et MCIE Webmail — adresse fixe, redirections, Cisco IOS, MikroTik, nftables, pfSense / OPNsense, box opérateur, double NAT, split DNS, vérifications
numero: B
couverture: 06-box-routeur.svg
etiquette: Annexe — Routeur physique
base: mcie-mail-annexe-routeur-physique
---

# Configuration du routeur physique pour le serveur MCIE Mail

> **MCIE Mail pour Debian 13** « trixie ». Cette annexe complète le **guide 4 — Réseau**. Elle s'adresse à la machine physique (PC, mini-PC, portable) ou virtuelle qui héberge les deux applications **MCIE Mail Server** (portail d'administration, Postfix, Dovecot) et **MCIE Webmail**.

## 1. Ce qu'il faut configurer

Devant le serveur, le **routeur physique** (box de l'opérateur, routeur Cisco ou MikroTik, pare-feu pfSense / OPNsense, routeur Linux) doit :

1. donner au serveur une **adresse IP fixe** (bail DHCP statique ou adresse hors plage DHCP) ;
2. **rediriger** les ports publics vers le serveur (NAT / PAT), en **TCP** uniquement ;
3. **ne jamais** exposer l'administration (10999), SSH (22), ManageSieve (4190) ni l'API interne (10998) ;
4. permettre aux postes du réseau local de joindre `mail.domaine` (hairpin NAT ou **split DNS**).

![Box et routeur](images/06-box-routeur.svg)

## 2. La commande `mcie-routeur`

Sur le serveur, la commande **`mcie-routeur`** lit les ports réels de MCIE Mail Server et de MCIE Webmail, détecte l'adresse IP, l'interface, l'adresse MAC et la passerelle, puis affiche **le tableau des redirections et les configurations prêtes à copier** pour chaque type de routeur. Elle ne modifie rien.

```sh
sudo mcie-routeur                     # tout : réception, Let's Encrypt, nomades, webmail
sudo mcie-routeur --minimal           # 25 et 80 seulement
sudo mcie-routeur --sans-webmail      # le webmail reste interne
sudo mcie-routeur --ports-standard    # ajoute 465, 587, 993
sudo mcie-routeur --wan-if Dialer1    # nom de l'interface Internet du routeur Cisco / MikroTik
sudo mcie-routeur --fichier           # enregistre /root/mcie-routeur-HOTE.txt et une copie sur le Bureau
```

## 3. Tableau de référence

| Port externe | Port du serveur | Application | Obligatoire ? |
|---|---|---|---|
| 25 | 10025 | MCIE Mail Server — réception du courrier | **oui** |
| 80 | 10080 | MCIE Mail Server — Let's Encrypt | oui (certificat automatique) |
| 443 | 10443 | MCIE Mail Server — autoconfiguration, MTA-STS | conseillé |
| 10465 (ou 465) | 10465 | MCIE Mail Server — envoi SMTP TLS | si utilisateurs nomades |
| 10587 (ou 587) | 10587 | MCIE Mail Server — envoi STARTTLS | si utilisateurs nomades |
| 10993 (ou 993) | 10993 | MCIE Mail Server — IMAPS | si utilisateurs nomades |
| 10445 | 10445 | **MCIE Webmail** | si webmail depuis Internet |
| — | 10999 | MCIE Mail Server — **administration** | **jamais** |
| — | 22 | SSH | **jamais** (VPN) |

Protocole **TCP** pour toutes les lignes, **IP source : toutes**. Aucun port UDP n'est nécessaire. N'utilisez **jamais** la fonction « DMZ » de la box vers le serveur.

## 4. Étape 1 — Adresse fixe du serveur

Relevez l'adresse MAC et l'adresse IP du serveur :

```sh
ip -br link ; ip -br -4 addr ; ip route show default
```

Puis, sur le routeur, créez une **réservation DHCP** (bail statique) *MAC → IP*, ou fixez l'adresse sur le serveur (`mcie-config`, rubrique Réseau) en dehors de la plage DHCP.

## 5. Cisco IOS / IOS-XE (ISR 1000, 4000, routeurs de TP)

```text
configure terminal
interface GigabitEthernet0/0/0
 description WAN
 ip nat outside
interface GigabitEthernet0/0/1
 description LAN
 ip nat inside
!
ip nat inside source static tcp 192.168.1.20 10025 interface GigabitEthernet0/0/0 25
ip nat inside source static tcp 192.168.1.20 10080 interface GigabitEthernet0/0/0 80
ip nat inside source static tcp 192.168.1.20 10443 interface GigabitEthernet0/0/0 443
ip nat inside source static tcp 192.168.1.20 10465 interface GigabitEthernet0/0/0 10465
ip nat inside source static tcp 192.168.1.20 10587 interface GigabitEthernet0/0/0 10587
ip nat inside source static tcp 192.168.1.20 10993 interface GigabitEthernet0/0/0 10993
ip nat inside source static tcp 192.168.1.20 10445 interface GigabitEthernet0/0/0 10445
!
ip dhcp pool MCIE-MAIL
 host 192.168.1.20 255.255.255.0
 client-identifier 0100.5056.aabb.cc
 default-router 192.168.1.1
end
write memory
```

Remplacez l'adresse, les noms d'interfaces et l'identifiant client (`01` suivi de l'adresse MAC) : **`mcie-routeur` les écrit pour vous**. Si une ACL filtre l'entrée du WAN, autorisez les ports **internes** (10025, 10080…) vers le serveur. Vérifications :

```text
show ip nat translations | include 192.168.1.20
show ip nat statistics
show ip dhcp binding
```

## 6. MikroTik RouterOS

```text
/ip firewall nat add chain=dstnat in-interface=ether1 protocol=tcp dst-port=25 action=dst-nat to-addresses=192.168.1.20 to-ports=10025 comment="MCIE réception"
/ip firewall nat add chain=dstnat in-interface=ether1 protocol=tcp dst-port=80 action=dst-nat to-addresses=192.168.1.20 to-ports=10080 comment="MCIE Let's Encrypt"
/ip firewall nat add chain=dstnat in-interface=ether1 protocol=tcp dst-port=10445 action=dst-nat to-addresses=192.168.1.20 to-ports=10445 comment="MCIE Webmail"
/ip dhcp-server lease add address=192.168.1.20 mac-address=00:50:56:AA:BB:CC comment="MCIE Mail"
```

Une ligne par port du tableau ; la règle de filtre *forward* « accept established, related, dstnat » doit exister (configuration par défaut).

## 7. Routeur Linux (nftables)

```text
table ip nat {
  chain prerouting { type nat hook prerouting priority dstnat;
    iifname "wan0" tcp dport 25 dnat to 192.168.1.20:10025
    iifname "wan0" tcp dport 80 dnat to 192.168.1.20:10080
    iifname "wan0" tcp dport 10445 dnat to 192.168.1.20:10445
  }
  chain postrouting { type nat hook postrouting priority srcnat; oifname "wan0" masquerade }
}
```

Activez le routage : `sysctl -w net.ipv4.ip_forward=1` (et dans `/etc/sysctl.d/`).

## 8. pfSense et OPNsense

**Firewall › NAT › Port Forward › Add** pour chaque ligne : interface **WAN**, protocole **TCP**, destination **WAN address**, port de destination = port externe, **Redirect target IP** = adresse du serveur, **Redirect target port** = port du serveur, *Filter rule association* : **Add associated filter rule**. Réservation : **Services › DHCP Server › LAN › Static mappings**. Pour le réseau local, activez **NAT Reflection** (*System › Advanced › Firewall & NAT*) ou une **Host Override** dans *Services › DNS Resolver*.

## 9. Box opérateur

| Box | Redirections | Réservation DHCP | Port 25 |
|---|---|---|---|
| Freebox | Paramètres › Mode avancé › **Gestion des ports** | Mode avancé › **DHCP › Baux permanents** | espace abonné : désactiver le **blocage du SMTP sortant** ; IP fixe gratuite |
| Livebox | Paramètres avancés › Réseau › **NAT/PAT** | Réseau › **DHCP › Baux statiques** | selon l'offre : vérifier le filtrage du port 25 ; relais conseillé pour l'envoi |
| Bbox | Services de la box › **Redirection de ports** | **DHCP › Adresses fixes** | débloquer le port 25 dans l'espace client |
| SFR Box | Réseau › **NAT – Translation de ports** | **DHCP › IP statiques** | débloquer le port 25 dans l'espace client |

Pour chaque ligne du tableau : port externe, IP du serveur, port interne, TCP. Le détail écran par écran est dans le **guide 4, § 5**.

## 10. Double NAT (box + routeur)

Deux solutions :

- **box en mode bridge** (ou DMZ de la box **vers le routeur**, jamais vers le serveur) : seul le routeur fait le NAT ;
- **deux niveaux de redirection** : sur la box, ports publics → adresse WAN du routeur (mêmes ports) ; sur le routeur, ports → serveur.

## 11. Accès depuis le réseau local

Si un poste interne n'atteint pas `mail.domaine` alors que l'extérieur y arrive, le routeur ne fait pas de *hairpin NAT*. Créez un **enregistrement DNS local** (split DNS) `mail.domaine → IP du serveur` sur le DNS interne (Synology DNS Server, Active Directory, box, routeur). Voir le guide 5.

## 12. Vérifications

| Test | Où | Résultat attendu |
|---|---|---|
| `nc -vz mail.domaine 25` | depuis l'extérieur (4G) | `220 … ESMTP` |
| `curl -I http://mail.domaine/.well-known/acme-challenge/test` | extérieur | réponse du serveur (404 normal) |
| `https://mail.domaine:10445` | extérieur | page de connexion **MCIE Webmail** |
| `https://IP:10999` | réseau local seulement | portail **MCIE Mail Server** ; depuis l'extérieur : **aucune réponse** |
| `mc-email-admin --diagnostic` | serveur | tous les contrôles au vert |

En cas de problème : `sudo mcie-reparer`, puis `sudo mcie-rapport` et joignez le fichier à une *Issue* sur [github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail/issues).
