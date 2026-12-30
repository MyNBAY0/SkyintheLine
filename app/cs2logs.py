"""Scanner read-only e limitato dei log runtime di CS2 (Player.log, Logs/*.log)
e degli artefatti di crash. Non legge mai interi file enormi: solo la coda."""
import datetime
import re
from pathlib import Path

from . import paradox, steam
from .util import read_json

SCAN_TAIL = 1024 * 1024
READ_TAIL = 512 * 1024
READ_MAX_LINES = 1500
MAX_MOD_LOGS = 40
MAX_CRASH_FILES = 50
_MAX_CACHE = 128

_RE_TS = re.compile(r"^\s*\[\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\]\s*")
_RE_ERR = re.compile(r"\[(?:ERROR|Error)\b")
_RE_WARN = re.compile(r"\[(?:WARN|Warning)\b")
_RE_EXC = re.compile(r"\b[A-Za-z_][\w.]*Exception\b")
_RE_LEVEL_MARK = re.compile(r"\[(?:ERROR|Error|WARN|Warning|INFO|Info|FATAL|Fatal)\s*\]")
_RE_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_RE_HEX = re.compile(r"\b0x[0-9a-fA-F]+\b")
_RE_NUM = re.compile(r"\b\d+(?:\.\d+)?\b")
_RE_WS = re.compile(r"\s+")

_TAIL_CACHE = {}
_ID_MAP = {}


def _iso(ts):
    return datetime.datetime.fromtimestamp(ts).isoformat(timespec="seconds")


def locate(ctx, d=None):
    d = d or steam.detect(ctx)
    return paradox.locate(d)


def log_dir(ctx, d=None):
    base = locate(ctx, d)
    if not base:
        return None
    logs = base / "Logs"
    return logs if logs.is_dir() else None


def invalidate():
    _TAIL_CACHE.clear()
    _ID_MAP.clear()


def game_version(ctx, d=None):
    base = locate(ctx, d)
    if not base:
        return ""
    data = read_json(base / "continue_game.json")
    if isinstance(data, dict):
        v = str(data.get("rawGameVersion") or "").strip()
        if v:
            return v
    return ""


