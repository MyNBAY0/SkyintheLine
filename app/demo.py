"""Ambiente DEMO: ricrea un albero Steam/Proton finto ma realistico dentro demo-root/.
BepInEx e le mod Thunderstore installate sono VERI (scaricati dalla rete);
solo gioco, prefisso e cache Paradox sono simulati. Serve per provare la UI senza CS2."""
import os
from pathlib import Path

from . import bepinex, profiles, thunderstore
from .util import log_event, read_json, write_json

DEMOMods = ["algernon-Line_Tool_Lite", "Ranthos-MassExodus",
            "slyh-Traffic_Lights_Enhancement_Alpha", "ConsolidatedPixels-PropPainting"]


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _dummy(path, size=4096):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"MZ")  # header PE finto
        f.truncate(size)  # file sparse: dimensione realistica senza occupare disco


def seed(ctx, force=False):
    marker = ctx.base / ".seeded.json"
    if marker.exists() and not force:
        return False
    steam_root = ctx.base / "steam"
    if force:
        import shutil
        import time as _time
        for p in (steam_root, ctx.profiles_dir):
            for attempt in (1, 2, 3):
                if not p.exists():
                    break
                try:
                    shutil.rmtree(p)
                except OSError:
                    if attempt == 3:
                        raise
                    _time.sleep(0.2)  # race con letture/backup in corso: riprova
        ctx.profiles_dir.mkdir(parents=True, exist_ok=True)
    lib = steam_root
    game = lib / "steamapps" / "common" / "Cities Skylines II"
    prefix = lib / "steamapps" / "compatdata" / "949230" / "pfx"
    userlow = prefix / "drive_c" / "users" / "steamuser" / "AppData" / "LocalLow" / "Colossal Order" / "Cities Skylines II"
    cache = userlow / ".cache" / "Mods"

    # --- file Steam (VDF realistici) ---
    _write(lib / "steamapps" / "libraryfolders.vdf",
           '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"label"\t\t""\n'
           '\t\t"apps"\n\t\t{\n\t\t\t"949230"\t\t"61234567890"\n\t\t}\n\t}\n}\n' % str(lib))
    _write(lib / "steamapps" / "appmanifest_949230.acf",
           '"AppState"\n{\n\t"appid"\t\t"949230"\n\t"Universe"\t\t"1"\n'
           '\t"name"\t\t"Cities: Skylines II"\n\t"StateFlags"\t\t"4"\n'
           '\t"installdir"\t\t"Cities Skylines II"\n\t"buildid"\t\t"16000000"\n}\n')
    _write(lib / "config" / "config.vdf",
           '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
           '\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t\t{\n'
           '\t\t\t\t\t\t"name"\t\t"proton_experimental"\n\t\t\t\t\t\t"config"\t\t""\n'
           '\t\t\t\t\t\t"priority"\t\t"250"\n\t\t\t\t\t}\n\t\t\t\t}\n'
           '\t\t\t}\n\t\t}\n\t}\n}\n')
    # Launch options SENZA override winhttp: la diagnostica lo segnalerà (fix dimostrabile)
    _write(lib / "userdata" / "76561198000000001" / "config" / "localconfig.vdf",
           '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
           '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t\t{\n'
           '\t\t\t\t\t\t"LaunchOptions"\t\t""\n\t\t\t\t\t\t"LastPlayed"\t\t"1763000000"\n'
           '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n')

    # --- gioco finto ---
    _dummy(game / "Cities2.exe", 900_000)
    _dummy(game / "Cities2_Data" / "globalgamemanagers", 2_000_000)
    _dummy(game / "Cities2_Data" / "Managed" / "Assembly-CSharp.dll", 30_000_000)
    _dummy(game / "Colossal" / "Cities2" / "Cities2_Data" / "StreamingAssets" / "placeholder", 1024)

    # --- BepInEx VERO (download da GitHub; fallback finto se offline) ---
    try:
        bepinex.install(str(game))
    except Exception as e:
        log_event("warn", f"Demo: BepInEx reale non scaricabile ({e}); uso placeholder")
        _dummy(game / "winhttp.dll", 60_000)
        _dummy(game / "BepInEx" / "core" / "BepInEx.dll", 300_000)
        _write(game / "doorstop_config.ini", "[UnityDoorstop]\nenabled=true\ntargetAssembly=BepInEx\\core\\BepInEx.Preloader.dll\n")
        (game / "BepInEx" / "plugins").mkdir(parents=True, exist_ok=True)
        write_json(game / ".skyline-bepinex.json", {"version": "5.4.23.6 (demo)"})

    # --- cache Paradox Mods finta (schema moderno + storico/locali per il preflight) ---
    (userlow / "Saves").mkdir(parents=True, exist_ok=True)
    _write(userlow / "continue_game.json", '{"rawGameVersion": "1.7.0f1"}')
    pdx_mods = {
        "75863": ("Extended Radio", "1.0.3", 4_500_000),
        "77250": ("Anarchy", "1.2.0", 1_200_000),
        "80123": ("Move It", "2.1.4", 2_800_000),
        "81000": ("Better Bulldozer", "0.9.1", 900_000),
        "81001": ("Traffic", "1.1.0", 3_100_000),
    }
    cache_items = []

    def _rec(mid, ver, latest, req="1.7.*", deps=None, size=1_000_000, changelog=""):
        name = pdx_mods[mid][0]
        cache_items.append({
            "source": "pdx_mods", "id": mid, "version": ver, "latestVersion": latest,
            "userModVersion": ver, "displayName": name, "author": "Demo Author",
            "size": size, "shortDescription": f"{name} (demo)", "description": f"{name} (demo)",
            "installedDate": "2026-01-10T10:00:00.000Z", "latestUpdate": "2026-01-10T10:00:00.000Z",
            "requiredGameVersion": req, "dependencies": deps or [], "changelog": changelog,
            "rating": 4.5, "subscriptionsTotal": 1234, "tags": ["QoL"],
            "thumbnailPath": "",
        })

    for mid, (name, ver, size) in pdx_mods.items():
        deps = [{"id": "126542", "displayName": "Missing Pack", "type": "MOD"}] if mid == "80123" else []
        req = "1.6.*" if mid == "81001" else "1.7.*"
        _rec(mid, ver, ver, req=req, deps=deps, size=size)
    # storico: Extended Radio aveva 1.0.2, ancora presente in HOLD_ALL
    _rec("75863", "1.0.2", "1.0.3", size=4_400_000)
    write_json(cache / "pdx_mods_cache.json", {"items": cache_items})
    write_json(cache / "playset_config.json", {
        "activePlaysetId": "ps-qol",
        "playsets": [
            {"id": "ps-vanilla", "modifiedWith": "Cities: Skylines II", "modifiedAt": "2026-01-10T10:00:00.000Z",
             "presentation": {"name": "Vanilla"}, "mods": []},
            {"id": "ps-qol", "modifiedWith": "Cities: Skylines II", "modifiedAt": "2026-01-10T10:00:00.000Z",
             "presentation": {"name": "QoL 2026"}, "mods": [
                {"source": "pdx_mods", "sourceId": "75863", "isEnabled": True},
                {"source": "pdx_mods", "sourceId": "77250", "isEnabled": True},
                {"source": "pdx_mods", "sourceId": "80123", "isEnabled": True},
                {"source": "pdx_mods", "sourceId": "81000", "isEnabled": False}]},
            {"id": "ps-test", "modifiedWith": "Cities: Skylines II", "modifiedAt": "2026-01-10T10:00:00.000Z",
             "presentation": {"name": "Test mod"}, "mods": [
                {"source": "pdx_mods", "sourceId": "81001", "isEnabled": True},
                {"source": "pdx_mods", "sourceId": "77250", "isEnabled": True}]},
        ],
    })
    for mid, (name, ver, size) in pdx_mods.items():
        folder = cache / "pdx_mods" / f"{mid}_{ver}"
        _dummy(folder / f"{name.replace(' ', '')}.dll", size)
    # Harmony in versioni diverse tra due mod
    _write(cache / "pdx_mods" / "75863_1.0.3" / "0Harmony.dll", "fake harmony 2.2.2.0")
    _write(cache / "pdx_mods" / "80123_2.1.4" / "0Harmony.dll", "fake harmony 2.3.3.0")
    # versione vecchia locale per il ripristino Paradox (B)
    _dummy(cache / "pdx_mods_HOLD_ALL" / "75863_1.0.2" / "ExtendedRadio.dll", 4_400_000)
    _write(cache / "pdx_mods_HOLD_ALL" / "75863_1.0.2" / "old-version.txt", "1.0.2")

    # --- log runtime e crash demo per il preflight ---
    _write(userlow / "Player.log", "Unity 6000.0.0f1\n[INFO] Cities: Skylines II started\n[INFO] Loading done\n")
    loop_lines = ["[2026-12-29 18:54:41,969] [INFO] Mod load"]
    for i in range(230):
        loop_lines.append(f"[2026-12-29 18:54:41,969] [ERROR] DemoMod road spawn failed: System.IndexOutOfRangeException at row {i}")
    _write(userlow / "Logs" / "DemoMod.log", "\n".join(loop_lines) + "\n")
    _write(userlow / "Logs" / "OtherMod.log",
           "[ERROR] Asset bundle missing for Building 42\n[WARN] deprecated setting\n[ERROR] Asset bundle missing for Building 43\n")
    crash_dir = userlow / ".cache" / "backtrace" / "crashpad" / "reports"
    crash_dir.mkdir(parents=True, exist_ok=True)
    (crash_dir / "demo-crash.dmp").write_bytes(b"MDMP" + b"0" * 2048)
    rep_dir = userlow / "Logs" / ".ParkingLotTool-Logs" / "Crash"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "Crash_demo.zip").write_bytes(b"PK\x03\x04demo")

    # --- profili con mod Thunderstore VERE ---
    profiles.create(ctx, "Vanilla+", slug="default")
    ctx.config["active_profile"] = "default"
    ctx.save()
    pkgs, _ = thunderstore.catalog(ctx)
    available = [fn for fn in DEMOMods if thunderstore.get_pkg(pkgs, fn)]
    if len(available) < 3:
        small = sorted((p for p in pkgs if p["categories"] == ["Mods"] and p["latest"]["size"] < 500_000),
                       key=lambda p: p["latest"]["size"])
        available += [p["full_name"] for p in small[:4] if p["full_name"] not in available]
    for fn in available[:2]:
        try:
            thunderstore.install(ctx, "default", fn)
        except Exception as e:
            log_event("warn", f"Demo: installazione {fn} fallita ({e})")
    heavy = profiles.create(ctx, "Città moddata")
    for fn in available[:4]:
        try:
            thunderstore.install(ctx, heavy, fn)
        except Exception as e:
            log_event("warn", f"Demo: installazione {fn} fallita ({e})")
    profiles.activate(ctx, "default")

    write_json(marker, {"seeded": True})
    log_event("demo", "Ambiente demo pronto: Steam finto, BepInEx e mod Thunderstore reali")
    return True
