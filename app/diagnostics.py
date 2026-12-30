"""Read-only compatibility checks. Unknown configuration is never reported as missing."""
import os
import re
import shutil
from collections import Counter
from pathlib import Path
from . import bepinex, cs2logs, launch_options, paradox, profiles, steam, vdf
from .i18n import t
from .util import backup_file, human_size, log_event

WINHTTP_SNIPPET = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'


def _default_fix_path(d, lang="it"):
    """Dove scrivere il fix se nessun file sorgente è stato selezionato:
    localconfig.vdf dell'account più recente, altrimenti config.vdf."""
    from pathlib import Path as _P
    root = _P(d["steam_root"]) if d.get("steam_root") else None
    if root:
        accts = d.get("steam_accounts") or []
        pick = next((a for a in accts if a["most_recent"]), accts[0] if accts else None)
        if pick:
            return root / "userdata" / str(pick["id"]) / "config" / "localconfig.vdf"
        return root / "config" / "config.vdf"
    raise RuntimeError(t(lang, "Radice Steam non rilevata: impostala nelle Impostazioni"))


NOTES = [
    {"title": "Proton e override", "body": "Per le mod BepInEx 5 sotto Proton serve winhttp=n,b prima di %command%. Un override nel registro del prefisso può essere valido, ma non viene dedotto dai soli file di gioco."},
    {"title": "File ≠ caricamento", "body": "BepInEx installato indica che i file sono presenti. Avvia il gioco e controlla il log per confermare il caricamento effettivo."},
    {"title": "Configurazione Steam", "body": "Skyline legge tutti i userdata/<account>/config/localconfig.vdf e i blocchi apps in config.vdf. Se più account hanno valori diversi, seleziona quello corretto nelle Impostazioni."},
    {"title": "Modifiche sicure", "body": "Il fix automatico è disponibile solo con Steam completamente chiuso. Dopo la scrittura, Skyline rilegge il file e verifica che le altre impostazioni non siano cambiate."},
    {"title": "Dopo le patch", "body": "Aggiorna le mod e controlla BepInEx/LogOutput.log. Questo strumento verifica la configurazione, non garantisce la compatibilità fra tutte le mod."},
    {"title": "Paradox Mods", "body": "I playset cloud e le mod scaricate localmente sono cose diverse: 0 B nella cache non significa che il tuo account non abbia playset. I file Paradox non verificati non vengono modificati automaticamente."},
]

WINHTTP_TITLES = {
    "missing": "Override winhttp mancante",
    "disabled": "Override winhttp disattivato",
    "invalid": "Override winhttp non valido",
}


def _reason(lang, a):
    """Translate the fixed Italian reason produced by launch_options.analyze."""
    r = a.get("reason") or ""
    prefix = "Modalità winhttp insufficienti: "
    if r.startswith(prefix):
        return t(lang, "Modalità winhttp insufficienti: {item}", item=r[len(prefix):])
    return t(lang, r)


def _runtime_detail(lang, b):
    rd = b["runtime_detail"]
    prefix = "Errori nel log: "
    if rd.startswith(prefix):
        return t(lang, "Errori nel log: {line}", line=rd[len(prefix):])
    return t(lang, rd)


def _req_matches(req, version):
    """Confronta requiredGameVersion (1.7.*, 1.6.*, 1.*, *.*.*) con la versione gioco."""
    req = str(req or "").strip()
    if not req:
        return True
    gtoks = []
    for part in str(version or "").split("."):
        m = re.match(r"\d+", part)
        gtoks.append(m.group(0) if m else "")
    for i, tok in enumerate(req.split(".")):
        if tok in ("", "*"):
            continue
        if tok.endswith("*"):
            prefix = tok.rstrip("*")
            if not prefix:
                continue
            if i >= len(gtoks) or not gtoks[i].startswith(prefix):
                return False
        else:
            m = re.match(r"\d+", tok)
            if not m:
                return False
            if i >= len(gtoks) or gtoks[i] != m.group(0):
                return False
    return True


def _dll_version(path):
    try:
        with open(path, "rb") as f:
            raw = f.read(4 * 1024 * 1024)
    except OSError:
        return ""
    # il version resource PE è UTF-16: ha priorità sulle stringhe ASCII sparse nel binario
    for found in (re.findall(r"(\d+\.\d+\.\d+\.\d+)", raw.decode("utf-16le", errors="ignore")),
                  [x.decode("ascii", "ignore") for x in re.findall(rb"(\d+\.\d+\.\d+\.\d+)", raw)]):
        if found:
            counts = Counter(found)
            return max(counts.items(), key=lambda kv: (kv[1], tuple(int(x) for x in kv[0].split("."))))[0]
    return ""


