"""Paradox Mods: playset e cache mod locali nel prefisso Proton.

Percorso: <pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods
File: playset_config.json, pdx_mods_cache.json, pdx_mods/ e mods_subscribed/.
Supporta lo schema moderno del gioco (presentation/sourceId/isEnabled) e quello legacy della demo.
Ogni scrittura crea un backup .bak e usa scrittura atomica; la sync in-game puo sovrascrivere."""
import datetime
import os
import re
import shutil
from pathlib import Path

from .i18n import t
from .util import (backup_file, dir_size, human_size, log_event, read_json,
                   safe_rmtree, write_json)

ACTIVE_KEYS = ("activePlaysetId", "activePlayset", "activePlaysetID", "active")
PLAYSET_KEYS = ("playsets", "Playsets")
_STATS_CACHE = {}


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


def _ver_key(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or "")) or [0])


def _stats(path):
    """(dimensione, numero file) con cache per mtime: la cache reale ha centinaia di cartelle."""
    try:
        st = path.stat()
    except OSError:
        return 0, 0
    key = str(path)
    hit = _STATS_CACHE.get(key)
    if hit and hit[0] == st.st_mtime_ns:
        return hit[1]
    size = count = 0
    for f in path.rglob("*"):
        try:
            if f.is_file():
                size += f.stat().st_size
                count += 1
        except OSError:
            pass
    _STATS_CACHE[key] = (st.st_mtime_ns, (size, count))
    return size, count


def _cache_index(cache):
    """pdx_mods_cache.json -> {id: voce piu recente}."""
    raw = read_json(cache / "pdx_mods_cache.json")
    items = raw.get("items") if isinstance(raw, dict) else raw
    if isinstance(items, dict):
        items = list(items.values())
    idx = {}
    if isinstance(items, list):
        for it in items:
            if not isinstance(it, dict) or it.get("id") is None:
                continue
            if it.get("source", "pdx_mods") != "pdx_mods":
                continue
            mid = str(it["id"])
            prev = idx.get(mid)
            if prev is None or _ver_key(it.get("version")) >= _ver_key(prev.get("version")):
                idx[mid] = it
    return idx


def _mod_index(md):
    """mod_directory.json (schema legacy demo) -> {id: {name, version}}."""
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


def _extract_playsets(raw):
    """Estrae i playset (schema moderno o legacy). Ritorna (playsets, active_id, schema)."""
    if not isinstance(raw, dict):
        return [], None, None
    playsets = None
    list_key = None
    for k in PLAYSET_KEYS:
        if isinstance(raw.get(k), list):
            playsets = raw[k]
            list_key = k
            break
    if playsets is None:
        for v in raw.values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "name" in v[0] and any(
                    kk in v[0] for kk in ("id", "playsetId", "playsetID")):
                playsets = v
                break
    if playsets is None:
        return [], None, None
    active = None
    for k in ACTIVE_KEYS:
        if k in raw:
            active = str(raw[k])
            break
    modern = False
    out = []
    for ps in playsets:
        if not isinstance(ps, dict):
            continue
        pid = str(ps.get("id") or ps.get("playsetId") or ps.get("playsetID") or "")
        pres = ps.get("presentation") if isinstance(ps.get("presentation"), dict) else {}
        mods_raw = ps.get("mods", ps.get("Mods", []))
        mods = []
        if isinstance(mods_raw, list):
            for m in mods_raw:
                if isinstance(m, dict):
                    if "sourceId" in m or "isEnabled" in m or "presentation" in ps:
                        modern = True
                    mid = str(m.get("sourceId") or m.get("modId") or m.get("id") or m.get("modID") or "")
                    en = m.get("isEnabled") if "isEnabled" in m else m.get("enabled", True)
                    mods.append({"id": mid, "enabled": bool(en),
                                 "source": str(m.get("source") or "pdx_mods")})
                else:
                    mods.append({"id": str(m), "enabled": True, "source": "pdx_mods"})
        elif isinstance(mods_raw, dict):
            for mid, mv in mods_raw.items():
                en = mv.get("enabled", mv.get("isEnabled", True)) if isinstance(mv, dict) else bool(mv)
                mods.append({"id": str(mid), "enabled": bool(en), "source": "pdx_mods"})
        out.append({
            "id": pid,
            "name": str(pres.get("name") or ps.get("name") or pid),
            "description": str(pres.get("description") or ps.get("description") or ""),
            "thumbnail": pres.get("thumbnailUrl") or "",
            "immutable": bool(ps.get("isImmutable", False)),
            "offdisk": bool(ps.get("isOffdisk", False)),
            "created_at": ps.get("createdAt") or "",
            "modified_at": ps.get("modifiedAt") or "",
            "mods": mods,
        })
    schema = "modern" if modern else ("legacy" if out else None)
    return out, active, schema


