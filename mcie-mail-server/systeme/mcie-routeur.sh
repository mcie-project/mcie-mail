#!/bin/sh
# mcie-routeur : configuration du routeur physique (box, routeur, pare-feu) pour CE serveur MCIE Mail
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#
# Affiche, pour MCIE Mail Server ET MCIE Webmail, le tableau exact des redirections à créer et des
# configurations prêtes à copier : Cisco IOS / IOS-XE, MikroTik RouterOS, Linux nftables, pfSense / OPNsense,
# box opérateur (Freebox, Livebox, Bbox, SFR). Rien n'est modifié sur le serveur ni sur le routeur.
#
#   mcie-routeur                      tout le tableau (réception, Let's Encrypt, nomades, webmail)
#   mcie-routeur --minimal            seulement 25 et 80 (réception + Let's Encrypt)
#   mcie-routeur --sans-webmail       ne pas publier le webmail sur Internet
#   mcie-routeur --ports-standard     publier aussi 465 / 587 / 993 vers les ports MCIE
#   mcie-routeur --wan-if NOM         interface Internet du routeur Cisco / MikroTik (défaut : GigabitEthernet0/0/0 / ether1)
#   mcie-routeur --ip A.B.C.D         adresse du serveur (défaut : détectée)
#   mcie-routeur --fichier            enregistre aussi /root/mcie-routeur-HOTE.txt (+ copie sur le Bureau)
set -u

CONF=/etc/mc-email-admin/config.json
MINIMAL=0; WEBMAIL=1; STANDARD=0; WAN_CISCO=GigabitEthernet0/0/0; WAN_MK=ether1; IP=""; FICHIER=0
while [ $# -gt 0 ]; do
	case "$1" in
		--minimal) MINIMAL=1 ;;
		--sans-webmail) WEBMAIL=0 ;;
		--ports-standard) STANDARD=1 ;;
		--wan-if) shift; WAN_CISCO="${1:-$WAN_CISCO}"; WAN_MK="${1:-$WAN_MK}" ;;
		--ip) shift; IP="${1:-}" ;;
		--fichier) FICHIER=1 ;;
		-h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
		*) echo "Option inconnue : $1 (mcie-routeur --help)"; exit 1 ;;
	esac
	shift
done

# --- ports de la configuration MCIE (valeurs par défaut sinon)
port() {
	v=""
	[ -r "$CONF" ] && v=$(python3 -c "import json,sys; print(json.load(open('$CONF')).get('ports',{}).get('$1',''))" 2>/dev/null)
	[ -n "$v" ] && echo "$v" || echo "$2"
}
P_SMTP=$(port smtp 10025); P_HTTP=$(port http 10080); P_HTTPS=$(port https 10443)
P_SMTPS=$(port smtps 10465); P_SUB=$(port submission 10587); P_IMAPS=$(port imaps 10993)
P_WEB=$(port webmail 10445); P_ADMIN=$(port admin 10999)

# --- machine
[ -z "$IP" ] && IP=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
[ -z "$IP" ] && IP=$(hostname -I 2>/dev/null | awk '{print $1}')
[ -z "$IP" ] && IP=192.168.1.20
IFACE=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')
GW=$(ip -4 route show default 2>/dev/null | awk '{print $3; exit}')
MAC=$( [ -n "$IFACE" ] && cat "/sys/class/net/$IFACE/address" 2>/dev/null )
NOM=$(hostname -f 2>/dev/null || hostname)
DHCP=non; ip -4 addr show "${IFACE:-lo}" 2>/dev/null | grep -q dynamic && DHCP=oui

# --- règles : "externe interne description"
REGLES="25 $P_SMTP Réception_du_courrier_(obligatoire)
80 $P_HTTP Let's_Encrypt_(certificat)"
if [ "$MINIMAL" = 0 ]; then
	REGLES="$REGLES
443 $P_HTTPS Autoconfiguration_et_MTA-STS
$P_SMTPS $P_SMTPS Envoi_SMTP_TLS_(utilisateurs_nomades)
$P_SUB $P_SUB Envoi_SMTP_STARTTLS_(utilisateurs_nomades)
$P_IMAPS $P_IMAPS Lecture_IMAPS_(utilisateurs_nomades)"
	[ "$STANDARD" = 1 ] && REGLES="$REGLES
465 $P_SMTPS Envoi_SMTP_TLS_(port_standard)
587 $P_SUB Envoi_STARTTLS_(port_standard)
993 $P_IMAPS IMAPS_(port_standard)"
	[ "$WEBMAIL" = 1 ] && REGLES="$REGLES
$P_WEB $P_WEB MCIE_Webmail"
fi

