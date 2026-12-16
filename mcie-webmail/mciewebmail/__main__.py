# -*- coding: utf-8 -*-
"""mcie-webmail [--port N] [--no-tls] [--afficher-config] [--version]"""
import argparse, json, sys

from . import VERSION, app, config


def main():
    ap = argparse.ArgumentParser(prog='mcie-webmail', description='MCIE Webmail %s : messagerie web pour MCIE Mail Server' % VERSION)
    ap.add_argument('--port', type=int, help='port HTTPS (défaut : 10445, ou réglage « webmail » de MCIE Mail Server)')
    ap.add_argument('--bind', help='adresse d\'écoute (défaut : 0.0.0.0)')
    ap.add_argument('--no-tls', action='store_true', help='HTTP simple (derrière un proxy HTTPS ou pour des essais)')
    ap.add_argument('--afficher-config', action='store_true', help='affiche la configuration effective puis quitte')
    ap.add_argument('--version', action='store_true')
    a = ap.parse_args()
    if a.version:
        print('MCIE Webmail %s' % VERSION)
        return 0
    cfg = config.charger()
    if a.port:
        cfg['port'] = a.port
    if a.bind:
        cfg['ecoute'] = a.bind
    if a.afficher_config:
        print(json.dumps(cfg, ensure_ascii=False, indent=1))
        return 0
    app.demarrer(cfg, tls=not a.no_tls)
    return 0


if __name__ == '__main__':
    sys.exit(main())
