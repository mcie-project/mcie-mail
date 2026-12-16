---
titre: Installer le schéma MCIE Mail Server sur le Synology en ligne de commande
sous_titre: Attributs mail2 et mcieMailEtat, classe mcieMailCompte — SSH, copie du paquet schéma, installation par script ou à la main, vérification, retour arrière, dépannage
numero: A
couverture: terminal/s05-script.png
---

# Installer le schéma MCIE Mail Server sur le Synology en ligne de commande

Ce guide installe sur le serveur LDAP du Synology (paquet **LDAP Server**) le **schéma MCIE Mail Server** : les attributs **`mail2`** (adresse de la boîte créée par MCIE Mail Server) et **`mcieMailEtat`** (état de la boîte), réunis dans la classe auxiliaire **`mcieMailCompte`**. Sans ce schéma, la page **Messagerie › Boîtes liées (Synology / AD)** de MCIE Mail Server ne peut pas lier les boîtes aux comptes.

Tout se fait **en ligne de commande, en SSH**. Comptez 10 minutes.

> **Ce qu'il ne faut pas faire**
>
> Le fichier `mcie-schema-synology.zip` **n'est pas un paquet DSM** (.spk). Ne l'installez pas par **Centre de paquets › Installation manuelle** : DSM répond « Le fichier est corrompu ou n'est pas valide ». C'est un dossier contenant un script, à lancer en root comme décrit ci-dessous.

