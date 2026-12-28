"""Read-only analysis of Steam's launch string. Never executes shell commands.
Only assignments before %command% can affect the Proton process.
"""
import re
import shlex

_ASSIGN = re.compile(r'(?P<name>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>"(?:\\.|[^"\\])*"|\'[^\']*\'|[^\s]*)')
_DLL = re.compile(r'^\s*winhttp(?:\.dll)?\s*=\s*(.*?)\s*$', re.I)


def _assignments(prefix):
    result = []
    pos = 0
    # `env VAR=...` is equivalent for our supported, non-option form.
    if re.match(r'^\s*env\s+', prefix):
        pos = re.match(r'^\s*env\s+', prefix).end()
    while pos < len(prefix):
        if prefix[pos].isspace():
            pos += 1
            continue
        m = _ASSIGN.match(prefix, pos)
        if not m:
            break
        value = m.group('value')
        quoted = value[:1] in ('"', "'")
        if value.startswith('"'):
            value = re.sub(r'\\(["\\$`])', r'\1', value[1:-1])
        elif value.startswith("'"):
            value = value[1:-1]
        result.append({"name": m.group('name'), "value": value,
                       "start": m.start(), "end": m.end(), "quoted": quoted})
        pos = m.end()
    return result


def analyze(options):
    out = {"status": "missing", "valid": False, "options": options or "",
           "value": None, "reason": "Nessuna voce WINEDLLOVERRIDES prima di %command%",
           "has_command": False, "ignored": False}
    if not isinstance(options, str) or not options.strip():
        return out
    try:
        tokens = shlex.split(options, comments=False, posix=True)
    except ValueError:
        return {**out, "status": "unknown", "reason": "Virgolette non bilanciate: impossibile interpretare le opzioni"}
    has_command = "%command%" in tokens
    end = len(options)
    if has_command:
        idx = tokens.index("%command%")
        # Locate the placeholder outside quoted strings, without evaluating anything.
        try:
            lex = shlex.shlex(options, posix=True, punctuation_chars=False)
            lex.whitespace_split = True
            lex.commenters = ""
            positions = []
            while True:
                t = lex.get_token()
                if t is None:
                    break
                positions.append((t, lex.instream.tell()))
            end = positions[idx][1]
        except (ValueError, AttributeError):
            return {**out, "status": "unknown", "reason": "Stringa di avvio non interpretabile"}
    prefix = options[:end]
    assignments = _assignments(prefix)
    matches = [a for a in assignments if a["name"].upper() == "WINEDLLOVERRIDES"]
    out.update(has_command=has_command,
               ignored=has_command and any(a["name"].upper() == "WINEDLLOVERRIDES" for a in _assignments(options[end:])))
    if not matches:
        if out["ignored"]:
            out["reason"] = "WINEDLLOVERRIDES è dopo %command%: non configura il gioco"
        return out
    a = matches[-1]  # In shell, a later assignment to the same variable wins.
    value = a["value"]
    out["value"] = value
    entries = []
    for item in value.split(";"):
        m = _DLL.match(item)
        if m:
            modes = {x.strip().casefold() for x in m.group(1).split(",") if x.strip()}
            entries.append((item, modes))
    if not entries:
        out["reason"] = "WINEDLLOVERRIDES non contiene winhttp"
        return out
    item, modes = entries[-1]
    native = bool(modes & {"n", "native"})
    builtin = bool(modes & {"b", "builtin"})
    disabled = not modes
    out.update(native=native, builtin=builtin, disabled=disabled, assignment=a)
    if native and builtin:
        reason = "winhttp=n,b (native, builtin) effettivo"
        reason += " prima di %command%" if has_command else "; %command% assente ma non necessario (Steam esegue il comando alla fine)"
        out.update(status="configured", valid=True, reason=reason)
    elif disabled:
        out.update(status="disabled", reason="winhttp è disattivato (voce senza modalità)")
    else:
        out.update(status="invalid", reason=f"Modalità winhttp insufficienti: {item}")
    if ";" in value and not a["quoted"]:
        out.update(status="invalid", valid=False, reason="Punto e virgola non quotato: la shell separa i comandi; usa le virgolette")
    return out


def merge_override(options):
    """Idempotent repair; preserve unrelated options, assignments and DLL entries."""
    options = (options or "").strip()
    a = analyze(options)
    if a["valid"]:
        return options
    if not options:
        return 'WINEDLLOVERRIDES="winhttp=n,b" %command%'
    if a.get("assignment"):
        x = a["assignment"]
        kept = [s.strip() for s in a["value"].split(";") if s.strip() and not _DLL.match(s)]
        value = ";".join(kept + ["winhttp=n,b"])
        return options[:x["start"]] + x["name"] + '="' + value.replace("\\", "\\\\").replace('"', '\\"') + '"' + options[x["end"]:]
    if "%command%" in options:
        # Insert immediately before the original placeholder, not inside its quotes.
        m = re.search(r'(?<!\S)(["\']?)%command%\1(?!\S)', options)
        if m:
            return options[:m.start()] + 'WINEDLLOVERRIDES="winhttp=n,b" ' + options[m.start():]
    return 'WINEDLLOVERRIDES="winhttp=n,b" ' + options + ('' if a["has_command"] else ' %command%')
