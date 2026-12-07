# ArthuriOS

Turn an old laptop into a safe first computer for a young child/toddler!


En app för en treåring som pratar svenska. Den är det enda som körs när
`arthuri` loggar in: ingen skrivbordsmiljö, bara appen i helskärm.

## Bokstavsleken
- **Bokstavstangent:** bokstaven visas stort (**B b**), rösten säger "Be!", sedan kommer en bild
  och rösten säger **"Be som en brandbil!"** (finska: "Pee niin kuin paloauto!"). Samma tangent
  igen ger nästa sak på den bokstaven.
- **Siffra 1–9:** siffran visas och sägs, sedan dyker lika många saker upp en i taget medan
  rösten räknar ("Ett, två, tre").
- **Mellanslag / Enter / klick:** en slumpad bokstav.
- **Flaggorna** uppe till höger: svenska eller finska (sparas till nästa gång).
- **Volymtangenterna** fungerar och visar en volymstapel.
- **Dörren** nere till höger: håll inne i 3 sekunder för att logga ut.

## Lägga till bilder
Bilderna finns i `/srv/arthurios/bilder/` (en undermapp per kategori, valfritt namn).
Filnamnet är ordet på svenska och finska, med ` = ` emellan. Första bokstaven i
ordet bestämmer bokstaven, så samma bild hamnar under olika bokstäver på de två språken.

| Filnamn                      | Svenska                | Suomi                    |
|------------------------------|------------------------|--------------------------|
| `brandbil = paloauto.jpg`    | Be som en brandbil!    | Pee niin kuin paloauto!  |
| `ett lejon = leijona.png`    | Ell som ett lejon!     | Äl niin kuin leijona!    |
| `Mormor = Mummi.jpg`         | Emm som Mormor!  (stor bokstav = namn) | Äm niin kuin Mummi! |
| `brandbil = paloauto 2.jpg`  | en till bild på samma sak | |
| `brandbil.jpg`               | bara svenska           | –                        |
| `= paloauto.jpg`             | –                      | bara suomi               |

Egna inspelningar: samma namn som bilden + `.sv.mp3` eller `.fi.mp3` (även .ogg/.wav).
Bilder i mappen `familj/` används inte till siffrorna.

Nya bilder syns nästa gång appen startar (logga ut och in). Ljudet för nya ord
skapas automatiskt i bakgrunden, eller direkt med:

    cd /opt/arthurios/app && sudo -u arthuri /opt/arthurios/venv/bin/python -m arthurios.tts

## Så fungerar det
- `system/arthurios.desktop` → `/usr/share/wayland-sessions/`: inloggningssessionen "ArthuriOS".
- `system/session.sh` startar kioskfönsterhanteraren **cage** med `system/run-app.sh`, som kör
  appen och startar om den vid krasch. När appen avslutas normalt tar sessionen slut och datorn
  går tillbaka till inloggningsskärmen.
- arthuris konto använder sessionen via AccountsService (`Session=arthurios`).
- Tal: **Piper**, rösterna `sv_SE-alma-medium` och `fi_FI-harri-medium`, takt 1.4
  (`arthurios/lang.py`, `config.py`). Varje fras
  sparas som wav i `/var/cache/arthurios/tal/`.
- Logg: `/home/arthuri/.cache/arthurios/app.log`

## Installera / uppdatera

    sudo ./install.sh

Startbilderna byggs från OpenMoji med `tools/build_startbilder.py` och ordlistan
`tools/startord.tsv`. Layouten kan kollas utan skärm:

    SDL_VIDEODRIVER=offscreen ARTHURIOS_BILDER=innehall/bilder ARTHURIOS_LJUDCACHE=/tmp/tal \
      /opt/arthurios/venv/bin/python tools/skarmbilder.py /tmp/bilder sv:B fi:P sv:3

Bildkällor och licenser: `innehall/CREDITS.md`.
