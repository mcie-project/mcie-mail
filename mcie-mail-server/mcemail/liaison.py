# -*- coding: utf-8 -*-
"""Liaison des boîtes aux lettres avec l'annuaire LDAP du Synology (LDAP Server / OpenLDAP) ou Active Directory.

Principe (mode « liaison mail2 ») :
- chaque compte de l'annuaire garde son adresse d'inscription dans l'attribut standard `mail` (« mail 1 ») ;
- MCIE Mail Server écrit l'adresse de la boîte qu'il crée dans l'attribut `mail2` (« mail 2 »), avec l'état
  `mcieMailEtat` (attente = mot de passe à initialiser par « Première connexion », actif, suspendu), sur la classe
  auxiliaire `mcieMailCompte` ajoutée au compte (schéma MCIE à installer sur le serveur LDAP, voir schema_*) ;
- l'utilisateur se connecte avec son identifiant, son adresse d'inscription ou l'adresse de sa boîte ;
- le mot de passe reste celui de l'annuaire : il est vérifié par liaison (« bind ») et modifié par l'opération
  standard Password Modify (RFC 3062, ldappasswd), jamais copié ni stocké par MCIE.

Jetons « Première connexion » / « Mot de passe oublié » : 256 bits aléatoires, conservés seulement sous forme
d'empreinte SHA-256, à usage unique, durée limitée, un seul jeton actif par compte, demandes limitées par compte et
par adresse IP, envoyés uniquement à l'adresse d'inscription enregistrée dans l'annuaire."""
import base64
import hashlib
import json
import os
import re
import secrets
import smtplib
import tempfile
import threading
import time
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from .core import DATA_DIR, Invalide, RE_ATTR, audit, domaines_noms, port, run

OC = 'mcieMailCompte'
A_BOITE = 'mail2'
A_ETAT = 'mcieMailEtat'
# Active Directory : attributs standard du schéma AD (Windows Server 2012 et plus, classe auxiliaire
# msDS-CloudExtensions des comptes utilisateur) : aucune extension de schéma, rien d'irréversible.
AD_BOITE = 'msDS-cloudExtensionAttribute1'   # « mail 2 » : adresse de la boîte
AD_ETAT = 'msDS-cloudExtensionAttribute2'    # attente / actif / suspendu
ETATS = ('attente', 'actif', 'suspendu')
# OID privés : arc 2.25 (UUID, ITU-T X.667), aucun enregistrement nécessaire
OID = '2.25.13211060569819317857940614418742445467'
JETONS = DATA_DIR + '/jetons.json'
DUREE = {'premiere': 24 * 3600, 'oubli': 30 * 60, 'invitation': 72 * 3600}
LIMITE_COMPTE = (3, 3600)   # 3 demandes par heure et par compte
LIMITE_IP = (10, 3600)      # 10 demandes par heure et par adresse IP
_verrou = threading.RLock()
_ip = {}


# ------------------------------------------------------------------ configuration
def actif(cfg):
    a = cfg['annuaire']
    return a['type'] in ('ldap', 'ad') and a.get('liaison') == 'mail2'


def est_ad(a):
    return a.get('type') == 'ad'


def ab(a):
    """Attribut de l'adresse de la boîte (« mail 2 »)."""
    return AD_BOITE if est_ad(a) else A_BOITE


def ae(a):
    """Attribut de l'état de la boîte."""
    return AD_ETAT if est_ad(a) else A_ETAT


def filtre_lie(a):
    return '(%s=*)' % AD_BOITE if est_ad(a) else '(objectClass=%s)' % OC


def attr_login(a):
    return a.get('attr_login') or ('sAMAccountName' if est_ad(a) else 'uid')


# ------------------------------------------------------------------ schéma MCIE
def schema_ldif():
    """Schéma au format cn=config (OpenLDAP 2.4+ avec configuration dynamique)."""
    return ('dn: cn=mcie-mail,cn=schema,cn=config\nobjectClass: olcSchemaConfig\ncn: mcie-mail\n'
            "olcAttributeTypes: ( %s.1.1 NAME 'mail2' DESC 'MCIE Mail : adresse de la boite creee par MCIE Mail Server' "
            "EQUALITY caseIgnoreIA5Match SUBSTR caseIgnoreIA5SubstringsMatch SYNTAX 1.3.6.1.4.1.1466.115.121.1.26{256} SINGLE-VALUE )\n"
            "olcAttributeTypes: ( %s.1.2 NAME 'mcieMailEtat' DESC 'MCIE Mail : attente, actif ou suspendu' "
            "EQUALITY caseIgnoreMatch SYNTAX 1.3.6.1.4.1.1466.115.121.1.15{16} SINGLE-VALUE )\n"
            "olcObjectClasses: ( %s.2.1 NAME 'mcieMailCompte' DESC 'MCIE Mail : compte lie a une boite' SUP top AUXILIARY "
            "MUST ( mail2 ) MAY ( mcieMailEtat ) )\n") % (OID, OID, OID)


def schema_slapd():
    """Même schéma au format slapd.conf (fichier .schema inclus par « include »)."""
    return ('# MCIE Mail : schema (mail2, mcieMailEtat, classe auxiliaire mcieMailCompte)\n'
            "attributetype ( %s.1.1 NAME 'mail2'\n\tDESC 'MCIE Mail : adresse de la boite creee par MCIE Mail Server'\n"
            "\tEQUALITY caseIgnoreIA5Match\n\tSUBSTR caseIgnoreIA5SubstringsMatch\n\tSYNTAX 1.3.6.1.4.1.1466.115.121.1.26{256}\n\tSINGLE-VALUE )\n\n"
            "attributetype ( %s.1.2 NAME 'mcieMailEtat'\n\tDESC 'MCIE Mail : attente, actif ou suspendu'\n\tEQUALITY caseIgnoreMatch\n"
            "\tSYNTAX 1.3.6.1.4.1.1466.115.121.1.15{16}\n\tSINGLE-VALUE )\n\n"
            "objectclass ( %s.2.1 NAME 'mcieMailCompte'\n\tDESC 'MCIE Mail : compte lie a une boite'\n\tSUP top AUXILIARY\n"
            "\tMUST ( mail2 )\n\tMAY ( mcieMailEtat ) )\n") % (OID, OID, OID)


