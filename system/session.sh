#!/bin/sh
# Login session for the child: only the app, in the cage kiosk compositor.
# When the app ends (the door) the session ends and the computer returns to the login screen.
export XKB_DEFAULT_LAYOUT=${ARTHURIOS_KEYBOARD:-se}   # keyboard layout
export SDL_VIDEODRIVER=wayland
# -d: no window decorations.  (Without -s, Ctrl+Alt+F-keys can't switch console.)
exec cage -d -- /opt/arthurios/app/system/run-app.sh
