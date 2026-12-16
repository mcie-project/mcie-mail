#!/bin/sh
# =====================================================================
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#  MCIE Mail — rapport complet de la machine (physique ou virtuelle)
#  Installé par install.sh sous le nom : mcie-rapport
#
#    sudo mcie-rapport            écrit /root/mcie-rapport-NOM-DATE.txt et une copie sur le bureau
#                                 de chaque utilisateur (dossier Bureau), à envoyer tel quel pour analyse
#
#  Aucun mot de passe, aucune clé ni aucun secret n'est écrit dans le rapport
#  (mots de passe de l'annuaire, clés DKIM, clés TLS, jetons : masqués ou absents).
# =====================================================================
[ "$(id -u)" = 0 ] || { echo "Lancez en administrateur : sudo mcie-rapport"; exit 1; }
D=$(date +%Y%m%d-%H%M%S)
H=$(hostname 2>/dev/null || echo serveur)
R=/root/mcie-rapport-$H-$D.txt
export LC_ALL=C.UTF-8

titre() { printf '\n==================== %s ====================\n' "$1"; }
cmd() {   # cmd "libellé" commande… : sortie limitée, erreurs incluses
	printf '\n--- %s\n$ %s\n' "$1" "$2"
	timeout 60 sh -c "$2" 2>&1 | head -n "${3:-80}"
}

