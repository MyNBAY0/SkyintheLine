"""Steam/Proton discovery. Reads every account, selects an explicit/most-recent
account, and keeps configuration provenance. Never infers 'missing' from an I/O error.
"""
import shutil
from pathlib import Path
from . import vdf
from .util import now as now_iso
from .launch_options import analyze

APPID = "949230"
GAME_DIRNAME = "Cities Skylines II"


STEAMID64_BASE = 76561197960265728


def _alias_pairs(sid):
    """SteamID64 e account ID a 32 bit (cartelle userdata) sono lo stesso account."""
    try:
        n = int(str(sid))
    except (TypeError, ValueError):
        return ()
    if n > STEAMID64_BASE:
        return (str(n), str(n - STEAMID64_BASE))
    return (str(n),)


def _account_list(sources, names, recent):
    """Account noti (loginusers.vdf) + cartelle userdata, senza doppioni tra alias."""
    source_ids = {s["account_id"] for s in sources if s["account_id"] is not None}
    universe = set(names) | source_ids
    groups, seen = [], set()
    for sid in sorted(universe):
        if sid in seen:
            continue
        group = set(_alias_pairs(sid)) & universe
        if len(group) == 1 and sid != next(iter(group)):
            continue
        if len(group) == 1 and sid.isdigit() and int(sid) < STEAMID64_BASE:
            paired = str(int(sid) + STEAMID64_BASE)
            if paired in universe:
                group.add(paired)
        seen |= group
        groups.append(group)
    out = []
    for group in groups:
        from_sources = sorted(group & source_ids)
        if from_sources:
            aid = from_sources[0]
        else:
            sids = sorted(group, key=lambda x: -len(str(x)))
            aid = sids[0]
        label = next((names[x] for x in group if x in names), aid)
        out.append({"id": aid, "name": label,
                    "most_recent": any(x in recent for x in group)})
    return sorted(out, key=lambda a: a["id"])


def candidate_roots(ctx):
    roots = []
    if ctx.config.get("steam_root"):
        roots.append(Path(ctx.config["steam_root"]).expanduser())
    if ctx.demo:
        roots.append(ctx.base / "steam")
    home = Path.home()
    roots += [home / ".local/share/Steam", home / ".steam/steam", home / ".steam/root",
              home / ".steam/debian-installation", home / ".var/app/com.valvesoftware.Steam/data/Steam"]
    seen, out = set(), []
    for root in roots:
        try:
            key = root.resolve()
        except OSError:
            continue
        if key not in seen and root.is_dir():
            seen.add(key)
            out.append(root)
    return out


def libraries(root):
    libs = [root]
    path = root / "steamapps" / "libraryfolders.vdf"
    if path.exists():
        try:
            data = vdf.read_document(path)[0]
        except (OSError, vdf.VDFError):
            data = {}
        lf = vdf.get_key(data, "libraryfolders", {})
        if isinstance(lf, dict):
            for value in lf.values():
                p = vdf.get_key(value, "path") if isinstance(value, dict) else value
                if isinstance(p, str) and p.startswith(("/", "~")):
                    libs.append(Path(p).expanduser())
    seen, out = set(), []
    for lib in libs:
        try:
            key = lib.resolve()
        except OSError:
            continue
        if key not in seen and (lib / "steamapps").is_dir():
            seen.add(key)
            out.append(lib)
    return out


def steam_running():
    try:
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            try:
                comm = (proc / "comm").read_text().strip().casefold()
                exe = (proc / "exe").resolve().name.casefold()
            except OSError:
                continue
            # Do not confuse steamwebhelper with a terminal/browser launched by us.
            if comm in ("steam", "steam.sh") or exe in ("steam", "steam.sh"):
                return True
    except OSError:
        pass
    return False