def script_nas():
    """Script à lancer sur le NAS Synology en root : Planificateur de tâches de DSM (sans SSH) ou SSH.
    Ce n'est PAS un paquet DSM (.spk) : le Centre de paquets le refuserait (« fichier corrompu ou non valide »)."""
    return r'''#!/bin/sh
# MCIE Mail : ajoute le schema mail2 / mcieMailEtat / mcieMailCompte au serveur LDAP du Synology (paquet LDAP Server).
# Version 3 (15/12/2026) : sans ldapadd (absent de DSM) ; test de la configuration avant redemarrage ;
# attente du demarrage jusqu'a 90 s ; compte rendu detaille en cas d'echec (cause exacte donnee par slapd).
# Ce n'est PAS un paquet du Centre de paquets : a lancer en root, au choix :
#   - SSH :  sudo sh /volume1/<dossier>/mcie-schema-synology/mcie-schema-synology.sh
#   - DSM > Panneau de configuration > Planificateur de taches > Creer > Tache declenchee > Script defini par l'utilisateur,
#     utilisateur root, commande :  sh /volume1/<dossier>/mcie-schema-synology/mcie-schema-synology.sh
# Option --diagnostic : affiche ce que le script a trouve, sans rien modifier.
# Compte rendu : mcie-schema-resultat.txt, a cote de ce script (lisible dans File Station).
ICI="$(cd "$(dirname "$0")" && pwd)"
JOURNAL="$ICI/mcie-schema-resultat.txt"
MODE="${1:-}"
TMPD=/tmp/mcie-schema.$$

pid_slapd() {
  for p in /proc/[0-9]*; do
    [ "$(cat "$p/comm" 2>/dev/null)" = slapd ] || continue
    [ -n "$(tr '\000' ' ' < "$p/cmdline" 2>/dev/null)" ] || continue   # processus zombie ou en cours d'arret
    echo "${p#/proc/}"; return 0
  done
  return 1
}

outil() {  # outil NOM : chemin d'un outil OpenLDAP (PATH, dossier de slapd, paquet LDAP Server)
  command -v "$1" 2>/dev/null && return 0
  for d in "$(dirname "$EXE" 2>/dev/null)" /var/packages/DirectoryServer/target/bin /var/packages/DirectoryServer/target/sbin \
           /var/packages/DirectoryServer/target/usr/bin /var/packages/DirectoryServer/target/usr/sbin /usr/syno/bin /usr/local/bin /usr/bin /usr/sbin; do
    [ -x "$d/$1" ] && { echo "$d/$1"; return 0; }
  done
  f=$(find /var/packages/DirectoryServer/ /usr/syno /usr/local -name "$1" -type f 2>/dev/null | head -n 1)
  [ -n "$f" ] && [ -x "$f" ] && { echo "$f"; return 0; }
  return 1
}

paquet() {  # nom interne du paquet LDAP Server
  for p in DirectoryServer LDAPServer; do synopkg status "$p" >/dev/null 2>&1 && { echo "$p"; return 0; }; done
  return 1
}

arreter() {
  P=$(paquet) && { synopkg stop "$P" >/dev/null 2>&1; }
  i=0; while pid_slapd >/dev/null && [ $i -lt 20 ]; do sleep 1; i=$((i + 1)); done
  if PID=$(pid_slapd); then kill "$PID"; sleep 3; fi
  ! pid_slapd >/dev/null
}

attendre() {  # attendre N : slapd present dans les N secondes
  i=0; while [ $i -lt "$1" ]; do pid_slapd >/dev/null && return 0; sleep 2; i=$((i + 2)); done
  return 1
}

demarrer() {
  if P=$(paquet); then
    echo "synopkg start $P :"; synopkg start "$P" 2>&1 | sed 's/^/  /'
    attendre 90 && return 0
    echo "synopkg status $P :"; synopkg status "$P" 2>&1 | sed 's/^/  /'
    return 1
  fi
  # sans synopkg : relance avec la ligne de commande d'origine
  sh -c "$ARGS" 2>&1 | sed 's/^/  /'
  attendre 30
}

cause() {  # pourquoi slapd ne demarre pas : test de la configuration et essai au premier plan (mode debogage)
  echo "---- diagnostic du demarrage ----"
  echo "slapd tournait sous : $UIDSLAPD"
  ls -la "$CONFD/cn=config/cn=schema" 2>&1 | sed 's/^/  /'
  if [ -x "$TMPD/slaptest" ]; then
    echo "slaptest :"; "$TMPD/slaptest" -F "$CONFD" -u 2>&1 | tail -n 15 | sed 's/^/  /'
  fi
  if command -v timeout >/dev/null 2>&1; then
    echo "slapd au premier plan (10 s, -d 256) :"
    timeout 10 sh -c "$ARGS -d 256" 2>&1 | tail -n 25 | sed 's/^/  /'
    pkill -x slapd 2>/dev/null; sleep 1
  fi
  [ -f /var/log/messages ] && { echo "journal systeme :"; grep -i -e slapd -e directoryserver /var/log/messages | tail -n 15 | sed 's/^/  /'; }
  echo "---- fin du diagnostic ----"
}

principal() {
  echo "== MCIE Mail : schema LDAP, version 3 ($(date '+%d/%m/%Y %H:%M:%S'))"
  [ "$(id -u)" = 0 ] || { echo "ERREUR : lancez ce script en root (SSH : sudo ; Planificateur de taches : utilisateur root)."; return 1; }
  for f in mcie-mail.schema mcie-mail.ldif; do
    [ -f "$ICI/$f" ] || { echo "ERREUR : $f absent a cote du script (decompressez tout le dossier)."; return 1; }
  done
  PID=$(pid_slapd) || { echo "ERREUR : slapd ne tourne pas. Demarrez le paquet LDAP Server (Centre de paquets) et relancez."; return 1; }
  ARGS=$(tr '\000' ' ' < "/proc/$PID/cmdline")
  EXE=$(readlink "/proc/$PID/exe")
  UIDSLAPD=$(grep -i '^Uid:' "/proc/$PID/status" | awk '{print $2}')
  echo "slapd (pid $PID, uid $UIDSLAPD) : $ARGS"
  echo "programme : $EXE ; paquet : $(paquet || echo '?')"
  CONF=$(echo "$ARGS" | sed -n 's/.* -f *\([^ ]*\).*/\1/p')
  CONFD=$(echo "$ARGS" | sed -n 's/.* -F *\([^ ]*\).*/\1/p')
  if [ -z "$CONF" ] && [ -z "$CONFD" ]; then
    for c in /var/packages/DirectoryServer/target/etc/data/slapd.d /var/packages/DirectoryServer/target/etc/openldap/slapd.d /etc/openldap/slapd.d; do
      [ -d "$c" ] && CONFD="$c" && break
    done
    [ -n "$CONFD" ] || for c in /var/packages/DirectoryServer/target/etc/data/slapd.conf /var/packages/DirectoryServer/target/etc/openldap/slapd.conf /etc/openldap/slapd.conf; do
      [ -f "$c" ] && CONF="$c" && break
    done
  fi
  echo "configuration : ${CONF:+fichier $CONF}${CONFD:+dossier cn=config $CONFD}"
  echo "ldapadd : $(outil ldapadd || echo absent)"
  if [ "$MODE" = "--diagnostic" ]; then
    [ -n "$CONFD" ] && ls -la "$CONFD" "$CONFD/cn=config/cn=schema" 2>&1
    [ -n "$CONF" ] && grep -n '^include' "$CONF"
    echo "(diagnostic : rien n'a ete modifie)"; return 0
  fi

  if [ -n "$CONF" ] && [ -f "$CONF" ]; then
    # ---------- slapd.conf : ligne include + redemarrage
    if grep -q 'mcie-mail.schema' "$CONF"; then
      echo "Le schema est deja declare dans $CONF."; return 0
    fi
    DIR=$(dirname "$CONF")/schema; [ -d "$DIR" ] || DIR=$(dirname "$CONF")
    cp -p "$CONF" "$CONF.avant-mcie-$(date +%Y%m%d%H%M%S)" || return 1
    cp "$ICI/mcie-mail.schema" "$DIR/mcie-mail.schema" && chmod 644 "$DIR/mcie-mail.schema" || return 1
    L=$(grep -n '^include' "$CONF" | tail -n 1 | cut -d: -f1)
    if [ -n "$L" ]; then sed -i "${L}a include $DIR/mcie-mail.schema" "$CONF"; else sed -i "1i include $DIR/mcie-mail.schema" "$CONF"; fi
    echo "Schema ajoute a $CONF ($DIR/mcie-mail.schema)."
    echo "Redemarrage de LDAP Server..."
    arreter; demarrer && { echo "slapd tourne : OK."; return 0; }
    echo "ERREUR : slapd ne redemarre pas : remise de la configuration d'origine."
    if command -v timeout >/dev/null 2>&1; then echo "slapd au premier plan :"; timeout 10 sh -c "$ARGS -d 256" 2>&1 | tail -n 20 | sed 's/^/  /'; pkill -x slapd; sleep 1; fi
    cp -p "$(ls -t "$CONF".avant-mcie-* | head -n 1)" "$CONF"; demarrer && echo "Configuration d'origine remise, slapd tourne."
    return 1
  fi

  [ -n "$CONFD" ] && [ -d "$CONFD/cn=config" ] || { echo "ERREUR : configuration de slapd introuvable. Lancez : sh $0 --diagnostic et envoyez le resultat."; return 1; }
  # ---------- cn=config
  if ls "$CONFD/cn=config/cn=schema/" 2>/dev/null | grep -q 'mcie-mail'; then
    echo "Le schema est deja present dans $CONFD."; return 0
  fi
  # 1) a chaud, si ldapadd et la socket ldapi existent
  LA=$(outil ldapadd)
  S=$(echo "$ARGS" | tr ' ' '\n' | sed -n 's#^ldapi://\(.*\)$#\1#p' | head -n 1)
  [ -n "$S" ] || S=$(find /run /var/run /var/packages/DirectoryServer/ -type s -name 'ldapi*' 2>/dev/null | head -n 1)
  if [ -n "$LA" ] && [ -n "$S" ]; then
    case "$S" in /*) U=$(echo "$S" | sed 's#/#%2F#g') ;; *) U="$S" ;; esac
    "$LA" -Y EXTERNAL -H "ldapi://$U" -f "$ICI/mcie-mail.ldif" && { echo "Schema ajoute a chaud (cn=config, ldapi)."; return 0; }
    echo "Ajout a chaud refuse : passage a la methode hors ligne."
  fi
  # 2) hors ligne : slapd arrete, slapadd -n0 (slapadd = slapd appele sous ce nom), puis redemarrage
  [ -x "$EXE" ] || { echo "ERREUR : programme slapd introuvable ($EXE)."; return 1; }
  SAUVE="$ICI/slapd.d-avant-mcie-$(date +%Y%m%d%H%M%S).tar"
  mkdir -p "$TMPD" && ln -sf "$EXE" "$TMPD/slapadd"
  PROPRIO=$(stat -c '%U:%G' "$CONFD/cn=config.ldif" 2>/dev/null || echo root:root)
  echo "Arret de LDAP Server..."
  arreter || { echo "ERREUR : impossible d'arreter slapd."; return 1; }
  tar -C "$(dirname "$CONFD")" -cf "$SAUVE" "$(basename "$CONFD")" || { demarrer; echo "ERREUR : sauvegarde impossible."; return 1; }
  echo "Sauvegarde de la configuration : $SAUVE"
  ln -sf "$EXE" "$TMPD/slaptest"
  remettre() {
    rm -rf "$CONFD" && tar -C "$(dirname "$CONFD")" -xpf "$SAUVE" && echo "Configuration d'origine remise."
    if demarrer; then echo "slapd tourne avec la configuration d'origine : LDAP Server fonctionne comme avant."
    else echo "!!! slapd ne redemarre pas : Centre de paquets > LDAP Server > Executer ; sinon restaurez $SAUVE (guide, par. 10)."; fi
  }
  if "$TMPD/slapadd" -n0 -F "$CONFD" -l "$ICI/mcie-mail.ldif" 2>&1 | sed 's/^/  /'; then :; fi
  if ! ls "$CONFD/cn=config/cn=schema/" | grep -q mcie-mail; then
    echo "ERREUR : slapadd n'a pas ajoute le schema ; configuration inchangee."
    remettre; rm -rf "$TMPD"; return 1
  fi
  chown -R "$PROPRIO" "$CONFD"
  for f in "$CONFD"/cn=config/cn=schema/*mcie-mail*; do chmod --reference="$CONFD/cn=config.ldif" "$f" 2>/dev/null || chmod 600 "$f"; done
  echo "Schema ajoute (cn=config, hors ligne). Test de la configuration :"
  if ! "$TMPD/slaptest" -F "$CONFD" -u 2>&1 | sed 's/^/  /'; then :; fi
  echo "Demarrage de LDAP Server (jusqu'a 90 s)..."
  if demarrer; then echo "slapd tourne : OK."; rm -rf "$TMPD"; return 0; fi
  echo "ERREUR : slapd ne demarre pas avec le schema."
  arreter >/dev/null 2>&1
  cause
  echo "Remise de la configuration d'origine..."
  remettre
  rm -rf "$TMPD"
  return 1
}

principal > "$JOURNAL" 2>&1
RC=$?
cat "$JOURNAL"
[ $RC = 0 ] && [ "$MODE" != "--diagnostic" ] && echo "Termine : MCIE Mail Server > Boites liees (Synology / AD) > Verifier le schema." | tee -a "$JOURNAL"
exit $RC
'''


