#!/bin/sh
# Install or update ArthuriOS. Run from the repository:  sudo ./install.sh
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
OWNER=${SUDO_USER:-one}
CHILD=${CHILD:-arthuri}     # the child's user account (change with: sudo CHILD=name ./install.sh)

# The program
install -d -o "$OWNER" -g "$OWNER" /opt/arthurios
rsync -a --delete --exclude .git --exclude content --exclude '__pycache__' "$REPO/" /opt/arthurios/app/
chown -R root:root /opt/arthurios/app
chmod 755 /opt/arthurios/app/system/*.sh

# Python environment and voices
if [ ! -x /opt/arthurios/venv/bin/python ]; then
    sudo -u "$OWNER" python3 -m venv /opt/arthurios/venv
fi
sudo -u "$OWNER" /opt/arthurios/venv/bin/python -m pip install -q -r "$REPO/requirements.txt"
# The voices the language files (and settings.json) use. The grown-ups' page can download other
# voices too, so the child's group may write here.
install -d -o "$OWNER" -g "$CHILD" -m 2775 /opt/arthurios/voices
chgrp "$CHILD" /opt/arthurios/voices/* 2>/dev/null || true
chmod g+w /opt/arthurios/voices/* 2>/dev/null || true
(cd /opt/arthurios/app && sudo -u "$OWNER" -g "$CHILD" /opt/arthurios/venv/bin/python -m arthurios.voices)

# Face and hand tracking for the camera games (MediaPipe)
install -d -o "$OWNER" -g "$OWNER" /opt/arthurios/models
[ -f /opt/arthurios/models/face_landmarker.task ] || sudo -u "$OWNER" curl -sSL \
    -o /opt/arthurios/models/face_landmarker.task \
    https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
[ -f /opt/arthurios/models/hand_landmarker.task ] || sudo -u "$OWNER" curl -sSL \
    -o /opt/arthurios/models/hand_landmarker.task \
    https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task

# Pictures: the base pictures are only copied on the first install (when the picture folder
# is empty), so pictures the family has deleted don't come back. Run with --pictures to add
# base pictures that are missing (deleted ones then come back too).
install -d -o "$OWNER" -g "$OWNER" -m 755 /srv/arthurios /srv/arthurios/pictures
if [ "${1:-}" = "--pictures" ] || [ "${1:-}" = "--bilder" ] || [ -z "$(find /srv/arthurios/pictures -type f -not -path '*/.*' -print -quit)" ]; then
    sudo -u "$OWNER" rsync -a --ignore-existing "$REPO/content/pictures/" /srv/arthurios/pictures/
fi
# The child's account may move pictures to the archive (Ctrl+Shift+Delete in the app), so the
# picture folders belong to the child's group too; new files there get that group as well.
install -d -o "$OWNER" -g "$CHILD" -m 2775 /srv/arthurios/archive /srv/arthurios/archive/removed
# family/ is for the family's own photos: private (never copied to the repository) and left
# out of the counting game. Created here so it's always there to upload into.
install -d -o "$OWNER" -g "$CHILD" -m 2775 /srv/arthurios/pictures/family
chgrp -R "$CHILD" /srv/arthurios/pictures /srv/arthurios/archive/removed
chmod -R g+w /srv/arthurios/pictures /srv/arthurios/archive/removed
find /srv/arthurios/pictures /srv/arthurios/archive/removed -type d -exec chmod g+s {} +
cp "$REPO/content/CREDITS.md" /srv/arthurios/pictures/.CREDITS.md 2>/dev/null || true

# Settings the grown-ups' page changes (the child's account runs the page, so it may write them)
[ -f /srv/arthurios/settings.json ] || echo '{}' > /srv/arthurios/settings.json
chown "$OWNER:$CHILD" /srv/arthurios/settings.json
chmod 664 /srv/arthurios/settings.json

# Speech cache (written by the child's account while the app runs, and below), and the folder
# tools/admin-on.sh uses to switch the grown-ups' page on (the owner is in the child's group)
install -d -o "$CHILD" -g "$CHILD" /var/cache/arthurios /var/cache/arthurios/speech
install -d -o "$CHILD" -g "$CHILD" -m 2770 /var/cache/arthurios/admin
# Screenshots (Print Screen, or the page). They may show the camera picture of the child, so
# only the child's account and its group (the parent) can read them. See the README.
install -d -o "$CHILD" -g "$CHILD" -m 2770 /srv/arthurios/screenshots
# Own recordings for the games (Games tab on the page), made by the app as the child's account.
install -d -o "$OWNER" -g "$CHILD" -m 2775 /srv/arthurios/sounds
# Add-on games (docs/making-a-game.md). Only the owner may write here: the app runs as the
# child's account and refuses add-ons it could change itself. The example (Sparkles) is put in
# once; it's off until switched on in the page's Settings. Delete it and it stays deleted.
install -d -o "$OWNER" -g "$OWNER" -m 0755 /srv/arthurios/games
if [ ! -e /srv/arthurios/games/.example-added ]; then
    install -o "$OWNER" -g "$OWNER" -m 0644 "$REPO/examples/games/sparkles.py" /srv/arthurios/games/
    touch /srv/arthurios/games/.example-added
fi
(cd /opt/arthurios/app && sudo -u "$CHILD" /opt/arthurios/venv/bin/python -W ignore -m arthurios.tts)

# Firewall: nothing may connect in, except SSH, and the grown-ups' page from the home network
# (private addresses only). Going out (updates, voices, remote help) is not affected.
# Skip with: sudo FIREWALL=no ./install.sh
ADMIN_PORT=${ADMIN_PORT:-8080}
ADMIN_TLS_PORT=${ADMIN_TLS_PORT:-8443}     # the same page over HTTPS, for recording with a microphone
if [ "${FIREWALL:-yes}" = "yes" ] && command -v ufw >/dev/null; then
    ufw default deny incoming >/dev/null
    ufw default allow outgoing >/dev/null
    if [ -e /usr/sbin/sshd ]; then
        ufw allow 22/tcp comment "SSH" >/dev/null
    fi
    for net in 192.168.0.0/16 10.0.0.0/8 172.16.0.0/12; do
        ufw allow from "$net" to any port "$ADMIN_PORT" proto tcp comment "ArthuriOS parents page" >/dev/null
        ufw allow from "$net" to any port "$ADMIN_TLS_PORT" proto tcp comment "ArthuriOS parents page https" >/dev/null
    done
    ufw --force enable >/dev/null
    echo "Firewall on: SSH, and the grown-ups' page (ports $ADMIN_PORT, $ADMIN_TLS_PORT) from the home network."
fi

# Login session
install -m 644 "$REPO/system/arthurios.desktop" /usr/share/wayland-sessions/arthurios.desktop
echo "Done."
