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
