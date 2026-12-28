"""Utility condivise: logging, I/O JSON atomico, backup, download, lock globale."""
import collections
import datetime
import json
import os
import re
import shutil
import threading
import tempfile
import stat
import urllib.request
from pathlib import Path

LOCK = threading.RLock()
LOG = collections.deque(maxlen=250)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) SkylineMM/0.1 (+https://localhost)"}


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_event(kind, msg):
    LOG.appendleft({"ts": now(), "kind": kind, "msg": msg})


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def atomic_write(path, data):
    """Same-directory atomic replace, flush + fsync, preserving permissions."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def write_json(path, obj):
    atomic_write(path, json.dumps(obj, indent=2, ensure_ascii=False).encode("utf-8"))


def backup_file(path, keep=5):
    """Crea <file>.bak-<timestamp> e mantiene solo gli ultimi `keep` backup."""
    path = Path(path)
    if not path.exists():
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    bak = path.with_name(path.name + f".bak-{stamp}")
    shutil.copy2(path, bak)
    baks = sorted(path.parent.glob(path.name + ".bak-*"))
    for old in baks[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
    return bak


def download(url, timeout=90):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024


def slugify(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", s.strip().lower()).strip("-")
    return s or "profilo"


def dir_size(path):
    total = 0
    path = Path(path)
    if not path.exists():
        return 0
    for p in path.rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def safe_rmtree(path, must_be_under):
    """Rimuove un albero solo se realmente contenuto in `must_be_under` (guardia anti-disastri)."""
    path = Path(path).resolve()
    root = Path(must_be_under).resolve()
    if path == root or root not in path.parents:
        raise ValueError(f"rifiuto di rimuovere {path}: fuori da {root}")
    if path.exists():
        shutil.rmtree(path)


MAX_ZIP_TOTAL = 1536 * 1024 * 1024  # 1.5 GiB uncompressed: blocca zip bomb


def safe_extract_zip(zf, dest, max_total=MAX_ZIP_TOTAL):
    """Estrae uno zip proteggendo dal path traversal; rimuove un eventuale
    prefisso comune 'BepInEx/plugins/' (alcuni pacchetti Thunderstore lo includono)."""
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    names = [n for n in zf.namelist() if not n.endswith("/")]
    prefix = ""
    if names and all(n.startswith("BepInEx/plugins/") for n in names):
        prefix = "BepInEx/plugins/"
    if sum(info.file_size for info in zf.infolist()) > max_total:
        raise ValueError("Archivio troppo grande una volta estratto")
    count = 0
    for info in zf.infolist():
        n = info.filename
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ValueError("Link simbolico non consentito nello zip")
        if info.file_size > 512 * 1024 * 1024:
            raise ValueError("File troppo grande nello zip")
        rel = n[len(prefix):] if prefix and n.startswith(prefix) else n
        if not rel or rel.endswith("/"):
            continue
        target = (dest / rel).resolve()
        if target != dest and dest not in target.parents:
            raise ValueError(f"percorso non sicuro nello zip: {n}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(n) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)
        count += 1
    return count