def _folder_entries(cache, idx, legacy_idx):
    entries = []
    for source in ("pdx_mods", "mods_subscribed"):
        root = cache / source
        if not root.is_dir():
            continue
        for p in sorted(root.iterdir()):
            if not p.is_dir():
                continue
            m = re.match(r"^(\d+)(?:_(.+))?$", p.name)
            if not m:
                continue
            mid, ver = m.group(1), (m.group(2) or "")
            info = idx.get(mid) or {}
            size, files = _stats(p)
            lver = str(info.get("latestVersion") or "")
            iver = str(info.get("version") or "")
            entries.append({
                "folder": p.name, "source": source, "id": mid, "version": ver,
                "size": size, "file_count": files,
                "name": str(info.get("displayName") or legacy_idx.get(mid, {}).get("name") or f"Mod {mid}"),
                "latest_version": lver, "installed_version": iver,
                "current": bool((ver and ver in (iver, lver)) or (not ver and not iver)),
            })
    return entries


def _all_cache_records(cache):
    """Tutti i record di pdx_mods_cache.json raggruppati per id (storico versioni)."""
    raw = read_json(cache / "pdx_mods_cache.json")
    items = raw.get("items") if isinstance(raw, dict) else raw
    if isinstance(items, dict):
        items = list(items.values())
    out = {}
    if isinstance(items, list):
        for it in items:
            if not isinstance(it, dict) or it.get("id") is None:
                continue
            if it.get("source", "pdx_mods") != "pdx_mods":
                continue
            out.setdefault(str(it["id"]), []).append(it)
    return out


def _pdx_folders(cache, mod_id):
    root = cache / "pdx_mods"
    out = []
    if not root.is_dir():
        return out
    pat = re.compile(rf"^{re.escape(str(mod_id))}_(.+)$")
    for p in root.iterdir():
        if p.is_dir():
            m = pat.match(p.name)
            if m:
                out.append((m.group(1), p))
    return out


def _installed_version(cache, idx, mod_id):
    """Versione installata: cartella della versione cache piu' alta, altrimenti
    la cartella piu' recente in pdx_mods, altrimenti la versione di cache."""
    info = idx.get(str(mod_id)) or {}
    cache_v = str(info.get("version") or "")
    folders = _pdx_folders(cache, mod_id)
    if cache_v and any(v == cache_v for v, _ in folders):
        return cache_v
    if folders:
        return max(folders, key=lambda fv: _ver_key(fv[0]))[0]
    return cache_v


def _utc_ms():
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def _stamp(ps):
    ps["modifiedAt"] = _utc_ms()


def _raw_playsets(pd):
    for k in PLAYSET_KEYS:
        if isinstance(pd.get(k), list):
            return k, pd[k]
    for k, v in pd.items():
        if isinstance(v, list) and v and isinstance(v[0], dict) and "name" in v[0] and any(
                kk in v[0] for kk in ("id", "playsetId", "playsetID")):
            return k, v
    return None, None


