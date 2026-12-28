"""Read-only compatibility checks. Unknown configuration is never reported as missing."""
import os
import shutil
from pathlib import Path
from . import bepinex, launch_options, paradox, profiles, steam, vdf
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


def run(ctx, d=None, b=None):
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
