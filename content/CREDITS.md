# Credits

## Pictures

The drawings (.png) in `pictures/` are from **OpenMoji** (https://openmoji.org),
license CC BY-SA 4.0. They have only been renamed.

The photos are from Wikimedia Commons; each photo's author and license are listed in
`CREDITS-PICTURES.md`.

## Word list for translating (`arthurios/dictionary/nouns.tsv.gz`)

Translations of English nouns into Swedish, Finnish and German, from the English **Wiktionary**
(https://en.wiktionary.org), Wiktionary contributors, license CC BY-SA 4.0. Extracted with
wiktextract by kaikki.org (https://kaikki.org); filtered by `tools/make_dictionary.py`.

## Voices

The voices are Piper voices (https://github.com/rhasspy/piper), downloaded by `install.sh`
from https://huggingface.co/rhasspy/piper-voices: `sv_SE-alma-medium`, `fi_FI-harri-medium`
and `en_GB-alba-medium`. See each voice's model card there for its license.

## Sounds (`arthurios/sounds/`)

- `lion1.wav`, `lion2.wav`: cut from "Lion raring-sound1TamilNadu178.ogg" by த*உழவன்,
  public domain. https://commons.wikimedia.org/wiki/File:Lion_raring-sound1TamilNadu178.ogg
- `siren.wav`: cut (the two tones, repeated) from "Hoorn van een ambulance - SoundCloud - Beeld en Geluid.ogg"
  by Beeld en Geluid, CC BY-SA 3.0.
  https://commons.wikimedia.org/wiki/File:Hoorn_van_een_ambulance_-_SoundCloud_-_Beeld_en_Geluid.ogg
- The pop, bell, tada and xylophone notes are made in code (`arthurios/sfx.py`).
