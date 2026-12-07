#!/bin/sh
# Installera/uppdatera appen. Kör från repot:  sudo ./install.sh
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
OWNER=${SUDO_USER:-one}
CHILD=${CHILD:-arthuri}     # barnets användarkonto (kan ändras: sudo CHILD=namn ./install.sh)

# Programmet
install -d -o "$OWNER" -g "$OWNER" /opt/arthurios
rsync -a --delete --exclude .git --exclude innehall --exclude '__pycache__' "$REPO/" /opt/arthurios/app/
chown -R root:root /opt/arthurios/app
chmod 755 /opt/arthurios/app/system/*.sh

# Python-miljö och röst
if [ ! -x /opt/arthurios/venv/bin/python ]; then
    sudo -u "$OWNER" python3 -m venv /opt/arthurios/venv
fi
sudo -u "$OWNER" /opt/arthurios/venv/bin/python -m pip install -q -r "$REPO/requirements.txt"
install -d -o "$OWNER" -g "$OWNER" /opt/arthurios/voices
for f in sv_SE-alma-medium.onnx sv_SE-alma-medium.onnx.json fi_FI-harri-medium.onnx fi_FI-harri-medium.onnx.json; do
    [ -f "/opt/arthurios/voices/$f" ] || sudo -u "$OWNER" curl -sSL -o "/opt/arthurios/voices/$f" \
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/$(echo "$f" | cut -c1-2)/$(echo "$f" | cut -d- -f1)/$(echo "$f" | cut -d- -f2)/medium/$f"
done

# Ansiktsigenkänning för kameralekarna (MediaPipe)
install -d -o "$OWNER" -g "$OWNER" /opt/arthurios/models
[ -f /opt/arthurios/models/face_landmarker.task ] || sudo -u "$OWNER" curl -sSL \
    -o /opt/arthurios/models/face_landmarker.task \
    https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task

# Bilder: grundbilderna kopieras bara vid första installationen (när bildmappen är tom),
# så att bilder som familjen har tagit bort inte kommer tillbaka. Kör med --bilder för
# att lägga till nya grundbilder som saknas (borttagna kommer då också tillbaka).
install -d -o "$OWNER" -g "$OWNER" -m 755 /srv/arthurios /srv/arthurios/bilder
if [ "${1:-}" = "--bilder" ] || [ -z "$(find /srv/arthurios/bilder -type f -not -path '*/.*' -print -quit)" ]; then
    sudo -u "$OWNER" rsync -a --ignore-existing "$REPO/innehall/bilder/" /srv/arthurios/bilder/
fi
cp "$REPO/innehall/CREDITS.md" /srv/arthurios/bilder/.CREDITS.md 2>/dev/null || true

# Ljudcache (skrivs av arthuri när appen kör, och här nedan)
install -d -o "$CHILD" -g "$CHILD" /var/cache/arthurios /var/cache/arthurios/tal
(cd /opt/arthurios/app && sudo -u "$CHILD" /opt/arthurios/venv/bin/python -W ignore -m arthurios.tts)

# Inloggningssession
install -m 644 "$REPO/system/arthurios.desktop" /usr/share/wayland-sessions/arthurios.desktop
echo "Klart."
