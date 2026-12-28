"""Profili in stile Skyve: ogni profilo ha il suo set di mod; l'applicazione
sincronizza BepInEx/plugins del gioco tracciando SOLO le cartelle gestite da noi
(manifest .skyline-managed.json): le mod manuali dell'utente non vengono mai toccate."""
import re
import shutil
import time
from pathlib import Path

from .i18n import t
from .util import (log_event, read_json, safe_rmtree, slugify, write_json)

MANAGED = ".skyline-managed.json"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def valid_slug(slug):
    return isinstance(slug, str) and bool(SLUG_RE.match(slug))


def profile_dir(ctx, slug):
    if not valid_slug(slug):
        raise RuntimeError(t(ctx.lang, "Nome profilo non valido"))
    return ctx.profiles_dir / slug


def valid_mod_dir(name):
    return isinstance(name, str) and bool(name) and name not in (".", "..") and "/" not in name and "\\" not in name


def list_profiles(ctx):
    out = []
    for p in sorted(ctx.profiles_dir.iterdir()):
        if not p.is_dir():
            continue
        meta = read_json(p / "meta.json", {}) or {}
        mods = read_json(p / "mods.json", {}) or {}
        out.append({
            "slug": p.name,
            "name": meta.get("name", p.name),
            "created": meta.get("created", ""),
            "mod_count": len(mods),
            "enabled_count": sum(1 for m in mods.values() if m.get("enabled", True)),
            "active": p.name == ctx.active_profile,
        })
    return out


def ensure_default(ctx):
    if not any(p["slug"] == "default" for p in list_profiles(ctx)):
        create(ctx, "Vanilla+", slug="default")
    if ctx.active_profile not in [p["slug"] for p in list_profiles(ctx)]:
        ctx.config["active_profile"] = "default"
        ctx.save()


def create(ctx, name, slug=None):
    slug = slug or slugify(name)
    base = slug
    i = 2
    while profile_dir(ctx, slug).exists():
        slug = f"{base}-{i}"
        i += 1
    p = profile_dir(ctx, slug)
    (p / "plugins").mkdir(parents=True, exist_ok=True)
    write_json(p / "meta.json", {"name": name, "created": time.strftime("%Y-%m-%d %H:%M:%S")})
    write_json(p / "mods.json", {})
    log_event("profile", f"Creato profilo '{name}'")
    return slug


def delete(ctx, slug):
    if slug == "default":
        raise RuntimeError(t(ctx.lang, "Il profilo predefinito non può essere eliminato"))
    if slug == ctx.active_profile:
        raise RuntimeError(t(ctx.lang, "Non puoi eliminare il profilo attivo: attivane un altro prima"))
    target = profile_dir(ctx, slug)
    if not target.exists():
        raise RuntimeError(t(ctx.lang, "Profilo inesistente"))
    safe_rmtree(target, ctx.profiles_dir)
    log_event("profile", f"Eliminato profilo '{slug}'")


def duplicate(ctx, slug, new_name):
    src = profile_dir(ctx, slug)
    if not src.exists():
        raise RuntimeError(t(ctx.lang, "Profilo sorgente inesistente"))
    new_slug = create(ctx, new_name)
    dst = profile_dir(ctx, new_slug)
    shutil.copytree(src / "plugins", dst / "plugins", dirs_exist_ok=True)
    shutil.copy2(src / "mods.json", dst / "mods.json")
    log_event("profile", f"Duplicato '{slug}' → '{new_name}'")
    return new_slug


def activate(ctx, slug):
    if not profile_dir(ctx, slug).exists():
        raise RuntimeError(t(ctx.lang, "Profilo inesistente"))
    ctx.config["active_profile"] = slug
    ctx.save()
    log_event("profile", f"Attivato profilo '{slug}'")
    return maybe_auto_apply(ctx)


def load_mods(ctx, slug):
    return read_json(profile_dir(ctx, slug) / "mods.json", {}) or {}


def save_mods(ctx, slug, mods):
    write_json(profile_dir(ctx, slug) / "mods.json", mods)


def apply(ctx):
    """Copia le mod attive del profilo in BepInEx/plugins del gioco (hardlink quando possibile)."""
    from . import steam as steam_mod
    d = steam_mod.detect(ctx)
    if not d["game_exists"]:
        raise RuntimeError(t(ctx.lang, "Gioco non trovato: impossibile applicare il profilo"))
    plugins = Path(d["game_path"]) / "BepInEx" / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    marker = read_json(plugins / MANAGED, {}) or {}
    for old in marker.get("dirs", []):
        target = plugins / old
        if target.exists() and (plugins.resolve() in target.resolve().parents):
            shutil.rmtree(target)
    mods = load_mods(ctx, ctx.active_profile)
    applied = []
    for fn, m in mods.items():
        if not m.get("enabled", True) or not valid_mod_dir(fn):
            continue
        src = profile_dir(ctx, ctx.active_profile) / "plugins" / fn
        if not src.is_dir():
            continue
        dst = plugins / fn
        if plugins.resolve() not in dst.resolve().parents:
            continue
        shutil.copytree(src, dst, dirs_exist_ok=True)
        applied.append(fn)
    write_json(plugins / MANAGED, {
        "profile": ctx.active_profile, "dirs": applied,
        "applied_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    log_event("apply", f"Profilo '{ctx.active_profile}' applicato al gioco: {len(applied)} mod")
    return {"applied": applied, "profile": ctx.active_profile}


def sync_state(ctx, d=None):
    from . import steam as steam_mod
    d = d or steam_mod.detect(ctx)
    if not d["game_exists"]:
        return {"in_sync": False, "reason": t(ctx.lang, "gioco non trovato"), "managed": [], "expected": []}
    plugins = Path(d["game_path"]) / "BepInEx" / "plugins"
    marker = read_json(plugins / MANAGED, {}) or {}
    mods = load_mods(ctx, ctx.active_profile)
    expected = sorted(fn for fn, m in mods.items() if m.get("enabled", True) and valid_mod_dir(fn))
    managed = sorted(marker.get("dirs", []))
    ok = marker.get("profile") == ctx.active_profile and managed == expected
    return {"in_sync": ok, "profile_applied": marker.get("profile"),
            "applied_at": marker.get("applied_at"), "managed": managed, "expected": expected}


def maybe_auto_apply(ctx):
    if ctx.config.get("auto_apply", True):
        try:
            return apply(ctx)
        except Exception as e:
            log_event("warn", f"Auto-apply non riuscito: {e}")
            return {"error": str(e)}
    return None
