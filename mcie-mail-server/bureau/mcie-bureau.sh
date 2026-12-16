#!/bin/sh
# =====================================================================
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#  MCIE Mail — intégration au bureau graphique (Xfce, et tout bureau XDG)
#  Installé par install.sh sous le nom : mcie-bureau
#
#    sudo mcie-bureau            installe (ou met à jour) :
#        - le sous-menu « MCIE Mail » du menu Applications :
#            MCIE Mail Server Administration, MCIE Webmail, Diagnostic, Guides MCIE Mail
#        - les icônes MCIE, et les raccourcis sur le bureau de chaque utilisateur
#        - le fond d'écran MCIE Mail (même style que le menu de démarrage de l'ISO)
#          pour tous les utilisateurs, et pour l'écran de connexion (LightDM)
#    sudo mcie-bureau --retirer  enlève menu, icônes, raccourcis automatiques et fond
#
#  Sans bureau graphique installé, les entrées sont posées quand même : elles
#  apparaîtront si un bureau est ajouté plus tard (relancez alors sudo mcie-bureau).
# =====================================================================
set -u
ICI="$(cd "$(dirname "$0")" && pwd)"
PARTAGE=/usr/local/share/mcie
APPS=/usr/share/applications
FONDS=/usr/share/backgrounds/mcie
FOND="$FONDS/mcie-mail-fond-1920x1080.png"
LIB=/usr/local/lib/mcie

[ "$(id -u)" = 0 ] || { echo "Lancez en administrateur : sudo mcie-bureau"; exit 1; }

retirer() {
	rm -f "$APPS"/mcie-admin.desktop "$APPS"/mcie-webmail.desktop "$APPS"/mcie-diagnostic.desktop "$APPS"/mcie-guides.desktop "$APPS"/mcie-reparer.desktop "$APPS"/mcie-rapport.desktop "$APPS"/mcie-routeur.desktop "$APPS"/mcie-mise-a-jour.desktop "$APPS"/mcie-langue.desktop
	rm -f /etc/xdg/menus/applications-merged/mcie-mail.menu /usr/share/desktop-directories/mcie-mail.directory
	rm -f /etc/xdg/autostart/mcie-raccourci.desktop /etc/xdg/autostart/mcie-session.desktop
	for t in 48 128 256; do rm -f /usr/share/icons/hicolor/${t}x${t}/apps/mcie-*.png; done
	command -v update-alternatives >/dev/null && update-alternatives --remove desktop-background "$FOND" >/dev/null 2>&1
	rm -rf "$FONDS" "$LIB/session-bureau.sh"
	X=/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml
	if grep -q 'MCIE Mail' "$X" 2>/dev/null; then rm -f "$X"; [ -f "$X.avant-mcie" ] && mv "$X.avant-mcie" "$X"; fi
	[ -f /etc/lightdm/lightdm-gtk-greeter.conf.avant-mcie ] && mv /etc/lightdm/lightdm-gtk-greeter.conf.avant-mcie /etc/lightdm/lightdm-gtk-greeter.conf
	rm -f /etc/lightdm/lightdm-gtk-greeter.conf.d/50-mcie.conf /usr/share/lightdm/lightdm-gtk-greeter.conf.d/99-mcie.conf
	command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor 2>/dev/null
	echo "Intégration MCIE Mail retirée du bureau (les raccourcis déjà copiés sur les bureaux restent)."
}
[ "${1:-}" = "--retirer" ] && { retirer; exit 0; }

# ------------------------------------------------------------------ adresses
PORT=$(mc-email-admin --ports 2>/dev/null | awk 'NR==1{print $1}'); PORT=${PORT:-10999}
WPORT=$(mc-email-admin --ports 2>/dev/null | awk '/[Ww]ebmail/{print $1; exit}'); WPORT=${WPORT:-10445}
# Nom complet (celui du certificat : Let's Encrypt ou autorité locale MCIE), sinon localhost
NOM=$(hostname -f 2>/dev/null || true)
case "$NOM" in *.*) ;; *) NOM=localhost ;; esac
ADMIN="https://$NOM:$PORT"
WEBMAIL="https://$NOM:$WPORT"
DOC=/usr/share/doc/mcie-mail-server

