#!/bin/sh
# =====================================================================
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#  MCIE Mail — réparation générale de la machine
#  Installé par install.sh sous le nom : mcie-reparer
#
#    sudo mcie-reparer              tout vérifier et réparer, puis écrire le rapport (mcie-rapport)
#    sudo mcie-reparer --messagerie seulement la messagerie (mc-email-admin --reparer)
#    sudo mcie-reparer --bureau     seulement le bureau (menu, raccourcis, fond d'écran)
#    sudo mcie-reparer --liste      affiche les réparations possibles
#
#  Chaque étape dit ce qu'elle a trouvé et ce qu'elle a fait ; rien n'est supprimé.
# =====================================================================
[ "$(id -u)" = 0 ] || { echo "Lancez en administrateur : sudo mcie-reparer"; exit 1; }
MODE="${1:---tout}"
OK=0; KO=0
etape() { printf '\n== %s\n' "$1"; }
bon() { echo "  OK  $1"; OK=$((OK + 1)); }
mauvais() { echo "  !!  $1"; KO=$((KO + 1)); }

liste() {
	cat <<'EOF'
Réparations faites par « sudo mcie-reparer » :
  1. Paquets : installations interrompues (dpkg --configure -a, apt-get -f install), paquets de messagerie manquants
  2. Disque : place libre sur / et /var (alerte sous 10 %)
  3. Messagerie : mc-email-admin --reparer (configuration Postfix, Dovecot, rspamd, DKIM, droits, files, services)
  4. Services : redémarrage de ceux qui sont arrêtés (portail, webmail, postfix, dovecot, rspamd, redis, fail2ban, nftables, ssh)
  5. Portail et webmail : réponse HTTPS, API interne du webmail (clé partagée)
  6. Certificat Let's Encrypt : renouvellement s'il expire bientôt
  7. Réseau : nom complet de la machine dans /etc/hosts, résolution DNS
  8. SSH, énergie, stockage : mcie-ssh, mcie-energie (jamais de veille, capot ignoré, écran allumé), mcie-stockage (carte SD)
  9. Bureau : mcie-bureau et mcie-langue (français partout ; menu Applications › MCIE Mail, raccourcis, fond d'écran posé de nouveau dans les sessions ouvertes)
 10. Rapport complet : mcie-rapport (fichier sur le bureau, à envoyer pour analyse)
EOF
}
[ "$MODE" = --liste ] && { liste; exit 0; }

reparer_bureau() {
	etape "Bureau : menu, raccourcis, fond d'écran"
	if [ -x /usr/local/sbin/mcie-bureau ]; then
		/usr/local/sbin/mcie-bureau >/dev/null 2>&1 && bon "menu Applications › MCIE Mail, raccourcis et fond réinstallés" || mauvais "mcie-bureau a échoué"
		[ -x /usr/local/sbin/mcie-langue ] && { /usr/local/sbin/mcie-langue >/dev/null 2>&1 && bon "bureau en français (mcie-langue ; fermez la session pour l'appliquer)" || mauvais "mcie-langue a échoué"; }
		for pid in $(pgrep -x xfdesktop 2>/dev/null); do
			u=$(ps -o user= -p "$pid" | tr -d ' ')
			env_=$(tr '\0' '\n' < /proc/$pid/environ 2>/dev/null)
			bus=$(echo "$env_" | sed -n 's/^DBUS_SESSION_BUS_ADDRESS=//p'); dp=$(echo "$env_" | sed -n 's/^DISPLAY=//p'); xa=$(echo "$env_" | sed -n 's/^XAUTHORITY=//p')
			su "$u" -s /bin/sh -c "DBUS_SESSION_BUS_ADDRESS='$bus' DISPLAY='${dp:-:0}' XAUTHORITY='$xa' /usr/local/lib/mcie/session-bureau.sh --forcer" >/dev/null 2>&1 \
				&& bon "fond d'écran et raccourcis reposés dans la session de $u"
		done
	else
		mauvais "mcie-bureau absent : réinstallez MCIE Mail Server (sudo sh install.sh)"
	fi
}

[ "$MODE" = --bureau ] && { reparer_bureau; echo; echo "Bilan : $OK correct(s), $KO problème(s)."; exit 0; }
if [ "$MODE" = --messagerie ]; then mc-email-admin --reparer; exit $?; fi

echo "MCIE Mail — réparation générale ($(date '+%d/%m/%Y %H:%M'))"

etape "1. Paquets"
if dpkg --audit 2>/dev/null | grep -q .; then
	DEBIAN_FRONTEND=noninteractive dpkg --configure -a >/dev/null 2>&1; DEBIAN_FRONTEND=noninteractive apt-get -f install -y -q >/dev/null 2>&1
	dpkg --audit 2>/dev/null | grep -q . && mauvais "paquets encore cassés : sudo dpkg --audit" || bon "installations interrompues terminées"
else
	bon "aucun paquet cassé"
fi
mc-email-admin --installer-paquets >/dev/null 2>&1 && bon "paquets de messagerie présents" || mauvais "paquets de messagerie incomplets (réseau ?)"

etape "2. Disque"
for p in / /var; do
	L=$(df -P "$p" | awk 'NR==2{print 100-$5}' | tr -d %)
	[ "${L:-100}" -ge 10 ] && bon "$p : $L % libre" || mauvais "$p : seulement $L % libre (journaux : sudo journalctl --vacuum-size=200M ; anciens paquets : sudo apt-get clean)"
done

etape "3. Messagerie (mc-email-admin --reparer)"
T=$(mktemp); mc-email-admin --reparer > "$T" 2>&1; RC=$?
sed 's/^/  /' "$T" | tail -n 40; rm -f "$T"
[ $RC = 0 ] && bon "messagerie vérifiée" || mauvais "messagerie : voir ci-dessus"

etape "4. Services"
for s in mc-email-admin mcie-webmail postfix dovecot rspamd redis-server fail2ban nftables ssh; do
	systemctl list-unit-files "$s.service" 2>/dev/null | grep -q "$s" || continue
	if systemctl is-active -q "$s"; then bon "$s actif"
	else
		systemctl restart "$s" 2>/dev/null; sleep 2
		systemctl is-active -q "$s" && bon "$s redémarré" || mauvais "$s ne démarre pas : sudo journalctl -u $s -n 50"
	fi
done

etape "5. Portail et webmail"
PA=$(mc-email-admin --ports 2>/dev/null | awk 'NR==1{print $1}'); PW=$(mc-email-admin --ports 2>/dev/null | awk '/[Ww]ebmail/{print $1; exit}')
c=$(curl -sk -o /dev/null -w '%{http_code}' -m 8 "https://127.0.0.1:${PA:-10999}/"); [ "$c" = 200 ] && bon "portail : HTTPS $c" || mauvais "portail : HTTPS $c"
if systemctl list-unit-files mcie-webmail.service >/dev/null 2>&1 && [ -d /opt/mcie-webmail ]; then
	c=$(curl -sk -o /dev/null -w '%{http_code}' -m 8 "https://127.0.0.1:${PW:-10445}/connexion"); [ "$c" = 200 ] && bon "webmail : HTTPS $c" || mauvais "webmail : HTTPS $c"
	if [ -f /etc/mc-email-admin/interne.cle ]; then
		r=$(curl -s -m 5 -X POST -H "X-MCIE-Cle: $(cat /etc/mc-email-admin/interne.cle)" http://127.0.0.1:10998/etat)
		echo "$r" | grep -q '"ok": true' && bon "API interne du webmail : $r" || { systemctl restart mc-email-admin; mauvais "API interne muette : portail redémarré"; }
	fi
fi

etape "6. Certificat Let's Encrypt"
if command -v certbot >/dev/null && [ -d /etc/letsencrypt/live ] && ls /etc/letsencrypt/live/*/fullchain.pem >/dev/null 2>&1; then
	certbot renew -q --no-random-sleep-on-renew 2>/dev/null && bon "certificats à jour (renouvelés si besoin)" || mauvais "renouvellement impossible : port 80 → 10080 ouvert ? enregistrement A ?"
else
	bon "pas de certificat Let's Encrypt (certificat auto-signé ou autorité locale)"
fi

etape "7. Réseau et nom"
F=$(hostname -f 2>/dev/null)
case "$F" in *.*) bon "nom complet : $F" ;; *) mauvais "nom complet absent : sudo mcie-configurer-domaine (ou sudo mcie-config)" ;; esac
getent hosts debian.org >/dev/null 2>&1 && bon "résolution DNS correcte" || mauvais "résolution DNS impossible : /etc/resolv.conf, box"

etape "8. SSH et énergie"
[ -x /usr/local/sbin/mcie-ssh ] && { /usr/local/sbin/mcie-ssh >/dev/null 2>&1; systemctl is-active -q ssh && bon "SSH actif" || mauvais "SSH inactif"; }
[ -x /usr/local/sbin/mcie-energie ] && { /usr/local/sbin/mcie-energie >/dev/null 2>&1 && bon "jamais de veille, capot ignoré, écran allumé"; }
[ -x /usr/local/sbin/mcie-stockage ] && { /usr/local/sbin/mcie-stockage >/dev/null 2>&1 && bon "stockage réglé (carte SD / eMMC : noatime, journal limité, zram)"; }

if [ -x /usr/bin/xfce4-session ] || ls /usr/share/xsessions/*.desktop >/dev/null 2>&1; then reparer_bureau; fi

etape "10. Rapport"
[ -x /usr/local/sbin/mcie-rapport ] && /usr/local/sbin/mcie-rapport | sed 's/^/  /'

echo
echo "Bilan : $OK correct(s), $KO problème(s) restant(s)."
[ $KO = 0 ] || echo "Envoyez le rapport (fichier mcie-rapport-… sur le bureau) pour analyse."
exit $KO
