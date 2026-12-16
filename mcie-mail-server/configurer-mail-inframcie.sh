#!/bin/sh
# =====================================================================
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#  MCIE Mail — configuration pour mail.inframcie.fr
#  MCIE Mail Server 2.5.2 + MCIE Webmail 1.0.2 (Debian 13)
#
#  Installé par install.sh sous le nom : mcie-configurer-domaine
#  Usage (sur le serveur, après install.sh des deux applications) :
#    sudo mcie-configurer-domaine --email-le vous@exemple.fr
#    (ou : sudo sh configurer-mail-inframcie.sh --email-le vous@exemple.fr)
#
#  Options :
#    --domaine DOMAINE    domaine de messagerie (défaut : inframcie.fr)
#    --hostname NOM       nom complet du serveur (défaut : mail.DOMAINE)
#    --email-le ADRESSE   e-mail du compte Let's Encrypt (une adresse qui
#                         ne dépend PAS de ce serveur, ex. Gmail/Free)
#    --ip IP              IP locale du serveur pour /etc/hosts
#                         (par défaut : la première de « hostname -I »)
#    --sans-letsencrypt   garde le certificat actuel (essais en local)
#    --sans-appliquer     enregistre seulement, sans appliquer
#
#  Ce que fait le script :
#    1. nom de la machine : mail / mail.inframcie.fr (+ /etc/hosts)
#    2. MCIE Mail Server : serveur mail.inframcie.fr, domaine principal inframcie.fr
#       (sélecteur DKIM « mail »), contact@ / postmaster@ / abuse@
#    3. paquets manquants + application de la configuration
#    4. certificat Let's Encrypt pour mail.inframcie.fr (port 80 -> 10080)
#       utilisé par Postfix, Dovecot ET MCIE Webmail, renouvellement auto
#    5. MCIE Webmail : suit MCIE Mail Server, titre « MCIE Webmail —
#       inframcie.fr », certificat public
#    6. affiche la zone DNS à publier chez l'hébergeur
# =====================================================================
set -eu

DOMAINE=inframcie.fr
HOTE=""
EMAIL_LE=""
IP=""
LE=1
APPLIQUER=1

while [ $# -gt 0 ]; do
  case "$1" in
    --domaine) shift; DOMAINE=$(printf '%s' "${1:-}" | tr 'A-Z' 'a-z') ;;
    --hostname) shift; HOTE=$(printf '%s' "${1:-}" | tr 'A-Z' 'a-z') ;;
    --email-le) shift; EMAIL_LE="${1:-}" ;;
    --ip) shift; IP="${1:-}" ;;
    --sans-letsencrypt) LE=0 ;;
    --sans-appliquer) APPLIQUER=0 ;;
    -h|--help) sed -n 2,33p "$0"; exit 0 ;;
    *) echo "Option inconnue : $1 (voir --help)"; exit 1 ;;
  esac
  shift
done