# ------------------------------------------------------------------ icônes et fonds
mkdir -p "$PARTAGE" "$FONDS" "$LIB"
for t in 48 128 256; do mkdir -p /usr/share/icons/hicolor/${t}x${t}/apps; done
for v in admin webmail diagnostic guides reparer rapport; do
	if [ -f "$ICI/mcie-$v.png" ]; then
		install -m 644 "$ICI/mcie-$v.png" /usr/share/icons/hicolor/256x256/apps/mcie-$v.png
		for t in 48 128; do
			[ -f "$ICI/mcie-$v-$t.png" ] && install -m 644 "$ICI/mcie-$v-$t.png" /usr/share/icons/hicolor/${t}x${t}/apps/mcie-$v.png
		done
	fi
done
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor 2>/dev/null
for f in "$ICI"/mcie-mail-fond-*.png; do [ -f "$f" ] && install -m 644 "$f" "$FONDS/"; done

# ------------------------------------------------------------------ menu Applications › MCIE Mail
mkdir -p /usr/share/desktop-directories /etc/xdg/menus/applications-merged
cat > /usr/share/desktop-directories/mcie-mail.directory <<'EOF'
[Desktop Entry]
Type=Directory
Name=MCIE Mail
Comment=Serveur de messagerie MCIE Mail : administration, webmail, guides
Icon=mcie-admin
EOF
cat > /etc/xdg/menus/applications-merged/mcie-mail.menu <<'EOF'
<!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN" "http://www.freedesktop.org/standards/menu-spec/1.0/menu.dtd">
<Menu>
  <Name>Applications</Name>
  <Menu>
    <Name>MCIE Mail</Name>
    <Directory>mcie-mail.directory</Directory>
    <Include><Category>X-MCIE-Mail</Category></Include>
  </Menu>
</Menu>
EOF

entree() {  # fichier nom commentaire commande icône catégories
	cat > "$APPS/$1" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=$2
Comment=$3
Exec=$4
Icon=$5
Terminal=false
Categories=$6
StartupNotify=true
EOF
	chmod 644 "$APPS/$1"
}
entree mcie-admin.desktop "MCIE Mail Server Administration" "Portail d'administration du serveur de messagerie ($ADMIN)" \
	"xdg-open $ADMIN" mcie-admin "X-MCIE-Mail;Network;Email;System;"
entree mcie-webmail.desktop "MCIE Webmail" "Messagerie web : courrier, calendrier, contacts, tâches ($WEBMAIL)" \
	"xdg-open $WEBMAIL" mcie-webmail "X-MCIE-Mail;Network;Email;"
entree mcie-diagnostic.desktop "Diagnostic MCIE Mail Server" "Vérification de bout en bout du serveur de messagerie" \
	"xdg-open $ADMIN/diagnostic" mcie-diagnostic "X-MCIE-Mail;System;"
entree mcie-reparer.desktop "Réparer MCIE Mail" "Vérifie et répare la messagerie, les services, le webmail, le bureau (sudo mcie-reparer)" \
	"/usr/local/bin/mcie-terminal mcie-reparer" mcie-reparer "X-MCIE-Mail;System;"
entree mcie-rapport.desktop "Rapport MCIE Mail" "Rapport complet de la machine, à envoyer pour analyse (sudo mcie-rapport)" \
	"/usr/local/bin/mcie-terminal mcie-rapport" mcie-rapport "X-MCIE-Mail;System;"
entree mcie-routeur.desktop "Configuration du routeur MCIE Mail" "Redirections de ports et configurations Cisco, MikroTik, pfSense, box pour ce serveur (mcie-routeur)" \
	"/usr/local/bin/mcie-terminal mcie-routeur --fichier" mcie-diagnostic "X-MCIE-Mail;System;Network;"
