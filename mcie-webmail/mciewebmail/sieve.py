# -*- coding: utf-8 -*-
"""Règles de courrier et réponse automatique (absence) : script Sieve envoyé à Dovecot par ManageSieve (RFC 5804).
Les règles s'appliquent sur le serveur, même quand le webmail est fermé (comme les règles serveur d'Outlook/Exchange)."""
import base64, re, socket, ssl

NOM_SCRIPT = 'mcie-webmail'


def _qs(s):
    return '"%s"' % str(s).replace('\\', '\\\\').replace('"', '\\"')


def generer(regles, absence):
    """regles : [{'champ': from|to|subject, 'op': contains|is, 'valeur', 'action': fileinto|seen|delete|redirect|flag, 'cible', 'stop'}]
    absence : {'actif', 'sujet', 'message', 'jours', 'debut', 'fin'}"""
    ext = {'fileinto', 'imap4flags'}
    corps = []
    for r in regles:
        if not r.get('actif', True) or not r.get('valeur'):
            continue
        champ = {'from': 'address :all "from"', 'to': 'address :all ["to", "cc"]', 'subject': 'header "subject"'}.get(r['champ'])
        if not champ:
            continue
        op = ':is' if r.get('op') == 'is' else ':contains'
        test = champ.replace('address ', 'address %s ' % op, 1) if champ.startswith('address') else 'header %s "subject"' % op
        test += ' ' + _qs(r['valeur'])
        act = r.get('action')
        if act == 'fileinto' and r.get('cible'):
            a = 'fileinto %s;' % _qs(r['cible'])
        elif act == 'seen':
            a = 'addflag "\\\\Seen";'
        elif act == 'flag':
            a = 'addflag "\\\\Flagged";'
        elif act == 'delete':
            a = 'discard;'
        elif act == 'redirect' and r.get('cible'):
            a = 'redirect :copy %s;' % _qs(r['cible'])
            ext.add('copy')
        else:
            continue
        corps.append('# %s\nif %s {\n    %s%s\n}' % (r.get('nom', 'règle').replace('\n', ' '), test, a, '\n    stop;' if r.get('stop') else ''))
    if absence.get('actif') and absence.get('message'):
        ext.add('vacation')
        cond = []
        if absence.get('debut') or absence.get('fin'):
            ext.update({'date', 'relational'})
            if absence.get('debut'):
                cond.append('currentdate :value "ge" "date" %s' % _qs(absence['debut']))
            if absence.get('fin'):
                cond.append('currentdate :value "le" "date" %s' % _qs(absence['fin']))
        v = 'vacation :days %d :subject %s %s;' % (max(1, min(int(absence.get('jours') or 1), 30)),
                                                     _qs(absence.get('sujet') or 'Réponse automatique'), _qs(absence['message']))
        corps.append('# Réponse automatique (absence)\n' + ('if allof(%s) {\n    %s\n}' % (', '.join(cond), v) if cond else v))
    return 'require [%s];\n\n%s\n' % (', '.join(_qs(x) for x in sorted(ext)), '\n\n'.join(corps))


class ManageSieve:
    def __init__(self, hote, port, verifier=False, timeout=15):
        self.s = socket.create_connection((hote, port), timeout=timeout)
        self.hote, self.verifier = hote, verifier
        self.f = self.s.makefile('rb')
        self.caps = self._reponse()[1]

    def _ligne(self):
        l = self.f.readline()
        if not l:
            raise OSError('connexion ManageSieve fermée')
        return l.decode('utf-8', 'replace').rstrip('\r\n')

    def _reponse(self):
        lignes = []
        while True:
            l = self._ligne()
            m = re.match(r'^\{(\d+)\+?\}$', l)
            if m:
                lignes.append(self.f.read(int(m.group(1))).decode('utf-8', 'replace'))
                continue
            if re.match(r'^(OK|NO|BYE)\b', l, re.I):
                return l.split()[0].upper(), lignes, l
            lignes.append(l)

    def cmd(self, texte, litteral=None):
        if litteral is not None:
            b = litteral.encode('utf-8')
            self.s.sendall(texte.encode() + (' {%d+}\r\n' % len(b)).encode() + b + b'\r\n')
        else:
            self.s.sendall(texte.encode() + b'\r\n')
        etat, lignes, fin = self._reponse()
        if etat != 'OK':
            raise OSError('ManageSieve : %s' % fin)
        return lignes

    def connexion(self, utilisateur, mdp):
        if any(l.upper().startswith('"STARTTLS"') for l in self.caps):
            self.cmd('STARTTLS')
            ctx = ssl.create_default_context()
            if not self.verifier:
                ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
            self.s = ctx.wrap_socket(self.s, server_hostname=self.hote)
            self.f = self.s.makefile('rb')
            self.caps = self._reponse()[1]
        jeton = base64.b64encode(('\0%s\0%s' % (utilisateur, mdp)).encode()).decode()
        self.cmd('AUTHENTICATE "PLAIN" "%s"' % jeton)

    def deposer(self, nom, script):
        self.cmd('PUTSCRIPT %s' % _qs(nom), script)
        self.cmd('SETACTIVE %s' % _qs(nom))

    def fermer(self):
        try:
            self.s.sendall(b'LOGOUT\r\n')
            self.s.close()
        except OSError:
            pass


def publier(cfg, utilisateur, mdp, regles, absence):
    script = generer(regles, absence)
    m = ManageSieve(cfg.get('sieve', {}).get('hote', '127.0.0.1'), int(cfg.get('sieve', {}).get('port', 4190)))
    try:
        m.connexion(utilisateur, mdp)
        m.deposer(NOM_SCRIPT, script)
    finally:
        m.fermer()
    return script