def _cmd(cfg, outil, dn=None, mdp=None, extra=()):
    """Commande ldap* avec StartTLS / CA comme le reste de MCIE ; mot de passe dans un fichier temporaire (0600)."""
    from .pages_a import _ldap_cmd
    a = cfg['annuaire']
    return _ldap_cmd(cfg, [outil, '-x', '-H', a['uri'].rstrip('/')] + list(extra), dn, mdp)


def _lancer(cfg, outil, extra=(), dn=None, mdp=None, inp=None, timeout=30):
    cmd, env, pwf = _cmd(cfg, outil, dn, mdp, extra)
    try:
        return run(cmd, inp=inp, env=env, timeout=timeout, ro=(outil in ('ldapsearch', 'ldapwhoami')))
    finally:
        if pwf and os.path.exists(pwf):
            os.remove(pwf)


def ecriture(cfg):
    a = cfg['annuaire']
    if a.get('ecriture_dn'):
        return a['ecriture_dn'], a.get('ecriture_pw', '')
    raise Invalide('Renseignez le compte d\'écriture de l\'annuaire (Synology : uid=root,cn=users,dc=… et son mot de passe) dans « Annuaire LDAP / AD ».')


def schema_present(cfg):
    """True si le serveur LDAP connaît mail2 et mcieMailCompte (lecture du sous-schéma) ;
    Active Directory : présence de msDS-cloudExtensionAttribute1 et 2 dans le schéma (Windows Server 2012+)."""
    a = cfg['annuaire']
    if est_ad(a):
        rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-o', 'ldif-wrap=no', '-s', 'base', '-b', '', '(objectClass=*)', 'schemaNamingContext'],
                          a['bind_dn'] or None, a['bind_pw'])
        snc = ''.join(l.split(':', 1)[1].strip() for l in out.splitlines() if l.lower().startswith('schemanamingcontext:'))
        if rc != 0 or not snc:
            return False, 'Lecture du schéma AD impossible (code %s) : %s' % (rc, out[:200])
        rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-o', 'ldif-wrap=no', '-b', snc,
                                              '(|(lDAPDisplayName=%s)(lDAPDisplayName=%s))' % (AD_BOITE, AD_ETAT), 'lDAPDisplayName'],
                          a['bind_dn'] or None, a['bind_pw'])
        n = sum(1 for l in out.splitlines() if l.lower().startswith('ldapdisplayname:'))
        ok = rc in (0, 4) and n >= 2
        return ok, ('Active Directory : attributs %s (boîte) et %s (état) présents — aucun schéma à installer.' % (AD_BOITE, AD_ETAT) if ok
                    else 'Attributs msDS-cloudExtensionAttribute1/2 absents : niveau de schéma AD antérieur à Windows Server 2012 (mettez à jour le schéma de la forêt).')
    rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-o', 'ldif-wrap=no', '-b', 'cn=Subschema', '-s', 'base', '(objectClass=*)', 'attributeTypes', 'objectClasses'],
                      a['bind_dn'] or None, a['bind_pw'])
    if rc != 0:
        return False, 'Lecture du schéma impossible (code %s) : %s' % (rc, out[:200])
    t = out.lower()
    ok = "name 'mail2'" in t and "name 'mciemailcompte'" in t
    return ok, ('Schéma MCIE présent sur le serveur LDAP (mail2, mcieMailEtat, mcieMailCompte).' if ok
                else 'Schéma MCIE absent : cliquez « Créer les attributs sur le serveur LDAP ».')