def _harmony_scan(ctx, d, b):
    """(version -> [mod labels]) per Paradox (pdx_mods) e profilo Thunderstore attivo."""
    found = {}
    base = paradox.locate(d)
    if base is not None:
        cache = paradox.cache_dir(base)
        idx = paradox._cache_index(cache) if (cache / "pdx_mods_cache.json").is_file() else {}
        root = cache / "pdx_mods"
        if root.is_dir():
            for folder in sorted(root.iterdir()):
                if not folder.is_dir():
                    continue
                mid = folder.name.split("_", 1)[0]
                label = str((idx.get(mid) or {}).get("displayName") or folder.name)
                for dll in list(folder.glob("0Harmony.dll")) + list(folder.glob("*/0Harmony.dll")):
                    ver = _dll_version(dll)
                    if ver:
                        found.setdefault(ver, set()).add(label)
    try:
        plugins = profiles.profile_dir(ctx, ctx.active_profile) / "plugins"
    except Exception:
        plugins = None
    if plugins and plugins.is_dir():
        for folder in sorted(plugins.iterdir()):
            if not folder.is_dir() or folder.name.startswith(".skyline-"):
                continue
            for dll in list(folder.glob("0Harmony.dll")) + list(folder.glob("*/0Harmony.dll")):
                ver = _dll_version(dll)
                if ver:
                    found.setdefault(ver, set()).add(folder.name)
    return found