def _tail_text(path, limit):
    """Legge solo la coda; se il file e' piu' grande scarta la prima riga parziale."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        start = max(0, size - limit)
        f.seek(start)
        raw = f.read(limit)
    if start > 0:
        nl = raw.find(b"\n")
        if nl >= 0:
            raw = raw[nl + 1:]
    return raw.decode("utf-8", errors="replace"), (start > 0)


def _level(line):
    if _RE_ERR.search(line) or _RE_EXC.search(line):
        return "error"
    if _RE_WARN.search(line):
        return "warn"
    return "info"


def _fingerprint(line):
    s = _RE_TS.sub("", line.strip())
    s = _RE_LEVEL_MARK.sub("[]", s)
    s = _RE_UUID.sub("<uuid>", s)
    s = _RE_HEX.sub("<hex>", s)
    s = _RE_NUM.sub("<n>", s)
    s = _RE_WS.sub(" ", s).strip()
    return s[:180]


def _parse_tail(lines):
    errors = warnings = seq = 0
    sigs = {}
    latest_error = ""
    last_err_seq = -1
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        seq += 1
        if _RE_ERR.search(line):
            is_err = True
        elif _RE_WARN.search(line):
            is_err = False
            warnings += 1
            continue
        elif _RE_EXC.search(line):
            is_err = True
        else:
            continue
        if not is_err:
            continue
        errors += 1
        sig = _fingerprint(line)
        rec = sigs.get(sig)
        if rec is None:
            sigs[sig] = {"signature": sig, "count": 1, "example": line[:300]}
        else:
            rec["count"] += 1
        if seq > last_err_seq:
            latest_error = line[:300]
            last_err_seq = seq
    top = sorted(sigs.values(), key=lambda x: -x["count"])[:5]
    loop = bool(errors >= 200 and top and top[0]["count"] / errors >= 0.5)
    return {"errors": errors, "warnings": warnings, "top": top, "error_loop": loop,
            "latest_error": latest_error}


def _file_stats(path):
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), st.st_mtime_ns, st.st_size)
    hit = _TAIL_CACHE.get(key)
    if hit is not None:
        return {**hit, "size": st.st_size, "modified": _iso(st.st_mtime)}
    try:
        text, _ = _tail_text(path, SCAN_TAIL)
    except OSError:
        return None
    parsed = _parse_tail(text.splitlines())
    if len(_TAIL_CACHE) >= _MAX_CACHE:
        _TAIL_CACHE.clear()
    _TAIL_CACHE[key] = parsed
    return {**parsed, "size": st.st_size, "modified": _iso(st.st_mtime)}


def _collect_crash_files(root, pattern):
    out = []
    if not root.is_dir():
        return out
    for p in sorted(root.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            if not p.is_file():
                continue
            st = p.stat()
        except OSError:
            continue
        out.append({"name": p.name, "date": _iso(st.st_mtime), "size": st.st_size})
        if len(out) >= MAX_CRASH_FILES:
            break
    return out


def scan(ctx, refresh=False, d=None):
    if refresh:
        invalidate()
    base = locate(ctx, d)
    out = {"available": False, "files": [], "crashes": {"dumps": [], "reports": []},
           "game_version": "", "scanned_at": steam.now_iso()}
    if not base or not base.is_dir():
        _ID_MAP.clear()
        return out
    out["available"] = True
    out["game_version"] = game_version(ctx, d)
    candidates = []
    for name, kind in (("Player.log", "player"), ("Player-prev.log", "player")):
        p = base / name
        if p.is_file():
            candidates.append((p, name, kind))
    logs = base / "Logs"
    if logs.is_dir():
        mod_logs = []
        for p in logs.glob("*.log"):
            try:
                if p.is_file():
                    mod_logs.append((p.stat().st_mtime_ns, p))
            except OSError:
                pass
        mod_logs.sort(key=lambda t: (-t[0], t[1].name))
        for _, p in mod_logs[:MAX_MOD_LOGS]:
            candidates.append((p, p.name, "mod-log"))
    _ID_MAP.clear()
    seen_names = set()
    counter = 0
    for path, name, kind in candidates:
        if kind == "player":
            token = "player" if name == "Player.log" else "player-prev"
        else:
            counter += 1
            token = f"log-{counter}"
        if token in _ID_MAP:
            token = f"log-{counter}"
        stats = _file_stats(path)
        if stats is None:
            continue
        _ID_MAP[token] = {"path": path, "name": name, "kind": kind}
        key = name if name not in seen_names else str(path)
        seen_names.add(name)
        out["files"].append({"id": token, "kind": kind, "name": name, **stats})
    out["crashes"]["dumps"] = _collect_crash_files(
        base / ".cache" / "backtrace" / "crashpad" / "reports", "*.dmp")
    out["crashes"]["reports"] = _collect_crash_files(
        base / "Logs" / ".ParkingLotTool-Logs" / "Crash", "*.zip")
    return out


def read(ctx, token, refresh=False):
    token = str(token or "")
    if refresh or token not in _ID_MAP:
        scan(ctx, refresh=refresh)
    info = _ID_MAP.get(token)
    if not info:
        raise ValueError("Log non trovato")
    path = info["path"]
    try:
        st = path.stat()
        text, cut = _tail_text(path, READ_TAIL)
    except OSError:
        raise ValueError("Log non leggibile")
    raw_lines = text.splitlines()
    truncated = bool(cut or len(raw_lines) > READ_MAX_LINES)
    raw_lines = raw_lines[-READ_MAX_LINES:]
    entries = []
    errors = warnings = 0
    for i, raw in enumerate(raw_lines, 1):
        level = _level(raw)
        if level == "error":
            errors += 1
        elif level == "warn":
            warnings += 1
        entries.append({"line": i, "level": level, "message": raw.strip()})
    return {"available": True, "id": token, "name": info["name"],
            "entries": entries, "summary": {"entries": len(entries), "errors": errors, "warnings": warnings},
            "truncated": truncated, "modified": _iso(st.st_mtime), "size": st.st_size}
