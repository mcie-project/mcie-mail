#!/bin/sh
# =============================================================================
#  MCIE Mail — certificat unique et délivrabilité (Debian 13)          v1.0.0
#  Projet : https://github.com/mcie-project/mcie-project
#
#  1. Un seul certificat pour tout le serveur : Postfix (SMTP), Dovecot (IMAP),
#     portail d'administration MCIE Mail Server (mc-email-admin, port 10999)
#     et MCIE Webmail (port 10445). Le certificat Let's Encrypt du serveur mail
#     (ou, à défaut, celui de Postfix) est recopié à l'emplacement que chaque
#     application utilise déjà (propriétaire et droits conservés), puis les
#     services sont relancés. Un « deploy hook » Certbot refait la copie à
#     chaque renouvellement.
#  2. Contrôle anti-spam : nom du serveur, DNS inverse (PTR), SPF, DKIM, DMARC,
#     signature DKIM par Rspamd, et enregistrements à créer chez le registraire.
#
#  Usage :  sudo sh mcie-certificat-unique.sh             (applique + contrôle)
#           sudo sh mcie-certificat-unique.sh --verifier  (contrôle seul)
#           sudo sh mcie-certificat-unique.sh --domaine inframcie.fr --hote mail.inframcie.fr
#  Journal : /var/log/mcie-certificat-unique.log ; sauvegardes : /var/backups/mcie-certificats/
# =============================================================================
set -u
VERSION=1.0.0
JOURNAL=/var/log/mcie-certificat-unique.log
SAUVE=/var/backups/mcie-certificats/$(date +%Y%m%d-%H%M%S)
HOOK=/etc/letsencrypt/renewal-hooks/deploy/mcie-certificat-unique.sh
VERIFIER=0; DOMAINE=""; HOTE=""; DEPUIS_HOOK=0

while [ $# -gt 0 ]; do
  case "$1" in
    --verifier) VERIFIER=1 ;;
    --domaine) shift; DOMAINE="${1:-}" ;;
    --hote) shift; HOTE="${1:-}" ;;
    --hook) DEPUIS_HOOK=1 ;;
    -h|--help) sed -n '2,22p' "$0"; exit 0 ;;
  esac
  shift
done

[ "$(id -u)" -eq 0 ] || { echo "Lancez ce script avec sudo (droits root)."; exit 1; }
exec 3>>"$JOURNAL"
dire()  { printf '%s\n' "$*"; printf '%s %s\n' "$(date '+%F %T')" "$*" >&3; }
ok()    { dire "  [OK]  $*"; }
alerte(){ dire "  [!!]  $*"; }
info()  { dire "  [..]  $*"; }

dire "=== MCIE Mail — certificat unique et délivrabilité v$VERSION ==="

# --------------------------------------------------------------------------
# Nom du serveur et domaine
# --------------------------------------------------------------------------
[ -n "$HOTE" ] || HOTE=$(postconf -h myhostname 2>/dev/null || hostname -f)
[ -n "$DOMAINE" ] || DOMAINE=$(postconf -h mydomain 2>/dev/null || echo "${HOTE#*.}")
info "Serveur : $HOTE — domaine : $DOMAINE"

# --------------------------------------------------------------------------
# 1. Certificat de référence
# --------------------------------------------------------------------------
CERT=""; CLE=""
for d in "/etc/letsencrypt/live/$HOTE" "/etc/letsencrypt/live/$DOMAINE" /etc/letsencrypt/live/mail.*; do
  if [ -f "$d/fullchain.pem" ] && [ -f "$d/privkey.pem" ]; then CERT="$d/fullchain.pem"; CLE="$d/privkey.pem"; break; fi
done
if [ -z "$CERT" ]; then
  PC=$(postconf -h smtpd_tls_cert_file 2>/dev/null); PK=$(postconf -h smtpd_tls_key_file 2>/dev/null)
  if [ -f "$PC" ] && [ -f "$PK" ]; then CERT="$PC"; CLE="$PK"; alerte "Pas de certificat Let's Encrypt : celui de Postfix ($PC) sert de référence."; fi
fi
if [ -z "$CERT" ]; then
  alerte "Aucun certificat trouvé. Créez-le d'abord : sudo mcie-configurer-domaine --email-le vous@exemple.fr"
  exit 2
