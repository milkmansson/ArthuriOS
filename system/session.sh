#!/bin/sh
# Inloggningssession för arthuri: bara appen, i kioskfönsterhanteraren cage.
# När appen avslutas (dörren) tar sessionen slut och datorn går till inloggningsskärmen.
export XKB_DEFAULT_LAYOUT=se
export SDL_VIDEODRIVER=wayland
# -d: inga fönsterramar.  (Utan -s går det inte att byta konsol med Ctrl+Alt+F-tangenter.)
exec cage -d -- /opt/arthurios/app/system/run-app.sh
