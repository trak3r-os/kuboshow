glyphs.json: contornos de glifos (ASCII, Latin-1 y euro) de DejaVu Sans Bold, aplanados con make_font.py
para el deck "text" (texto 3D). DejaVu se distribuye bajo la licencia libre de Bitstream Vera/DejaVu
(ver LICENSE-DejaVu.txt); los cambios permitidos incluyen esta conversion. Para usar otra tipografia:
    python3 make_font.py --ttf RUTA.ttf

glyphs_serif.json: contornos de DejaVu Serif Bold, por los autores de DejaVu.
La licencia Bitstream Vera/DejaVu está en LICENSE-DejaVu.txt y se aplica a ambas tipografías.
Regeneración en un sistema con DejaVu y fontTools:
    python3 make_font.py --ttf /usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf --salida assets/fonts/glyphs_serif.json

Tipografias de estilo demoscene / retro (convertidas con make_font.py a glyphs_<nombre>.json), todas bajo la
SIL Open Font License 1.1 (texto completo en OFL-<familia>.txt de esta carpeta). Se redistribuyen solo los
contornos de los glifos, con nombres de archivo propios; los nombres reservados de las fuentes originales no se usan
como nombre de producto.
  pixel      Press Start 2P (Cody "CodeMan38" Boisclair)      OFL-pressstart2p.txt
  pixelify   Pixelify Sans (Stefie Justprince)                 OFL-pixelifysans.txt
  silk       Silkscreen Bold (Jason Kottke)                    OFL-silkscreen.txt
  terminal   VT323 (Peter Hull)                                OFL-vt323.txt
  militar    Black Ops One (James Grieshaber)                  OFL-blackopsone.txt
  orbitron   Orbitron (Matt McInerney)                         OFL-orbitron.txt
  audio      Audiowide (Astigmatic)                            OFL-audiowide.txt
  bungee     Bungee (David Jonathan Ross)                      OFL-bungee.txt
  techmono   Share Tech Mono (Carrois Apostrophe)              OFL-sharetechmono.txt
  michroma   Michroma (Vernon Adams)                           OFL-michroma.txt
Fuente de descarga: repositorio google/fonts (carpeta ofl/). Regeneracion: python3 make_font.py --ttf RUTA.ttf --salida assets/fonts/glyphs_<nombre>.json

Fonts of the web interface (ui/font_*.woff2), chosen in Appearance. SIL Open Font License 1.1, subset to Latin with
pyftsubset and without the original font names; the CSS calls them "Desk Condensed", "Desk Tech" and "Desk Mono".
  font_condensed                Roboto Condensed, variable weight (The Roboto Project Authors)   OFL-robotocondensed.txt
  font_tech_500, font_tech_700  Rajdhani Medium and Bold (Indian Type Foundry)                    OFL-rajdhani.txt
  font_mono                     Share Tech Mono (Carrois Apostrophe)                              OFL-sharetechmono.txt
Source: google/fonts repository (ofl/ folder). To rebuild one:
    pyftsubset FONT.ttf --flavor=woff2 --name-IDs=0,13,14 --layout-features=kern,liga,tnum,mark,mkmk,ccmp,locl \
      --unicodes=U+0020-007E,U+00A0-017F,U+2010-2015,U+2018-201E,U+2022,U+2026,U+2030,U+2032,U+2033,U+2039,U+203A,U+20AC,U+2122,U+2190-2193,U+2212,U+00D7