entree mcie-mise-a-jour.desktop "Mise à jour MCIE Mail" "Télécharge et installe la dernière version de MCIE Mail Server et MCIE Webmail depuis GitHub (mcie-mise-a-jour)" \
	"/usr/local/bin/mcie-terminal mcie-mise-a-jour" mcie-reparer "X-MCIE-Mail;System;"
entree mcie-langue.desktop "Remettre le bureau en français" "Corrige les menus affichés dans une autre langue, par exemple Alimentation (mcie-langue)" \
	"/usr/local/bin/mcie-terminal mcie-langue" mcie-reparer "X-MCIE-Mail;System;Settings;"
entree mcie-guides.desktop "Guides MCIE Mail" "Manuels et guides PDF de MCIE Mail" \
	"xdg-open $DOC" mcie-guides "X-MCIE-Mail;Documentation;"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS" 2>/dev/null

# ------------------------------------------------------------------ fond d'écran par défaut
# Debian : alternative « desktop-background » (utilisée par Xfce, GNOME, LightDM pour les nouveaux comptes)
if command -v update-alternatives >/dev/null && [ -e /usr/share/images/desktop-base/desktop-background ]; then
	update-alternatives --install /usr/share/images/desktop-base/desktop-background desktop-background "$FOND" 90 >/dev/null 2>&1
	update-alternatives --set desktop-background "$FOND" >/dev/null 2>&1
fi
# Écran de connexion LightDM (GTK greeter) : fichier principal + dossier lu après 01_debian.conf
if [ -d /etc/lightdm ]; then
	G=/etc/lightdm/lightdm-gtk-greeter.conf
	[ -f "$G" ] && [ ! -f "$G.avant-mcie" ] && cp "$G" "$G.avant-mcie"
	[ -f "$G" ] || printf '[greeter]\n' > "$G"
	grep -q '^\[greeter\]' "$G" || printf '[greeter]\n' >> "$G"
	sed -i '/^#\{0,1\}background=/d' "$G"
	sed -i "s#^\[greeter\]#[greeter]\nbackground=$FOND#" "$G"
	mkdir -p /usr/share/lightdm/lightdm-gtk-greeter.conf.d
	printf '[greeter]\nbackground=%s\n' "$FOND" > /usr/share/lightdm/lightdm-gtk-greeter.conf.d/99-mcie.conf
fi

# ------------------------------------------------------------------ à chaque ouverture de session
cat > "$LIB/session-bureau.sh" <<'EOS'
#!/bin/sh
# MCIE Mail : raccourcis sur le bureau et fond d'écran, à l'ouverture de session (Xfce).
# Le fond est posé sur chaque écran branché et chaque espace de travail, même si xfdesktop n'a encore créé
# aucune propriété (compte neuf, machine physique). Relance à la main : /usr/local/lib/mcie/session-bureau.sh --forcer
FOND=__FOND__
APPS=__APPS__
BUREAU=$(xdg-user-dir DESKTOP 2>/dev/null)
[ -n "$BUREAU" ] && [ "$BUREAU" != "$HOME" ] || BUREAU="$HOME/Bureau"
mkdir -p "$BUREAU"
for n in mcie-admin mcie-webmail mcie-reparer mcie-rapport mcie-diagnostic; do
	S=$APPS/$n.desktop; F="$BUREAU/$n.desktop"
	[ -f "$S" ] || continue
	cmp -s "$S" "$F" || cp "$S" "$F"
	chmod 755 "$F"
	command -v gio >/dev/null 2>&1 && gio set -t string "$F" metadata::xfce-exe-checksum "$(sha256sum "$F" | cut -d' ' -f1)" 2>/dev/null
