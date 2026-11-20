glyphs.json: contornos de glifos (ASCII, Latin-1 y euro) de DejaVu Sans Bold, aplanados con make_font.py
para el deck "text" (texto 3D). DejaVu se distribuye bajo la licencia libre de Bitstream Vera/DejaVu
(ver LICENSE-DejaVu.txt); los cambios permitidos incluyen esta conversion. Para usar otra tipografia:
    python3 make_font.py --ttf RUTA.ttf

glyphs_serif.json: contornos de DejaVu Serif Bold, por los autores de DejaVu.
La licencia Bitstream Vera/DejaVu está en LICENSE-DejaVu.txt y se aplica a ambas tipografías.
Regeneración en un sistema con DejaVu y fontTools:
    python3 make_font.py --ttf /usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf --salida assets/fonts/glyphs_serif.json