sortie() {
echo "=================================================================================="
echo " MCIE Mail pour Debian 13 — configuration du routeur physique"
echo " Serveur : $NOM   IP : $IP   interface : ${IFACE:-?}   MAC : ${MAC:-?}"
echo " Passerelle (box / routeur) : ${GW:-?}   adresse obtenue par DHCP : $DHCP"
echo " Applications : MCIE Mail Server (administration $P_ADMIN) + MCIE Webmail ($P_WEB)"
echo "=================================================================================="
echo
echo "1. ADRESSE FIXE DU SERVEUR"
if [ "$DHCP" = oui ]; then
	echo "   L'adresse est donnée par DHCP : créez un BAIL STATIQUE (réservation) sur la box / le routeur :"
else
	echo "   Adresse fixe configurée sur le serveur ; vérifiez qu'elle est hors de la plage DHCP du routeur."
	echo "   (Ou réservation DHCP :)"
fi
echo "   MAC ${MAC:-?}  ->  IP $IP   (nom : ${NOM%%.*})"
echo
echo "2. REDIRECTIONS DE PORTS (NAT / PAT) — protocole TCP uniquement, IP source : toutes"
printf "   %-10s %-16s %-10s %s\n" "Externe" "Vers" "Interne" "Rôle"
echo "$REGLES" | while read -r e i d; do printf "   %-10s %-16s %-10s %s\n" "$e" "$IP" "$i" "$(echo "$d" | tr '_' ' ')"; done
echo "   ----"
echo "   À NE JAMAIS rediriger : $P_ADMIN (portail d'administration), 22 (SSH), 4190, 10998, ni la « DMZ » de la box."
echo
echo "3. CISCO IOS / IOS-XE (ISR, routeur de TP) — à coller en mode configuration"
echo "   ! interfaces : remplacez les noms si besoin"
echo "   interface $WAN_CISCO"
echo "    ip nat outside"
echo "   interface GigabitEthernet0/0/1"
echo "    ip nat inside"
echo "   !"
echo "$REGLES" | while read -r e i d; do echo "   ip nat inside source static tcp $IP $i interface $WAN_CISCO $e"; done
echo "   !"
[ -n "$MAC" ] && {
echo "   ! réservation DHCP (si le routeur Cisco est le serveur DHCP)"
echo "   ip dhcp pool MCIE-MAIL"
echo "    host $IP 255.255.255.0"
echo "    client-identifier 01$(echo "$MAC" | tr -d ':' | sed 's/\(....\)/\1./g; s/\.$//')"
echo "    default-router ${GW:-192.168.1.1}"
}
echo "   end"
echo "   write memory"
echo "   ! vérifier : show ip nat translations | include $IP"
echo
echo "4. MIKROTIK ROUTEROS (terminal)"
echo "$REGLES" | while read -r e i d; do
	echo "   /ip firewall nat add chain=dstnat in-interface=$WAN_MK protocol=tcp dst-port=$e action=dst-nat to-addresses=$IP to-ports=$i comment=\"MCIE $(echo "$d" | tr '_' ' ')\""
done
[ -n "$MAC" ] && echo "   /ip dhcp-server lease add address=$IP mac-address=$MAC comment=\"MCIE Mail\""
echo
echo "5. ROUTEUR LINUX (nftables) — à ajouter dans la table nat du routeur"
echo "   table ip nat {"
echo "     chain prerouting { type nat hook prerouting priority dstnat;"
echo "$REGLES" | while read -r e i d; do echo "       iifname \"wan0\" tcp dport $e dnat to $IP:$i"; done
echo "     }"
echo "   }"
echo
echo "6. PFSENSE / OPNSENSE (interface web)"
echo "   Firewall › NAT › Port Forward › Add, une ligne par redirection :"
echo "   Interface WAN · Protocol TCP · Destination « WAN address » · Destination port = Externe ·"
echo "   Redirect target IP = $IP · Redirect target port = Interne · « Add associated filter rule »."
echo "   Réservation : Services › DHCP Server › LAN › Static mappings (MAC ${MAC:-?} -> $IP)."
echo
echo "7. BOX OPÉRATEUR"
echo "   Freebox : Paramètres de la Freebox › Mode avancé › Gestion des ports (et Baux DHCP permanents)."
echo "             Débloquer le port 25 : espace abonné › Ma Freebox › Blocage du SMTP sortant : désactivé."
echo "   Livebox : Paramètres avancés › Réseau › NAT/PAT (et DHCP › Baux statiques)."
echo "   Bbox    : Services de la box › Redirection de ports (et DHCP › Adresses fixes)."
echo "   SFR Box : Réseau › NAT (Translation de ports) (et DHCP › IP statiques)."
echo "   Pour chaque ligne du tableau 2 : port externe, IP $IP, port interne, TCP."
echo
echo "8. DOUBLE NAT (box + routeur) : redirigez sur la box vers l'adresse WAN du routeur (mêmes ports),"
echo "   puis sur le routeur vers $IP ; ou mettez la box en mode bridge / DMZ VERS LE ROUTEUR (jamais vers le serveur)."
echo
echo "9. DNS ET ACCÈS DEPUIS LE RÉSEAU LOCAL"
echo "   Si les postes internes n'atteignent pas mail.domaine par l'IP publique (pas de « hairpin NAT »),"
echo "   créez un enregistrement DNS local (split DNS) : ${NOM} -> $IP (Synology DNS Server, box, routeur)."
echo
echo "10. VÉRIFIER DEPUIS L'EXTÉRIEUR (4G ou autre réseau)"
echo "   nc -vz mail.votre-domaine 25      (doit répondre « 220 … ESMTP »)"
echo "   https://mail.votre-domaine:$P_WEB  (MCIE Webmail)"
echo "   Puis, sur le serveur : mc-email-admin --diagnostic"
echo
echo "Guide détaillé : Guide 4 — Réseau, et « Configuration du routeur physique » (Aide › Documentation)."
}

if [ "$FICHIER" = 1 ]; then
	F="/root/mcie-routeur-$(hostname -s 2>/dev/null || echo serveur).txt"
	sortie | tee "$F"
	for d in /home/*/Bureau /home/*/Desktop; do
		[ -d "$d" ] || continue
		u=$(stat -c %U "$d"); cp "$F" "$d/" 2>/dev/null && chown "$u" "$d/$(basename "$F")" 2>/dev/null
	done
	echo; echo "Enregistré : $F"
else
	sortie
fi