def creer_schema(cfg, utilisateur='admin'):
    """Ajoute le schéma par cn=config avec le compte d'écriture (accepté si ce compte administre cn=config)."""
    ok, txt = schema_present(cfg)
    if est_ad(cfg['annuaire']):
        return [(ok, txt)]
    if ok:
        return [(True, 'Le schéma MCIE est déjà présent sur le serveur LDAP.')]
    dn, pw = ecriture(cfg)
    rc, out = _lancer(cfg, 'ldapadd', [], dn, pw, inp=schema_ldif())
    if rc == 0:
        audit(utilisateur, 'annuaire : schéma MCIE ajouté (mail2)', cfg['annuaire']['uri'])
        return [(True, 'Attributs mail2 et mcieMailEtat créés sur le serveur LDAP (cn=config).')]
    return [(False, 'Le serveur LDAP refuse l\'ajout à distance (code %s : %s). C\'est le cas habituel du Synology : téléchargez le « paquet schéma » '
                    'ci-dessous et lancez-le sur le NAS en SSH (sudo sh mcie-schema-synology.sh), puis « Vérifier le schéma ».' % (rc, out[:160]))]


# ------------------------------------------------------------------ lecture des comptes
def _ldif(texte):
    L, cur = [], None
    for l in texte.splitlines():
        if not l.strip():
            if cur:
                L.append(cur)
            cur = None
            continue
        if l.startswith('#') or ':' not in l:
            continue
        k, _, v = l.partition(':')
        v = base64.b64decode(v[1:].strip()).decode('utf-8', 'replace') if v.startswith(':') else v.strip()
        k = k.strip().lower()
        if k == 'dn':
            if cur:
                L.append(cur)
            cur = {'dn': v}
        elif cur is not None:
            cur.setdefault(k, []).append(v)
    if cur:
        L.append(cur)
    return L


def echapper(v):
    """Valeur dans un filtre LDAP (RFC 4515)."""
    return ''.join('\\%02x' % ord(c) if c in '*()\\\x00' else c for c in v)


