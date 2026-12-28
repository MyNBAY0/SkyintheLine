"""Paradox Mods: gestione locale di playset e cache mod dentro il prefisso Proton.
Percorso: <pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods
File: playset_config.json (playset), mod_directory.json (indice mod), mods_subscribed/ (mod scaricate).
Nota: i playset sono sincronizzati col server Paradox dal gioco; le modifiche locali
vengono salvate con backup .bak e possono essere sovrascritte dalla sync in-game."""
import re
from pathlib import Path

from .i18n import t
from .util import (backup_file, dir_size, human_size, log_event, read_json,
                   safe_rmtree, write_json)

ACTIVE_KEYS = ("activePlaysetId", "activePlayset", "activePlaysetID", "active")
PLAYSET_KEYS = ("playsets", "Playsets")


def locate(d):
    if not d.get("prefix_path"):
        return None
    users = Path(d["prefix_path"]) / "drive_c" / "users"
    if not users.exists():
        return None
    candidates = ["steamuser"] + [p.name for p in users.iterdir() if p.name != "steamuser"]
    for u in candidates:
        base = users / u / "AppData" / "LocalLow" / "Colossal Order" / "Cities Skylines II"
        if base.exists():
            return base
    return None


def cache_dir(base):
    for name in (".cache/Mods", ".cache/mods"):
        p = base / name
        if p.exists():
            return p
    return base / ".cache" / "Mods"


def _extract_playsets(raw):
    """Estrae i playset dal JSON con euristiche difensive sullo schema."""
    if not isinstance(raw, dict):
        return [], None, False
    playsets = None
    for k in PLAYSET_KEYS:
        if isinstance(raw.get(k), list):
            playsets = raw[k]
            break
    if playsets is None:
        for v in raw.values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "name" in v[0] and any(
                    kk in v[0] for kk in ("id", "playsetId", "playsetID")):
                playsets = v
                break
    if playsets is None:
        return [], None, False
    active = None
    for k in ACTIVE_KEYS:
        if k in raw:
            active = str(raw[k])
            break
    out = []
    for ps in playsets:
        if not isinstance(ps, dict):
            continue
        pid = str(ps.get("id") or ps.get("playsetId") or ps.get("playsetID") or "")
        mods_raw = ps.get("mods", ps.get("Mods", []))
        mods = []
        if isinstance(mods_raw, list):
            for m in mods_raw:
                if isinstance(m, dict):
                    mid = str(m.get("modId") or m.get("id") or m.get("modID") or "")
                    mods.append({"id": mid, "enabled": bool(m.get("enabled", True))})
                else:
                    mods.append({"id": str(m), "enabled": True})
        elif isinstance(mods_raw, dict):
            for mid, mv in mods_raw.items():
                en = mv.get("enabled", True) if isinstance(mv, dict) else bool(mv)
                mods.append({"id": str(mid), "enabled": bool(en)})
        out.append({"id": pid, "name": ps.get("name", pid), "mods": mods})
    return out, active, True


def _mod_index(md):
    """mod_directory.json → {id: {name, version}} (schema difensivo)."""
    idx = {}
    if isinstance(md, dict):
        mods = md.get("mods") or md.get("Mods") or {}
        if isinstance(mods, dict):
            for mid, m in mods.items():
                if isinstance(m, dict):
                    idx[str(mid)] = {
                        "name": m.get("displayName") or m.get("name") or str(mid),
                        "version": m.get("installedVersion") or m.get("version") or "",
                    }
    return idx


def _subscribed(cache):
    sub = cache / "mods_subscribed"
    out = []
    if sub.exists():
        for p in sorted(sub.iterdir()):
            if not p.is_dir():
                continue
            m = re.match(r"^(\d+)(?:_(.+))?$", p.name)
            out.append({
                "folder": p.name,
                "id": m.group(1) if m else p.name,
                "version": (m.group(2) if m and m.group(2) else ""),
                "size": dir_size(p),
                "file_count": sum(1 for f in p.rglob("*") if f.is_file()),
            })
    return out


