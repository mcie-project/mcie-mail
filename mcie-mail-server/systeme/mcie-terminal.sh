#!/bin/sh
# MCIE Mail : ouvre un terminal qui lance une commande d'administration (avec sudo) et attend avant de se fermer.
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
# Utilisé par les raccourcis « Réparer MCIE Mail » et « Rapport MCIE Mail » du bureau.
#   mcie-terminal mcie-reparer        mcie-terminal mcie-rapport
if [ -z "${MCIE_DANS_TERMINAL:-}" ] && [ -n "${DISPLAY:-}" ]; then
	for t in x-terminal-emulator xfce4-terminal gnome-terminal xterm; do
		command -v "$t" >/dev/null 2>&1 && exec "$t" -e env MCIE_DANS_TERMINAL=1 "$0" "$@"
	done
fi
echo "MCIE Mail : sudo $* (mot de passe de votre compte)"
sudo "$@"
echo
printf 'Terminé. Appuyez sur Entrée pour fermer cette fenêtre. '
read -r _