def _compte(a, e):
    lg = attr_login(a).lower()
    v = lambda k: (e.get(k) or [''])[0]  # noqa
    b, et = v(ab(a).lower()), v(ae(a).lower())
    lie = bool(b) if est_ad(a) else OC.lower() in [x.lower() for x in e.get('objectclass', [])]
    return {'dn': e['dn'], 'login': v(lg), 'nom': v('displayname') or v('cn'), 'mail': v('mail').lower(), 'boite': b.lower(),
            'etat': (et or ('attente' if b else '')).lower(), 'lie': lie}


def comptes(cfg, terme=''):
    a = cfg['annuaire']
    f = '(&%s%s' % (a['filtre_base'], a['restriction'] or '')
    t = echapper((terme or '').strip()[:80])
    if t:
        f += '(|(%s=*%s*)(cn=*%s*)(mail=*%s*)(%s=*%s*))' % (attr_login(a), t, t, t, ab(a), t)
    f += ')'
    rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-o', 'ldif-wrap=no', '-b', a['base'], '-z', '2000', f,
                                          attr_login(a), 'cn', 'displayName', 'mail', ab(a), ae(a), 'objectClass'], a['bind_dn'] or None, a['bind_pw'])
    if rc not in (0, 4):
        from .pages_a import aide_ldap
        raise Invalide('Lecture de l\'annuaire impossible (code %s) : %s%s' % (rc, out[:300], aide_ldap(out)))
    L = [_compte(a, e) for e in _ldif(out)]
    return sorted([c for c in L if c['login']], key=lambda c: c['login'].lower())


def trouver(cfg, identifiant):
    """Compte lié correspondant à un identifiant, une adresse d'inscription ou une adresse de boîte (ou None)."""
    a = cfg['annuaire']
    i = (identifiant or '').strip().lower()
    if not re.match(r'^[a-z0-9._%+\-@]{1,200}$', i):
        return None
    t = echapper(i)
    upn = '(userPrincipalName=%s)' % t if est_ad(a) else ''
    f = '(&%s%s%s(|(%s=%s)(mail=%s)(%s=%s)%s))' % (a['filtre_base'], a['restriction'] or '', filtre_lie(a), attr_login(a), t, t, ab(a), t, upn)
    rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-o', 'ldif-wrap=no', '-b', a['base'], '-z', '3', f,
                                          attr_login(a), 'cn', 'displayName', 'mail', ab(a), ae(a), 'objectClass'], a['bind_dn'] or None, a['bind_pw'])
    L = _ldif(out) if rc in (0, 4) else []
    if len(L) != 1:   # aucun compte, ou ambiguïté (même adresse d'inscription sur deux comptes) : refus
        return None
    return _compte(a, L[0])


def _par_dn(cfg, dn):
    a = cfg['annuaire']
    rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-o', 'ldif-wrap=no', '-b', dn, '-s', 'base', '(objectClass=*)',
                                          attr_login(a), 'cn', 'displayName', 'mail', ab(a), ae(a), 'objectClass'], a['bind_dn'] or None, a['bind_pw'])
    L = _ldif(out) if rc == 0 else []
    if not L:
        raise Invalide('Compte introuvable dans l\'annuaire : %s' % dn)
    return _compte(a, L[0])


def _dn_ok(cfg, dn):
    base = cfg['annuaire']['base'].lower()
    if not dn or '\n' in dn or not dn.lower().endswith(base) or len(dn) > 400:
        raise Invalide('DN invalide.')
    return dn


# ------------------------------------------------------------------ écriture (lier, modifier, délier)
def _modifier(cfg, ldif):
    dn, pw = ecriture(cfg)
    rc, out = _lancer(cfg, 'ldapmodify', [], dn, pw, inp=ldif, timeout=60)
    if rc != 0:
        from .pages_a import aide_ldap
        aide = aide_ldap(out)
        if 'mail2' in out.lower() or 'undefined' in out.lower() or 'objectclass' in out.lower():
            aide += ' — Le schéma MCIE (mail2) est-il installé sur le serveur LDAP ? (Annuaire › Liaison des boîtes › Vérifier le schéma)'
        raise Invalide('L\'annuaire a refusé la modification (code %s) : %s%s' % (rc, out[:300], aide))


def _adresse_libre(cfg, adresse, dn=None):
    from .core import email_ok
    adr = email_ok(adresse.strip().lower(), domaines_noms(cfg))
    if any(u['email'] == adr for u in cfg['locaux']) or any(x['src'] == adr for x in cfg['alias']):
        raise Invalide('%s est déjà un compte local ou un alias de MCIE Mail Server.' % adr)
    a = cfg['annuaire']
    rc, out = _lancer(cfg, 'ldapsearch', ['-LLL', '-b', a['base'], '(|(%s=%s)(mail=%s))' % (ab(a), echapper(adr), echapper(adr)), '1.1'], a['bind_dn'] or None, a['bind_pw'])
    autres = [l.split(':', 1)[1].strip() for l in out.splitlines() if l.lower().startswith('dn:')] if rc in (0, 4) else []
    if [x for x in autres if x.lower() != (dn or '').lower()]:
        raise Invalide('%s est déjà utilisée par un autre compte de l\'annuaire.' % adr)
    return adr


def proposer(cfg, c, domaine):
    from .ldapsync import _ascii
    base = _ascii(c['login'].split('@')[0]) or _ascii(c['nom'])
    return '%s@%s' % (base, domaine) if base else ''


def lier(cfg, dn, adresse, utilisateur='admin', inviter=False):
    dn = _dn_ok(cfg, dn)
    c = _par_dn(cfg, dn)
    adr = _adresse_libre(cfg, adresse, dn)
    a = cfg['annuaire']
    L = ['dn: %s' % dn, 'changetype: modify']
    if not c['lie'] and not est_ad(a):
        L += ['add: objectClass', 'objectClass: %s' % OC, '-']
    L += ['replace: %s' % ab(a), '%s: %s' % (ab(a), adr), '-']
    if not c['lie'] or not c['etat']:
        L += ['replace: %s' % ae(a), '%s: attente' % ae(a), '-']
    _modifier(cfg, '\n'.join(L) + '\n')
    audit(utilisateur, 'annuaire : boîte liée', '%s -> %s' % (c['login'], adr))
    res = [(True, 'Boîte %s liée au compte %s (état : %s).' % (adr, c['login'], c['etat'] or 'attente'))]
    from .ldapsync import creer_boites
    res.append(creer_boites(cfg, [adr]))
    if inviter:
        res.append(inviter_compte(cfg, dn, utilisateur))
    return res