Dépôt du projet : **[https://github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail)** (paquet schéma dans `telechargements/`).

## 1. Ce qu'il faut avant de commencer

| Élément | Détail |
|---|---|
| Synology | DSM 7, paquet **LDAP Server** installé et démarré (Centre de paquets) |
| Compte DSM | membre du groupe **administrators** (son mot de passe sert aussi pour `sudo`) |
| Paquet schéma | `mcie-schema-synology.zip` : MCIE Mail Server › **Boîtes liées (Synology / AD)** › **Télécharger le paquet schéma (NAS)** |
| Poste | un terminal avec SSH : **PowerShell** ou **Invite de commandes** de Windows 10/11, Terminal de macOS ou de Linux, ou PuTTY |
| Adresse du NAS | par exemple `192.168.1.10` (DSM › Panneau de configuration › Réseau) |

Contenu du paquet :

| Fichier | Rôle |
|---|---|
| `mcie-schema-synology.sh` | script d'installation : détecte la configuration de slapd, sauvegarde, ajoute le schéma, redémarre LDAP Server, vérifie |
| `mcie-mail.schema` | schéma au format `slapd.conf` (inclus par une ligne `include`) |
| `mcie-mail.ldif` | même schéma au format `cn=config` (configuration dynamique d'OpenLDAP) |
| `LISEZ-MOI.txt` | rappel des deux méthodes (Planificateur de tâches ou SSH) |

Le schéma n'enlève et ne modifie rien d'existant : l'attribut `mail` (adresse d'inscription) et les comptes restent tels quels.

## 2. Activer SSH sur le Synology

1. DSM › **Panneau de configuration › Terminal et SNMP › Terminal**.
2. Cochez **Activer le service SSH**, port **22** (ou un autre port si vous le changez).
3. **Appliquer**.

Désactivez-le à la fin (§ 9) si vous ne vous en servez pas.

## 3. Copier le paquet schéma sur le NAS

**Méthode A — File Station (la plus simple)** : ouvrez **File Station**, allez dans votre dossier personnel `home` (c'est `/volume1/homes/VOTRE-COMPTE` en ligne de commande, voir § 4 bis), puis **Charger › Charger - Ignorer** et choisissez `mcie-schema-synology.zip`.

**Méthode B — en ligne de commande depuis le poste** (PowerShell ou terminal), dans le dossier où se trouve le zip :

```bash
scp mcie-schema-synology.zip admin@192.168.1.10:/volume1/homes/admin/
```

![Copie du paquet par scp depuis PowerShell](images/terminal/s01-scp.png)

Si `scp` répond « subsystem request failed » ou « Connection closed », activez SFTP dans DSM (**Panneau de configuration › Services de fichiers › FTP › SFTP › Activer le service SFTP**) ou ajoutez l'option `-O` (ancien protocole) : `scp -O mcie-schema-synology.zip admin@192.168.1.10:/volume1/homes/admin/`.

## 4. Se connecter en SSH et décompresser

```bash
ssh admin@192.168.1.10
```

À la première connexion, répondez `yes` pour accepter l'empreinte du NAS, puis tapez le mot de passe du compte (rien ne s'affiche pendant la saisie : c'est normal).

```bash
cd /volume1/homes/admin
7z x mcie-schema-synology.zip
ls mcie-schema-synology
```

![Connexion SSH et décompression](images/terminal/s02-ssh.png)

`7z` est fourni avec DSM. À défaut : `python3 -m zipfile -e mcie-schema-synology.zip .`

## 4 bis. Accéder à un répertoire du NAS en SSH

En SSH, les **dossiers partagés** de DSM sont sous **`/volume1`** (ou `/volume2`… si le NAS a plusieurs volumes) : le dossier partagé `partage` de File Station est `/volume1/partage`, et le dossier `home` d'un utilisateur est `/volume1/homes/NOM-DU-COMPTE`.

| Dans File Station | En SSH |
|---|---|
| dossier partagé `public` | `/volume1/public` |
| dossier `home` du compte `admin` | `/volume1/homes/admin` (aussi `~` une fois connecté en `admin`) |
| `web` (Web Station) | `/volume1/web` |
| sous-dossier `public/MCIE Mail/schema` | `"/volume1/public/MCIE Mail/schema"` (guillemets : il y a une espace) |

Pour connaître le chemin exact d'un dossier : **File Station › clic droit sur le dossier › Propriétés › Emplacement** (par exemple `/volume1/public/mcie`).

Les commandes utiles :

```bash
pwd                                   # dossier courant
ls /volume1                           # volumes : liste des dossiers partagés (et dossiers système @…)
ls -la /volume1/homes/admin           # contenu détaillé d'un dossier (droits, taille, date)
cd /volume1/public                    # aller dans un dossier partagé
cd "/volume1/public/MCIE Mail"        # chemin avec espaces : entre guillemets
cd ~                                  # revenir dans son dossier home
cd ..                                 # remonter d'un niveau
cd -                                  # revenir au dossier précédent
find /volume1 -name 'mcie-schema-synology*' 2>/dev/null   # retrouver un fichier sur tout le volume
df -h /volume1                        # place libre sur le volume
```

![Se déplacer dans les dossiers du NAS](images/terminal/s04-dossiers.png)

- **Tab** complète les noms de dossiers et de fichiers : tapez `cd /volume1/ho` puis **Tab**.
- Les dossiers qui commencent par `@` (`@appstore`, `@eaDir`, `@database`…) appartiennent à DSM : n'y touchez pas.
- Un dossier refusé (« Permission denied ») appartient à un autre compte : `sudo ls -la /volume1/homes/autre-compte`. Un fichier créé en root (avec `sudo -i`) n'est pas modifiable ensuite depuis File Station par un autre compte : faites-le dans votre dossier `home`, ou rendez-le-vous avec `sudo chown admin:users fichier`.
- Le dossier `home` n'existe que si le **service d'accueil utilisateur** est activé (**Panneau de configuration › Utilisateur et groupe › Avancé › Activer le service d'accueil utilisateur**) ; sinon, utilisez un dossier partagé comme `/volume1/public`.

## 5. Repérer la configuration du serveur LDAP (facultatif, recommandé)

Le script le fait tout seul ; ces commandes permettent de savoir à l'avance ce qu'il va modifier.

```bash
sudo -i                                   # devenir root (mot de passe du compte DSM)
ps -ef | grep '[s]lapd'                   # ligne de commande de slapd
synopkg list | grep -i -e ldap -e directory   # nom interne du paquet LDAP Server
```

![Repérer slapd et sa configuration](images/terminal/s03-slapd.png)

| Ce que montre `ps` | Mode de configuration | Ce que fera le script |
|---|---|---|
| `-f /chemin/slapd.conf` | fichier **slapd.conf** | copie `mcie-mail.schema` dans le dossier `schema` voisin, ajoute `include …/mcie-mail.schema` après le dernier `include`, redémarre LDAP Server |
| `-F /chemin/slapd.d`, ou ni `-f` ni `-F` | **cn=config** (configuration dynamique) | si `ldapadd` existe : ajout à chaud par `ldapi` ; sinon (cas de DSM, où `ldapadd` est absent) : arrêt de LDAP Server quelques secondes, **sauvegarde** de `slapd.d`, ajout hors ligne (`slapadd -n0`), redémarrage |

Pour tout voir sans rien modifier : `sh /volume1/homes/admin/mcie-schema-synology/mcie-schema-synology.sh --diagnostic`.

Notez le chemin affiché après `-f` (ou `-F`) : c'est le fichier que le script sauvegarde avant de le modifier. Les chemins exacts dépendent de la version de DSM et de LDAP Server : fiez-vous à ce que la commande affiche chez vous.

## 6. Installer le schéma avec le script (recommandé)

Toujours en root (`sudo -i`) :

```bash
sh /volume1/homes/admin/mcie-schema-synology/mcie-schema-synology.sh
```

![Installation par le script](images/terminal/s05-script.png)

Le script :

1. vérifie qu'il tourne en root et que les fichiers du schéma sont présents ;
2. lit la ligne de commande de slapd (dans `/proc`) pour trouver sa configuration ;
3. **sauvegarde** la configuration : `slapd.conf.avant-mcie-AAAAMMJJHHMMSS`, ou, en cn=config, l'archive `slapd.d-avant-mcie-AAAAMMJJHHMMSS.tar` à côté du script ;
4. ajoute le schéma : ligne `include` (slapd.conf) ; en cn=config, `ldapadd` par `ldapi` s'il existe, sinon **hors ligne** : LDAP Server arrêté, `slapadd -n0 -F …` (c'est le programme `slapd` lui-même, appelé sous le nom `slapadd` : rien à installer), droits des fichiers remis ;
5. teste la configuration (`slaptest`), redémarre LDAP Server (`synopkg`) et attend jusqu'à **90 secondes** que slapd tourne ; **en cas d'échec, écrit la cause exacte** (section « diagnostic du demarrage ») **et remet la configuration sauvegardée** ;
6. écrit tout dans **`mcie-schema-resultat.txt`**, à côté du script.

Relancer le script ne fait rien de plus si le schéma est déjà déclaré (« Le schema est deja declare »).

## 7. Installer le schéma à la main (sans le script)

Pour comprendre chaque étape, ou si le script ne trouve pas la configuration. En root :

**Cas slapd.conf** (remplacez le chemin par celui relevé au § 5) :

```bash
CONF=/chemin/relevé/slapd.conf
cp "$CONF" "$CONF.avant-mcie"                                   # 1. sauvegarde
SCH="$(dirname "$CONF")/schema"; [ -d "$SCH" ] || SCH="$(dirname "$CONF")"
cp /volume1/homes/admin/mcie-schema-synology/mcie-mail.schema "$SCH/"   # 2. copie du schéma
chmod 644 "$SCH/mcie-mail.schema"
grep -n '^include' "$CONF"                                      # 3. repérer les include existants
L=$(grep -n '^include' "$CONF" | tail -n 1 | cut -d: -f1)
sed -i "${L}a include $SCH/mcie-mail.schema" "$CONF"            # 4. ajout après le dernier include
grep -n 'mcie-mail' "$CONF"                                     #    contrôle
synopkg restart DirectoryServer                                  # 5. redémarrage de LDAP Server
ps -ef | grep '[s]lapd'                                          # 6. slapd doit tourner
```

L'ordre compte : le schéma MCIE doit être inclus **après** `core.schema` (qui définit les types de base) ; l'ajouter après le dernier `include` le garantit.

**Cas cn=config** (dossier relevé après `-F` au § 5). DSM ne fournit pas `ldapadd` (« ldapadd: command not found ») : l'ajout se fait hors ligne, avec `slapadd`, qui est le programme `slapd` appelé sous un autre nom.

```bash
CONFD=/chemin/relevé/slapd.d
PAQ=DirectoryServer                              # nom vu avec synopkg list (§ 5)
SLAPD=$(readlink /proc/$(pidof slapd)/exe)        # programme slapd
mkdir -p /tmp/mcie && ln -sf "$SLAPD" /tmp/mcie/slapadd
synopkg stop $PAQ                                 # 1. arrêt de LDAP Server
tar -C "$(dirname "$CONFD")" -cf /volume1/homes/admin/slapd.d-avant-mcie.tar "$(basename "$CONFD")"   # 2. sauvegarde
/tmp/mcie/slapadd -n0 -F "$CONFD" -l /volume1/homes/admin/mcie-schema-synology/mcie-mail.ldif         # 3. ajout
ls "$CONFD/cn=config/cn=schema/"                  #    un fichier cn={N}mcie-mail.ldif doit apparaître
chown -R --reference="$CONFD/cn=config.ldif" "$CONFD"   # 4. propriétaire d'origine
synopkg start $PAQ                                # 5. redémarrage
pidof slapd                                       # 6. slapd doit tourner
```

Si `ldapadd` est disponible (autre système qu'un Synology) : `ldapadd -Y EXTERNAL -H ldapi:/// -f mcie-mail.ldif`, à chaud.

## 8. Vérifier

**Depuis MCIE Mail Server** (le plus simple) : **Messagerie › Boîtes liées (Synology / AD) › Vérifier le schéma** doit afficher « Schéma MCIE présent sur le serveur LDAP ».

**En ligne de commande**, depuis le serveur MCIE Mail (ou le NAS si `ldapsearch` y est installé) :

```bash
ldapsearch -x -H ldap://192.168.1.10 -D 'uid=root,cn=users,dc=exemple,dc=fr' -W \
  -b cn=Subschema -s base attributeTypes objectClasses | grep -i -e mail2 -e mcieMail
```

![Vérification du schéma](images/terminal/s06-verif.png)

Les trois noms `mail2`, `mcieMailEtat` et `mcieMailCompte` doivent apparaître. Ensuite, dans MCIE Mail Server : étape **2. Activer la liaison des boîtes**, puis **Appliquer maintenant**, puis étape **3** pour créer les boîtes (guide 6, § 2.2 bis).

## 9. Après l'installation

- Supprimez le dossier et le zip du NAS si vous le souhaitez : `rm -r /volume1/homes/admin/mcie-schema-synology*` (gardez `mcie-schema-resultat.txt` si besoin).
- Quittez root et SSH : `exit` deux fois.
- Désactivez SSH (**Panneau de configuration › Terminal et SNMP**) si vous ne vous en servez pas.
- Une **mise à jour de LDAP Server ou de DSM** peut remplacer `slapd.conf` : après une mise à jour, refaites « Vérifier le schéma » dans MCIE Mail Server et relancez le script si le schéma a disparu (tant que le schéma n'est pas revenu, les boîtes liées ne peuvent plus se connecter ni recevoir de courrier).

## 10. Revenir en arrière

À ne faire que si **aucune boîte n'est liée** (sinon, déliez d'abord les boîtes dans MCIE Mail Server : sans le schéma, les comptes qui portent `mail2` et `mcieMailCompte` ne seraient plus lisibles correctement par slapd).

```bash
sudo -i
ls /chemin/relevé/slapd.conf.avant-mcie*                   # sauvegardes disponibles
cp /chemin/relevé/slapd.conf.avant-mcie-AAAAMMJJHHMMSS /chemin/relevé/slapd.conf
synopkg restart DirectoryServer
```

En cn=config, le schéma ne se retire pas à chaud : remettez l'archive faite par le script (ou au § 7) :

```bash
synopkg stop DirectoryServer
cd "$(dirname /chemin/relevé/slapd.d)" && rm -rf slapd.d && tar -xpf /volume1/homes/admin/mcie-schema-synology/slapd.d-avant-mcie-AAAAMMJJHHMMSS.tar
synopkg start DirectoryServer
```

## 11. Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| « Le fichier est corrompu ou n'est pas valide » | zip ouvert par le **Centre de paquets** | ce n'est pas un paquet DSM : suivez ce guide (§ 3 à 6) |
| `Permission denied` à la connexion SSH | compte hors du groupe administrators, ou SSH désactivé | DSM › Utilisateur › groupe **administrators** ; § 2 |
| `sudo: ... incorrect password` | mot de passe du compte DSM mal saisi | retapez-le (rien ne s'affiche) |
| `ERREUR : lancez ce script en root` | lancé sans `sudo -i` | `sudo -i` puis relancez, ou `sudo sh …/mcie-schema-synology.sh` |
| `ERREUR : slapd ne tourne pas` | LDAP Server arrêté | Centre de paquets › LDAP Server › **Exécuter** |
| `configuration de slapd introuvable` | chemin non standard | § 5, puis méthode à la main (§ 7) ; envoyez `mcie-schema-resultat.txt` à l'administrateur |
| `ATTENTION : slapd ne tourne plus` | erreur dans la configuration après l'ajout | § 10 (restaurer la sauvegarde), puis vérifiez que la ligne `include` pointe sur le bon fichier |
| `ldapadd: command not found` (ligne 21) | **première version** du script, qui exigeait `ldapadd`, absent de DSM | prenez le **nouveau** paquet schéma (version 3, sans `ldapadd`) : MCIE Mail Server › Boîtes liées › Télécharger le paquet schéma, ou le fichier `mcie-schema-synology.zip` fourni ; le compte rendu commence par « schema LDAP, version 3 » |
| `ERREUR : slapd ne demarre pas` puis « remise de la configuration d'origine » | LDAP Server lent à redémarrer (versions 1 et 2 n'attendaient que 3 s), ou refus réel de slapd | version 3 : attente jusqu'à 90 s ; si l'échec persiste, la section « diagnostic du demarrage » de `mcie-schema-resultat.txt` donne la cause exacte (test de configuration, slapd au premier plan, journal système). LDAP Server est remis comme avant dans tous les cas : vérifiez-le dans le Centre de paquets |
| `7z: command not found` | outil absent | `python3 -m zipfile -e mcie-schema-synology.zip .` ou décompressez avec File Station |
| `No such file or directory` en tapant un chemin | mauvais volume ou dossier, espace sans guillemets | § 4 bis : `ls /volume1`, chemin relevé dans File Station › Propriétés, guillemets |
| `sh: …/mcie-schema-synology.sh: not found` alors que le fichier existe | fins de ligne Windows (fichier ouvert puis enregistré sous Windows) | `sed -i 's/\r$//' mcie-schema-synology.sh` puis relancez ; ou recopiez le zip d'origine |
| MCIE : « Schéma MCIE absent » après le script | LDAP Server pas redémarré | `synopkg restart DirectoryServer` (nom vu au § 5), puis « Vérifier le schéma » |

## 12. Référence : le schéma MCIE

Identifiants (OID) privés sous l'arc **2.25** (UUID, recommandation ITU-T X.667) : aucun enregistrement nécessaire, aucun conflit possible avec un autre schéma.

```text
attributetype ( 2.25.13211060569819317857940614418742445467.1.1 NAME 'mail2'
	DESC 'MCIE Mail : adresse de la boite creee par MCIE Mail Server'
	EQUALITY caseIgnoreIA5Match
	SUBSTR caseIgnoreIA5SubstringsMatch
	SYNTAX 1.3.6.1.4.1.1466.115.121.1.26{256}
	SINGLE-VALUE )

attributetype ( 2.25.13211060569819317857940614418742445467.1.2 NAME 'mcieMailEtat'
	DESC 'MCIE Mail : attente, actif ou suspendu'
	EQUALITY caseIgnoreMatch
	SYNTAX 1.3.6.1.4.1.1466.115.121.1.15{16}
	SINGLE-VALUE )

objectclass ( 2.25.13211060569819317857940614418742445467.2.1 NAME 'mcieMailCompte'
	DESC 'MCIE Mail : compte lie a une boite'
	SUP top AUXILIARY
	MUST ( mail2 )
	MAY ( mcieMailEtat ) )
```

| Élément | Type | Valeurs | Écrit par |
|---|---|---|---|
| `mail` | attribut standard (inchangé) | adresse d'inscription (« mail 1 ») | DSM / l'administrateur |
| `mail2` | attribut MCIE, une valeur, chaîne IA5 (ASCII), 256 caractères | adresse de la boîte (« mail 2 ») | MCIE Mail Server (Boîtes liées) |
| `mcieMailEtat` | attribut MCIE, une valeur | `attente`, `actif`, `suspendu` | MCIE Mail Server ; `actif` après la première connexion |
| `mcieMailCompte` | classe **auxiliaire** | ajoutée au compte quand une boîte est liée, retirée quand elle est déliée | MCIE Mail Server |