def _recent_accounts(root):
    """Chiavi = SteamID a 64 bit, identici ai nomi delle cartelle userdata/."""
    try:
        data = vdf.read_document(root / "config" / "loginusers.vdf")[0]
        users = vdf.get_key(data, "users", {})
    except (OSError, vdf.VDFError):
        return set(), {}, []
    recent, names, errors = set(), {}, []
    if not isinstance(users, dict):
        return recent, names, ["loginusers.vdf: struttura non riconosciuta"]
    stamped = []
    for sid, user in users.items():
        if not isinstance(user, dict) or not str(sid).isdigit():
            continue
        sid64 = str(sid)
        names[sid64] = str(vdf.get_key(user, "PersonaName") or vdf.get_key(user, "AccountName") or sid64)
        if str(vdf.get_key(user, "MostRecent", "0")) == "1":
            recent.add(sid64)
        try:
            stamp = int(str(vdf.get_key(user, "timestamp", "0")))
        except ValueError:
            stamp = 0
        auto = str(vdf.get_key(user, "AutoLogin", "0")) == "1"
        stamped.append((stamp, auto, sid64))
    # Le versioni recenti di Steam non scrivono MostRecent: usano AutoLogin/timestamp.
    if not recent and any(stamp for stamp, _, _ in stamped):
        recent.add(max(stamped)[2])
    return recent, names, errors


def _read_sources(root):
    recent, names, errors = _recent_accounts(root)
    sources = []
    paths = []
    userdata = root / "userdata"
    if userdata.is_dir():
        for user in sorted(userdata.iterdir()):
            if user.is_dir() and user.name.isdigit():
                paths.append((user.name, user / "config" / "localconfig.vdf"))
    paths.append((None, root / "config" / "config.vdf"))
    for aid, path in paths:
        if not path.is_file():
            continue
        key64 = aid
        if aid is not None and aid not in names and aid.isdigit():
            candidate = str(int(aid) + STEAMID64_BASE)
            if candidate in names:
                key64 = candidate
        record = {"account_id": aid,
                  "account_name": names.get(key64, "Configurazione globale" if aid is None else aid),
                  "path": str(path), "root": str(root), "most_recent": key64 in recent,
                  "options": None, "key_path": None, "analysis": None, "error": None}
        try:
            _, entries, _ = vdf.read_document(path)
            apps = vdf.app_entries(entries, APPID)
            if len(apps) > 1:
                raise vdf.VDFError("Blocchi apps/949230 duplicati")
            if apps:
                app = apps[0]
                values = [e for e in entries if e["path"] == app["path"] + ("launchoptions",)
                          and e["value_start"] is not None]
                if len(values) > 1:
                    raise vdf.VDFError("LaunchOptions duplicato")
                record["key_path"] = list(app["path"] + ("launchoptions",))
                record["options"] = str(values[0]["value"]) if values else ""
                record["analysis"] = analyze(record["options"])
        except (OSError, vdf.VDFError) as exc:
            record["error"] = str(exc)
            errors.append(f"{path}: {exc}")
        sources.append(record)
    return sources, recent, errors, names