def overview(ctx, d):
    base = locate(d)
    if base is None or not cache_dir(base).is_dir():
        return {"present": False, "writable": False, "playsets": [], "total_size_h": "0 B", "reason": t(ctx.lang, "Cache Paradox non inizializzata: avvia il gioco e apri Paradox Mods almeno una volta.")}
    cache = cache_dir(base)
    pd = read_json(cache / "playset_config.json")
    md = read_json(cache / "mod_directory.json")
    playsets, active, known = _extract_playsets(pd or {})
    idx = _mod_index(md or {})
    sub = _subscribed(cache)
    sizes = {}
    for s in sub:
        sizes[s["id"]] = max(sizes.get(s["id"], 0), s["size"])
    for ps in playsets:
        ps["active"] = ps["id"] == active
        for m in ps["mods"]:
            info = idx.get(m["id"], {})
            m["name"] = info.get("name", f"Mod {m['id']}")
            m["version"] = info.get("version", "")
            m["size"] = sizes.get(m["id"], 0)
    def _raw(name):
        try:
            text = (cache / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        return text[:40_000] + ("\n…[troncato]" if len(text) > 40_000 else "")

    return {
        "present": True, "path": str(cache), "schema_known": known,
        "writable": bool(ctx.demo and known),
        "write_reason": t(ctx.lang, "Ambiente demo") if ctx.demo else t(ctx.lang, "Schema Paradox non verificato sul tuo gioco: sola lettura per evitare di corrompere i playset. Servono campioni anonimi dei file per abilitare le modifiche."),
        "file_count": sum(s["file_count"] for s in sub),
        "playsets": playsets, "active_id": active,
        "subscribed": sub, "total_size": sum(s["size"] for s in sub),
        "total_size_h": human_size(sum(s["size"] for s in sub)),
        "raw": {"playset_config.json": _raw("playset_config.json"),
                "mod_directory.json": _raw("mod_directory.json")},
        "schema": {"playset_file": (cache / "playset_config.json").is_file(), "index_file": (cache / "mod_directory.json").is_file()},
    }


def _load_pd(ctx, d):
    base = locate(d)
    if base is None:
        raise RuntimeError(t(ctx.lang, "Cache Paradox Mods non trovata nel prefisso"))
    cache = cache_dir(base)
    f = cache / "playset_config.json"
    pd = read_json(f)
    if not isinstance(pd, dict):
        raise RuntimeError(t(ctx.lang, "playset_config.json assente o non leggibile"))
    return f, pd


def set_active(ctx, d, playset_id):
    if not ctx.demo:
        raise RuntimeError(t(ctx.lang, "Scrittura Paradox disabilitata: schema locale non ancora verificato"))
    f, pd = _load_pd(ctx, d)
    playsets, active, known = _extract_playsets(pd)
    if not known:
        raise RuntimeError(t(ctx.lang, "Schema playset_config.json non riconosciuto: modifica manuale consigliata"))
    if playset_id not in [p["id"] for p in playsets]:
        raise RuntimeError(t(ctx.lang, "Playset inesistente"))
    key = next((k for k in ACTIVE_KEYS if k in pd), "activePlaysetId")
    old = pd.get(key)
    pd[key] = int(playset_id) if isinstance(old, int) else playset_id
    backup_file(f)
    write_json(f, pd)
    log_event("paradox", f"Playset Paradox attivo → '{playset_id}' (backup creato)")
    return {"active": playset_id}


def toggle_mod(ctx, d, playset_id, mod_id):
    if not ctx.demo:
        raise RuntimeError(t(ctx.lang, "Scrittura Paradox disabilitata: schema locale non ancora verificato"))
    f, pd = _load_pd(ctx, d)
    playsets, _, known = _extract_playsets(pd)
    if not known:
        raise RuntimeError(t(ctx.lang, "Schema playset_config.json non riconosciuto"))
    key = next((k for k in PLAYSET_KEYS if isinstance(pd.get(k), list)), None)
    if key is None:
        raise RuntimeError(t(ctx.lang, "Lista playset non trovata nel file"))
    for ps in pd[key]:
        pid = str(ps.get("id") or ps.get("playsetId") or ps.get("playsetID") or "")
        if pid != str(playset_id):
            continue
        mods = ps.get("mods", ps.get("Mods"))
        if isinstance(mods, list):
            for m in mods:
                mid = str(m.get("modId") or m.get("id") or m.get("modID") or "") if isinstance(m, dict) else str(m)
                if mid == str(mod_id) and isinstance(m, dict):
                    m["enabled"] = not bool(m.get("enabled", True))
                    backup_file(f)
                    write_json(f, pd)
                    log_event("paradox", f"Mod Paradox {mod_id} → {'on' if m['enabled'] else 'off'} nel playset {playset_id}")
                    return {"id": str(mod_id), "enabled": m["enabled"]}
        elif isinstance(mods, dict) and str(mod_id) in mods:
            mv = mods[str(mod_id)]
            if isinstance(mv, dict):
                mv["enabled"] = not bool(mv.get("enabled", True))
                new = mv["enabled"]
            else:
                mods[str(mod_id)] = not bool(mv)
                new = mods[str(mod_id)]
            backup_file(f)
            write_json(f, pd)
            return {"id": str(mod_id), "enabled": new}
    raise RuntimeError(t(ctx.lang, "Mod o playset non trovati nel file"))


def cleanup(ctx, d):
    if not ctx.demo:
        raise RuntimeError(t(ctx.lang, "Pulizia cache disabilitata: impossibile verificare le referenze Paradox; nessun file eliminato"))
    """Rimuove versioni vecchie di mod non più referenziate dai playset."""
    base = locate(d)
    if base is None:
        raise RuntimeError(t(ctx.lang, "Cache Paradox Mods non trovata"))
    cache = cache_dir(base)
    pd_text = ""
    try:
        pd_text = (cache / "playset_config.json").read_text()
    except OSError:
        pass
    sub = _subscribed(cache)
    by_id = {}
    for s in sub:
        by_id.setdefault(s["id"], []).append(s)

    def vkey(v):
        return tuple(int(x) for x in re.findall(r"\d+", v) or [0])

    removed, freed = [], 0
    for mid, versions in by_id.items():
        if len(versions) < 2:
            continue
        versions.sort(key=lambda s: vkey(s["version"]), reverse=True)
        for old in versions[1:]:
            if old["version"] and old["version"] in pd_text:
                continue  # ancora referenziata: non toccare
            safe_rmtree(cache / "mods_subscribed" / old["folder"], cache / "mods_subscribed")
            removed.append(old["folder"])
            freed += old["size"]
    log_event("paradox", f"Pulizia cache Paradox: {len(removed)} vecchie versioni, {human_size(freed)} liberati")
    return {"removed": removed, "freed": freed, "freed_h": human_size(freed)}
