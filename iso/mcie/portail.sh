#!/bin/sh
# MCIE Mail Server — lien vers le portail d'administration, pour les serveurs en ligne de commande.
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#   mcie-portail            affiche l'adresse du portail (une ligne par adresse IP du serveur) et l'état du service
#   mcie-portail --court    une seule ligne (utilisée par le message d'accueil)
# Installé par l'ISO dans /usr/local/bin/mcie-portail ; appelé à chaque ouverture de session (/etc/update-motd.d/60-mcie).

PORT=$(mc-email-admin --ports 2>/dev/null | awk 'NR==1{print $1}')
PORT=${PORT:-10999}
IPS=$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$')
NOM=$(timeout 2 hostname -f 2>/dev/null || hostname)

if [ "${1:-}" = "--court" ]; then
	for ip in $IPS; do printf 'https://%s:%s ' "$ip" "$PORT"; done
	echo
	exit 0
fi

if systemctl is-active --quiet mc-email-admin 2>/dev/null; then
	ETAT="en service"
elif systemctl is-active --quiet mcie-premier-demarrage 2>/dev/null || [ -f /etc/systemd/system/multi-user.target.wants/mcie-premier-demarrage.service ]; then
	ETAT="installation en cours (suivi : sudo tail -f /var/log/mcie-installation.log)"
else
	ETAT="ARRÊTÉ (dépannage : sudo mc-email-admin --reparer)"
fi

echo "┌────────────────────────────────────────────────────────────────────┐"
echo "│  MCIE Mail Server — portail d'administration                       │"
echo "└────────────────────────────────────────────────────────────────────┘"
if [ -n "$IPS" ]; then
	for ip in $IPS; do echo "   → https://$ip:$PORT"; done
else
	echo "   → aucune adresse IPv4 : vérifiez le réseau (ip -br a)"
fi
echo "   → https://$NOM:$PORT  (si ce nom est connu de votre DNS)"
echo "   Identifiant : admin      Service : $ETAT"
if mc-email-admin --mdp-defaut >/dev/null 2>&1; then
	echo "   Mot de passe initial : admin   (le portail vous fera choisir le vôtre à la première connexion)"
fi
WPORT=$(mc-email-admin --ports 2>/dev/null | awk '/Webmail/{print $1}'); WPORT=${WPORT:-10445}
if [ -d /opt/mcie-webmail ]; then
	W=$(systemctl is-active mcie-webmail 2>/dev/null)
	echo "   Webmail des utilisateurs : https://$(echo $IPS | cut -d' ' -f1):$WPORT  (service : ${W:-inconnu})"
fi
echo "   Configurer le serveur (IP fixe, DNS, nom, LDAP/AD, admin, webmail) : sudo mcie-config"
echo "   Ouvrez cette adresse dans le navigateur d'un autre ordinateur du réseau."
echo "   Guides PDF : /usr/share/doc/mcie-mail-server   Diagnostic : sudo mc-email-admin --diagnostic"
echo