def detect(ctx):
    d = {"found": False, "steam_root": None, "library": None, "game_path": None,
         "prefix_path": None, "proton_name": None, "launch_options": None,
         "launch_analysis": analyze(""), "launch_sources": [], "launch_errors": [],
         "steam_account_id": None, "localconfig_path": None, "launch_key_path": None,
         "launch_inherited": False, "steam_accounts": [],
         "flatpak": False, "steam_running": steam_running(), "game_exists": False,
         "prefix_exists": False, "warnings": []}
    roots = candidate_roots(ctx)
    chosen = None
    for root in roots:
        for lib in libraries(root):
            manifest = lib / "steamapps" / f"appmanifest_{APPID}.acf"
            if not manifest.is_file():
                continue
            try:
                state = vdf.get_key(vdf.read_document(manifest)[0], "AppState", {})
                installdir = vdf.get_key(state, "installdir", GAME_DIRNAME)
                if not isinstance(installdir, str) or not installdir or Path(installdir).name != installdir:
                    raise vdf.VDFError("installdir non valido")
            except (OSError, vdf.VDFError) as exc:
                d["warnings"].append(f"{manifest}: {exc}")
                continue
            chosen = (root, lib, lib / "steamapps" / "common" / installdir)
            break
        if chosen:
            break
    if chosen:
        root, lib, game = chosen
        d.update(found=True, steam_root=str(root), library=str(lib), game_path=str(game),
                 prefix_path=str(lib / "steamapps" / "compatdata" / APPID / "pfx"),
                 flatpak=".var/app/com.valvesoftware.Steam" in str(root.resolve()))
    elif roots:
        d["steam_root"] = str(roots[0])
    # Steam keeps per-account launch options in the client installation that
    # owns the selected game library. Do not mix them with a second install
    # (for example RPM Steam and Flatpak Steam) found on the same machine.
    config_root = chosen[0] if chosen else (roots[0] if roots else None)
    sources, recent, errors, names = [], set(), [], {}
    if config_root:
        root = config_root
        records, ids, issues, account_names = _read_sources(root)
        names.update(account_names)
        sources.extend(records)
        recent.update(ids)
        errors.extend(issues)
        try:
            cfg = vdf.read_document(root / "config" / "config.vdf")[0]
            mapping = vdf.find_key(cfg, "CompatToolMapping")
            entry = vdf.get_key(mapping, APPID, {})
            name = vdf.get_key(entry, "name")
            if name and not d["proton_name"]:
                d["proton_name"] = name
        except (OSError, vdf.VDFError):
            pass
    d["launch_sources"], d["launch_errors"] = sources, errors
    d["steam_accounts"] = _account_list(sources, names, recent)

    global_rec = next((s for s in sources if s["account_id"] is None), None)
    per_account = {}
    for s in sources:
        if s["account_id"] is not None:
            per_account.setdefault(s["account_id"], []).append(s)

    def resolve_account(aid):
        if aid in per_account:
            return aid
        aliases = set(_alias_pairs(aid))
        if aid.isdigit():
            aliases.add(str(int(aid) + STEAMID64_BASE) if int(aid) < STEAMID64_BASE else str(int(aid) - STEAMID64_BASE))
        return next((a for a in per_account if a in aliases), aid)

    def effective(aid):
        """Valore effettivo per un account: il suo localconfig.vdf ha precedenza;
        se manca il blocco app, si eredita il valore globale di config.vdf (come fa Steam)."""
        aid = resolve_account(aid)
        own = [s for s in per_account.get(aid, []) if s["analysis"] is not None]
        if own:
            return {**own[0], "inherited": False}
        if global_rec is not None and global_rec["analysis"] is not None:
            return {**global_rec, "inherited": True, "account_id": aid,
                    "account_name": names.get(aid, aid)}
        return None

    candidates = []
    preferred = str(ctx.config.get("steam_account_id") or "")
    if preferred:
        rec = effective(preferred)
        if rec:
            candidates = [rec]
        else:
            d["launch_errors"].append("L'account Steam selezionato non ha configurazione locale; verifica le opzioni in Steam")
    else:
        flagged = [a for a in d["steam_accounts"] if a["most_recent"]]
        if flagged:
            candidates = [r for a in flagged if (r := effective(a["id"]))]
        if not candidates and len(per_account) == 1:
            candidates = [r for a in per_account if (r := effective(a))]
        if not candidates and per_account:
            effs = [effective(a) for a in per_account]
            effs = [e for e in effs if e]
            if effs and all(e["options"] == effs[0]["options"] for e in effs):
                candidates = [effs[0]]
        if not candidates and global_rec is not None and global_rec["analysis"] is not None \
                and not per_account:
            candidates = [{**global_rec, "inherited": False}]

    selected = candidates[0] if len(candidates) == 1 else None
    if selected:
        d.update(launch_options=selected["options"], launch_analysis=selected["analysis"],
                 steam_account_id=selected["account_id"], localconfig_path=selected["path"],
                 launch_key_path=selected["key_path"], launch_inherited=selected.get("inherited", False))
    elif candidates or errors or len(per_account) > 1:
        d["launch_analysis"] = {**analyze(""), "status": "unknown",
                                "reason": "Più account Steam con configurazioni diverse: seleziona l'account corretto nelle Impostazioni. Non è detto che l'override manchi."}
    if ctx.config.get("game_path"):
        d["game_path"] = str(Path(ctx.config["game_path"]).expanduser())
    if ctx.config.get("prefix_path"):
        d["prefix_path"] = str(Path(ctx.config["prefix_path"]).expanduser())
    d["game_exists"] = bool(d["game_path"] and Path(d["game_path"]).is_dir())
    d["prefix_exists"] = bool(d["prefix_path"] and Path(d["prefix_path"]).is_dir())
    return d


def launch_command(d):
    if d.get("flatpak") and shutil.which("flatpak"):
        return ["flatpak", "run", "com.valvesoftware.Steam", "steam://rungameid/" + APPID]
    if shutil.which("steam"):
        return ["steam", "-applaunch", APPID]
    return None
