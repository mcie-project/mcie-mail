#!/bin/sh
# MCIE Mail Server : installation OU mise à jour sur Debian 13, en root.
#   sudo ./install.sh                    installe, ou met à jour la version déjà présente (toujours)
#   sudo ./install.sh --sans-appliquer   met à jour sans installer les paquets ni appliquer la configuration de messagerie
#   sudo ./install.sh --domaine exemple.fr --hostname mail.exemple.fr   (sans questions)
# Variable facultative : MCEMAIL_ADMIN_PASSWORD (mot de passe de « admin » à la première installation).
# Sans elle : identifiant « admin », mot de passe initial « admin », à changer obligatoirement à la première connexion.
set -eu

DEST=/opt/mc-email-admin
CONF=/etc/mc-email-admin
DATA=/var/lib/mc-email-admin
APPLIQUER=1
DOMAINE=""
HOTE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --sans-appliquer) APPLIQUER=0 ;;
    --domaine) shift; DOMAINE="${1:-}" ;;
    --hostname) shift; HOTE="${1:-}" ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "Option inconnue : $1"; exit 1 ;;
  esac
  shift
done

[ "$(id -u)" = 0 ] || { echo "Lancez ce script en root (sudo ./install.sh)."; exit 1; }

# Configuration requise : 64 bits x86-64, 2 Go de RAM (4 Go avec ClamAV), 20 Go de disque
ARCH=$(dpkg --print-architecture 2>/dev/null || uname -m)
case "$ARCH" in amd64|x86_64) ;; *) echo "Attention : architecture $ARCH — MCIE Mail Server est prévu pour Debian 13 amd64.";; esac
RAM_MO=$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
DISQUE_GO=$(df -Pk / 2>/dev/null | awk 'NR==2{print int($4/1048576)}')
[ "${RAM_MO:-0}" -ge 1800 ] || echo "Attention : ${RAM_MO} Mo de mémoire — minimum 2 Go (4 Go avec l'antivirus ClamAV)."
[ "${DISQUE_GO:-0}" -ge 5 ] || echo "Attention : ${DISQUE_GO} Go libres sur / — prévoyez 20 Go minimum (40 Go conseillés)."
INTERACTIF=0
[ -t 0 ] && INTERACTIF=1

. /etc/os-release
case "${ID:-} ${ID_LIKE:-}" in
  *rocky*|*rhel*|*fedora*|*centos*|*almalinux*)
    echo "Ce système est « ${PRETTY_NAME:-inconnu} ». Cette version est MCIE Mail pour Debian 13 ;"
    echo "la version pour Rocky Linux est prévue prochainement : https://github.com/mcie-project/mcie-mail"
    exit 1 ;;
esac
if [ "${VERSION_ID:-}" != "13" ]; then
  echo "Attention : ce système est « ${PRETTY_NAME:-inconnu} ». MCIE Mail Server est conçu pour Debian 13."
  if [ "$INTERACTIF" = 1 ]; then
    printf "Continuer quand même ? [o/N] "; read -r r || r=""
    [ "$r" = "o" ] || [ "$r" = "O" ] || exit 1
  elif [ "${MCEMAIL_FORCER:-0}" != 1 ]; then
    echo "Arrêt (mettez MCEMAIL_FORCER=1 pour forcer)."; exit 1
  fi
fi

SRC="$(cd "$(dirname "$0")" && pwd)"
[ -f "$SRC/mcemail/core.py" ] || { echo "Dossier mcemail introuvable à côté de install.sh."; exit 1; }
NOUVELLE=$(sed -n "s/^VERSION = '\(.*\)'/\1/p" "$SRC/mcemail/core.py")
ANCIENNE=""
[ -f "$DEST/mcemail/core.py" ] && ANCIENNE=$(sed -n "s/^VERSION = '\(.*\)'/\1/p" "$DEST/mcemail/core.py")

if [ -n "$ANCIENNE" ]; then
  echo "== Mise à jour de MCIE Mail Server $ANCIENNE -> $NOUVELLE"
else
  echo "== Installation de MCIE Mail Server $NOUVELLE"
fi

echo "== Paquets nécessaires à l'application"
# Une erreur d'apt (dépôt injoignable…) ne doit pas empêcher la mise à jour du code.
apt-get update -q || echo "ATTENTION : apt-get update a échoué (on continue)."
DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3 openssl ca-certificates bind9-dnsutils ldap-utils iputils-arping \
  || echo "ATTENTION : installation de paquets incomplète (on continue)."
command -v python3 >/dev/null || { echo "python3 est absent : installez-le (apt-get install python3) puis relancez."; exit 1; }