def changer_etat(cfg, dn, etat, utilisateur='admin'):
    dn = _dn_ok(cfg, dn)
    if etat not in ETATS:
        raise Invalide('État inconnu.')
    c = _par_dn(cfg, dn)
    if not c['lie']:
        raise Invalide('Ce compte n\'a pas de boîte liée.')
    _modifier(cfg, 'dn: %s\nchangetype: modify\nreplace: %s\n%s: %s\n-\n' % (dn, ae(cfg['annuaire']), ae(cfg['annuaire']), etat))
    if etat == 'suspendu':
        supprimer_jetons(c['dn'])
    audit(utilisateur, 'annuaire : état de la boîte', '%s -> %s' % (c['boite'], etat))
    return [(True, 'Boîte %s : %s.' % (c['boite'], {'attente': 'en attente de première connexion', 'actif': 'active', 'suspendu': 'suspendue (connexion refusée, courrier toujours reçu)'}[etat]))]


def delier(cfg, dn, utilisateur='admin'):
    dn = _dn_ok(cfg, dn)
    c = _par_dn(cfg, dn)
    if not c['lie']:
        return [(True, 'Ce compte n\'était pas lié.')]
    a = cfg['annuaire']
    L = ['dn: %s' % dn, 'changetype: modify']
    if not est_ad(a):
        L += ['delete: objectClass', 'objectClass: %s' % OC, '-']
    L += ['delete: %s' % ab(a), '-']
    if c['etat']:
        L += ['delete: %s' % ae(a), '-']
    _modifier(cfg, '\n'.join(L) + '\n')
    supprimer_jetons(dn)
    audit(utilisateur, 'annuaire : boîte déliée', '%s (%s)' % (c['login'], c['boite']))
    return [(True, 'Boîte %s déliée du compte %s : plus de connexion ni de réception. Le courrier déjà reçu reste sur le serveur (/var/mail/vhosts).' % (c['boite'], c['login']))]