def _playet_mod(m, idx, legacy_idx, cache=None):
    mid = m["id"]
    info = idx.get(mid)
    if info:
        lv = str(info.get("latestVersion") or info.get("version") or "")
        iv = _installed_version(cache, idx, mid) if cache is not None else str(info.get("version") or "")
        tags = [str(x.get("displayName") or x.get("id") or "") for x in (info.get("tags") or []) if isinstance(x, dict)]
        deps = [{"id": str(x.get("id") or ""), "name": str(x.get("displayName") or x.get("id") or ""),
                 "type": str(x.get("type") or "MOD")}
                for x in (info.get("dependencies") or []) if isinstance(x, dict)]
        return {
            "id": mid, "enabled": m["enabled"], "source": m.get("source", "pdx_mods"),
            "name": str(info.get("displayName") or f"Mod {mid}"),
            "author": str(info.get("author") or ""),
            "version": iv, "latest_version": lv, "update_available": bool(lv and iv and lv != iv),
            "description": str(info.get("shortDescription") or ""),
            "long_description": str(info.get("longDescription") or "")[:4000],
            "icon": str(info.get("thumbnailPath") or ""),
            "size": int(info.get("size") or 0),
            "rating": info.get("rating"), "subscriptions": info.get("subscriptionsTotal"),
            "state": str(info.get("state") or ""),
            "installed_date": info.get("installedDate") or "",
            "tags": tags, "dependencies": deps,
            "forum_links": info.get("forumLinks") or [],
            "external_links": info.get("externalLinks") or [],
        }
    leg = legacy_idx.get(mid, {})
    return {
        "id": mid, "enabled": m["enabled"], "source": m.get("source", "pdx_mods"),
        "name": leg.get("name", f"Mod {mid}"), "author": "", "version": leg.get("version", ""),
        "latest_version": "", "update_available": False, "description": "",
        "long_description": "", "icon": "", "size": 0, "rating": None, "subscriptions": None,
        "state": "", "installed_date": "", "tags": [], "dependencies": [],
        "forum_links": [], "external_links": [],
    }