mkdir -p "$DEST" "$CONF" "$DATA" "$DATA/acme/.well-known/acme-challenge"
chmod 700 "$CONF"
chmod 711 "$DATA"
chmod 755 "$DATA/acme" "$DATA/acme/.well-known" "$DATA/acme/.well-known/acme-challenge"

# Arrêt de l'ancienne version (même port possible) et sauvegarde de son code et de sa configuration
if systemctl list-unit-files 2>/dev/null | grep -q '^mcie-mailadmin\.service'; then
  systemctl disable --now mcie-mailadmin 2>/dev/null || true
  echo "Ancien service mcie-mailadmin arrêté ; ses réglages sont repris automatiquement."
fi
if [ -n "$ANCIENNE" ]; then
  systemctl stop mc-email-admin 2>/dev/null || true
  SAUV="$DATA/avant-maj-$ANCIENNE-$(date +%Y%m%d-%H%M%S).tar.gz"
  tar -czf "$SAUV" -C / "${DEST#/}/mcemail" $( [ -f "$CONF/config.json" ] && echo "${CONF#/}/config.json" ) 2>/dev/null || true
  chmod 600 "$SAUV" 2>/dev/null || true
  echo "Ancienne version sauvegardée : $SAUV"
fi

# Copie du code (remplace toujours l'ancienne version, même identique)
rm -rf "$DEST/mcemail.new"
cp -r "$SRC/mcemail" "$DEST/mcemail.new"
find "$DEST/mcemail.new" -name __pycache__ -type d -prune -exec rm -rf {} +
rm -rf "$DEST/mcemail"
mv "$DEST/mcemail.new" "$DEST/mcemail"
chmod -R u=rwX,go=rX "$DEST"
printf '#!/bin/sh\nPYTHONPATH=%s exec /usr/bin/python3 -m mcemail "$@"\n' "$DEST" > /usr/local/bin/mc-email-admin
chmod 755 /usr/local/bin/mc-email-admin
MC=/usr/local/bin/mc-email-admin
# Assistant de configuration en console (réseau, nom, messagerie, annuaire, admin) : « sudo mcie-config »
printf '#!/bin/sh\nexec /usr/local/bin/mc-email-admin --assistant "$@"\n' > /usr/local/sbin/mcie-config
chmod 755 /usr/local/sbin/mcie-config
# Guides PDF / HTML (portail › Aide › Documentation et guides)
if [ -d "$SRC/guides" ]; then
  mkdir -p /usr/share/doc/mcie-mail-server
  cp -r "$SRC/guides/." /usr/share/doc/mcie-mail-server/
fi
# Système : « mcie-energie » (jamais de veille, capot ignoré, écran jamais éteint) et « mcie-ssh » (SSH, root compris)
if [ -d "$SRC/systeme" ]; then
  install -m 755 "$SRC/systeme/mcie-energie.sh" /usr/local/sbin/mcie-energie
  install -m 755 "$SRC/systeme/mcie-ssh.sh" /usr/local/sbin/mcie-ssh
  install -m 755 "$SRC/systeme/mcie-reparer.sh" /usr/local/sbin/mcie-reparer
  install -m 755 "$SRC/systeme/mcie-stockage.sh" /usr/local/sbin/mcie-stockage
  install -m 755 "$SRC/systeme/mcie-rapport.sh" /usr/local/sbin/mcie-rapport
  install -m 755 "$SRC/systeme/mcie-terminal.sh" /usr/local/bin/mcie-terminal
  install -m 755 "$SRC/systeme/mcie-routeur.sh" /usr/local/sbin/mcie-routeur
  install -m 755 "$SRC/systeme/mcie-mise-a-jour.sh" /usr/local/sbin/mcie-mise-a-jour
  install -m 755 "$SRC/systeme/mcie-langue.sh" /usr/local/sbin/mcie-langue
  install -m 755 "$SRC/systeme/mcie-certificat-webmail.sh" /usr/local/sbin/mcie-certificat-webmail
fi
# Bureau graphique : menu Applications › MCIE Mail, icônes, raccourcis, fond d'écran : « sudo mcie-bureau »
if [ -f "$SRC/bureau/mcie-bureau.sh" ]; then
  rm -rf /usr/local/share/mcie/bureau
  mkdir -p /usr/local/share/mcie
  cp -r "$SRC/bureau" /usr/local/share/mcie/bureau
  chmod 755 /usr/local/share/mcie/bureau/mcie-bureau.sh
  printf '#!/bin/sh\nexec /bin/sh /usr/local/share/mcie/bureau/mcie-bureau.sh "$@"\n' > /usr/local/sbin/mcie-bureau
  chmod 755 /usr/local/sbin/mcie-bureau