# ------------------------------------------------------------------ jetons (première connexion, mot de passe oublié)
def _lire():
    try:
        with open(JETONS, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault('jetons', {})
    d.setdefault('demandes', {})
    t = time.time()
    d['jetons'] = {k: v for k, v in d['jetons'].items() if v['exp'] > t}
    d['demandes'] = {k: [x for x in v if t - x < 3600] for k, v in d['demandes'].items()}
    d['demandes'] = {k: v for k, v in d['demandes'].items() if v}
    return d


def _ecrire(d):
    os.makedirs(DATA_DIR, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR, prefix='.jetons-')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(d, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, JETONS)


def _empreinte(j):
    return hashlib.sha256(j.encode()).hexdigest()


def supprimer_jetons(dn):
    with _verrou:
        d = _lire()
        d['jetons'] = {k: v for k, v in d['jetons'].items() if v['dn'].lower() != dn.lower()}
        _ecrire(d)


def _nouveau_jeton(dn, nature):
    j = secrets.token_urlsafe(32)
    with _verrou:
        d = _lire()
        d['jetons'] = {k: v for k, v in d['jetons'].items() if v['dn'].lower() != dn.lower()}   # un seul jeton actif par compte
        d['jetons'][_empreinte(j)] = {'dn': dn, 'type': nature, 'exp': int(time.time() + DUREE[nature]), 'cree': int(time.time())}
        _ecrire(d)
    return j


def _limite(cle, n_max):
    with _verrou:
        d = _lire()
        L = d['demandes'].get(cle, [])
        if len(L) >= n_max:
            return False
        d['demandes'][cle] = L + [time.time()]
        _ecrire(d)
        return True


def masquer(adr):
    if '@' not in adr:
        return '***'
    l, dom = adr.split('@', 1)
    return (l[:1] + '•' * max(2, len(l) - 2) + l[-1:] if len(l) > 2 else l[:1] + '••') + '@' + dom


def _lien(cfg, j):
    w = int(cfg['ports'].get('webmail') or 10445)
    return 'https://%s:%d/mot-de-passe?j=%s' % (cfg['serveur']['hostname'] or 'localhost', w, j)


def _envoyer(cfg, dest, sujet, texte):
    doms = domaines_noms(cfg)
    exp = 'ne-pas-repondre@' + (doms[0] if doms else (cfg['serveur']['hostname'] or 'localhost'))
    m = EmailMessage()
    m['From'] = formataddr(('MCIE Mail — ' + (doms[0] if doms else 'messagerie'), exp))
    m['To'] = dest
    m['Subject'] = sujet
    m['Message-ID'] = make_msgid(domain=exp.split('@')[1])
    m['Auto-Submitted'] = 'auto-generated'
    m.set_content(texte)
    with smtplib.SMTP('127.0.0.1', port(cfg, 'smtp'), timeout=30) as s:
        s.send_message(m)


def _message(cfg, c, nature, j):
    lien = _lien(cfg, j)
    duree = {'premiere': '24 heures', 'oubli': '30 minutes', 'invitation': '3 jours'}[nature]
    ouv = 'Bonjour %s,\n\n' % (c['nom'] or c['login'])
    if nature in ('premiere', 'invitation'):
        sujet = 'Première connexion à votre messagerie %s' % c['boite']
        corps = (ouv + 'Votre boîte aux lettres %s est prête. Pour l\'utiliser, choisissez votre mot de passe en ouvrant ce lien :\n\n%s\n\n'
                 'Le lien est valable %s et ne sert qu\'une fois.\n' % (c['boite'], lien, duree))
    else:
        sujet = 'Réinitialisation du mot de passe de %s' % c['boite']
        corps = (ouv + 'Une demande de nouveau mot de passe a été faite pour votre messagerie %s.\nPour choisir un nouveau mot de passe, ouvrez ce lien :\n\n%s\n\n'
                 'Le lien est valable %s et ne sert qu\'une fois. Votre mot de passe actuel reste valable tant que vous n\'en avez pas choisi un nouveau.\n' % (c['boite'], lien, duree))
    corps += ('\nVous vous connecterez ensuite avec votre identifiant (%s), votre adresse d\'inscription ou votre adresse de messagerie %s.\n\n'
              'Vous n\'êtes pas à l\'origine de cette demande ? Ignorez ce message : rien ne sera changé.\n'
              'Ne transmettez jamais ce lien. L\'équipe informatique ne vous demandera jamais votre mot de passe.\n\n— Messagerie %s\n') % (
        c['login'], c['boite'], cfg['serveur']['hostname'])
    return sujet, corps


def inviter_compte(cfg, dn, utilisateur='admin'):
    """Envoi par l'administrateur du lien de première connexion (72 h) à l'adresse d'inscription."""
    c = _par_dn(cfg, _dn_ok(cfg, dn))
    if not c['lie']:
        return (False, 'Liez d\'abord une boîte à ce compte.')
    if not c['mail']:
        return (False, 'Le compte %s n\'a pas d\'adresse d\'inscription (attribut mail) dans l\'annuaire : renseignez-la dans DSM.' % c['login'])
    if c['etat'] == 'suspendu':
        return (False, 'Boîte suspendue : réactivez-la d\'abord.')
    j = _nouveau_jeton(dn, 'invitation')
    sujet, corps = _message(cfg, c, 'invitation', j)
    try:
        _envoyer(cfg, c['mail'], sujet, corps)
    except Exception as ex:  # noqa
        supprimer_jetons(dn)
        return (False, 'Lien non envoyé (serveur de messagerie : %s).' % ex)
    audit(utilisateur, 'annuaire : lien de première connexion envoyé', '%s -> %s' % (c['boite'], masquer(c['mail'])))
    return (True, 'Lien de première connexion (valable 3 jours) envoyé à l\'adresse d\'inscription de %s (%s).' % (c['login'], masquer(c['mail'])))


def demander(cfg, nature, identifiant, ip):
    """Demande publique (webmail). Réponse toujours identique pour ne pas révéler l'existence d'un compte."""
    if nature not in ('premiere', 'oubli'):
        raise Invalide('Demande inconnue.')
    if not actif(cfg):
        return
    if not _limite('ip:' + ip, LIMITE_IP[0]):
        audit('webmail', 'jeton : trop de demandes (IP)', ip)
        return
    c = trouver(cfg, identifiant)
    if not c or not c['mail'] or c['etat'] == 'suspendu':
        audit('webmail', 'jeton : demande sans suite', '%s depuis %s' % ((identifiant or '')[:60], ip))
        return
    if not _limite('dn:' + c['dn'].lower(), LIMITE_COMPTE[0]):
        audit('webmail', 'jeton : trop de demandes (compte)', c['login'])
        return
    if nature == 'premiere' and c['etat'] == 'actif':
        # compte déjà initialisé : on prévient la personne au lieu d'envoyer un lien
        try:
            _envoyer(cfg, c['mail'], 'Votre messagerie %s est déjà activée' % c['boite'],
                     'Bonjour,\n\nUne « première connexion » a été demandée pour %s, mais ce compte est déjà activé.\n'
                     'Si vous avez oublié votre mot de passe, utilisez « Mot de passe oublié » sur la page de connexion du webmail.\n'
                     'Vous n\'êtes pas à l\'origine de cette demande ? Ignorez ce message.\n' % c['boite'])
        except Exception:  # noqa
            pass
        return
    if nature == 'oubli' and c['etat'] == 'attente':
        nature = 'premiere'
    j = _nouveau_jeton(c['dn'], nature)
    sujet, corps = _message(cfg, c, nature, j)
    try:
        _envoyer(cfg, c['mail'], sujet, corps)
        audit('webmail', 'jeton envoyé (%s)' % nature, '%s -> %s depuis %s' % (c['boite'], masquer(c['mail']), ip))
    except Exception as ex:  # noqa
        audit('webmail', 'jeton : envoi impossible', '%s : %s' % (c['boite'], ex))


def lire_jeton(cfg, j):
    if not isinstance(j, str) or not re.match(r'^[A-Za-z0-9_\-]{40,60}$', j):
        return None
    with _verrou:
        v = _lire()['jetons'].get(_empreinte(j))
    if not v:
        return None
    try:
        c = _par_dn(cfg, v['dn'])
    except Invalide:
        return None
    if not c['lie'] or c['etat'] == 'suspendu':
        return None
    return {'type': v['type'], 'exp': v['exp'], 'login': c['login'], 'boite': c['boite'], 'mail_masque': masquer(c['mail']), 'nom': c['nom'], 'dn': c['dn'], 'mail': c['mail']}


# ------------------------------------------------------------------ politique de mot de passe
COURANTS = set('''motdepasse motdepasse1 motdepasse123 azerty azertyuiop azerty123 azerty1234 qwerty qwertyuiop password password1 password123
123456789012 1234567890 0123456789 abcdefghijkl soleil soleil123 bonjour bonjour123 marseille paris1234 doudou123 loveyou chouchou
iloveyou admin123 administrateur welcome welcome123 changeme changez-moi motdepasse! azertyuiop1 111111111111 000000000000 aaaaaaaaaaaa
'''.split())


def politique(mdp, contexte=()):
    """Liste des manquements (vide = accepté). Règles inspirées des recommandations ANSSI / NIST SP 800-63B."""
    err = []
    if not isinstance(mdp, str):
        return ['Mot de passe invalide.']
    if len(mdp) < 12:
        err.append('au moins 12 caractères')
    if len(mdp) > 128:
        err.append('128 caractères au plus')
    if any(ord(c) < 32 for c in mdp):
        err.append('pas de caractère de contrôle')
    classes = sum(bool(re.search(p, mdp)) for p in (r'[a-z]', r'[A-Z]', r'[0-9]', r'[^A-Za-z0-9]'))
    if len(mdp) < 16 and classes < 3:
        err.append('au moins 3 types de caractères parmi minuscules, majuscules, chiffres et symboles (ou une phrase de passe de 16 caractères et plus)')
    bas = mdp.lower()
    if bas in COURANTS or re.sub(r'[^a-z]', '', bas) in COURANTS:
        err.append('mot de passe trop courant')
    if re.search(r'(.)\1{3,}', mdp):
        err.append('pas plus de 3 fois le même caractère à la suite')
    for s in ('abcdefghijklmnopqrstuvwxyz', '0123456789', 'azertyuiop', 'qwertyuiop'):
        if any(s[i:i + 5] in bas for i in range(len(s) - 4)):
            err.append('pas de suite évidente (abcde, 12345, azert…)')
            break
    for m in contexte:
        for part in re.split(r'[@._\-\s]+', (m or '').lower()):
            if len(part) >= 4 and part in bas:
                err.append('ne doit pas contenir votre nom, identifiant ou adresse')
                break
        else:
            continue
        break
    return err


def _ad_pwd(mdp):
    return base64.b64encode(('"%s"' % mdp).encode('utf-16-le')).decode()


def _ldappasswd(cfg, dn_cible, mdp, dn=None, pw=None, ancien=None):
    """Nouveau mot de passe. LDAP (Synology) : Password Modify (RFC 3062, ldappasswd).
    Active Directory : attribut unicodePwd, connexion chiffrée obligatoire (ldaps:// ou StartTLS) ;
    avec ancien=… : changement par l'utilisateur lui-même (suppression de l'ancien + ajout du nouveau)."""
    a = cfg['annuaire']
    if est_ad(a):
        if not (a['uri'].startswith('ldaps://') or a.get('starttls')):
            return 53, 'Active Directory n\'accepte les mots de passe que par une connexion chiffrée : utilisez ldaps:// (port 636) ou StartTLS dans « Annuaire LDAP / AD ».'
        if ancien is not None:
            ldif = 'dn: %s\nchangetype: modify\ndelete: unicodePwd\nunicodePwd:: %s\n-\nadd: unicodePwd\nunicodePwd:: %s\n-\n' % (dn_cible, _ad_pwd(ancien), _ad_pwd(mdp))
        else:
            ldif = 'dn: %s\nchangetype: modify\nreplace: unicodePwd\nunicodePwd:: %s\n-\n' % (dn_cible, _ad_pwd(mdp))
        if dn is None:
            dn, pw = ecriture(cfg)
        rc, out = _lancer(cfg, 'ldapmodify', [], dn, pw, inp=ldif)
        if rc == 19:
            out = 'refusé par la stratégie de mots de passe du domaine (complexité, historique ou âge minimal) — ' + out
        return rc, out
    fd, f = tempfile.mkstemp(prefix='mc-np-')
    os.write(fd, mdp.encode())
    os.close(fd)
    os.chmod(f, 0o600)
    try:
        if dn is None:
            dn, pw = ecriture(cfg)
        return _lancer(cfg, 'ldappasswd', ['-T', f, dn_cible], dn, pw)
    finally:
        os.remove(f)


def definir(cfg, j, mdp, mdp2, ip):
    """Définit le mot de passe à partir d'un jeton valide. Retourne (ok, message, info)."""
    info = lire_jeton(cfg, j)
    if not info:
        return False, 'Lien invalide ou expiré : refaites une demande.', None
    if mdp != mdp2:
        return False, 'Les deux saisies ne sont pas identiques.', info
    err = politique(mdp, (info['login'], info['boite'], info['mail'], info['nom']))
    if err:
        return False, 'Mot de passe refusé : ' + ' ; '.join(err) + '.', info
    rc, out = _ldappasswd(cfg, info['dn'], mdp)
    if rc != 0:
        audit('webmail', 'mot de passe : refus de l\'annuaire', '%s (code %s)' % (info['login'], rc))
        return False, 'L\'annuaire a refusé le mot de passe (sa propre politique ?) : %s' % out[:160], info
    with _verrou:
        d = _lire()
        d['jetons'].pop(_empreinte(j), None)
        d['jetons'] = {k: v for k, v in d['jetons'].items() if v['dn'].lower() != info['dn'].lower()}
        _ecrire(d)
    try:
        _modifier(cfg, 'dn: %s\nchangetype: modify\nreplace: %s\n%s: actif\n-\n' % (info['dn'], ae(cfg['annuaire']), ae(cfg['annuaire'])))
    except Invalide as ex:
        audit('webmail', 'mot de passe : état non mis à jour', str(ex)[:200])
    audit('webmail', 'mot de passe défini (%s)' % info['type'], '%s depuis %s' % (info['boite'], ip))
    _notifier(cfg, info, ip)
    return True, 'Mot de passe enregistré. Vous pouvez vous connecter.', info


def _notifier(cfg, info, ip):
    try:
        _envoyer(cfg, info['mail'], 'Mot de passe modifié : %s' % info['boite'],
                 'Bonjour,\n\nLe mot de passe de votre messagerie %s vient d\'être %s le %s (adresse IP %s).\n\n'
                 'Si vous n\'êtes pas à l\'origine de ce changement, prévenez immédiatement l\'administrateur de la messagerie.\n' % (
                     info['boite'], 'défini' if info.get('type') in ('premiere', 'invitation') else 'modifié', time.strftime('%d/%m/%Y à %H:%M'), ip))
    except Exception:  # noqa
        pass


def changer(cfg, identifiant, ancien, nouveau, nouveau2, ip):
    """Changement par l'utilisateur connecté au webmail (ancien mot de passe exigé)."""
    c = trouver(cfg, identifiant)
    if not c or c['etat'] != 'actif':
        return False, 'Compte introuvable ou non activé.'
    if nouveau != nouveau2:
        return False, 'Les deux saisies ne sont pas identiques.'
    if nouveau == ancien:
        return False, 'Le nouveau mot de passe doit être différent de l\'ancien.'
    err = politique(nouveau, (c['login'], c['boite'], c['mail'], c['nom']))
    if err:
        return False, 'Mot de passe refusé : ' + ' ; '.join(err) + '.'
    if not _limite('chg:' + c['dn'].lower(), 5):
        return False, 'Trop d\'essais : réessayez dans une heure.'
    rc, _ = _lancer(cfg, 'ldapsearch', ['-LLL', '-s', 'base', '-b', c['dn'], '(objectClass=*)', '1.1'], c['dn'], ancien)   # vérification par liaison
    if rc != 0:
        audit('webmail', 'mot de passe : ancien refusé', '%s depuis %s' % (c['boite'], ip))
        return False, 'Mot de passe actuel incorrect.'
    rc, out = _ldappasswd(cfg, c['dn'], nouveau, c['dn'], ancien, ancien=ancien)   # d'abord avec ses propres droits
    if rc != 0:
        rc, out = _ldappasswd(cfg, c['dn'], nouveau)
    if rc != 0:
        return False, 'L\'annuaire a refusé le mot de passe : %s' % out[:160]
    supprimer_jetons(c['dn'])
    audit('webmail', 'mot de passe changé', '%s depuis %s' % (c['boite'], ip))
    _notifier(cfg, dict(c, type='changement'), ip)
    return True, 'Mot de passe changé.'
