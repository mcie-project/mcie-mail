#!/bin/sh
# MCIE Mail Server — fin de l'installation Debian (preseed/late_command).
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
# Copie l'application dans le système installé et programme son installation au premier démarrage
# (systemctl, apt et les services ne fonctionnent pas correctement dans le chroot de l'installateur).

SRC=/cdrom/mcie
T=/target
REP=/var/lib/mcie

APP=$(ls -d "$SRC"/mcie-mail-server-* 2>/dev/null | head -n 1)
[ -n "$APP" ] || { echo "MCIE : application introuvable sur le support" >&2; exit 0; }

mkdir -p "$T/opt/mcie-installation"
cp -r "$APP" "$T/opt/mcie-installation/"
# Webmail (installé au premier démarrage, après l'application)
for W in "$SRC"/mcie-webmail-*; do [ -d "$W" ] && cp -r "$W" "$T/opt/mcie-installation/"; done
cp "$SRC/premier-demarrage.sh" "$T/opt/mcie-installation/premier-demarrage.sh"
cp "$SRC/bureau.sh" "$T/opt/mcie-installation/bureau.sh" 2>/dev/null
# Type choisi pendant l'installation (questions.sh) : « bureau » = Xfce + Firefox sur l'administration
[ "$(cat "$REP/type" 2>/dev/null)" = bureau ] && touch "$T/opt/mcie-installation/bureau"

# Lien vers le portail d'administration, en mode graphique comme en ligne de commande :
#   commande « mcie-portail » + affichage à chaque ouverture de session (console et SSH)
mkdir -p "$T/usr/local/bin"
cp "$SRC/portail.sh" "$T/usr/local/bin/mcie-portail"
chmod 755 "$T/usr/local/bin/mcie-portail"
mkdir -p "$T/etc/update-motd.d"
printf '#!/bin/sh\n[ -x /usr/local/bin/mcie-portail ] && /usr/local/bin/mcie-portail\n' > "$T/etc/update-motd.d/60-mcie"
chmod 755 "$T/etc/update-motd.d/60-mcie"
chmod 755 "$T/opt/mcie-installation/premier-demarrage.sh"
cp "$SRC/mcie-premier-demarrage.service" "$T/etc/systemd/system/mcie-premier-demarrage.service"
mkdir -p "$T/etc/systemd/system/multi-user.target.wants"
ln -sf /etc/systemd/system/mcie-premier-demarrage.service \
	"$T/etc/systemd/system/multi-user.target.wants/mcie-premier-demarrage.service"

# Réponses (root seul)
mkdir -p "$T/root/.mcie"
chmod 700 "$T/root/.mcie"
for f in domaine hostname mdp email_le; do
	[ -f "$REP/$f" ] && cp "$REP/$f" "$T/root/.mcie/$f"
done
chmod 600 "$T/root/.mcie/"* 2>/dev/null
rm -f "$REP/mdp"

# Guides sur le serveur
if [ -d "$SRC/guides" ]; then
	mkdir -p "$T/usr/share/doc/mcie-mail-server"
	cp -r "$SRC/guides/." "$T/usr/share/doc/mcie-mail-server/"
fi

# Message à l'écran de connexion
mkdir -p "$T/etc/issue.d"
cat > "$T/etc/issue.d/mcie.issue" <<'EOF'
MCIE Mail Server : installation automatique en cours (premier démarrage).
Suivi : sudo tail -f /var/log/mcie-installation.log
Portail d'administration (quand l'installation sera finie) : https://\4:10999

EOF
exit 0