fi
# Configuration d'un domaine en une commande (nom, domaine, Let's Encrypt, webmail, zone DNS) : « sudo mcie-configurer-domaine »
if [ -f "$SRC/configurer-mail-inframcie.sh" ]; then
  install -m 755 "$SRC/configurer-mail-inframcie.sh" /usr/local/sbin/mcie-configurer-domaine
fi
# À l'ouverture de session d'un administrateur, tant que l'assistant n'a jamais été lancé : proposition de le lancer
cat > /etc/profile.d/mcie-config.sh <<'EOPROF'
# MCIE Mail Server : proposer l'assistant de configuration à la première ouverture de session (console ou SSH)
if [ -n "${PS1:-}" ] && [ -t 0 ] && [ ! -e /var/lib/mc-email-admin/.assistant-console ] && [ -x /usr/local/sbin/mcie-config ]; then
	if [ "$(id -u)" = 0 ] || id -nG 2>/dev/null | grep -qw sudo; then
		echo
		echo "  MCIE Mail Server : le serveur n'est pas encore configuré avec l'assistant."
		echo "  Réseau (IP fixe, DNS), nom, messagerie, annuaire LDAP/AD, administrateur :  sudo mcie-config"
		printf "  Lancer l'assistant maintenant ? [O/n] "
		read -r _r
		case "$_r" in n*|N*) echo "  Plus tard : sudo mcie-config" ;; *) sudo /usr/local/sbin/mcie-config ;; esac
		unset _r
	fi
fi
EOPROF
chmod 644 /etc/profile.d/mcie-config.sh
INSTALLEE=$("$MC" --version 2>/dev/null | awk '{print $NF}')
if [ "$INSTALLEE" != "$NOUVELLE" ]; then
  echo "ERREUR : la copie a échoué (version lue : ${INSTALLEE:-aucune}, attendue : $NOUVELLE)."; exit 1
fi
echo "Code $NOUVELLE copié dans $DEST."

# Certificat auto-signé de l'interface (seulement s'il n'existe pas)
if [ ! -f "$CONF/web.crt" ] || [ ! -f "$CONF/web.key" ]; then
  NOM=$(hostname -f 2>/dev/null || hostname)
  [ -n "$NOM" ] || NOM=mc-email-admin
  openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=$NOM" \
    -addext "subjectAltName=DNS:$NOM,DNS:localhost,IP:127.0.0.1" \
    -keyout "$CONF/web.key" -out "$CONF/web.crt" 2>/dev/null
  chmod 600 "$CONF/web.key"
fi

# Configuration : migration au format actuel (réglages, comptes et mots de passe conservés)
"$MC" --migrer

# Administrateur : demandé seulement à la première installation
if ! "$MC" --a-admin; then
  if [ -n "${MCEMAIL_ADMIN_PASSWORD:-}" ]; then
    "$MC" --set-password --password-env MCEMAIL_ADMIN_PASSWORD
  else
    # Mot de passe initial : identifiant « admin », mot de passe « admin » ; le portail impose de le changer à la première connexion.
    "$MC" --mot-de-passe-defaut
  fi
fi

# Adresse contact@ du domaine de l'application (le domaine est demandé s'il n'y en a pas encore)
if [ -z "$DOMAINE" ] && [ "$INTERACTIF" = 1 ] && ! grep -q '"nom":' "$CONF/config.json" 2>/dev/null; then
  printf "Domaine de messagerie (ex. inframcie.fr, vide = plus tard) : "; read -r DOMAINE || DOMAINE=""
  if [ -n "$DOMAINE" ] && [ -z "$HOTE" ]; then
    printf "Nom complet du serveur [mail.%s] : " "$DOMAINE"; read -r HOTE || HOTE=""
    [ -n "$HOTE" ] || HOTE="mail.$DOMAINE"
  fi
fi
echo "== Adresses de contact"
"$MC" --contacts ${DOMAINE:+--domaine "$DOMAINE"} ${HOTE:+--hostname "$HOTE"}

# Service
cp "$SRC/mc-email-admin.service" /etc/systemd/system/mc-email-admin.service
systemctl daemon-reload
systemctl enable mc-email-admin >/dev/null 2>&1
systemctl restart mc-email-admin