done
# Énergie (MCIE Mail) : écran jamais éteint, jamais de veille, capot fermé = rien
command -v xset >/dev/null 2>&1 && [ -n "${DISPLAY:-}" ] && xset s off s noblank -dpms 2>/dev/null
if command -v xfconf-query >/dev/null 2>&1; then
	pm() { xfconf-query -c xfce4-power-manager -p "/xfce4-power-manager/$1" -s "$3" 2>/dev/null || xfconf-query -c xfce4-power-manager -p "/xfce4-power-manager/$1" -n -t "$2" -s "$3" 2>/dev/null; }
	pm dpms-enabled bool false; pm blank-on-ac int 0; pm blank-on-battery int 0
	pm dpms-on-ac-sleep uint 0; pm dpms-on-ac-off uint 0; pm dpms-on-battery-sleep uint 0; pm dpms-on-battery-off uint 0
	pm inactivity-on-ac uint 14; pm inactivity-on-battery uint 14
	pm lid-action-on-ac uint 0; pm lid-action-on-battery uint 0; pm logind-handle-lid-switch bool true
	pm lock-screen-suspend-hibernate bool false
	xfconf-query -c xfce4-screensaver -p /saver/enabled -s false 2>/dev/null || xfconf-query -c xfce4-screensaver -p /saver/enabled -n -t bool -s false 2>/dev/null
	xfconf-query -c xfce4-screensaver -p /saver/idle-activation/enabled -s false 2>/dev/null || xfconf-query -c xfce4-screensaver -p /saver/idle-activation/enabled -n -t bool -s false 2>/dev/null
fi
command -v xfconf-query >/dev/null 2>&1 && [ -f "$FOND" ] || exit 0
MARQUE="$HOME/.config/mcie/fond-$(stat -c %Y "$FOND" 2>/dev/null || echo 0)"
[ -f "$MARQUE" ] && [ "${1:-}" != "--forcer" ] && exit 0
# attendre le bureau (xfdesktop), 40 s au plus
i=0; while [ $i -lt 40 ] && ! pgrep -u "$(id -u)" -x xfdesktop >/dev/null 2>&1; do sleep 1; i=$((i + 1)); done
sleep 3
poser() {  # poser PROPRIETE TYPE VALEUR
	xfconf-query -c xfce4-desktop -p "$1" -s "$3" 2>/dev/null || xfconf-query -c xfce4-desktop -p "$1" -n -t "$2" -s "$3" 2>/dev/null
}
# écrans branchés (noms xrandr : HDMI-1, eDP-1, Virtual-1…), sinon noms courants
ECRANS=$(xrandr --listmonitors 2>/dev/null | awk 'NR>1{print $NF}')
[ -n "$ECRANS" ] || ECRANS=$(xrandr 2>/dev/null | awk '/ connected/{print $1}')
[ -n "$ECRANS" ] || ECRANS="Virtual-1 VGA-1 HDMI-1 HDMI-2 DP-1 DP-2 eDP-1 LVDS-1 DVI-D-1"
NB=$(xfconf-query -c xfwm4 -p /general/workspace_count 2>/dev/null); case "$NB" in ''|*[!0-9]*) NB=4 ;; esac
CHEMINS=$(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep '/last-image$' | sed 's#/last-image$##')
for e in $ECRANS 0; do
	w=0; while [ $w -lt "$NB" ]; do CHEMINS="$CHEMINS /backdrop/screen0/monitor$e/workspace$w"; w=$((w + 1)); done
done
n=0
for c in $CHEMINS; do
	poser "$c/last-image" string "$FOND" && n=$((n + 1))
	poser "$c/image-style" int 5
	poser "$c/color-style" int 0
done
xfdesktop --reload >/dev/null 2>&1 &
if [ $n -gt 0 ]; then
	mkdir -p "$HOME/.config/mcie"
	for v in "$HOME/.config/mcie"/fond-*; do [ -f "$v" ] && rm -f "$v"; done
	touch "$MARQUE"