[ -n "$HOTE" ] || HOTE="mail.$DOMAINE"
COURT=${HOTE%%.*}
VALIDE='^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$'
echo "$DOMAINE" | grep -Eq "$VALIDE" || { echo "Domaine invalide : $DOMAINE"; exit 1; }
echo "$HOTE" | grep -Eq "$VALIDE" || { echo "Nom de serveur invalide : $HOTE"; exit 1; }
[ "$HOTE" != "$DOMAINE" ] || { echo "Le nom du serveur doit différer du domaine (ex. mail.$DOMAINE)."; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Lancez en administrateur : sudo mcie-configurer-domaine ..."; exit 1; }
MC=/usr/local/bin/mc-email-admin
CONF=/etc/mc-email-admin/config.json
WM_CONF=/etc/mcie-webmail/config.json
ACME=/var/lib/mc-email-admin/acme
[ -x "$MC" ] || { echo "MCIE Mail Server n'est pas installé : sudo sh install.sh d'abord."; exit 1; }
if [ "$LE" = 1 ] && [ -z "$EMAIL_LE" ]; then
  echo "Indiquez l'e-mail Let's Encrypt : --email-le vous@exemple.fr (ou --sans-letsencrypt)."; exit 1
fi
[ -n "$IP" ] || IP=$(hostname -I 2>/dev/null | awk '{print $1}')
[ -n "$IP" ] || { echo "IP locale introuvable : précisez --ip 192.168.x.y"; exit 1; }

echo "== MCIE Mail : configuration de $HOTE (domaine $DOMAINE, IP locale $IP)"

# Sauvegarde
SAUV=/var/lib/mc-email-admin/avant-inframcie-$(date +%Y%m%d-%H%M%S).tar.gz
tar czf "$SAUV" /etc/mc-email-admin /etc/hostname /etc/hosts $( [ -d /etc/mcie-webmail ] && echo /etc/mcie-webmail ) 2>/dev/null || true
echo "Sauvegarde : $SAUV"

# ---------------------------------------------------------------- 1. nom de la machine
echo "== 1. Nom de la machine"
hostnamectl set-hostname "$COURT" 2>/dev/null || echo "$COURT" > /etc/hostname
# une seule ligne pour mail.inframcie.fr dans /etc/hosts
sed -i "/[[:space:]]$HOTE\([[:space:]]\|$\)/d" /etc/hosts
sed -i "/^127\.0\.1\.1[[:space:]]/d" /etc/hosts
printf '%s\t%s %s\n' "$IP" "$HOTE" "$COURT" >> /etc/hosts
echo "hostname -f : $(hostname -f 2>/dev/null || echo '?')"

# ---------------------------------------------------------------- 2. MCIE Mail Server
echo "== 2. MCIE Mail Server"
"$MC" --migrer
python3 - "$CONF" "$HOTE" "$DOMAINE" "$EMAIL_LE" <<'PY'
import json, os, sys
fic, hote, dom, email = sys.argv[1:5]
cfg = json.load(open(fic, encoding='utf-8'))
s = cfg.setdefault('serveur', {})
s['hostname'] = hote
if email:
    s['le_email'] = email
if not s.get('alerte_email'):
    s['alerte_email'] = 'contact@' + dom
doms = cfg.setdefault('domaines', [])
d = next((x for x in doms if x.get('nom') == dom), None)
if d is None:
    doms.insert(0, {'nom': dom, 'actif': True, 'selecteur': 'mail', 'catchall': ''})
else:
    d['actif'] = True
    d.setdefault('selecteur', 'mail')
    doms.remove(d); doms.insert(0, d)   # domaine principal (mydomain)
# le nom du serveur ne doit pas être un domaine de messagerie
cfg['domaines'] = [x for x in doms if x.get('nom') != hote]
tmp = fic + '.tmp'
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w', encoding='utf-8') as f:
    json.dump(cfg, f, indent=2, ensure_ascii=False)
os.replace(tmp, fic)
print('Serveur : %s | domaine principal : %s | e-mail Let\'s Encrypt : %s' % (hote, dom, s.get('le_email') or '(aucun)'))
PY
"$MC" --contacts --domaine "$DOMAINE" --hostname "$HOTE"

# ---------------------------------------------------------------- 3. application
if [ "$APPLIQUER" = 1 ]; then
  echo "== 3. Paquets et application"
  if ! "$MC" --pret; then echo "Configuration incomplète (voir ci-dessus)."; exit 1; fi
  "$MC" --installer-paquets || echo "ATTENTION : paquets incomplets."
  "$MC" --apply || { echo "ERREUR : application refusée, ancienne configuration remise."; exit 1; }
  systemctl restart mc-email-admin
else
  echo "== 3. (--sans-appliquer) : rien n'est appliqué."
fi

# ---------------------------------------------------------------- 4. Let's Encrypt
CERT=/etc/letsencrypt/live/$HOTE/fullchain.pem
CLE=/etc/letsencrypt/live/$HOTE/privkey.pem
if [ "$LE" = 1 ] && [ "$APPLIQUER" = 1 ]; then
  echo "== 4. Certificat Let's Encrypt pour $HOTE"
  PUB=$(dig +short A "$HOTE" @1.1.1.1 2>/dev/null | tail -n1 || true)
  echo "DNS public : $HOTE -> ${PUB:-(aucun enregistrement A)}"
  [ -n "$PUB" ] || echo "ATTENTION : créez d'abord l'enregistrement A (voir la zone DNS plus bas)."
  mkdir -p "$ACME/.well-known/acme-challenge"; chmod 755 "$ACME"
  if certbot certonly --webroot -w "$ACME" --non-interactive --agree-tos --keep-until-expiring \
       -m "$EMAIL_LE" -d "$HOTE"; then
    mkdir -p /etc/letsencrypt/renewal-hooks/deploy
    cat > /etc/letsencrypt/renewal-hooks/deploy/mc-email <<'EOH'
#!/bin/sh
# MCIE Mail : recharge les services après renouvellement du certificat.
systemctl reload postfix dovecot 2>/dev/null || true
systemctl restart mc-email-admin 2>/dev/null || true
systemctl restart mcie-webmail 2>/dev/null || true
EOH
    chmod 755 /etc/letsencrypt/renewal-hooks/deploy/mc-email
    python3 - "$CONF" <<'PY'
import json, os, sys
fic = sys.argv[1]
cfg = json.load(open(fic, encoding='utf-8'))
cfg['serveur']['tls'] = 'letsencrypt'
tmp = fic + '.tmp'
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w', encoding='utf-8') as f:
    json.dump(cfg, f, indent=2, ensure_ascii=False)
os.replace(tmp, fic)
PY
    "$MC" --apply && echo "Postfix et Dovecot utilisent le certificat Let's Encrypt."
  else
    echo "ATTENTION : certbot a échoué. Vérifiez : enregistrement A de $HOTE vers votre IP publique,"
    echo "redirection 80 -> $IP:10080 sur la box, puis relancez ce script."
    LE=0
  fi
fi

# ---------------------------------------------------------------- 5. MCIE Webmail
if [ -d /opt/mcie-webmail ]; then
  echo "== 5. MCIE Webmail"
  mkdir -p /etc/mcie-webmail
  [ -f "$WM_CONF" ] || printf '{\n "suivre_mcie": true\n}\n' > "$WM_CONF"
  UTIL_LE=0; [ "$LE" = 1 ] && [ -f "$CERT" ] && UTIL_LE=1
  python3 - "$WM_CONF" "$DOMAINE" "$HOTE" "$CERT" "$CLE" "$UTIL_LE" <<'PY'
import json, sys
fic, dom, hote, cert, cle, le = sys.argv[1:7]
c = json.load(open(fic, encoding='utf-8'))
c['suivre_mcie'] = True                  # ports, domaines et nom repris de MCIE Mail Server
c['titre'] = 'MCIE Webmail — ' + dom
c['nom_serveur'] = hote
c['domaines'] = [dom]
if le == '1':
    c['cert'], c['cle'] = cert, cle      # certificat public : plus d'alerte dans le navigateur
json.dump(c, open(fic, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('Webmail : %s (certificat %s)' % (c['titre'], 'Let\'s Encrypt' if le == '1' else 'auto-signé'))
PY
  systemctl restart mcie-webmail && echo "Service mcie-webmail redémarré."
else
  echo "== 5. MCIE Webmail non installé (sudo sh install.sh dans mcie-webmail-1.0.2), étape ignorée."
fi

# Bureau graphique : liens du menu Applications › MCIE Mail avec le nouveau nom
if [ -x /usr/local/sbin/mcie-bureau ] && { [ -x /usr/bin/xfce4-session ] || ls /usr/share/xsessions/*.desktop >/dev/null 2>&1; }; then
  /usr/local/sbin/mcie-bureau >/dev/null 2>&1 && echo "Menu Applications › MCIE Mail mis à jour ($HOTE)."
fi

# ---------------------------------------------------------------- 6. zone DNS et résumé
WM=$("$MC" --ports | awk '/[Ww]ebmail/{print $1; exit}'); WM=${WM:-10445}
echo
echo "=================================================================="
echo " MCIE Mail — $HOTE configuré"
echo "=================================================================="
echo " Administration : https://$IP:$("$MC" --ports | awk 'NR==1{print $1}') (réseau local uniquement)"
echo " Webmail        : https://$HOTE:$WM"
echo " Clients (Outlook, Thunderbird, téléphone) :"
echo "   IMAP  $HOTE  port 10993 SSL/TLS"
echo "   SMTP  $HOTE  port 10465 SSL/TLS (ou 10587 STARTTLS)"
echo "   Identifiant : adresse complète (ex. contact@$DOMAINE)"
echo
echo " Box / routeur : 25 -> $IP:10025   80 -> $IP:10080   443 -> $IP:10443"
echo "                 + $WM -> $IP:$WM pour le webmail depuis Internet"
echo
echo " Zone DNS à publier pour $DOMAINE (DKIM : clé réelle ci-dessous) :"
case "$HOTE" in *."$DOMAINE") NOMA=${HOTE%."$DOMAINE"} ;; *) NOMA="$HOTE." ;; esac
printf '   %-20s A      <IP publique>\n' "$NOMA"
echo "   @                    MX 10  $HOTE."
echo "   @                    TXT    \"v=spf1 mx -all\""
echo "   _dmarc               TXT    \"v=DMARC1; p=quarantine; rua=mailto:postmaster@$DOMAINE\""
echo "   autoconfig           CNAME  $HOTE."
echo "   autodiscover         CNAME  $HOTE."
echo "   PTR (chez le FAI)    <IP publique> -> $HOTE"
DKIM=$(PYTHONPATH=/opt/mc-email-admin python3 -c "from mcemail.apply import dkim_public; print(dkim_public('$DOMAINE', 'mail'))" 2>/dev/null || true)
if [ -n "$DKIM" ]; then
  echo "   mail._domainkey      TXT    \"$DKIM\""
else
  echo "   mail._domainkey      TXT    -> page « Délivrabilité » de l'interface (zone complète à recopier)"
fi
echo
echo " Contrôle : sudo mc-email-admin --reparer   |   mots de passe contact@ : /etc/mc-email-admin/contacts.txt"
echo "=================================================================="