# Messagerie : paquets manquants, puis application de la configuration (Postfix, Dovecot, Rspamd… sur les ports configurés).
# Retour arrière automatique si un contrôle échoue.
if [ "$APPLIQUER" = 1 ]; then
  if "$MC" --pret >/tmp/mc-email-pret.txt 2>&1; then
    echo "== Paquets de messagerie"
    "$MC" --installer-paquets || echo "ATTENTION : installation des paquets incomplète (voir ci-dessus)."
    echo "== Application de la configuration"
    if "$MC" --apply; then
      echo "Configuration appliquée."
    else
      echo "ATTENTION : l'application a échoué ; l'ancienne configuration a été remise (lignes ERR ci-dessus)."
    fi
  else
    echo "Configuration de messagerie incomplète, rien n'est appliqué pour l'instant :"
    sed 's/^/  /' /tmp/mc-email-pret.txt
    echo "Terminez avec l'assistant de démarrage de l'interface, puis « Appliquer »."
  fi
  rm -f /tmp/mc-email-pret.txt
fi

# Serveur de messagerie : jamais de veille (même portable capot fermé), écran jamais éteint
if [ -x /usr/local/sbin/mcie-energie ]; then
  echo "== Énergie"
  /usr/local/sbin/mcie-energie || echo "ATTENTION : réglages d'énergie incomplets (sudo mcie-energie pour réessayer)."
fi
# Carte SD / eMMC : moins d'écritures (noatime, journal limité, zram) ; SSD : journal limité et fstrim
if [ -x /usr/local/sbin/mcie-stockage ]; then
  echo "== Stockage"
  /usr/local/sbin/mcie-stockage || echo "ATTENTION : réglages de stockage incomplets (sudo mcie-stockage)."
fi

# Bureau graphique présent : tout en français (corrige des menus, ex. Alimentation, affichés dans une autre langue)
if [ -x /usr/local/sbin/mcie-langue ] && { [ -x /usr/bin/xfce4-session ] || ls /usr/share/xsessions/*.desktop >/dev/null 2>&1; }; then
  echo "== Langue du bureau"
  /usr/local/sbin/mcie-langue || echo "ATTENTION : langue incomplète (sudo mcie-langue)."
fi
# Bureau graphique présent (Xfce, GNOME…) : menu Applications › MCIE Mail et fond d'écran
if [ -x /usr/local/sbin/mcie-bureau ] && { [ -x /usr/bin/xfce4-session ] || ls /usr/share/xsessions/*.desktop >/dev/null 2>&1; }; then
  echo "== Bureau graphique"
  /usr/local/sbin/mcie-bureau || echo "ATTENTION : intégration au bureau incomplète (sudo mcie-bureau pour réessayer)."
fi

# Redémarre l'interface en dernier, pour être sûr qu'elle tourne avec le nouveau code
systemctl restart mc-email-admin
sleep 2
if systemctl is-active --quiet mc-email-admin; then ETAT="actif"; else ETAT="ARRÊTÉ (journalctl -u mc-email-admin)"; fi
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
echo
echo "=================================================================="
echo " MCIE Mail Server : version installée $("$MC" --version | awk '{print $NF}')${ANCIENNE:+ (avant : $ANCIENNE)} — service : $ETAT"
echo " Rechargez la page de l'interface (Ctrl+F5) : la version est affichée en bas à gauche et sur la page de connexion."
echo "=================================================================="
ADMIN=$("$MC" --ports | awk 'NR==1{print $1}')
echo "Administration : https://${IP:-IP-DU-SERVEUR}:${ADMIN:-10999}  (certificat auto-signé : acceptez l'alerte du navigateur)"
if "$MC" --mdp-defaut >/dev/null 2>&1; then
  echo "Connexion : identifiant « admin », mot de passe « admin » — le portail vous demandera aussitôt d'en choisir un autre."
fi
echo "Ports configurés :"
"$MC" --ports | sed 's/^/  /'
if [ "$APPLIQUER" = 1 ] && "$MC" --pret >/dev/null 2>&1; then
  echo
  echo "== Vérification de bout en bout (et réparation)"
  "$MC" --reparer || true
fi
echo
echo "Commandes utiles : mc-email-admin --reparer   (vérifie et répare)   |   mc-email-admin --diagnostic"
echo "Bureau graphique (menu Applications › MCIE Mail, fond d'écran) : sudo mcie-bureau"
echo "Problème ? sudo mcie-reparer (répare tout)   |   sudo mcie-rapport (rapport complet à envoyer)   |   https://github.com/mcie-project/mcie-mail/issues"
echo "Jamais de veille / capot ignoré / écran allumé : sudo mcie-energie (--etat, --retirer)   |   SSH root : sudo mcie-ssh (--root off, --etat)"
echo "Domaine en une commande (ex. mail.inframcie.fr + Let's Encrypt) : sudo mcie-configurer-domaine --domaine inframcie.fr --email-le vous@exemple.fr"
