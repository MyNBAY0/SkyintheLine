"""Valve text KeyValues parser with source locations and strict error reporting.
Never interpret a failed read as an empty Steam configuration. No binary VDF support.
"""
import re
from pathlib import Path

class VDFError(ValueError):
    pass

_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|(\[\$[^\]]+\])|([^\s{}"]+)')
_ESCAPES = {'\\"': '"', "\\\\": "\\", "\\n": "\n", "\\t": "\t", "\\r": "\r"}
_WHITESPACE = re.compile(r'(?:\s+|//[^\r\n]*)*')


def _unescape(s):
    return re.sub(r"\\.", lambda m: _ESCAPES.get(m.group(0), m.group(0)[1:]), s)


def _escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def _tokens(text):
    pos = 0
    while pos < len(text):
        ws = _WHITESPACE.match(text, pos)
        pos = ws.end()
        if pos == len(text):
            break
        m = _TOKEN.match(text, pos)
        if not m:
            raise VDFError(f"Sintassi VDF non valida alla posizione {pos}")
        pos = m.end()
        if m.group(1) is not None:
            yield ("s", _unescape(m.group(1)), m.start(), m.end())
        elif m.group(2):
            yield ("b", m.group(2), m.start(), m.end())
        elif m.group(4):
            yield ("s", m.group(4), m.start(), m.end())


def parse_document(text):
    """Return (last-value dictionary, source entries). Entry paths are case-folded.
    Duplicate keys remain visible in entries, so writers can refuse ambiguity.
    """
    tokens = list(_tokens(text))
    pos = 0
    entries = []
    def obj(path):
        nonlocal pos
        result = {}
        while pos < len(tokens):
            kind, key, start, _ = tokens[pos]
            if kind == "b" and key == "}":
                pos += 1
                return result
            if kind != "s":
                raise VDFError(f"Chiave VDF non valida alla posizione {start}")
            pos += 1
            if pos >= len(tokens):
                raise VDFError(f"Valore mancante per {key!r}")
            typ, value, a, b = tokens[pos]
            pos += 1
            child = path + (key.casefold(),)
            if typ == "b" and value == "{":
                value = obj(child)
                end = tokens[pos-1][3]
                vs, ve = a, b  # opening/closing brace tokens
            elif typ == "s":
                end, vs, ve = b, a, b
            else:
                raise VDFError(f"Valore non valido per {key!r}")
            result[key] = value
            entries.append({"path": child, "key": key, "value": value,
                            "start": start, "end": end, "value_start": vs, "value_end": ve})
        if path:
            raise VDFError("Parentesi graffa di chiusura mancante")
        return result
    data = obj(())
    if not data:
        raise VDFError("File VDF vuoto")
    return data, entries


def parse(text):
    return parse_document(text)[0]


def read_document(path):
    raw = Path(path).read_bytes()
    if raw.startswith(b"\x00") or (raw and b"\x00" in raw[:100]):
        raise VDFError("VDF binario non supportato: nessuna modifica automatica")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise VDFError("File VDF non UTF-8: lettura sicura non disponibile") from exc
    data, entries = parse_document(text)
    return data, entries, text


def load(path):
    """Compatibility API; errors are available through read_document()."""
    try:
        return read_document(path)[0]
    except (OSError, VDFError):
        return {}


def get_key(obj, key, default=None):
    if not isinstance(obj, dict):
        return default
    for k, value in obj.items():
        if k.casefold() == key.casefold():
            return value
    return default


def find_key(obj, key):
    if isinstance(obj, dict):
        value = get_key(obj, key)
        if value is not None:
            return value
        for v in obj.values():
            value = find_key(v, key)
            if value is not None:
                return value
    return None


def app_entries(entries, appid):
    # Steam stores unrelated per-game data under webstorage/apps and
    # shadercachemanager/app; only Software/Valve/Steam/apps contains the
    # actual per-game settings and LaunchOptions.
    settings_path = ("software", "valve", "steam", "apps", str(appid).casefold())
    return [e for e in entries if len(e["path"]) >= len(settings_path)
            and e["path"][-len(settings_path):] == settings_path
            and isinstance(e["value"], dict)]


def find_app_block(text, appid):
    matches = app_entries(parse_document(text)[1], appid)
    if len(matches) != 1:
        return None
    e = matches[0]
    return (e["value_start"], e["value_end"])


def set_launch_options(path, appid, options, key_path=None):
    """Surgical, atomic replacement of one exact app LaunchOptions value.
    Refuses duplicate/ambiguous app blocks; preserves all unrelated source bytes.
    Returns False only when the desired value is already present.
    """
    from .util import atomic_write
    path = Path(path)
    _, entries, text = read_document(path)
    apps = app_entries(entries, appid)
    if len(apps) != 1:
        raise VDFError("Blocco apps/949230 assente o duplicato: scrittura annullata")
    app = apps[0]
    wanted = tuple(key_path) if key_path else app["path"] + ("launchoptions",)
    if wanted[:-1] != app["path"] or wanted[-1] != "launchoptions":
        raise VDFError("Percorso LaunchOptions non appartenente al gioco")
    matches = [e for e in entries if e["path"] == wanted and e["value_start"] is not None]
    if len(matches) > 1:
        raise VDFError("LaunchOptions duplicato: scrittura annullata")
    if matches:
        e = matches[0]
        if e["value"] == options:
            return False
        a, b = e["value_start"], e["value_end"]
    else:
        a = b = app["value_start"] + 1  # immediately AFTER the opening brace
    replacement = '"' + _escape(options) + '"' if matches else '\n"LaunchOptions" "' + _escape(options) + '"\n'
    new_text = text[:a] + replacement + text[b:]
    # Validate before touching the original: tutte le foglie scalari diverse da
    # LaunchOptions devono restare identiche (i blocchi embeddano i valori e non
    # sono confrontabili direttamente; la struttura è già validata dal parse).
    from collections import Counter
    _, after = parse_document(new_text)
    flat = lambda e: (e["path"], repr(e["value"]))
    scal = lambda es: Counter(flat(e) for e in es
                              if not isinstance(e["value"], dict) and e["path"] != wanted)
    changed = [e for e in after if e["path"] == wanted and e["value_start"] is not None]
    if scal(entries) != scal(after) or len(changed) != 1 or changed[0]["value"] != options:
        raise VDFError("Verifica della struttura VDF fallita: file originale preservato")
    atomic_write(path, new_text.encode("utf-8"))
    return True


def merge_winhttp_override(opts):
    from .launch_options import merge_override
    return merge_override(opts)


def _block_tree(toks):
    """Albero dei blocchi: dict(key, start, brace_open_end, brace_close_start, children)."""
    pos = 0

    def parse(level):
        nonlocal pos
        blocks = []
        while pos < len(toks):
            kind, key, start, _ = toks[pos]
            if kind == "b" and key == "}":
                pos += 1  # consuma la graffa di chiusura
                return blocks
            if kind == "s" and pos + 1 < len(toks) \
                    and toks[pos + 1][0] == "b" and toks[pos + 1][1] == "{":
                open_end = toks[pos + 1][3]
                pos += 2
                children = parse(level + 1)
                close_start = toks[pos - 1][2]  # token '}' appena consumato
                blocks.append({"key": key, "start": start, "open_end": open_end,
                               "close_start": close_start, "children": children})
            else:
                pos += 2  # chiave/valore scalare: salta entrambi i token
        return blocks

    return parse(0)


def _find_steam_block(blocks):
    """Primo blocco 'steam' discendente di 'valve' (chain Software>Valve>Steam)."""

    def walk(node, under_valve):
        for b in node:
            key = b["key"].casefold()
            if key == "steam" and under_valve:
                return b
            found = walk(b["children"], under_valve or key == "valve")
            if found:
                return found
        return None

    return walk(blocks, False)


def _find_root_block(blocks):
    for name in ("userroamingconfigstore", "userlocalconfigstore", "installconfigstore"):
        for b in blocks:
            if b["key"].casefold() == name:
                return b
    return blocks[0] if blocks else None


def ensure_launch_options(path, appid, options):
    """Blocchi apps/<appid>/LaunchOptions assente → lo crea dentro il blocco Steam.
    Se il blocco esiste già, delega a set_launch_options. Preserva tutti gli altri byte."""
    from .util import atomic_write
    path = Path(path)
    entries, text = [], ""
    if path.exists():
        _, entries, text = read_document(path)
    apps = app_entries(entries, appid)
    if len(apps) > 1:
        raise VDFError("Blocchi apps/<appid> duplicati: scrittura annullata")
    if apps:
        return set_launch_options(path, appid, options)

    toks = list(_tokens(text)) if text.strip() else []
    tree = _block_tree(toks)
    steam_block = _find_steam_block(tree)
    apps_block = next((c for c in (steam_block or {}).get("children", [])
                       if c["key"].casefold() == "apps"), None)
    esc = _escape(options)
    if apps_block is not None:
        # Esiste già "apps": ci aggiungiamo il blocco del gioco dentro.
        ind = "\t" * (_line_indent(text, apps_block["close_start"]) + 1)
        block = (ind + '"%s"\n' % appid + ind + '{\n'
                 + ind + '\t"LaunchOptions"\t\t"%s"\n' % esc
                 + ind + '}\n')
        new_text = text[:apps_block["close_start"]] + block + text[apps_block["close_start"]:]
    else:
        ind = "\t" * (_line_indent(text, steam_block["close_start"]) + 1) if steam_block else "\t\t\t"
        block = (ind + '"apps"\n' + ind + '{\n'
                 + ind + '\t"%s"\n' % appid + ind + '\t{\n'
                 + ind + '\t\t"LaunchOptions"\t\t"%s"\n' % esc
                 + ind + '\t}\n' + ind + '}\n')
        if steam_block is not None:
            new_text = text[:steam_block["close_start"]] + block + text[steam_block["close_start"]:]
        else:
            root_key = "InstallConfigStore" if path.name.casefold() == "config.vdf" \
                else "UserLocalConfigStore"
            new_text = ('"%s"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
                        % root_key) + block + "\t\t\t}\n\t\t}\n\t}\n}\n"
    # Validazione prima di scrivere: nessuna foglia scalare rimossa o modificata;
    # l'unica novità deve essere la catena di blocchi fino alla voce LaunchOptions.
    from collections import Counter
    _, after = parse_document(new_text)
    flat = lambda e: (e["path"], repr(e["value"]))
    scal = lambda es: Counter(flat(e) for e in es if not isinstance(e["value"], dict))
    removed = list((scal(entries) - scal(after)).elements())
    leaf = [e for e in after if e["path"][-2:] == (str(appid), "launchoptions")
            and e["value_start"] is not None]
    depth = len(leaf[0]["path"]) if leaf else 0
    covered = 0
    for k in range(1, depth):
        if any(e["path"] == leaf[0]["path"][:k] for e in entries):
            covered = k
    ok = (not removed and len(leaf) == 1 and leaf[0]["value"] == options
          and len(after) == len(entries) + (depth - covered))
    if not ok:
        raise VDFError("Verifica della struttura VDF fallita: file originale preservato")
    atomic_write(path, new_text.encode("utf-8"))
    return True


def _line_indent(text, pos):
    """Numero di tabulazioni all'inizio della riga che contiene pos."""
    line_start = text.rfind("\n", 0, pos) + 1
    n = 0
    while line_start + n < len(text) and text[line_start + n] == "\t":
        n += 1
    return n
