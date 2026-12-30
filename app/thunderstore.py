"""Catalogo Thunderstore (community cities-skylines-ii) + installazione mod con
risoluzione delle dipendenze. Cache su disco con TTL e snapshot offline di fallback."""
import io
import shutil
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

from . import bepinex, profiles
from .i18n import t
from .util import (download, human_size, log_event, read_json, safe_extract_zip,
                   safe_rmtree, write_json)

CATALOG_URL = "https://thunderstore.io/c/cities-skylines-ii/api/v1/package/"
TTL = 600  # secondi
MAX_VERSIONS = 40
SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "catalog_snapshot.json"
_MEM = {"packages": None, "meta": None}


# Mod manager per Windows: inutili su Linux (Skyline fa già quel lavoro)
EXCLUDE = {"ebkr-r2modman", "Kesomannen-GaleModManager"}


def _normalize(pkgs):
    out = []
    for p in pkgs:
        versions = p.get("versions") or []
        if not versions or p.get("is_deprecated") or p["full_name"] in EXCLUDE:
            continue
        latest = versions[0]
        out.append({
            "full_name": p["full_name"],
            "name": p["name"],
            "owner": p["owner"],
            "description": latest.get("description") or "",
            "icon": p.get("icon") or latest.get("icon") or "",
            "categories": p.get("categories") or [],
            "rating": p.get("rating_score", 0),
            "downloads": sum(v.get("downloads", 0) for v in versions),
            "website_url": p.get("website_url", ""),
            "is_nsfw": p.get("has_nsfw_content", False),
            "latest": {
                "version": latest["version_number"],
                "url": latest["download_url"],
                "size": latest.get("file_size", 0),
                "date": latest.get("date_created", ""),
                "deps": latest.get("dependencies", []),
            },
            "versions": [{"version": v["version_number"], "url": v["download_url"],
                          "size": v.get("file_size", 0), "date": v.get("date_created", ""),
                          "deps": v.get("dependencies", [])} for v in versions[:MAX_VERSIONS]],
        })
    out.sort(key=lambda x: -x["downloads"])
    return out


def catalog(ctx, force=False):
    """Ritorna (packages, meta). Ordine: memoria → cache disco fresca → rete → cache stale → snapshot."""
    cache_file = ctx.cache_dir / "catalog.json"
    if not force and _MEM["packages"] and time.time() - _MEM["meta"]["fetched_at"] < TTL:
        return _MEM["packages"], _MEM["meta"]
    disk = read_json(cache_file)
    if not force and disk and time.time() - disk.get("fetched_at", 0) < TTL:
        _MEM.update(packages=disk["packages"], meta=disk)
        return disk["packages"], disk
    try:
        import json
        raw = json.loads(download(CATALOG_URL, timeout=45))
        pkgs = _normalize(raw)
        meta = {"fetched_at": time.time(), "source": "live", "count": len(pkgs)}
        write_json(cache_file, {"packages": pkgs, **meta})
        _MEM.update(packages=pkgs, meta=meta)
        log_event("catalog", f"Catalogo Thunderstore aggiornato: {len(pkgs)} pacchetti")
        return pkgs, meta
    except Exception as e:
        if disk:
            meta = {**disk, "source": "cache (offline)"}
            _MEM.update(packages=disk["packages"], meta=meta)
            return disk["packages"], meta
        snap = read_json(SNAPSHOT)
        if snap:
            meta = {"fetched_at": snap.get("fetched_at", 0), "source": "snapshot incluso",
                    "count": len(snap["packages"])}
            _MEM.update(packages=snap["packages"], meta=meta)
            return snap["packages"], meta
        raise RuntimeError(t(ctx.lang, "Catalogo non disponibile: {error}", error=e))


def get_pkg(pkgs, full_name):
    return next((p for p in pkgs if p["full_name"] == full_name), None)


def latest_map(ctx):
    try:
        pkgs, _ = catalog(ctx)
        return {p["full_name"]: p["latest"]["version"] for p in pkgs}
    except Exception:
        return {}


def _resolve(pkgs, full_name, version=None):
    """Closure delle dipendenze, ordinata: prima le dipendenze, poi il pacchetto."""
    order, seen = [], set()

    def visit(fn, ver=None):
        if fn in seen:
            return
        seen.add(fn)
        p = get_pkg(pkgs, fn)
        if p is None:
            log_event("warn", f"Dipendenza non trovata nel catalogo: {fn}")
            return
        v = next((v for v in p["versions"] if v["version"] == ver), None) if ver else None
        v = v or p["latest"]
        for dep in v["deps"]:
            parts = dep.rsplit("-", 1)
            if len(parts) == 2:
                visit(parts[0], parts[1])
        order.append((p, v))

    visit(full_name, version)
    return order


