"""The open-source models behind the senses (models.json: who made each one, its licence, where it comes from). Each is
downloaded once, the first time it is needed, and checked; from then on it works with no internet."""

import hashlib
import json
import os
import re
import tarfile
import threading
import urllib.request

from .device import home

_one = threading.Lock()
_known = None
say = print  # hears that something is being downloaded


def models():
    global _known
    if _known is None:
        with open(os.path.join(os.path.dirname(__file__), "models.json"), encoding="utf-8") as file:
            _known = json.load(file)
    return _known


def folder():
    """CHRYSTY_MODELS, else ~/.chrysty/models. Copy it to every robot you sell, and none has to download anything."""
    return os.environ.get("CHRYSTY_MODELS") or os.path.join(home(), "models")


def model(name):
    """The path of a model: its file, or the folder of its files."""
    given = models()[name]
    here = os.path.join(folder(), name)
    with _one:
        for file, url, size, sha in given["files"]:
            if not os.path.exists(os.path.join(here, file)):
                _get(given["about"], here, file, url, size, sha)
    only = given["files"][0][0]
    return here if len(given["files"]) > 1 or only.endswith(".tar.bz2") else os.path.join(here, only)


def size(name):
    """In megabytes."""
    return sum(file[2] for file in models()[name]["files"]) / 1e6


def there(name):
    return all(os.path.exists(os.path.join(folder(), name, file[0])) for file in models()[name]["files"])


def _get(about, here, file, url, size, sha):
    os.makedirs(here, exist_ok=True)
    say(f"chrysty: downloading once: {about[0].lower()}{about[1:]} ({size / 1e6:.0f} MB)…")
    part, seen, got = os.path.join(here, f"{file}.part"), hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "chrysty"}), timeout=60) as answer, open(part, "wb") as out:
            while True:
                piece = answer.read(1 << 18)
                if not piece:
                    break
                got += len(piece)
                if got > size:
                    break
                out.write(piece)
                seen.update(piece)
    except OSError as error:
        raise ConnectionError(f"{about}: its model isn't here yet, and can't be downloaded ({error}). Connect it to the internet once, or copy the folder {folder()} from another one.") from None
    if got != size or seen.hexdigest() != sha:
        os.remove(part)
        raise ValueError(f"{about}: what came isn't the file that was expected ({url})")
    if file.endswith(".tar.bz2"):
        _unpack(part, here)
        with open(part, "wb"):  # its place, without its weight: it is there
            pass
    os.replace(part, os.path.join(here, file))


def _unpack(archive, here):
    """Its files, each under its own name in this one folder: an archive never says where they go."""
    with tarfile.open(archive, "r:bz2") as packed:
        for one in packed:
            if one.isfile() and "/test_wavs/" not in one.name:
                with packed.extractfile(one) as inside, open(os.path.join(here, os.path.basename(one.name)), "wb") as out:
                    while True:
                        piece = inside.read(1 << 18)
                        if not piece:
                            break
                        out.write(piece)


# What a Linux without a desktop lacks, for sound and for pictures.
PARTS = "sudo apt install libportaudio2 libegl1 libgles2 libgl1 libglib2.0-0"


def plain(error):
    """What went wrong, for whoever reads the program's words."""
    lacks = re.match(r"(lib[^\s:]+\.so[\d.]*): cannot open shared object", str(error))
    if lacks:
        return f"this computer needs a few parts of its system, once: {PARTS} (it has no {lacks[1]})"
    if isinstance(error, ImportError):
        return f'{error.name or error} isn\'t installed: pip install "chrysty[senses]>=1"'
    if type(error) in (ValueError, ConnectionError, RuntimeError) and str(error):
        return str(error)
    return f"{type(error).__name__}: {error}"