def overview(ctx, d):
    base = locate(d)
    if base is None or not cache_dir(base).is_dir():
        msg = t(ctx.lang, "Cache Paradox non inizializzata: avvia il gioco e apri Paradox Mods almeno una volta.")
        return {"present": False, "writable": False, "playsets": [], "total_size_h": "0 B",
                "total_size": 0, "reason": msg, "write_reason": msg, "subscribed": [], "schema_known": False}
    cache = cache_dir(base)
    pd = read_json(cache / "playset_config.json")
    md = read_json(cache / "mod_directory.json")
    playsets, active, schema = _extract_playsets(pd or {})
    known = schema is not None
    idx = _cache_index(cache)
    legacy_idx = _mod_index(md or {})
    sub = _folder_entries(cache, idx, legacy_idx)
    sizes = {}
    for s in sub:
        sizes[s["id"]] = max(sizes.get(s["id"], 0), s["size"])
    for ps in playsets:
        ps["active"] = str(ps["id"]) == str(active)
        ps["mods"] = [_playet_mod(m, idx, legacy_idx, cache) for m in ps["mods"]]
        ps["enabled_count"] = sum(1 for m in ps["mods"] if m["enabled"])
        ps["mod_count"] = len(ps["mods"])

    def _raw(name):
        try:
            text = (cache / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        return text[:40_000] + ("\n…[troncato]" if len(text) > 40_000 else "")

    writable = known
    if ctx.demo:
        write_reason = t(ctx.lang, "Ambiente demo")
    elif writable:
        write_reason = ""
    else:
        write_reason = t(ctx.lang, "Schema Paradox non verificato sul tuo gioco: sola lettura per evitare di corrompere i playset. Servono campioni anonimi dei file per abilitare le modifiche.")
    total = sum(s["size"] for s in sub)
    return {
        "present": True, "path": str(cache), "schema_known": known, "schema_mode": schema,
        "writable": writable, "write_reason": write_reason, "reason": write_reason,
        "file_count": sum(s["file_count"] for s in sub),
        "playsets": playsets, "active_id": active,
        "subscribed": sub, "total_size": total, "total_size_h": human_size(total),
        "old_versions": sum(1 for s in sub if s["version"] and not s["current"]),
        "cache_mods": len(idx) or len(legacy_idx),
        "raw": {"playset_config.json": _raw("playset_config.json"),
                "mod_directory.json": _raw("mod_directory.json")},
        "schema": {"playset_file": (cache / "playset_config.json").is_file(),
                   "index_file": (cache / "mod_directory.json").is_file(),
                   "cache_file": (cache / "pdx_mods_cache.json").is_file()},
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
    return cache, f, pd


def set_active(ctx, d, playset_id):
    _, f, pd = _load_pd(ctx, d)
    playsets, _, schema = _extract_playsets(pd)
    if not schema:
        raise RuntimeError(t(ctx.lang, "Schema playset_config.json non riconosciuto: modifica manuale consigliata"))
    if str(playset_id) not in [p["id"] for p in playsets]:
        raise RuntimeError(t(ctx.lang, "Playset inesistente"))
    key = next((k for k in ACTIVE_KEYS if k in pd), "activePlaysetId")
    old = pd.get(key)
    pd[key] = int(playset_id) if isinstance(old, int) and str(playset_id).isdigit() else str(playset_id)
    _, raw_list = _raw_playsets(pd)
    if raw_list is not None:
        old_s, new_s = str(old), str(playset_id)
        for ps in raw_list:
            if not isinstance(ps, dict):
                continue
            pid = str(ps.get("id") or ps.get("playsetId") or ps.get("playsetID") or "")
            if pid == new_s or (pid == old_s and old_s != new_s):
                _stamp(ps)
    backup_file(f)
    write_json(f, pd)
    log_event("paradox", f"Playset Paradox attivo → '{playset_id}' (backup creato)")
    return {"active": str(playset_id)}


def toggle_mod(ctx, d, playset_id, mod_id):
    _, f, pd = _load_pd(ctx, d)
    playsets, _, schema = _extract_playsets(pd)
    if not schema:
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
                if not isinstance(m, dict):
                    continue
                mid = str(m.get("sourceId") or m.get("modId") or m.get("id") or m.get("modID") or "")
                if mid != str(mod_id):
                    continue
                if "isEnabled" in m or "sourceId" in m:
                    m["isEnabled"] = not bool(m.get("isEnabled", True))
                    new = m["isEnabled"]
                else:
                    m["enabled"] = not bool(m.get("enabled", True))
                    new = m["enabled"]
                _stamp(ps)
                backup_file(f)
                write_json(f, pd)
                log_event("paradox", f"Mod Paradox {mod_id} → {'on' if new else 'off'} nel playset {playset_id}")
                return {"id": str(mod_id), "enabled": new}
        elif isinstance(mods, dict) and str(mod_id) in mods:
            mv = mods[str(mod_id)]
            if isinstance(mv, dict):
                mv["enabled"] = not bool(mv.get("enabled", True))
                new = mv["enabled"]
            else:
                mods[str(mod_id)] = not bool(mv)
                new = mods[str(mod_id)]
            _stamp(ps)
            backup_file(f)
            write_json(f, pd)
            return {"id": str(mod_id), "enabled": new}
    raise RuntimeError(t(ctx.lang, "Mod o playset non trovati nel file"))


def cleanup(ctx, d):
    """Rimuove versioni vecchie non referenziate, con controlli conservativi."""
    base = locate(d)
    if base is None:
        raise RuntimeError(t(ctx.lang, "Cache Paradox Mods non trovata"))
    cache = cache_dir(base)
    pd = read_json(cache / "playset_config.json")
    if not isinstance(pd, dict):
        raise RuntimeError(t(ctx.lang, "playset_config.json assente o non leggibile"))
    _, _, schema = _extract_playsets(pd)
    if not schema:
        raise RuntimeError(t(ctx.lang, "Schema playset_config.json non riconosciuto"))
    try:
        pd_text = (cache / "playset_config.json").read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise RuntimeError(t(ctx.lang, "playset_config.json assente o non leggibile"))
    idx = _cache_index(cache)
    legacy_idx = _mod_index(read_json(cache / "mod_directory.json") or {})
    sub = _folder_entries(cache, idx, legacy_idx)
    by_key = {}
    for s in sub:
        by_key.setdefault((s["source"], s["id"]), []).append(s)
    removed, freed = [], 0
    for (source, mid), versions in by_key.items():
        if len(versions) < 2:
            continue
        root = cache / source
        info = idx.get(mid) or {}
        versions.sort(key=lambda s: _ver_key(s["version"]), reverse=True)
        if source == "pdx_mods":
            if not info:
                continue  # senza metadati non sappiamo quale versione usa il gioco
            keep = {str(info.get(k) or "") for k in ("version", "userModVersion", "latestVersion")} - {""}
            if not keep:
                continue
            for old in versions:
                if not old["version"] or old["version"] in keep:
                    continue
                if f"{mid}_{old['version']}" in pd_text:
                    continue
                safe_rmtree(root / old["folder"], root)
                removed.append(old["folder"])
                freed += old["size"]
        else:
            # Legacy mods_subscribed (demo): tieni la versione piu recente.
            for old in versions[1:]:
                if old["version"] and old["version"] in pd_text:
                    continue
                safe_rmtree(root / old["folder"], root)
                removed.append(old["folder"])
                freed += old["size"]
    log_event("paradox", f"Pulizia cache Paradox: {len(removed)} vecchie versioni, {human_size(freed)} liberati")
    return {"removed": removed, "freed": freed, "freed_h": human_size(freed)}


LOCAL_ROOTS = ("pdx_mods", "mods_subscribed", "pdx_mods_HOLD_ALL", "pdx_mods_SOSPESI", "pdx_mods_HOLD_B")
_VER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _local_version_dirs(cache, mod_id):
    out = []
    pat = re.compile(rf"^{re.escape(str(mod_id))}_(.+)$")
    for root_name in LOCAL_ROOTS:
        root = cache / root_name
        if not root.is_dir():
            continue
        try:
            children = sorted(root.iterdir())
        except OSError:
            continue
        for p in children:
            if not p.is_dir():
                continue
            m = pat.match(p.name)
            if m:
                out.append({"root": root_name, "folder": p.name, "path": p, "version": m.group(1)})
    return out


def _mod_versions(cache, idx, mod_id, records_map=None):
    mod_id = str(mod_id)
    info = idx.get(mod_id) or {}
    records_map = records_map if records_map is not None else _all_cache_records(cache)
    installed = _installed_version(cache, idx, mod_id)
    latest = str(info.get("latestVersion") or "")
    if not latest:
        latest = max((str(r.get("latestVersion") or r.get("version") or "") for r in records_map.get(mod_id, [])),
                     key=_ver_key, default="")
    versions = {}
    for r in records_map.get(mod_id, []):
        v = str(r.get("version") or "")
        if not v:
            continue
        cur = versions.get(v, {})
        changelog = r.get("changelog")
        versions[v] = {
            **cur,
            "version": v,
            "userModVersion": str(r.get("userModVersion") or cur.get("userModVersion") or ""),
            "date": str(r.get("latestUpdate") or r.get("timestamp") or cur.get("date") or ""),
            "size": int(r.get("size") or cur.get("size") or 0),
            "requiredGameVersion": str(r.get("requiredGameVersion") or cur.get("requiredGameVersion") or ""),
            "dependencies": r.get("dependencies") if isinstance(r.get("dependencies"), list) else cur.get("dependencies", []),
            "changelog": changelog if changelog not in (None, "") else cur.get("changelog", []),
        }
    local_dirs = _local_version_dirs(cache, mod_id)
    by_ver = {}
    for d in local_dirs:
        by_ver.setdefault(d["version"], []).append(d)
        if d["version"] not in versions:
            versions[d["version"]] = {
                "version": d["version"], "userModVersion": "", "date": "",
                "size": _stats(d["path"])[0], "requiredGameVersion": "",
                "dependencies": [], "changelog": [],
            }
    out = []
    for v, rec in sorted(versions.items(), key=lambda kv: _ver_key(kv[0]), reverse=True):
        dirs = by_ver.get(v, [])
        sources = sorted({d["root"] for d in dirs}, key=lambda x: LOCAL_ROOTS.index(x) if x in LOCAL_ROOTS else 99)
        out.append({
            **rec,
            "latest": bool(latest and v == latest),
            "installed": bool(v == installed),
            "current": bool(v == installed),
            "local": sources,
            "sources": [{"root": d["root"], "folder": d["folder"]} for d in dirs],
            "available": bool(dirs),
        })
    return {"mod_id": mod_id, "installed_version": installed, "latest_version": latest,
            "versions": out}


def get_mod_versions(ctx, mod_id):
    mid = str(mod_id or "").strip()
    if not mid.isdigit():
        raise RuntimeError(t(ctx.lang, "ID mod non valido"))
    base = locate(steam_detect(ctx))
    if base is None or not cache_dir(base).is_dir():
        raise RuntimeError(t(ctx.lang, "Cache Paradox non inizializzata: avvia il gioco e apri Paradox Mods almeno una volta."))
    cache = cache_dir(base)
    idx = _cache_index(cache)
    records = _all_cache_records(cache)
    pd = read_json(cache / "playset_config.json") or {}
    playsets, active, _ = _extract_playsets(pd)
    in_active = any(str(m["id"]) == mid for ps in playsets if str(ps["id"]) == str(active) for m in ps["mods"])
    if mid not in idx and mid not in records and not in_active and not _local_version_dirs(cache, mid):
        raise RuntimeError(t(ctx.lang, "Mod non trovata nella cache Paradox"))
    res = _mod_versions(cache, idx, mid, records)
    rec = idx.get(mid) or next(iter(records.get(mid, [])), {}) or {}
    res["name"] = str(rec.get("displayName") or f"Mod {mid}")
    res["author"] = str(rec.get("author") or "")
    return res


def steam_detect(ctx):
    from . import steam
    return steam.detect(ctx)


def _game_running():
    proc = Path("/proc")
    if not proc.is_dir():
        return False
    for p in proc.iterdir():
        if not p.name.isdigit():
            continue
        try:
            raw = (p / "cmdline").read_bytes().lower()
        except OSError:
            continue
        if b"cities2.exe" in raw:
            return True
    return False


def install_local_version(ctx, mod_id, version):
    mid = str(mod_id or "").strip()
    ver = str(version or "").strip()
    if not mid.isdigit():
        raise RuntimeError(t(ctx.lang, "ID mod non valido"))
    if not _VER_RE.match(ver) or ".." in ver:
        raise RuntimeError(t(ctx.lang, "Versione non valida"))
    if _game_running():
        raise RuntimeError(t(ctx.lang, "Chiudi Cities: Skylines II prima di cambiare versione"))
    base = locate(steam_detect(ctx))
    if base is None or not cache_dir(base).is_dir():
        raise RuntimeError(t(ctx.lang, "Cache Paradox non inizializzata: avvia il gioco e apri Paradox Mods almeno una volta."))
    cache = cache_dir(base)
    idx = _cache_index(cache)
    records = _all_cache_records(cache)
    installed = _installed_version(cache, idx, mid)
    local_dirs = _local_version_dirs(cache, mid)
    if mid not in idx and mid not in records and not local_dirs:
        raise RuntimeError(t(ctx.lang, "Mod non trovata nella cache Paradox"))
    if ver == installed:
        raise RuntimeError(t(ctx.lang, "Questa versione è già quella installata"))
    choices = [d for d in local_dirs if d["version"] == ver]
    if not choices:
        raise RuntimeError(t(ctx.lang, "Versione non disponibile in locale: scaricala prima dal launcher Paradox"))
    src = choices[0]["path"]
    size = _stats(src)[0]
    try:
        free = shutil.disk_usage(cache).free
    except OSError:
        free = 0
    if free < size + 16 * 1024 * 1024:
        raise RuntimeError(t(ctx.lang, "Spazio su disco insufficiente per il ripristino"))
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    pdx_root = cache / "pdx_mods"
    pdx_root.mkdir(parents=True, exist_ok=True)
    staging = cache / f".skyline-staging-{stamp}"
    backup_dir = cache / ".skyline-backups" / stamp
    dest = pdx_root / f"{mid}_{ver}"
    moved = []
    try:
        shutil.copytree(src, staging)
        backup_dir.mkdir(parents=True, exist_ok=True)
        existing = [p for p in pdx_root.iterdir()
                    if p.is_dir() and re.match(rf"^{re.escape(mid)}_.+$", p.name)]
        try:
            for old in existing:
                shutil.move(str(old), str(backup_dir / old.name))
                moved.append(old.name)
            try:
                shutil.move(str(staging), str(dest))
            except Exception:
                if dest.exists():
                    safe_rmtree(dest, pdx_root)
                raise
        except Exception:
            for name in reversed(moved):
                b = backup_dir / name
                if b.exists():
                    try:
                        shutil.move(str(b), str(pdx_root / name))
                    except OSError:
                        pass
            if staging.exists():
                safe_rmtree(staging, cache)
            raise
    except Exception:
        if staging.exists():
            safe_rmtree(staging, cache)
        raise
    log_event("paradox", f"Mod Paradox {mid} ripristinata alla versione {ver} (backup in {backup_dir})")
    return {"installed_version": ver, "previous_version": installed,
            "backup_path": str(backup_dir), "restart_required": True}