def _staging_replace(plugins_root, dest, data):
    """Estrae in una directory temporanea e sostituisce `dest` solo a estrazione riuscita."""
    plugins_root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".skyline-staging-", dir=plugins_root))
    old = None
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            n = safe_extract_zip(zf, staging)
        if dest.exists():
            old = plugins_root / f".skyline-old-{uuid.uuid4().hex}"
            shutil.move(str(dest), str(old))
        try:
            shutil.move(str(staging), str(dest))
        except Exception:
            if old and old.exists() and not dest.exists():
                shutil.move(str(old), str(dest))
            raise
        if old and old.exists():
            safe_rmtree(old, plugins_root)
        return n
    finally:
        if staging.exists():
            safe_rmtree(staging, plugins_root)


def install(ctx, profile_slug, full_name, version=None):
    """Installa una mod (e dipendenze) nel profilo, anche una versione precedente."""
    from . import steam as steam_mod
    pkgs, _ = catalog(ctx)
    pkg = get_pkg(pkgs, full_name)
    if pkg is None:
        raise RuntimeError(t(ctx.lang, "Pacchetto non trovato: {name}", name=full_name))
    if version is not None and version != pkg["latest"]["version"] and not any(
            v["version"] == version for v in pkg["versions"]):
        raise RuntimeError(t(ctx.lang, "Versione non trovata: {version}", version=version))
    d = steam_mod.detect(ctx)
    mods = profiles.load_mods(ctx, profile_slug)
    before = dict(mods.get(full_name) or {})
    report = {"installed": [], "skipped": [], "bepinex": None, "warnings": [],
              "previous_version": before.get("version"), "changed": False}
    plugins_root = profiles.profile_dir(ctx, profile_slug) / "plugins"
    for p, v in _resolve(pkgs, full_name, version):
        fn = p["full_name"]
        if p["owner"] == "BepInEx" and p["name"] == "BepInExPack":
            if d["game_exists"]:
                ver, did = bepinex.ensure(ctx, d)
                report["bepinex"] = ver
                if did:
                    report["installed"].append(f"BepInEx {ver} (nel gioco)")
            else:
                report["warnings"].append("BepInExPack richiesto ma gioco non trovato: installa BepInEx dalla Diagnostica")
            continue
        if not profiles.valid_mod_dir(fn):
            raise RuntimeError(t(ctx.lang, "Pacchetto non valido: {name}", name=fn))
        existing = mods.get(fn)
        if existing and existing["version"] == v["version"]:
            report["skipped"].append(f"{fn} {v['version']} (già presente)")
            continue
        dest = plugins_root / fn
        data = download(v["url"], timeout=180)
        n = _staging_replace(plugins_root, dest, data)
        meta = dict(existing or {})
        meta.update({
            "full_name": fn, "name": p["name"], "owner": p["owner"],
            "version": v["version"], "enabled": (existing or {}).get("enabled", True),
            "description": p["description"], "icon": p["icon"],
            "deps": v["deps"], "size": v["size"], "files": n,
            "installed_at": (existing or {}).get("installed_at") or time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "thunderstore",
        })
        mods[fn] = meta
        report["installed"].append(f"{fn} {v['version']} ({human_size(v['size'])})")
        log_event("install", f"Installata {fn} {v['version']} nel profilo '{profile_slug}'")
    profiles.save_mods(ctx, profile_slug, mods)
    after = mods.get(full_name)
    report["version"] = after.get("version") if after else None
    report["changed"] = bool(before and after and before.get("version") != after.get("version"))
    profiles.maybe_auto_apply(ctx)
    return report


def remove(ctx, profile_slug, full_name):
    mods = profiles.load_mods(ctx, profile_slug)
    if full_name not in mods:
        raise RuntimeError(t(ctx.lang, "Mod non presente nel profilo"))
    dependents = [fn for fn, m in mods.items()
                  if fn != full_name and any(dep.rsplit("-", 1)[0] == full_name for dep in m.get("deps", []))]
    dest = profiles.profile_dir(ctx, profile_slug) / "plugins" / full_name
    if dest.exists():
        safe_rmtree(dest, profiles.profile_dir(ctx, profile_slug) / "plugins")
    del mods[full_name]
    profiles.save_mods(ctx, profile_slug, mods)
    profiles.maybe_auto_apply(ctx)
    log_event("uninstall", f"Rimossa {full_name} dal profilo '{profile_slug}'")
    return {"removed": full_name, "dependents_warning": dependents}


def update(ctx, profile_slug, full_name):
    mods = profiles.load_mods(ctx, profile_slug)
    if full_name not in mods:
        raise RuntimeError(t(ctx.lang, "Mod non presente nel profilo"))
    return install(ctx, profile_slug, full_name)


def set_enabled(ctx, profile_slug, full_name, enabled):
    mods = profiles.load_mods(ctx, profile_slug)
    if full_name not in mods:
        raise RuntimeError(t(ctx.lang, "Mod non presente nel profilo"))
    mods[full_name]["enabled"] = bool(enabled)
    profiles.save_mods(ctx, profile_slug, mods)
    profiles.maybe_auto_apply(ctx)
    log_event("toggle", f"{full_name} {'attivata' if enabled else 'disattivata'} ({profile_slug})")
    return {"full_name": full_name, "enabled": bool(enabled)}