fi
CERT=$(readlink -f "$CERT"); CLE=$(readlink -f "$CLE")
FIN=$(openssl x509 -in "$CERT" -noout -enddate 2>/dev/null | cut -d= -f2)
NOMS=$(openssl x509 -in "$CERT" -noout -ext subjectAltName 2>/dev/null | tr ',' '\n' | sed -n 's/.*DNS://p' | tr '\n' ' ')
ok "Certificat de référence : $CERT (expire : $FIN ; noms : $NOMS)"
EMPREINTE=$(openssl x509 -in "$CERT" -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2)

# Applique ou contrôle un couple (certificat, clé) utilisé par une application
copier() { # $1 libellé, $2 fichier certificat de l'application, $3 fichier clé
  lib="$1"; c="$2"; k="$3"
  [ -n "$c" ] || return 0
  c=$(readlink -f "$c" 2>/dev/null || echo "$c"); k=$(readlink -f "$k" 2>/dev/null || echo "$k")
  if [ "$c" = "$CERT" ]; then ok "$lib utilise déjà le certificat de référence."; return 0; fi
  act=$(openssl x509 -in "$c" -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2)
  if [ "$act" = "$EMPREINTE" ]; then ok "$lib : même certificat ($c)."; return 0; fi
  if [ "$VERIFIER" -eq 1 ]; then alerte "$lib utilise un AUTRE certificat : $c"; return 0; fi
  mkdir -p "$SAUVE"; cp -a "$c" "$SAUVE/" 2>/dev/null; [ -n "$k" ] && cp -a "$k" "$SAUVE/" 2>/dev/null
  for paire in "$CERT:$c" "$CLE:$k"; do
    src=${paire%%:*}; dst=${paire#*:}
    [ -n "$dst" ] || continue
    proprio=$(stat -c '%u:%g' "$dst" 2>/dev/null || echo 0:0); mode=$(stat -c '%a' "$dst" 2>/dev/null || echo 640)
    mkdir -p "$(dirname "$dst")"
    cat "$src" > "$dst.mcie-tmp" && mv -f "$dst.mcie-tmp" "$dst"
    chown "$proprio" "$dst"; chmod "$mode" "$dst"
  done
  ok "$lib : certificat de référence copié dans $c (ancien sauvegardé dans $SAUVE)."
  RELANCER=1
}

# Chemins de certificat d'une application : lus dans ses fichiers de configuration
chemins_app() { # $1 = motif des dossiers ; affiche « certificat clé »
  for f in $(grep -rIlsiE '(cert|crt|pem)' $1 2>/dev/null | grep -vE '\.(py|js|css|html|pem|crt|key|md|txt|pdf)$' | head -40); do
    c=$(grep -hoiE '(ssl_?)?cert(ificat|ificate)?(_?file|_?path|e)?[[:space:]]*[=:][[:space:]]*"?[^"[:space:],;]+\.(pem|crt)' "$f" | head -1 | sed -E 's/.*[=:][[:space:]]*"?//')
    k=$(grep -hoiE '(ssl_?)?(key|cle|clef|privkey)(_?file|_?path)?[[:space:]]*[=:][[:space:]]*"?[^"[:space:],;]+\.(pem|key)' "$f" | head -1 | sed -E 's/.*[=:][[:space:]]*"?//')
    if [ -n "$c" ] && [ -f "$c" ]; then echo "$c $k"; return 0; fi
  done
  for c in $(find $1 -maxdepth 4 -type f \( -name '*.crt' -o -name 'cert*.pem' -o -name 'fullchain*.pem' \) 2>/dev/null | head -1); do
    k=$(find "$(dirname "$c")" -maxdepth 1 -type f \( -name '*.key' -o -name 'key*.pem' -o -name 'privkey*.pem' \) | head -1)
    echo "$c $k"; return 0
  done
}

RELANCER=0
dire ""
dire "--- 1. Certificat unique ---"
# Postfix
PC=$(postconf -h smtpd_tls_cert_file 2>/dev/null); PK=$(postconf -h smtpd_tls_key_file 2>/dev/null)
if [ "$(readlink -f "$PC" 2>/dev/null)" != "$CERT" ]; then
  if [ "$VERIFIER" -eq 1 ]; then alerte "Postfix utilise $PC"
  else postconf -e "smtpd_tls_cert_file = $CERT" "smtpd_tls_key_file = $CLE" "smtp_tls_cert_file = $CERT" "smtp_tls_key_file = $CLE"; ok "Postfix réglé sur le certificat de référence."; RELANCER=1; fi
else ok "Postfix utilise le certificat de référence."; fi
# Dovecot
DC=$(doveconf -h ssl_cert 2>/dev/null | sed 's/^<//'); [ -n "$DC" ] || DC=$(doveconf -h ssl_server_cert_file 2>/dev/null)
if [ -n "$DC" ] && [ "$(readlink -f "$DC" 2>/dev/null)" != "$CERT" ]; then
  if [ "$VERIFIER" -eq 1 ]; then alerte "Dovecot utilise $DC"
  else
    F=/etc/dovecot/conf.d/99-mcie-certificat.conf
    if doveconf -h ssl_server_cert_file >/dev/null 2>&1; then printf 'ssl_server_cert_file = %s\nssl_server_key_file = %s\n' "$CERT" "$CLE" > "$F"
    else printf 'ssl_cert = <%s\nssl_key = <%s\n' "$CERT" "$CLE" > "$F"; fi
    ok "Dovecot réglé sur le certificat de référence ($F)."; RELANCER=1
  fi
else ok "Dovecot utilise le certificat de référence."; fi
# Portail d'administration MCIE Mail Server et MCIE Webmail
set -- $(chemins_app "/etc/mc-email-admin /etc/mcie-mail-server /etc/mcie-mail /opt/mc-email-admin /opt/mcie-mail-server /var/lib/mc-email-admin /usr/local/lib/mc-email-admin")
copier "Portail d'administration (mc-email-admin, 10999)" "${1:-}" "${2:-}"
set -- $(chemins_app "/etc/mcie-webmail /opt/mcie-webmail /var/lib/mcie-webmail /usr/local/lib/mcie-webmail")
copier "MCIE Webmail (10445)" "${1:-}" "${2:-}"

if [ "$RELANCER" -eq 1 ] && [ "$VERIFIER" -eq 0 ]; then
  for s in postfix dovecot $(systemctl list-units --type=service --all --no-legend 2>/dev/null | awk '{print $1}' | grep -E '^(mc-email-admin|mcie-webmail|mcie-mail)' ); do
    systemctl restart "$s" 2>/dev/null && ok "Service relancé : $s" || alerte "Relance impossible : $s"
  done
fi
# Renouvellement automatique
if [ "$VERIFIER" -eq 0 ] && [ "$DEPUIS_HOOK" -eq 0 ] && [ -d /etc/letsencrypt ]; then
  mkdir -p "$(dirname "$HOOK")"
  install -m 0755 "$0" /usr/local/sbin/mcie-certificat-unique
  printf '#!/bin/sh\n/usr/local/sbin/mcie-certificat-unique --hook >/dev/null 2>&1\n' > "$HOOK"; chmod 755 "$HOOK"
  ok "Renouvellement : le certificat sera recopié partout à chaque renouvellement (commande : mcie-certificat-unique)."
fi
[ "$DEPUIS_HOOK" -eq 1 ] && exit 0

# --------------------------------------------------------------------------
# 2. Délivrabilité (les messages ne doivent plus arriver en indésirables)
# --------------------------------------------------------------------------
dire ""
dire "--- 2. Délivrabilité ---"
command -v dig >/dev/null 2>&1 || apt-get install -y -qq bind9-dnsutils >/dev/null 2>&1
IP=$(curl -4 -s --max-time 8 https://api.ipify.org 2>/dev/null || dig +short myip.opendns.com @resolver1.opendns.com 2>/dev/null)
info "Adresse publique : ${IP:-inconnue}"
A=$(dig +short A "$HOTE" @1.1.1.1 | tail -1)
[ "$A" = "$IP" ] && ok "$HOTE pointe vers $IP." || alerte "$HOTE pointe vers « ${A:-rien} » au lieu de $IP : corrigez l'enregistrement A chez le registraire."
MX=$(dig +short MX "$DOMAINE" @1.1.1.1 | awk '{print $2}' | sed 's/\.$//' | tr '\n' ' ')
echo "$MX" | grep -qw "$HOTE" && ok "MX de $DOMAINE : $MX" || alerte "MX de $DOMAINE = « $MX » : il doit désigner $HOTE."
if [ -n "$IP" ]; then
  PTR=$(dig +short -x "$IP" @1.1.1.1 | sed 's/\.$//')
  [ "$PTR" = "$HOTE" ] && ok "DNS inverse (PTR) : $IP → $PTR" || alerte "DNS inverse de $IP = « ${PTR:-aucun} » : demandez à votre fournisseur d'accès (Free : espace abonné › Ma Freebox › Personnaliser mon reverse DNS) de mettre $HOTE. Sans PTR correct, Gmail et Outlook classent en indésirables."
fi
MH=$(postconf -h myhostname); [ "$MH" = "$HOTE" ] && ok "Postfix se présente comme $MH." || { [ "$VERIFIER" -eq 1 ] && alerte "Postfix se présente comme $MH" || { postconf -e "myhostname = $HOTE"; systemctl reload postfix; ok "Postfix se présente maintenant comme $HOTE."; }; }
SPF=$(dig +short TXT "$DOMAINE" @1.1.1.1 | tr -d '"' | grep -i 'v=spf1')
if [ -n "$SPF" ]; then
  echo "$SPF" | grep -qE "ip4:$IP|[[:space:]]mx([[:space:]]|$)|a:$HOTE" && ok "SPF : $SPF" || alerte "SPF présent mais sans ce serveur : $SPF"
else alerte "Pas d'enregistrement SPF."; fi
SEL=$(grep -rhoE 'selector[[:space:]]*=[[:space:]]*"?[a-zA-Z0-9_-]+' /etc/rspamd/local.d/dkim_signing.conf /etc/rspamd/override.d/dkim_signing.conf 2>/dev/null | head -1 | sed -E 's/.*=[[:space:]]*"?//')
[ -n "$SEL" ] || SEL=mcie
DKIMPUB=""
for k in /var/lib/rspamd/dkim/$DOMAINE.$SEL.key /var/lib/rspamd/dkim/$SEL.key /etc/rspamd/dkim/$DOMAINE.$SEL.key; do
  [ -f "$k" ] && DKIMPUB=$(openssl rsa -in "$k" -pubout 2>/dev/null | grep -v '^-' | tr -d '\n') && break
done
DKIMDNS=$(dig +short TXT "$SEL._domainkey.$DOMAINE" @1.1.1.1 | tr -d '" ')
if [ -n "$DKIMDNS" ]; then
  if [ -n "$DKIMPUB" ] && echo "$DKIMDNS" | grep -q "$(echo "$DKIMPUB" | cut -c1-60)"; then ok "DKIM : $SEL._domainkey.$DOMAINE correspond à la clé de Rspamd."
  else alerte "DKIM publié ($SEL._domainkey) mais différent de la clé de Rspamd, ou clé introuvable."; fi
else alerte "Pas d'enregistrement DKIM $SEL._domainkey.$DOMAINE."; fi
grep -qsE 'enabled[[:space:]]*=[[:space:]]*false' /etc/rspamd/local.d/dkim_signing.conf && alerte "Signature DKIM désactivée dans Rspamd." || ok "Signature DKIM Rspamd active (sélecteur $SEL)."
DMARC=$(dig +short TXT "_dmarc.$DOMAINE" @1.1.1.1 | tr -d '"')
[ -n "$DMARC" ] && ok "DMARC : $DMARC" || alerte "Pas d'enregistrement DMARC."

dire ""
dire "--- Enregistrements DNS à créer ou corriger chez le registraire (Amen) ---"
dire "  $HOTE.               A     ${IP:-<adresse publique>}"
dire "  $DOMAINE.            MX 10 $HOTE."
dire "  $DOMAINE.            TXT   \"v=spf1 mx a:$HOTE ip4:${IP:-<adresse publique>} -all\""
[ -n "$DKIMPUB" ] && dire "  $SEL._domainkey.$DOMAINE. TXT \"v=DKIM1; k=rsa; p=$DKIMPUB\""
dire "  _dmarc.$DOMAINE.     TXT   \"v=DMARC1; p=quarantine; adkim=r; aspf=r; rua=mailto:postmaster@$DOMAINE\""
dire "  Reverse DNS de ${IP:-<adresse publique>} : $HOTE (chez le fournisseur d'accès)"
dire ""
dire "--- Expéditeurs à faire passer par ce serveur (sinon : indésirables) ---"
dire "  * Site WordPress inframcie.fr : extension MCIE Webmail 1.4.5+, dans wp-config.php :"
dire "      define( 'MWM_SITE_SMTP_USER', 'contact@$DOMAINE' ); define( 'MWM_SITE_SMTP_PASS', '...' );"
dire "  * NAS Synology (LDAP Server, notifications, Synology MailPlus éventuel) :"
dire "      DSM › Panneau de configuration › Notification › E-mail › Fournisseur SMTP personnalisé :"
dire "      serveur $HOTE, port 587, STARTTLS, compte contact@$DOMAINE, expéditeur contact@$DOMAINE."
dire "  * MCIE Webmail et le portail : déjà envoyés par Postfix (signés DKIM)."
dire ""
dire "Terminé. Journal : $JOURNAL"
