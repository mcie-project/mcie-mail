#!/bin/sh
# MCIE Mail Server — installation au premier démarrage du serveur installé par l'ISO.
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
# Lance install.sh (non interactif) avec les réponses données pendant l'installation de Debian.
# En cas d'échec (réseau absent…), nouvel essai au démarrage suivant, 3 essais au maximum.
set -u

REP=/root/.mcie
LOG=/var/log/mcie-installation.log
MARQUE=/var/lib/mc-email-admin/.installe-par-iso
ESSAIS=/var/lib/mcie-installation.essais
ISSUE=/etc/issue.d/mcie.issue

exec >>"$LOG" 2>&1
umask 022
echo "===== $(date '+%F %T') : installation de MCIE Mail Server"

n=$(cat "$ESSAIS" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$ESSAIS"

# Attente du réseau et du DNS (jusqu'à 3 minutes)
i=0
until getent hosts deb.debian.org >/dev/null 2>&1 || [ $i -ge 90 ]; do sleep 2; i=$((i + 1)); done
getent hosts deb.debian.org >/dev/null 2>&1 || echo "Attention : deb.debian.org injoignable (réseau ou DNS)."

DOMAINE=$(cat "$REP/domaine" 2>/dev/null || true)
HOTE=$(cat "$REP/hostname" 2>/dev/null || true)
EMAIL_LE=$(cat "$REP/email_le" 2>/dev/null || true)
if [ -s "$REP/mdp" ]; then
	MCEMAIL_ADMIN_PASSWORD=$(cat "$REP/mdp")
	export MCEMAIL_ADMIN_PASSWORD
fi

APP=$(ls -d /opt/mcie-installation/mcie-mail-server-* | head -n 1)
cd "$APP" || exit 1

BUREAU=/opt/mcie-installation/bureau
# Variante bureau : certificat d'administration signé par une autorité locale (reconnue par Firefox), avant install.sh
[ -f "$BUREAU" ] && sh /opt/mcie-installation/bureau.sh certificat "$HOTE"

OK=0
# Sans MDP_ADMIN dans reponses.cfg : compte « admin » / mot de passe « admin », changement imposé à la première connexion
sh ./install.sh ${DOMAINE:+--domaine "$DOMAINE"} ${HOTE:+--hostname "$HOTE"} </dev/null && OK=1
unset MCEMAIL_ADMIN_PASSWORD
# Webmail MCIE : installé après l'application (il reprend ses ports, son nom de serveur et son certificat)
if [ "$OK" = 1 ]; then
	W=$(ls -d /opt/mcie-installation/mcie-webmail-* 2>/dev/null | head -n 1)
	if [ -n "$W" ]; then
		echo "== Webmail"
		sh "$W/install.sh" </dev/null || echo "Attention : installation du webmail impossible (voir ci-dessus) ; à la main : sudo sh $W/install.sh"
		# Pare-feu de MCIE : le port du webmail vient d'être déclaré, on réapplique
		mc-email-admin --apply >/dev/null 2>&1 || true
	fi
fi
# SSH avec tous les droits (root compris, comptes utilisateurs dans sudo) et serveur qui ne dort jamais
if [ "$OK" = 1 ]; then
	echo "== SSH et énergie"
	[ -x /usr/local/sbin/mcie-ssh ] && /usr/local/sbin/mcie-ssh </dev/null
	[ -x /usr/local/sbin/mcie-energie ] && /usr/local/sbin/mcie-energie </dev/null
	[ -x /usr/local/sbin/mcie-langue ] && /usr/local/sbin/mcie-langue </dev/null
fi

# Domaine en une commande (mcie-configurer-domaine) : nom de la machine, domaine, webmail, zone DNS ;
# Let's Encrypt seulement si EMAIL_LE a été donné (sinon certificat auto-signé, à demander plus tard).
if [ "$OK" = 1 ] && [ -n "$DOMAINE" ] && [ -n "$HOTE" ] && [ -x /usr/local/sbin/mcie-configurer-domaine ]; then
	echo "== Domaine $DOMAINE ($HOTE)"
	if [ -n "$EMAIL_LE" ]; then
		/usr/local/sbin/mcie-configurer-domaine --domaine "$DOMAINE" --hostname "$HOTE" --email-le "$EMAIL_LE" </dev/null \
			|| echo "Attention : mcie-configurer-domaine a échoué ; à la main : sudo mcie-configurer-domaine --email-le $EMAIL_LE"
	else
		/usr/local/sbin/mcie-configurer-domaine --domaine "$DOMAINE" --hostname "$HOTE" --sans-letsencrypt </dev/null \
			|| echo "Attention : mcie-configurer-domaine a échoué (voir ci-dessus)."
	fi
fi
# Variante bureau : Firefox ouvre l'administration à chaque ouverture de session
[ -f "$BUREAU" ] && sh /opt/mcie-installation/bureau.sh bureau

if [ "$OK" = 1 ] || [ "$n" -ge 3 ]; then
	# Fin : on efface les réponses (mot de passe compris) et on désactive ce service.
	if [ -f "$REP/mdp" ]; then
		dd if=/dev/zero of="$REP/mdp" bs=64 count=4 2>/dev/null
	fi
	rm -rf "$REP"
	mkdir -p /var/lib/mc-email-admin
	date '+%F %T' > "$MARQUE"
	systemctl disable mcie-premier-demarrage.service >/dev/null 2>&1 || true
fi

if [ "$OK" = 1 ]; then
	PORT=$(mc-email-admin --ports 2>/dev/null | awk 'NR==1{print $1}'); PORT=${PORT:-10999}
	WPORT=$(mc-email-admin --ports 2>/dev/null | awk '/Webmail/{print $1}'); WPORT=${WPORT:-10445}
	echo "===== Installation terminée."
	cat > "$ISSUE" <<EOF
MCIE Mail Server est installé.
  Portail d'administration : https://\4:$PORT   (identifiant : admin ; mot de passe initial : admin)
  Le mot de passe initial « admin » doit être changé à la première connexion au portail.
  Depuis le navigateur d'un autre ordinateur du réseau ; rappel après connexion : mcie-portail
  Webmail des utilisateurs : https://\4:$WPORT   (adresse e-mail + mot de passe de la boîte)
  Configurer le serveur (IP fixe, DNS, nom, annuaire LDAP/AD) : sudo mcie-config
  Domaine + Let's Encrypt en une commande : sudo mcie-configurer-domaine --email-le vous@exemple.fr
  SSH (root compris) : ssh root@ADRESSE-IP   |   jamais de veille, capot ignoré : mcie-energie --etat
  Vérifier et réparer : sudo mc-email-admin --reparer
  Guides : /usr/share/doc/mcie-mail-server

EOF
else
	echo "===== Échec de l'essai $n (voir ci-dessus)."
	if [ "$n" -ge 3 ]; then
		cat > "$ISSUE" <<EOF
MCIE Mail Server : l'installation automatique a échoué (journal : /var/log/mcie-installation.log).
Relancez-la à la main : cd $APP && sudo sh install.sh

EOF
	else
		cat > "$ISSUE" <<EOF
MCIE Mail Server : installation non terminée (essai $n/3), nouvel essai au prochain démarrage.
Journal : /var/log/mcie-installation.log — ou à la main : cd $APP && sudo sh install.sh

EOF
	fi
fi
exit 0
