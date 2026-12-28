"""Shows and requests the chapters share."""
import subprocess
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import docshots

get = docshots.get


def post(url, path, body):
    try:
        return docshots.post(url, path, body)
    except HTTPError as error:
        raise RuntimeError(f"{path}: {error.read().decode()[:300]}") from error


def gala(studio):
    """The "Saturday gala" show of the manual, on screen and saved."""
    docshots.configure_event(studio.url)


def clip(name, *colours):
    """A short clip that belongs to nobody: waves of four colours made by ffmpeg."""
    path = Path(tempfile.gettempdir(), name + ".mp4")
    chosen = ":".join(f"c{n}=0x{colour}" for n, colour in enumerate(colours))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"gradients=s=640x360:{chosen}:n={len(colours)}:speed=0.03:type=spiral:d=8:r=25",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "20", str(path)], check=True)
    return path


def upload(url, path):
    """Put a clip in the desk's library, as the Library panel does."""
    with urlopen(Request(url + "/api/clips/" + quote(path.name), path.read_bytes(), method="PUT"), timeout=60) as answer:
        answer.read()