fi
exit 0
EOS
sed -i -e "s#__FOND__#$FOND#" -e "s#__APPS__#$APPS#" "$LIB/session-bureau.sh"
chmod 755 "$LIB/session-bureau.sh"
rm -f /etc/xdg/autostart/mcie-raccourci.desktop "$LIB/raccourci-bureau.sh"
mkdir -p /etc/xdg/autostart
printf '[Desktop Entry]\nType=Application\nName=MCIE Mail : raccourcis et fond d'"'"'écran\nExec=%s\nNoDisplay=true\nX-GNOME-Autostart-Phase=Applications\n' "$LIB/session-bureau.sh" \
	> /etc/xdg/autostart/mcie-session.desktop

# Fond pour les nouveaux comptes Xfce (avant leur première session) : fichier système (l'original est gardé)
X=/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml
mkdir -p "$(dirname "$X")"
[ -f "$X" ] && ! grep -q 'MCIE Mail' "$X" && cp "$X" "$X.avant-mcie"
cat > "$X" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!-- MCIE Mail : fond d'écran par défaut (original : xfce4-desktop.xml.avant-mcie) -->
<channel name="xfce4-desktop" version="1.0">
  <property name="backdrop" type="empty">
    <property name="screen0" type="empty">
      <property name="monitor0" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
      <property name="monitorVirtual-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
      <property name="monitorVGA-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
      <property name="monitorHDMI-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
      <property name="monitorDP-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
      <property name="monitoreDP-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
      <property name="monitorLVDS-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="last-image" type="string" value="$FOND"/>
          <property name="image-style" type="int" value="5"/>
        </property>
      </property>
    </property>
  </property>
</channel>
EOF

# Comptes existants : raccourcis tout de suite (le fond sera posé à leur prochaine ouverture de session)
for maison in /home/*; do
	[ -d "$maison" ] || continue
	u=$(stat -c %U "$maison"); g=$(stat -c %G "$maison")
	B="$maison/Bureau"; [ -d "$maison/Desktop" ] && [ ! -d "$B" ] && B="$maison/Desktop"
	mkdir -p "$B"
	for n in mcie-admin mcie-webmail mcie-reparer mcie-rapport mcie-diagnostic; do cp "$APPS/$n.desktop" "$B/$n.desktop" && chmod 755 "$B/$n.desktop"; done
	chown "$u:$g" "$B" "$B"/mcie-*.desktop 2>/dev/null
done

# Fond tout de suite pour les sessions ouvertes (sinon à la prochaine ouverture de session)
if command -v xfconf-query >/dev/null 2>&1; then
	for pid in $(pgrep -x xfdesktop 2>/dev/null); do
		u=$(ps -o user= -p "$pid" | tr -d ' ')
		bus=$(tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | sed -n 's/^DBUS_SESSION_BUS_ADDRESS=//p')
		xa=$(tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | sed -n 's/^XAUTHORITY=//p')
		dp=$(tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | sed -n 's/^DISPLAY=//p')
		[ -n "$u" ] && [ -n "$bus" ] && su "$u" -s /bin/sh -c "DBUS_SESSION_BUS_ADDRESS='$bus' DISPLAY='${dp:-:0}' XAUTHORITY='$xa' $LIB/session-bureau.sh --forcer" >/dev/null 2>&1 || true
	done
fi

echo "MCIE Mail sur le bureau :"
echo "  menu Applications › MCIE Mail : Administration ($ADMIN), Webmail ($WEBMAIL), Diagnostic, Réparer, Rapport, Guides"
echo "  raccourcis sur le bureau : MCIE Mail Server Administration, MCIE Webmail, Diagnostic, Réparer, Rapport ; fond d'écran $FOND"
[ -x /usr/bin/xfce4-session ] || [ -d /usr/share/xsessions ] || echo "  (aucun bureau graphique installé : les entrées apparaîtront si vous en ajoutez un)"
exit 0