def run(ctx, d=None, b=None, refresh=False):
    L = ctx.lang
    d = d or steam.detect(ctx)
    b = b or bepinex.status(d.get("game_path"))
    checks = []

    def add(cid, title, status, detail, fix=None, copy=None, sources=None):
        checks.append({"id": cid, "title": title, "status": status, "detail": detail,
                       "fix": fix, "copy": copy, "sources": sources or []})

    add("steam", t(L, "Steam rilevato") if d["steam_root"] else t(L, "Steam non trovato"),
        "ok" if d["steam_root"] else "error",
        d["steam_root"] or t(L, "Installa Steam o imposta la radice nelle Impostazioni."))
    if d["found"] and d["game_exists"]:
        add("game", t(L, "Cities: Skylines II installato"), "ok", d["game_path"])
    elif d["game_exists"]:
        add("game", t(L, "Gioco con percorso manuale"), "info", d["game_path"])
    else:
        add("game", t(L, "Gioco non individuato"), "error",
            t(L, "Installa CS2 o imposta la cartella corretta nelle Impostazioni."))
    add("prefix", t(L, "Prefisso Proton presente") if d["prefix_exists"] else t(L, "Prefisso non inizializzato"),
        "ok" if d["prefix_exists"] else "warn",
        d["prefix_path"] or t(L, "Avvia il gioco una volta con Proton."))
    add("proton", t(L, "Versione Proton") if d["proton_name"] else t(L, "Versione Proton non rilevata"),
        "ok" if d["proton_name"] else "info",
        d["proton_name"] or t(L, "Non dedotta: controlla Steam → Proprietà → Compatibilità. Non implica che sia il primo avvio."))
    if b["installed"]:
        bad_arch = b["architecture"] not in (None, "x64")
        detail = t(L, "Versione {version} ({source}) · winhttp {winhttp}. Non certifica il caricamento in gioco.",
                   version=b["version"] or t(L, "non identificata"),
                   source=t(L, b["version_source"]),
                   winhttp=b["architecture"] or t(L, "formato non verificato"))
        add("bepinex", t(L, "BepInEx: file installati"), "error" if bad_arch else "ok", detail,
            fix={"id": "install_bepinex", "label": t(L, "Reinstalla x64")} if bad_arch else None)
    elif d["game_exists"]:
        add("bepinex", t(L, "BepInEx non installato"), "error",
            t(L, "Installa BepInEx 5 win_x64 dalla release ufficiale."),
            fix={"id": "install_bepinex", "label": t(L, "Installa BepInEx")})
    else:
        add("bepinex", t(L, "BepInEx: in attesa del gioco"), "warn",
            t(L, "Prima individua la cartella del gioco."))
    a = d["launch_analysis"]
    sel_id, sel_path = d.get("steam_account_id"), d.get("localconfig_path")
    src_rows = []
    for s in d["launch_sources"]:
        sa = s["analysis"]
        src_rows.append({
            "account_name": s["account_name"], "account_id": s["account_id"],
            "path": s["path"], "most_recent": s["most_recent"],
            "global": s["account_id"] is None,
            "selected": s["path"] == sel_path and s["account_id"] == sel_id,
            "options": s["options"],
            "status": ("unreadable" if s["error"] else "no_block") if sa is None else sa.get("status"),
            "error": s["error"],
            "inherited": bool(d.get("launch_inherited") and s["account_id"] is None
                              and sel_id is not None),
        })
    sel_label = next((r["account_name"] for r in src_rows if r["selected"]), None)
    who = (" · " + t(L, "Account usato: {name}", name=sel_label)) if sel_label else ""
    if d.get("launch_inherited") and sel_label:
        who += " (" + t(L, "senza blocco proprio: valore ereditato da config.vdf") + ")"
    if a["status"] == "configured":
        add("winhttp", t(L, "Override DLL winhttp configurato"), "ok",
            _reason(L, a) + " · " + t(L, "Letto dalla configurazione Steam.") + who,
            copy=d["launch_options"], sources=src_rows)
    elif a["status"] == "unknown":
        add("winhttp", t(L, "Override winhttp: scelta account necessaria"), "warn",
            t(L, "{reason}. Quando più account hanno valori diversi, Steam usa quello dell'account attivo: selezionalo nelle Impostazioni e riesegui i controlli.",
              reason=_reason(L, a)),
            copy=WINHTTP_SNIPPET, sources=src_rows)
    else:
        detail = t(L, "{reason}. Il fix preserva le altre opzioni e aggiunge solo l'override necessario.{who}",
                   reason=_reason(L, a), who=who)
        add("winhttp", t(L, WINHTTP_TITLES.get(a["status"], "Override winhttp da correggere")),
            "error", detail,
            fix={"id": "set_winhttp", "label": t(L, "Configura automaticamente")} if d["localconfig_path"] or d.get("steam_accounts") else None,
            copy=launch_options.merge_override(d["launch_options"] or ""), sources=src_rows)
    if b["installed"]:
        if b["doorstop_enabled"] is False:
            add("doorstop", t(L, "Doorstop disattivato"), "warn",
                t(L, "doorstop_config.ini ha enabled=false: impostalo su true per caricare BepInEx."))
        elif b["doorstop_target_ok"] is False or not b["doorstop"]:
            add("doorstop", t(L, "Configurazione Doorstop incompleta"), "warn",
                t(L, "File o assembly di destinazione mancante."),
                fix={"id": "install_bepinex", "label": t(L, "Ripristina BepInEx")})
        else:
            add("doorstop", t(L, "Configurazione Doorstop presente"), "ok",
                t(L, "File e assembly presenti; caricamento da verificare nel log."))
        add("runtime", t(L, "Caricamento BepInEx nel log"),
            "info" if b["runtime"] in ("unknown", "loaded") else "warn", _runtime_detail(L, b))
    if d["game_exists"]:
        sync = profiles.sync_state(ctx, d)
        add("sync", t(L, "Profilo applicato al gioco") if sync["in_sync"] else t(L, "Profilo non sincronizzato"),
            "ok" if sync["in_sync"] else "warn",
            sync.get("reason") or t(L, "Profilo {profile} · {count} mod · verifica di file e contenuto",
                                    profile=ctx.active_profile, count=len(sync["managed"])),
            fix=None if sync["in_sync"] else {"id": "reapply_profile", "label": t(L, "Applica adesso")})
    pdx = paradox.overview(ctx, d)
    add("paradox", t(L, "Cache Paradox Mods presente") if pdx["present"] else t(L, "Cache Paradox non inizializzata"),
        "ok" if pdx["present"] else "info",
        t(L, "{playsets} playset leggibili · {size} scaricati localmente · {path}",
          playsets=len(pdx.get("playsets", [])), size=pdx.get("total_size_h", "0 B"),
          path=pdx.get("path", pdx.get("reason", ""))))
    # --- Preflight CS2: log runtime, dump, dipendenze, versione gioco, Harmony ---
    logs = cs2logs.scan(ctx, refresh=refresh, d=d)
    if not logs["available"]:
        add("runtime_logs", t(L, "Log di gioco CS2"), "info",
            t(L, "Cartella dati CS2 non trovata: avvia il gioco almeno una volta."))
    else:
        loops = [f for f in logs["files"] if f.get("error_loop")]
        with_err = [f for f in logs["files"] if f.get("errors")]
        if loops:
            f = max(loops, key=lambda x: x["errors"])
            top = (f.get("top") or [{}])[0]
            add("runtime_logs", t(L, "Loop di errori nei log di gioco"), "error",
                t(L, "{file}: {count} errori, firma ripetuta {reps} volte · {sig}",
                  file=f["name"], count=f["errors"], reps=top.get("count", 0), sig=top.get("signature", "")))
        elif with_err:
            f = max(with_err, key=lambda x: x["errors"])
            add("runtime_logs", t(L, "Errori nei log di gioco"), "warn",
                t(L, "{files} file con errori · più recente: {file} ({count} errori) · {last}",
                  files=len(with_err), file=f["name"], count=f["errors"], last=f.get("latest_error", "")))
        else:
            add("runtime_logs", t(L, "Log di gioco senza errori"), "ok",
                t(L, "{count} file di log controllati (solo coda recente).", count=len(logs["files"])))
    dumps = logs.get("crashes", {}).get("dumps", [])
    if dumps:
        latest = dumps[0]
        add("crash_dumps", t(L, "Dump di crash presenti"), "warn",
            t(L, "{count} dump in crashpad · più recente: {name} ({size}) · un dump può essere dell'error reporter, non è prova certa di crash.",
              count=len(dumps), name=latest["name"], size=human_size(latest["size"])))
    elif logs["available"]:
        add("crash_dumps", t(L, "Nessun dump di crash"), "ok",
            t(L, "Nessun dump Crashpad/Backtrace trovato per CS2."))
    pdx_active = next((ps for ps in pdx.get("playsets", []) if ps.get("active")), None)
    if pdx.get("present") and pdx_active:
        enabled_ids = {str(m["id"]) for m in pdx_active.get("mods", []) if m.get("enabled")}
        missing = []
        for m in pdx_active.get("mods", []):
            if not m.get("enabled"):
                continue
            for dep in m.get("dependencies", []):
                did = str(dep.get("id") or "")
                if not did or dep.get("type", "MOD") != "MOD":
                    continue
                if did not in enabled_ids:
                    missing.append((m.get("name") or m["id"], did, dep.get("name") or did))
        if missing:
            examples = "; ".join(f"{a} → {c} ({b})" for a, b, c in missing[:4])
            add("mod_deps", t(L, "Dipendenze Paradox mancanti o disattivate"), "error",
                t(L, "{count} dipendenze mancanti nel playset attivo: {list}", count=len(missing), list=examples))
        else:
            add("mod_deps", t(L, "Dipendenze Paradox soddisfatte"), "ok",
                t(L, "Tutte le dipendenze delle mod abilitate sono presenti e attive."))
        gv = logs.get("game_version") or ""
        if not gv:
            add("mod_game_version", t(L, "Versione gioco per le mod"), "info",
                t(L, "Versione gioco non rilevata (continue_game.json assente): confronto non eseguito."))
        else:
            base = paradox.locate(d)
            cache = paradox.cache_dir(base) if base else None
            idx = paradox._cache_index(cache) if cache and (cache / "pdx_mods_cache.json").is_file() else {}
            bad = []
            for m in pdx_active.get("mods", []):
                if not m.get("enabled"):
                    continue
                req = str((idx.get(str(m["id"])) or {}).get("requiredGameVersion") or "")
                if req and not _req_matches(req, gv):
                    bad.append(f"{m.get('name') or m['id']} ({req})")
            if bad:
                add("mod_game_version", t(L, "Mod per una versione diversa del gioco"), "warn",
                    t(L, "{count} mod abilitate richiedono una versione diversa da {version}: {list}",
                      count=len(bad), version=gv, list="; ".join(bad[:5])))
            else:
                add("mod_game_version", t(L, "Mod compatibili con la versione del gioco"), "ok",
                    t(L, "Gioco {version}: nessuna mod abilitata richiede una minor diversa.", version=gv))
    else:
        add("mod_deps", t(L, "Dipendenze Paradox"), "info",
            t(L, "Playset Paradox non disponibile: controllo dipendenze non eseguito."))
    try:
        harmony = _harmony_scan(ctx, d, b)
    except Exception:
        harmony = {}
    if len(harmony) > 1:
        detail = " · ".join(f"{ver}: {', '.join(sorted(mods))}" for ver, mods in sorted(harmony.items(), key=lambda kv: tuple(int(x) for x in kv[0].split('.'))))
        add("harmony_versions", t(L, "Versioni Harmony diverse tra le mod"), "warn",
            t(L, "Le mod includono 0Harmony.dll in versioni diverse: {list}", list=detail))
    elif harmony:
        ver, mods = next(iter(harmony.items()))
        core = ""
        if b.get("installed") and b.get("doorstop_enabled") is not False and d.get("game_path"):
            core = str(Path(d["game_path"]) / "BepInEx" / "core" / "0Harmony.dll")
        if core and Path(core).is_file():
            add("harmony_versions", t(L, "BepInEx può sovrascrivere Harmony"), "warn",
                t(L, "Le mod includono Harmony {version} ({mods}) ma BepInEx è attivo con il proprio 0Harmony.dll (HarmonyX): può sovrascrivere la versione delle mod.",
                  version=ver, mods=", ".join(sorted(mods))))
        else:
            add("harmony_versions", t(L, "Harmony coerente tra le mod"), "ok",
                t(L, "Harmony {version} ({mods}); BepInEx non attivo o senza Harmony proprio.", version=ver, mods=", ".join(sorted(mods))))
    else:
        add("harmony_versions", t(L, "Nessuna DLL Harmony nelle mod"), "ok",
            t(L, "Nessun 0Harmony.dll trovato nelle mod installate."))
    has_pt = bool(shutil.which("protontricks"))
    add("protontricks", t(L, "protontricks (facoltativo)"), "ok" if has_pt else "info",
        t(L, "Disponibile") if has_pt else t(L, "Non necessario per il fix tramite Steam."))
    plugins = b.get("plugins_dir")
    if plugins and Path(plugins).is_dir():
        add("perms", t(L, "Cartella plugins scrivibile") if os.access(plugins, os.W_OK) else t(L, "Cartella plugins non scrivibile"),
            "ok" if os.access(plugins, os.W_OK) else "error", plugins)
    try:
        target = d["game_path"] if d["game_exists"] else str(Path.home())
        free = shutil.disk_usage(target).free
        add("disk", t(L, "Spazio su disco"), "ok" if free > 5 * 1024**3 else "warn",
            t(L, "{size} liberi", size=human_size(free)))
    except OSError:
        pass
    notes = [{"title": t(L, n["title"]), "body": t(L, n["body"])} for n in NOTES]
    return {"checks": checks, "notes": notes, "detect": d, "checked_at": steam.now_iso(),
            "summary": {s: sum(c["status"] == s for c in checks) for s in ("ok", "warn", "error", "info")}}