{
echo "MCIE Mail — rapport de la machine $H — $(date '+%d/%m/%Y %H:%M:%S')"
echo "(aucun mot de passe ni clé n'est inclus)"

titre "1. Machine"
cmd "Système" "cat /etc/os-release | head -n 4; uname -r"
cmd "Matériel" "cat /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/product_name 2>/dev/null; systemd-detect-virt 2>/dev/null || echo physique"
cmd "Processeur, mémoire, disques" "nproc; free -h; df -h -x tmpfs -x devtmpfs"
cmd "Démarrage" "uptime; [ -d /sys/firmware/efi ] && echo UEFI || echo BIOS"
cmd "Portable : capot et batterie" "ls /proc/acpi/button/lid 2>/dev/null && cat /proc/acpi/button/lid/*/state 2>/dev/null; ls /sys/class/power_supply 2>/dev/null; cat /sys/class/power_supply/BAT*/capacity 2>/dev/null"
cmd "Réseau" "hostname -f; hostname -I; ip -br addr; ip route | head -n 5; cat /etc/resolv.conf | grep -v '^#'"

titre "2. Installation MCIE (premier démarrage)"
cmd "Journal d'installation (fin)" "tail -n 150 /var/log/mcie-installation.log" 160
cmd "Type d'installation" "ls /opt/mcie-installation 2>/dev/null; [ -f /opt/mcie-installation/bureau ] && echo 'type : bureau graphique' || echo 'type : serveur'"
cmd "Versions" "mc-email-admin --version; cat /opt/mcie-webmail/VERSION 2>/dev/null; grep -m1 -i version /opt/mcie-webmail/mciewebmail/__init__.py 2>/dev/null"

titre "3. Services"
for s in mc-email-admin mcie-webmail postfix dovecot rspamd redis-server clamav-daemon fail2ban nftables ssh lightdm NetworkManager mcie-premier-demarrage; do
	printf '%-24s %-10s %s\n' "$s" "$(systemctl is-active $s 2>/dev/null)" "$(systemctl is-enabled $s 2>/dev/null)"
done
cmd "Ports à l'écoute" "ss -ltnp | sed 's/users:.*//' | sort -u" 60
cmd "État MCIE" "mc-email-admin --status" 60
cmd "Configuration complète ?" "mc-email-admin --pret"
cmd "Ports configurés" "mc-email-admin --ports"
cmd "Erreurs système depuis le démarrage" "journalctl -b -p err --no-pager | tail -n 60" 60

titre "4. Configuration MCIE Mail Server (sans secrets)"
cmd "Serveur, domaines, annuaire" "python3 - <<'PY'
import json
c = json.load(open('/etc/mc-email-admin/config.json'))
s = c.get('serveur', {})
print('serveur :', s.get('hostname'), '| TLS :', s.get('tls'), '| e-mail Let\\'s Encrypt :', 'oui' if s.get('le_email') else 'non')
print('domaines :', ', '.join('%s (%s)' % (d['nom'], 'actif' if d.get('actif') else 'inactif') for d in c.get('domaines', [])))
print('comptes locaux :', len(c.get('locaux', [])), '| alias :', len(c.get('alias', [])))
a = dict(c.get('annuaire', {}))
for k in list(a):
    if 'pw' in k or 'mdp' in k or 'secret' in k:
        a[k] = '***' if a[k] else ''
print('annuaire :', json.dumps(a, ensure_ascii=False))
print('options :', json.dumps(c.get('options', {}), ensure_ascii=False))
print('ports :', json.dumps(c.get('ports', {})))
PY"
cmd "Liaison des boîtes (Synology / AD)" "cd /opt/mc-email-admin && python3 - <<'PY'
from mcemail import core, liaison
cfg = core.load_cfg()
print('liaison active :', liaison.actif(cfg), '| type :', cfg['annuaire']['type'])
if cfg['annuaire']['type'] in ('ldap', 'ad'):
    print('attributs / schéma :', liaison.schema_present(cfg))
    try:
        L = liaison.comptes(cfg)
        from collections import Counter
        print('comptes de l\\'annuaire :', len(L), '| liés :', sum(c['lie'] for c in L), '| états :', dict(Counter(c['etat'] or 'non lié' for c in L)))
    except Exception as ex:
        print('lecture des comptes impossible :', ex)
PY"
cmd "API interne (webmail)" "[ -f /etc/mc-email-admin/interne.cle ] && curl -s -m 5 -X POST -H \"X-MCIE-Cle: \$(cat /etc/mc-email-admin/interne.cle)\" http://127.0.0.1:10998/etat; echo"
cmd "Webmail joignable" "curl -sk -o /dev/null -w 'HTTP %{http_code}\n' -m 5 https://127.0.0.1:\$(mc-email-admin --ports 2>/dev/null | awk '/[Ww]ebmail/{print \$1; exit}')/connexion"
cmd "Portail joignable" "curl -sk -o /dev/null -w 'HTTP %{http_code}\n' -m 5 https://127.0.0.1:\$(mc-email-admin --ports 2>/dev/null | awk 'NR==1{print \$1}')/"

titre "5. Certificats et DNS public"
cmd "Certificats Let's Encrypt" "certbot certificates 2>/dev/null | grep -E 'Certificate Name|Domains|Expiry' || echo 'aucun'"
cmd "Certificat du portail" "openssl x509 -in /etc/mc-email-admin/web.crt -noout -subject -enddate 2>/dev/null"
HOTE=$(hostname -f 2>/dev/null)
DOM=$(python3 -c "import json;c=json.load(open('/etc/mc-email-admin/config.json'));print((c.get('domaines') or [{}])[0].get('nom',''))" 2>/dev/null)
cmd "DNS de $DOM (résolveur 1.1.1.1)" "for t in MX TXT; do echo \"\$t \$(dig +short \$t $DOM @1.1.1.1 | tr '\n' ' ')\"; done; echo \"A $HOTE \$(dig +short A $HOTE @1.1.1.1)\"; echo \"_dmarc \$(dig +short TXT _dmarc.$DOM @1.1.1.1)\"; echo \"mail._domainkey \$(dig +short TXT mail._domainkey.$DOM @1.1.1.1 | cut -c1-60)…\""

titre "6. Bureau graphique (menu, raccourcis, fond d'écran)"
cmd "Paquets du bureau" "dpkg -l xfce4 xfdesktop4 lightdm xfce4-power-manager x11-xserver-utils firefox-esr 2>/dev/null | awk '/^ii/{print \$2, \$3}'"
cmd "Menu Applications › MCIE Mail" "ls -la /usr/share/applications/mcie-*.desktop /etc/xdg/menus/applications-merged/mcie-mail.menu 2>&1; grep -h '^Name=\|^Exec=' /usr/share/applications/mcie-*.desktop 2>/dev/null"
cmd "Fond d'écran installé" "ls -la /usr/share/backgrounds/mcie/ 2>&1; update-alternatives --display desktop-background 2>/dev/null | head -n 3; grep -h background /etc/lightdm/lightdm-gtk-greeter.conf /usr/share/lightdm/lightdm-gtk-greeter.conf.d/*.conf 2>/dev/null"
cmd "Démarrage de session" "ls -la /etc/xdg/autostart/mcie-*.desktop /usr/local/lib/mcie/ 2>&1"
for maison in /home/*; do
	[ -d "$maison" ] || continue
	u=$(basename "$maison")
	cmd "Compte $u : raccourcis et fond" "ls -la $maison/Bureau/mcie-*.desktop $maison/Desktop/mcie-*.desktop 2>/dev/null; ls $maison/.config/mcie/ 2>/dev/null; grep -o 'monitor[^\"]*\"\\|last-image\" type=\"string\" value=\"[^\"]*' $maison/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml 2>/dev/null | head -n 12" 30
done
cmd "Écrans branchés (session graphique)" "for p in \$(pgrep -x xfdesktop); do u=\$(ps -o user= -p \$p); dp=\$(tr '\\0' '\\n' < /proc/\$p/environ | sed -n 's/^DISPLAY=//p'); xa=\$(tr '\\0' '\\n' < /proc/\$p/environ | sed -n 's/^XAUTHORITY=//p'); su \$u -s /bin/sh -c \"DISPLAY=\$dp XAUTHORITY=\$xa xrandr --listmonitors\"; done"

titre "7. SSH et énergie"
cmd "SSH" "mcie-ssh --etat"
cmd "Stockage (carte SD / eMMC / SSD)" "lsblk -o NAME,SIZE,TYPE,TRAN,RM,ROTA,MOUNTPOINTS; mcie-stockage --etat"
cmd "Énergie (veille, capot, écran)" "mcie-energie --etat; grep -h '^Handle\|^IdleAction' /etc/systemd/logind.conf.d/*.conf 2>/dev/null"
cmd "fail2ban" "fail2ban-client status 2>/dev/null"

titre "8. Fin"
echo "Rapport écrit par mcie-rapport. À envoyer tel quel (il ne contient aucun mot de passe) : https://github.com/mcie-project/mcie-mail/issues"
} > "$R" 2>&1
chmod 600 "$R"

# copie sur le bureau de chaque utilisateur
for maison in /home/*; do
	[ -d "$maison" ] || continue
	B="$maison/Bureau"; [ -d "$maison/Desktop" ] && [ ! -d "$B" ] && B="$maison/Desktop"
	[ -d "$B" ] || continue
	cp "$R" "$B/" && chown "$(stat -c %U:%G "$maison")" "$B/$(basename "$R")" && chmod 600 "$B/$(basename "$R")"
done
echo "Rapport : $R ($(wc -l < "$R") lignes)"
echo "Copie sur le bureau des utilisateurs : $(basename "$R")"