def fix(ctx, fix_id):
    L = ctx.lang
    cs2logs.invalidate()
    d = steam.detect(ctx)
    if fix_id == "install_bepinex":
        if not d["game_exists"]:
            raise RuntimeError(t(L, "Gioco non trovato"))
        ver = bepinex.install(d["game_path"], lang=L)
        result = profiles.maybe_auto_apply(ctx)
        if result and result.get("error"):
            raise RuntimeError(result["error"])
        return {"msg": t(L, "BepInEx {version} installato. Avvia il gioco e verifica il log per confermare il caricamento.", version=ver)}
    if fix_id == "set_winhttp":
        a = d["launch_analysis"]
        if a["valid"]:
            return {"msg": t(L, "Override già configurato: nessuna modifica a Steam."), "changed": False}
        if a["status"] == "unknown":
            raise RuntimeError(t(L, "Valori diversi fra account: seleziona l'account nelle Impostazioni e riprova. Nessun file modificato."))
        if d["steam_running"] and not ctx.demo:
            raise RuntimeError(t(L, "Chiudi completamente Steam e riesegui i controlli. Nessuna modifica effettuata."))
        path = Path(d["localconfig_path"]) if d["localconfig_path"] else _default_fix_path(d, L)
        new_opts = launch_options.merge_override(d["launch_options"])
        if not launch_options.analyze(new_opts)["valid"]:
            raise RuntimeError(t(L, "Opzioni non correggibili automaticamente: conservata la configurazione originale"))
        before = path.read_bytes() if path.exists() else None
        backup = backup_file(path) if path.exists() else None
        try:
            changed = vdf.ensure_launch_options(path, steam.APPID, new_opts)
            _, entries, _ = vdf.read_document(path)
            matches = [e for e in entries if e["path"][-2:] == (steam.APPID, "launchoptions")
                       and e["value_start"] is not None]
            if len(matches) != 1 or not launch_options.analyze(str(matches[0]["value"]))["valid"]:
                raise RuntimeError(t(L, "Rilettura dopo il fix non riuscita"))
        except Exception:
            from .util import atomic_write
            if before is not None:
                atomic_write(path, before)
            raise
        log_event("fix", f"Override winhttp verificato in {path}")
        return {"msg": t(L, "Override scritto in {name} e rilettura verificata. Nessuna altra impostazione modificata.", name=path.name),
                "changed": changed, "backup": str(backup) if backup else None, "verified": True}
    if fix_id == "reapply_profile":
        rep = profiles.apply(ctx)
        return {"msg": t(L, "Profilo applicato e contenuto verificato: {count} mod", count=len(rep["applied"]))}
    raise RuntimeError(t(L, "Fix sconosciuto"))
