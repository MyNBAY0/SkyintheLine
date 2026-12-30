"""Test di regressione per Skyline (solo stdlib).
Esegui: python3 tests/test_regressions.py
"""
import io
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Ctx
from app import bepinex, cs2logs, diagnostics, launch_options, paradox, profiles, steam, thunderstore, util, vdf

GOOD = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'
APPID = "949230"
SID = "76561198012345678"  # SteamID a 64 bit, come le cartelle userdata reali


def make_root(base, launchoptions_local=None, launchoptions_global=None,
              most_recent=True, loginusers=True, sid=SID):
    base = Path(base)
    (base / "steamapps" / "common" / "Cities Skylines II").mkdir(parents=True, exist_ok=True)
    (base / "steamapps" / "compatdata" / "949230" / "pfx").mkdir(parents=True, exist_ok=True)
    (base / "config").mkdir(parents=True, exist_ok=True)
    (base / "steamapps" / "appmanifest_949230.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"949230"\n\t"installdir"\t\t"Cities Skylines II"\n}\n')

    def esc(s):
        return s.replace("\\", "\\\\").replace('"', '\\"')

    app_block = ""
    if launchoptions_global is not None:
        app_block = ('"apps"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t\t{\n'
                     '"LaunchOptions"\t\t"%s"\n\t\t\t\t\t}\n\t\t\t\t}\n' % esc(launchoptions_global))
    (base / "config" / "config.vdf").write_text(
        '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
        + app_block +
        '\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t{\n'
        '\t\t\t\t\t"name"\t\t"proton_experimental"\n\t\t\t\t}\n\t\t\t\t}\n'
        '\t\t\t}\n\t\t}\n\t}\n}\n')
    if loginusers:
        (base / "config" / "loginusers.vdf").write_text(
            '"users"\n{\n\t"%s"\n\t{\n\t\t"AccountName"\t\t"player"\n'
            '\t\t"PersonaName"\t\t"Player"\n\t\t"MostRecent"\t\t"%s"\n\t}\n}\n'
            % (sid, "1" if most_recent else "0"))
    if launchoptions_local is not None:
        cfg = base / "userdata" / sid / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "localconfig.vdf").write_text(
            '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
            '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t\t{\n'
            '\t\t\t\t\t\t"LaunchOptions"\t\t"%s"\n'
            '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n' % esc(launchoptions_local))
    return base


def ctx_for(tmp, root, **over):
    return Ctx(demo=False, project_root=tmp, overrides={"steam_root": str(root), **over})


def test_analyze_variants():
    cases_ok = [
        GOOD,
        'WINEDLLOVERRIDES=winhttp=n,b %command%',
        'env WINEDLLOVERRIDES="winhttp=n,b" %command%',
        'WINEDLLOVERRIDES="winhttp=n,b;version.dll=n,b" %command%',
        'WINEDLLOVERRIDES="winhttp=n,b"',                       # senza %command%: valido
        'FOO=1 WINEDLLOVERRIDES="winhttp=n,b" %command% -novid',
        'WINEDLLOVERRIDES="winhttp=native,builtin" %command%',
    ]
    for c in cases_ok:
        a = launch_options.analyze(c)
        assert a["status"] == "configured" and a["valid"], (c, a)
    a = launch_options.analyze('%command% WINEDLLOVERRIDES="winhttp=n,b"')
    assert a["status"] == "missing" and a["ignored"], a
    a = launch_options.analyze('WINEDLLOVERRIDES="winhttp=b" %command%')
    assert a["status"] == "invalid", a
    a = launch_options.analyze("WINEDLLOVERRIDES=winhttp=n,b;foo=bar %command%")
    assert a["status"] == "invalid", a  # ';' non quotato


def test_merge_override_roundtrip():
    assert launch_options.merge_override("") == GOOD
    assert launch_options.merge_override(GOOD) == GOOD
    m = launch_options.merge_override('FOO=1 %command%')
    assert launch_options.analyze(m)["valid"] and "FOO=1" in m, m
    m = launch_options.merge_override('WINEDLLOVERRIDES="d3d11=n,b" %command%')
    assert "d3d11=n,b" in m and "winhttp=n,b" in m and launch_options.analyze(m)["valid"], m
    m = launch_options.merge_override('WINEDLLOVERRIDES="winhttp=b" %command%')
    assert launch_options.analyze(m)["valid"], m


def test_detect_localconfig_wins_over_global(tmp):
    # Il caso dell'utente: localconfig corretto + config.vdf globale vuoto.
    root = make_root(tmp / "case", launchoptions_local=GOOD, launchoptions_global="")
    d = steam.detect(ctx_for(tmp, root))
    assert d["launch_analysis"]["status"] == "configured", d["launch_analysis"]
    assert d["launch_options"] == GOOD
    assert d["steam_account_id"] == SID
    assert not d["launch_inherited"]
    assert d["steam_accounts"] and d["steam_accounts"][0]["most_recent"]


def test_detect_most_recent_without_flag(tmp):
    # MostRecent assente ma un solo account → quello.
    root = make_root(tmp / "case2", launchoptions_local=GOOD, launchoptions_global="",
                     most_recent=False)
    d = steam.detect(ctx_for(tmp, root))
    assert d["launch_analysis"]["status"] == "configured", d["launch_analysis"]


def test_detect_ignores_webstorage_app_block(tmp):
    root = make_root(tmp / "case-webstorage", launchoptions_local=GOOD,
                     launchoptions_global="")
    target = root / "userdata" / SID / "config" / "localconfig.vdf"
    text = target.read_text()
    tail = '\t\t\t}\n\t\t}\n\t}\n}\n'
    webstorage = (
        '\t\t\t\t"webstorage"\n\t\t\t\t{\n'
        '\t\t\t\t\t"apps"\n\t\t\t\t\t{\n'
        '\t\t\t\t\t\t"949230"\n\t\t\t\t\t\t{\n'
        '\t\t\t\t\t\t\t"defaultlaunchoption"\t\t"ignored"\n'
        '\t\t\t\t\t\t}\n\t\t\t\t\t}\n\t\t\t\t}\n'
    )
    assert text.endswith(tail)
    target.write_text(text[:-len(tail)] + webstorage + tail)
    d = steam.detect(ctx_for(tmp, root))
    assert d["launch_analysis"]["status"] == "configured", d["launch_analysis"]
    assert not d["launch_errors"], d["launch_errors"]


def test_detect_inherits_global_when_account_has_no_block(tmp):
    root = make_root(tmp / "case3", launchoptions_local=None, launchoptions_global=GOOD)
    d = steam.detect(ctx_for(tmp, root))
    assert d["launch_analysis"]["status"] == "configured", d["launch_analysis"]
    assert d["launch_inherited"]


def test_detect_two_accounts_conflict_is_unknown(tmp):
    # Nessun MostRecent → due account con valori diversi = ambiguo (unknown);
    # con la preferenza esplicita vince l'account scelto.
    root = make_root(tmp / "case4", launchoptions_local=GOOD, launchoptions_global="",
                     most_recent=False)
    cfg = root / "userdata" / SID / "config"
    # secondo account con valore diverso
    other = "76561198099999999"
    (root / "userdata" / other / "config").mkdir(parents=True, exist_ok=True)
    esc = 'FOO=bar %command%'.replace('"', '\\"')
    (root / "userdata" / other / "config" / "localconfig.vdf").write_text(
        '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
        '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t\t{\n'
        '\t\t\t\t\t\t"LaunchOptions"\t\t"%s"\n'
        '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n' % esc)
    d = steam.detect(ctx_for(tmp, root))
    assert d["launch_analysis"]["status"] == "unknown", d["launch_analysis"]
    # con la preferenza esplicita vince l'account scelto
    d2 = steam.detect(ctx_for(tmp, root, steam_account_id=SID))
    assert d2["launch_analysis"]["status"] == "configured", d2["launch_analysis"]


def test_detect_does_not_mix_rpm_and_flatpak_configs(tmp):
    # Il client RPM gestisce il gioco, ma Flatpak ha lo stesso account Steam
    # e un'opzione diversa: non deve influenzare la diagnostica RPM.
    rpm = make_root(tmp / "rpm", launchoptions_local=None, launchoptions_global="")
    flatpak = make_root(tmp / "flatpak", launchoptions_local=GOOD, launchoptions_global="")
    ctx = ctx_for(tmp, rpm)
    with patch.object(steam, "candidate_roots", return_value=[rpm, flatpak]):
        d = steam.detect(ctx)
    assert d["steam_root"] == str(rpm)
    assert d["launch_analysis"]["status"] == "missing", d["launch_analysis"]
    assert all(str(rpm) in s["path"] for s in d["launch_sources"])


def test_fix_creates_block_when_missing(tmp):
    # Nessun blocco 949230 da nessuna parte: il fix deve CREARE localconfig.vdf.
    root = make_root(tmp / "case5", launchoptions_local=None, launchoptions_global=None)
    ctx = ctx_for(tmp, root)
    d = steam.detect(ctx)
    assert d["launch_analysis"]["status"] == "missing"
    ctx.demo = True  # evita il check "Steam in esecuzione" su /proc
    r = diagnostics.fix(ctx, "set_winhttp")
    assert r["changed"] and r["verified"]
    d2 = steam.detect(ctx)
    assert d2["launch_analysis"]["status"] == "configured", d2["launch_analysis"]


def test_fix_updates_empty_block(tmp):
    root = make_root(tmp / "case5b", launchoptions_local="", launchoptions_global=None)
    ctx = ctx_for(tmp, root)
    ctx.demo = True
    r = diagnostics.fix(ctx, "set_winhttp")
    assert r["changed"]
    d2 = steam.detect(ctx)
    assert d2["launch_analysis"]["status"] == "configured"


def test_fix_merges_and_preserves_other_entries(tmp):
    root = make_root(tmp / "case6", launchoptions_local=None, launchoptions_global=None)
    cfgdir = root / "userdata" / SID / "config"
    cfgdir.mkdir(parents=True, exist_ok=True)
    target = cfgdir / "localconfig.vdf"
    target.write_text(
        '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
        '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"999"\n\t\t\t\t\t{\n'
        '\t\t\t\t\t\t"LaunchOptions"\t\t"KEEPME %command%"\n'
        '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n')
    ctx = ctx_for(tmp, root)
    ctx.demo = True
    r = diagnostics.fix(ctx, "set_winhttp")
    assert r["changed"]
    _, entries, _ = vdf.read_document(target)
    keep = [e for e in entries if e["path"][-2:-1] == ("999",)]
    ours = [e for e in entries if e["path"][-2:] == (APPID, "launchoptions")]
    assert len(keep) == 1 and keep[0]["value"] == "KEEPME %command%"
    assert len(ours) == 1 and launch_options.analyze(str(ours[0]["value"]))["valid"]


def test_vdf_refuses_duplicates(tmp):
    root = make_root(tmp / "case7", launchoptions_local=GOOD, launchoptions_global="")
    target = root / "userdata" / SID / "config" / "localconfig.vdf"
    text = target.read_text()
    target.write_text(text.replace("\n\t\t\t}\n\t\t}\n\t}\n}\n",
                                   "\n\t\t\t\t\"apps\"\n\t\t\t\t{\n\t\t\t\t\t\"949230\"\n\t\t\t\t{\n\t\t\t\t\t\"LaunchOptions\"\t\t\"X %command%\"\n\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n"))
    try:
        vdf.ensure_launch_options(target, APPID, GOOD)
    except vdf.VDFError:
        pass
    else:
        raise AssertionError("duplicati non rifiutati")


def test_vdf_app_entries_ignores_webstorage_and_shadercache(tmp):
    text = (
        '"UserLocalConfigStore" { "Software" { "Valve" { "Steam" { '
        '"apps" { "949230" { "LaunchOptions" "%s" } } '
        '"webstorage" { "apps" { "949230" { "defaultlaunchoption" "ignored" } } } '
        '"shadercachemanager" { "app" { "949230" { "shadercachesize" "1" } } } '
        '} } } }\n' % GOOD
    )
    _, entries = vdf.parse_document(text)
    matches = vdf.app_entries(entries, APPID)
    assert len(matches) == 1, [entry["path"] for entry in matches]
    assert matches[0]["path"][-5:] == (
        "software", "valve", "steam", "apps", APPID
    )


def test_i18n_catalogs():
    import json
    import re
    from app import i18n
    root = Path(__file__).resolve().parent.parent
    base = root / "static" / "locales"
    it = json.loads((base / "it.json").read_text(encoding="utf-8"))
    assert it, "catalogo italiano vuoto"
    ph = re.compile(r"\{(\w+)\}")
    tags = re.compile(r"</?(?:code|b|br)\b[^>]*>|&lt;|&gt;")
    for lang in i18n.LANGS:
        path = base / f"{lang}.json"
        assert path.is_file(), f"manca {path.name}"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert set(data) == set(it), f"chiavi diverse in {lang}: {set(it) ^ set(data)}"
        for k, v in data.items():
            assert isinstance(v, str) and v.strip(), f"valore vuoto in {lang}: {k!r}"
            assert set(ph.findall(v)) == set(ph.findall(it[k])), f"placeholder diversi in {lang}: {k!r}"
            assert set(tags.findall(v)) == set(tags.findall(it[k])), f"tag HTML diversi in {lang}: {k!r}"
    assert i18n.normalize("xx") == "it" and i18n.normalize("de") == "de"
    assert i18n.t("en", "Profilo «{name}» creato", name="Test").count("Test") == 1
    assert i18n.t("it", "Gioco non trovato") == "Gioco non trovato"
    assert i18n.t("en", "Gioco non trovato") != "Gioco non trovato"
    # Every literal key used through t("...") / t(L, "...") must exist in the canonical catalog.
    js = (root / "static" / "app.js").read_text(encoding="utf-8")
    used = {json.loads('"' + m + '"') for m in re.findall(r'\bt\(\s*"((?:[^"\\]|\\.)*)"', js)}
    for f in (root / "app").glob("*.py"):
        src = f.read_text(encoding="utf-8")
        used |= {json.loads('"' + m + '"') for m in
                 re.findall(r'\bt\((?:L|lang|ctx\.lang),\s*"((?:[^"\\]|\\.)*)"', src)}
    missing = used - set(it)
    assert not missing, f"chiavi i18n mancanti da it.json: {sorted(missing)}"



def test_steam_real_layout_alias_and_timestamp_fallback(tmp):
    root = make_root(tmp / "steam", loginusers=False)
    sid64 = "76561198012345678"
    aid32 = str(int(sid64) - steam.STEAMID64_BASE)
    (root / "config" / "loginusers.vdf").write_text(
        '"users"\n{\n\t"%s"\n\t{\n\t\t"AccountName"\t\t"player"\n'
        '\t\t"PersonaName"\t\t"Player"\n\t\t"AutoLogin"\t\t"1"\n'
        '\t\t"timestamp"\t\t"1798038755"\n\t}\n}\n' % sid64)
    cfg = root / "userdata" / aid32 / "config"
    cfg.mkdir(parents=True)
    (cfg / "localconfig.vdf").write_text(
        '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
        '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"949230"\n\t\t\t\t\t{\n'
        '\t\t\t\t\t\t"LaunchOptions"\t\t"%s"\n\t\t\t\t\t}\n\t\t\t\t}\n'
        '\t\t\t}\n\t\t}\n\t}\n}\n' % GOOD.replace('"', '\\"'))
    d = steam.detect(ctx_for(tmp, root))
    assert d["steam_accounts"] == [{"id": aid32, "name": "Player", "most_recent": True}], d["steam_accounts"]
    assert d["steam_account_id"] == aid32
    assert d["launch_options"] == GOOD and d["launch_analysis"]["status"] == "configured"
    d2 = steam.detect(ctx_for(tmp, root, steam_account_id=sid64))
    assert d2["steam_account_id"] == aid32
    assert d2["launch_analysis"]["status"] == "configured"


def test_profiles_slug_validation_and_default_protect(tmp):
    ctx = Ctx(demo=True, project_root=tmp)
    for bad in ("../escape", "a/b", "", "UPPER", ".hidden", "x" * 65):
        assert not profiles.valid_slug(bad), bad
        try:
            profiles.profile_dir(ctx, bad)
            assert False, f"slug accettato: {bad!r}"
        except RuntimeError:
            pass
    profiles.ensure_default(ctx)
    assert profiles.profile_dir(ctx, "default") == ctx.profiles_dir / "default"
    try:
        profiles.delete(ctx, "default")
        assert False, "default eliminato"
    except RuntimeError:
        pass
    assert (ctx.profiles_dir / "default").is_dir()
    assert not profiles.valid_mod_dir("../x") and not profiles.valid_mod_dir("a/b")


def test_zip_total_cap_and_traversal(tmp):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("a.txt", "x" * 100)
    buf.seek(0)
    with zipfile.ZipFile(buf) as zf:
        try:
            util.safe_extract_zip(zf, tmp / "out1", max_total=50)
            assert False, "cap totale ignorato"
        except ValueError:
            pass
    buf2 = io.BytesIO()
    with zipfile.ZipFile(buf2, "w") as zf:
        zf.writestr("../evil.txt", "x")
    buf2.seek(0)
    with zipfile.ZipFile(buf2) as zf:
        try:
            util.safe_extract_zip(zf, tmp / "out2")
            assert False, "path traversal accettato"
        except ValueError:
            pass
    assert not (tmp / "evil.txt").exists()


def test_paradox_modern_schema_and_live_writes(tmp):
    pfx = tmp / "pfx"
    cache = (pfx / "drive_c" / "users" / "steamuser" / "AppData" / "LocalLow" /
             "Colossal Order" / "Cities Skylines II" / ".cache" / "Mods")
    (cache / "pdx_mods" / "100_0").mkdir(parents=True)
    (cache / "pdx_mods" / "100_0" / "old.dll").write_bytes(b"a" * 20)
    (cache / "pdx_mods" / "100_1" / "mod.dll").parent.mkdir(parents=True)
    (cache / "pdx_mods" / "100_1" / "mod.dll").write_bytes(b"b" * 30)
    (cache / "pdx_mods" / "100_2").mkdir(parents=True)
    (cache / "pdx_mods" / "100_2" / "mod.dll").write_bytes(b"c" * 40)
    pd = {"activePlaysetId": "ps1", "configVersion": 3, "playsets": [
        {"id": "ps1", "isImmutable": False, "presentation": {"name": "Citta", "description": "d", "thumbnailUrl": "https://x/t.jpg"},
         "mods": [{"source": "pdx_mods", "sourceId": "100", "isEnabled": True}]},
        {"id": "ps2", "presentation": {"name": "Vuoto"}, "mods": []}]}
    (cache / "playset_config.json").write_text(json.dumps(pd))
    (cache / "pdx_mods_cache.json").write_text(json.dumps({"items": [
        {"source": "pdx_mods", "id": "100", "version": "1", "latestVersion": "2",
         "displayName": "Mod Demo", "author": "Autore", "shortDescription": "desc",
         "thumbnailPath": "https://x/i.jpg", "size": 123, "rating": 4.5, "state": "published"},
        {"source": "pdx_mods", "id": "100", "version": "0", "latestVersion": "0", "displayName": "Vecchia"}]}))
    ctx = Ctx(demo=False, project_root=tmp)
    d = {"prefix_path": str(pfx)}
    o = paradox.overview(ctx, d)
    assert o["schema_mode"] == "modern" and o["schema_known"] and o["writable"], o.get("schema_mode")
    ps = next(p for p in o["playsets"] if p["id"] == "ps1")
    assert ps["name"] == "Citta" and ps["mod_count"] == 1 and ps["enabled_count"] == 1
    m = ps["mods"][0]
    assert m["name"] == "Mod Demo" and m["author"] == "Autore" and m["update_available"]
    assert o["active_id"] == "ps1" and o["cache_mods"] == 1
    assert len(o["subscribed"]) == 3 and o["old_versions"] == 1
    paradox.set_active(ctx, d, "ps2")
    assert json.loads((cache / "playset_config.json").read_text())["activePlaysetId"] == "ps2"
    assert list(cache.glob("playset_config.json.bak-*"))
    r = paradox.toggle_mod(ctx, d, "ps1", "100")
    assert r == {"id": "100", "enabled": False}
    assert json.loads((cache / "playset_config.json").read_text())["playsets"][0]["mods"][0]["isEnabled"] is False
    c = paradox.cleanup(ctx, d)
    assert c["removed"] == ["100_0"] and c["freed"] == 20, c
    assert not (cache / "pdx_mods" / "100_0").exists()
    assert (cache / "pdx_mods" / "100_1").is_dir() and (cache / "pdx_mods" / "100_2").is_dir()


def test_bepinex_read_log(tmp):
    game = tmp / "game"
    (game / "BepInEx").mkdir(parents=True)
    (game / "BepInEx" / "LogOutput.log").write_text(
        "[Message:   BepInEx] BepInEx 5.4.23.5 - Cities2\n"
        "[Info   :   BepInEx] 2 plugins to load\n"
        "[Info   :   TestMod] Loading [TestMod]\n"
        "[Warning:  HarmonyX] UnpatchAll has been called\n"
        "[Error  :   TestMod] Something broke\n"
        "continuation line without prefix\n")
    r = bepinex.read_log(str(game))
    assert r["available"] and r["summary"]["entries"] == 5, r["summary"]
    assert r["summary"]["errors"] == 1 and r["summary"]["warnings"] == 1
    assert r["entries"][-1]["level"] == "error" and r["entries"][-1]["source"] == "TestMod"
    assert bepinex.read_log(str(tmp / "missing"))["available"] is False


def test_bepinex_doorstop_general_section(tmp):
    game = tmp / "game"
    (game / "BepInEx" / "core").mkdir(parents=True)
    (game / "winhttp.dll").write_bytes(b"MZ")
    (game / "BepInEx" / "core" / "BepInEx.dll").write_bytes(b"MZ")
    (game / "BepInEx" / "core" / "BepInEx.Preloader.dll").write_bytes(b"MZ")
    (game / "doorstop_config.ini").write_text("[General]\nenabled = false\ntarget_assembly = BepInEx\\core\\BepInEx.Preloader.dll\n")
    st = bepinex.status(str(game))
    assert st["installed"] and st["doorstop_enabled"] is False and st["doorstop_target_ok"] is True, st



def _cs2_base(root):
    return (Path(root) / "drive_c" / "users" / "steamuser" / "AppData" / "LocalLow" /
            "Colossal Order" / "Cities Skylines II")


def _zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_cs2logs_scanner_bounded_and_loop(tmp):
    pfx = tmp / "pfx"
    base = _cs2_base(pfx)
    (base / "Logs").mkdir(parents=True)
    head = "".join(f"[ERROR] early failure {i}\n" for i in range(5))
    filler = ("x" * 1000 + "\n") * 1200  # ~1.2 MB: la testa esce dalla coda di 1 MiB
    tail = "".join(f"[ERROR] late failure {i}\n" for i in range(3))
    (base / "Player.log").write_text(head + filler + tail)
    loop_lines = ["[2026-12-29 18:54:41,969] [INFO] start"]
    for i in range(250):
        loop_lines.append(f"[2026-12-29 18:54:41,969] [ERROR] Item road check failed: System.IndexOutOfRangeException at line {100 + i}")
    loop_lines.append("[2026-12-29 18:54:42,000] [WARN] just a warning")
    (base / "Logs" / "Mod.log").write_text("\n".join(loop_lines) + "\n")
    crash = base / ".cache" / "backtrace" / "crashpad" / "reports"
    crash.mkdir(parents=True)
    (crash / "demo.dmp").write_bytes(b"MDMP" + b"0" * 100)
    rep = base / "Logs" / ".ParkingLotTool-Logs" / "Crash"
    rep.mkdir(parents=True)
    (rep / "Crash_DEMO.zip").write_bytes(b"PK\x03\x04")
    ctx = Ctx(demo=False, project_root=tmp, overrides={"prefix_path": str(pfx)})
    cs2logs.invalidate()
    res = cs2logs.scan(ctx)
    assert res["available"], res
    files = {f["name"]: f for f in res["files"]}
    assert files["Player.log"]["errors"] == 3, files["Player.log"]
    assert files["Mod.log"]["errors"] == 250 and files["Mod.log"]["warnings"] == 1
    assert files["Mod.log"]["error_loop"] is True
    top = files["Mod.log"]["top"][0]
    assert top["count"] == 250 and "<n>" in top["signature"] and "100" not in top["signature"], top
    assert files["Player.log"]["error_loop"] is False
    ids = {f["id"] for f in res["files"]}
    assert "player" in ids and any(i.startswith("log-") for i in ids)
    assert str(base) not in json.dumps(res)
    assert len(res["crashes"]["dumps"]) == 1 and len(res["crashes"]["reports"]) == 1
    r = cs2logs.read(ctx, "player")
    assert r["available"] and r["summary"]["errors"] == 3, r["summary"]
    try:
        cs2logs.read(ctx, "../../etc/passwd")
        assert False, "id arbitrario accettato"
    except ValueError:
        pass
    cs2logs.invalidate()


def test_diagnostics_preflight_checks(tmp):
    pfx = tmp / "pfx"
    base = _cs2_base(pfx)
    cache = base / ".cache" / "Mods"
    (base / "Logs").mkdir(parents=True)
    (base / "continue_game.json").write_text(json.dumps({"rawGameVersion": "1.7.0f1"}))
    (base / "Logs" / "Bad.log").write_text(
        "\n".join(f"[ERROR] boom failure number {i}" for i in range(220)) + "\n")
    (cache / "pdx_mods" / "200_1").mkdir(parents=True)
    (cache / "pdx_mods" / "200_1" / "0Harmony.dll").write_bytes(b"junk 2.2.2.0 junk")
    (cache / "pdx_mods" / "400_1").mkdir(parents=True)
    (cache / "pdx_mods" / "400_1" / "0Harmony.dll").write_bytes(b"junk 2.3.3.0 junk")
    pd = {"activePlaysetId": "ps1", "playsets": [
        {"id": "ps1", "presentation": {"name": "Test"}, "modifiedAt": "2026-01-01T00:00:00.000Z",
         "mods": [{"source": "pdx_mods", "sourceId": "200", "isEnabled": True},
                  {"source": "pdx_mods", "sourceId": "300", "isEnabled": True}]}]}
    (cache / "playset_config.json").write_text(json.dumps(pd))
    (cache / "pdx_mods_cache.json").write_text(json.dumps({"items": [
        {"source": "pdx_mods", "id": "200", "version": "1", "latestVersion": "1",
         "displayName": "Old Mod", "requiredGameVersion": "1.6.*",
         "dependencies": [{"id": "126542", "displayName": "Missing Pack", "type": "MOD"}]},
        {"source": "pdx_mods", "id": "300", "version": "1", "latestVersion": "1",
         "displayName": "Good Mod", "requiredGameVersion": "1.7.*", "dependencies": []},
        {"source": "pdx_mods", "id": "126542", "version": "3", "latestVersion": "3",
         "displayName": "Missing Pack", "requiredGameVersion": "1.5.*", "dependencies": []}]}))
    crash = base / ".cache" / "backtrace" / "crashpad" / "reports"
    crash.mkdir(parents=True)
    (crash / "x.dmp").write_bytes(b"MDMP" + b"0" * 50)
    ctx = Ctx(demo=False, project_root=tmp, overrides={"prefix_path": str(pfx)})
    cs2logs.invalidate()
    res = diagnostics.run(ctx, refresh=True)
    checks = {c["id"]: c for c in res["checks"]}
    assert checks["runtime_logs"]["status"] == "error", checks["runtime_logs"]
    assert checks["crash_dumps"]["status"] == "warn", checks["crash_dumps"]
    assert checks["mod_deps"]["status"] == "error" and "126542" in checks["mod_deps"]["detail"], checks["mod_deps"]
    assert checks["mod_game_version"]["status"] == "warn" and "Old Mod" in checks["mod_game_version"]["detail"], checks["mod_game_version"]
    assert checks["harmony_versions"]["status"] == "warn" and "2.2.2.0" in checks["harmony_versions"]["detail"] and "2.3.3.0" in checks["harmony_versions"]["detail"], checks["harmony_versions"]


def test_thunderstore_versions_and_atomic_switch(tmp):
    raw = [{"full_name": "Owner-Mod", "name": "Mod", "owner": "Owner", "is_deprecated": False,
            "categories": [], "rating_score": 1, "website_url": "", "has_nsfw_content": False,
            "versions": [{"version_number": f"1.{i}.0", "download_url": f"u{i}", "file_size": 10,
                          "date_created": "2026-01-01", "dependencies": [], "description": "d"}
                         for i in range(59, -1, -1)]}]
    norm = thunderstore._normalize(raw)
    assert len(norm[0]["versions"]) == 40 and norm[0]["latest"]["version"] == "1.59.0"
    pkgs = thunderstore._normalize([{**raw[0], "versions": [
        {"version_number": "2.0.0", "download_url": "u2", "file_size": 10, "date_created": "", "dependencies": []},
        {"version_number": "1.0.0", "download_url": "u1", "file_size": 10, "date_created": "", "dependencies": []}]}])
    ctx = Ctx(demo=True, project_root=tmp)
    profiles.create(ctx, "Test", slug="t")
    ctx.config["auto_apply"] = False
    calls = {"fail": None}

    def fake_download(url, timeout=90):
        if url == calls["fail"]:
            raise RuntimeError("rete giù")
        if url == "u2":
            return _zip_bytes({"v2.txt": "due"})
        return _zip_bytes({"v1.txt": "uno"})

    with patch.object(thunderstore, "catalog", return_value=(pkgs, {})), \
            patch.object(thunderstore, "download", side_effect=fake_download):
        rep = thunderstore.install(ctx, "t", "Owner-Mod", "1.0.0")
        assert rep["changed"] is False
        moddir = profiles.profile_dir(ctx, "t") / "plugins" / "Owner-Mod"
        assert (moddir / "v1.txt").is_file()
        thunderstore.set_enabled(ctx, "t", "Owner-Mod", False)
        calls["fail"] = "u2"
        try:
            thunderstore.install(ctx, "t", "Owner-Mod", "2.0.0")
            assert False, "download fallito ma install aggiornato"
        except RuntimeError:
            pass
        assert (moddir / "v1.txt").is_file()
        assert profiles.load_mods(ctx, "t")["Owner-Mod"]["version"] == "1.0.0"
        calls["fail"] = None
        rep = thunderstore.install(ctx, "t", "Owner-Mod", "2.0.0")
        assert rep["previous_version"] == "1.0.0" and rep["changed"] is True
        m = profiles.load_mods(ctx, "t")["Owner-Mod"]
        assert m["version"] == "2.0.0" and m["enabled"] is False
        assert (moddir / "v2.txt").is_file()
        # zip corrotto: la versione buona precedente resta intatta
        with patch.object(thunderstore, "download", return_value=b"not a zip"):
            try:
                thunderstore.install(ctx, "t", "Owner-Mod", "1.0.0")
                assert False, "zip corrotto accettato"
            except zipfile.BadZipFile:
                pass
        assert (moddir / "v2.txt").is_file() and profiles.load_mods(ctx, "t")["Owner-Mod"]["version"] == "2.0.0"
        rep = thunderstore.update(ctx, "t", "Owner-Mod")
        assert rep["previous_version"] == "2.0.0"


def test_paradox_versions_restore_and_modified_at(tmp):
    pfx = tmp / "pfx"
    cache = _cs2_base(pfx) / ".cache" / "Mods"
    (cache / "pdx_mods" / "100_1").mkdir(parents=True)
    (cache / "pdx_mods" / "100_1" / "current.txt").write_text("uno")
    (cache / "pdx_mods_HOLD_ALL" / "100_0").mkdir(parents=True)
    (cache / "pdx_mods_HOLD_ALL" / "100_0" / "old.txt").write_text("zero")
    pd = {"activePlaysetId": "ps1", "playsets": [
        {"id": "ps1", "modifiedWith": "Cities: Skylines II", "modifiedAt": "2026-01-01T00:00:00.000Z",
         "presentation": {"name": "Citta"}, "mods": [{"source": "pdx_mods", "sourceId": "100", "isEnabled": True}]},
        {"id": "ps2", "modifiedWith": "Cities: Skylines II", "modifiedAt": "2026-01-01T00:00:00.000Z",
         "presentation": {"name": "Vuoto"}, "mods": []}]}
    (cache / "playset_config.json").write_text(json.dumps(pd))
    (cache / "pdx_mods_cache.json").write_text(json.dumps({"items": [
        {"source": "pdx_mods", "id": "100", "version": "1", "latestVersion": "2",
         "displayName": "Mod Demo", "size": 10, "requiredGameVersion": "1.7.*", "changelog": ["fix"],
         "dependencies": [{"id": "999", "displayName": "Dep", "type": "MOD"}]},
        {"source": "pdx_mods", "id": "100", "version": "0", "userModVersion": "0.9.0",
         "latestVersion": "2", "displayName": "Mod Demo", "size": 5, "changelog": "vecchia"},
        {"source": "pdx_mods", "id": "100", "version": "2", "userModVersion": "2.0.0",
         "latestVersion": "2", "displayName": "Mod Demo", "size": 20, "changelog": "nuova"}]}))
    ctx = Ctx(demo=False, project_root=tmp, overrides={"prefix_path": str(pfx)})
    d = {"prefix_path": str(pfx)}
    o = paradox.overview(ctx, d)
    m = o["playsets"][0]["mods"][0]
    assert m["version"] == "1" and m["update_available"], m
    h = paradox.get_mod_versions(ctx, "100")
    assert h["installed_version"] == "1" and h["latest_version"] == "2"
    byver = {v["version"]: v for v in h["versions"]}
    assert byver["0"]["available"] and "pdx_mods_HOLD_ALL" in byver["0"]["local"]
    assert byver["1"]["installed"] and byver["1"]["available"] and byver["2"]["available"] is False
    assert byver["1"]["changelog"] == ["fix"]
    for bad in ("../x", "100_1/../2", "", "abc"):
        try:
            paradox.get_mod_versions(ctx, bad)
            assert False, f"id accettato: {bad}"
        except RuntimeError:
            pass
    for badver in ("../x", "0/1", "", "..", "a/b"):
        with patch.object(paradox, "_game_running", return_value=False):
            try:
                paradox.install_local_version(ctx, "100", badver)
                assert False, f"versione accettata: {badver}"
            except RuntimeError:
                pass
    with patch.object(paradox, "_game_running", return_value=True):
        try:
            paradox.install_local_version(ctx, "100", "0")
            assert False, "gioco in esecuzione non bloccato"
        except RuntimeError:
            pass
    with patch.object(paradox, "_game_running", return_value=False):
        try:
            paradox.install_local_version(ctx, "100", "2")
            assert False, "versione non locale accettata"
        except RuntimeError:
            pass
    real_move = shutil.move

    def failing_move(src, dst):
        if Path(src).name.startswith(".skyline-staging-"):
            raise OSError("disco pieno simulato")
        return real_move(src, dst)

    with patch.object(paradox, "_game_running", return_value=False), \
            patch.object(paradox.shutil, "move", side_effect=failing_move):
        try:
            paradox.install_local_version(ctx, "100", "0")
            assert False, "errore di move non propagato"
        except OSError:
            pass
    assert (cache / "pdx_mods" / "100_1" / "current.txt").is_file()
    assert not (cache / "pdx_mods" / "100_0").exists()
    assert not list(cache.glob(".skyline-staging-*"))
    with patch.object(paradox, "_game_running", return_value=False):
        r = paradox.install_local_version(ctx, "100", "0")
    assert r["installed_version"] == "0" and r["previous_version"] == "1" and r["restart_required"] is True
    assert (cache / "pdx_mods" / "100_0" / "old.txt").is_file()
    assert not (cache / "pdx_mods" / "100_1").exists()
    backup = Path(r["backup_path"])
    assert (backup / "100_1" / "current.txt").is_file()
    assert (cache / "pdx_mods_HOLD_ALL" / "100_0" / "old.txt").is_file()
    o2 = paradox.overview(ctx, d)
    m2 = o2["playsets"][0]["mods"][0]
    assert m2["version"] == "0" and m2["update_available"], m2
    with patch.object(paradox, "_game_running", return_value=False):
        try:
            paradox.install_local_version(ctx, "100", "0")
            assert False, "versione già corrente ripristinata"
        except RuntimeError:
            pass
    # modifiedAt aggiornato da toggle (anche su playset non attivo) e set_active
    paradox.toggle_mod(ctx, d, "ps1", "100")
    data = json.loads((cache / "playset_config.json").read_text())
    assert data["playsets"][0]["modifiedAt"] != "2026-01-01T00:00:00.000Z"
    assert data["playsets"][0]["modifiedAt"].endswith("Z") and "." in data["playsets"][0]["modifiedAt"]
    assert data["playsets"][0]["modifiedWith"] == "Cities: Skylines II"
    assert data["playsets"][1]["modifiedAt"] == "2026-01-01T00:00:00.000Z"
    before_ps1 = data["playsets"][0]["modifiedAt"]
    time.sleep(0.01)
    paradox.set_active(ctx, d, "ps2")
    data = json.loads((cache / "playset_config.json").read_text())
    assert data["activePlaysetId"] == "ps2"
    assert data["playsets"][0]["modifiedAt"] != before_ps1
    assert data["playsets"][1]["modifiedAt"] != "2026-01-01T00:00:00.000Z"
    assert data["playsets"][0]["modifiedWith"] == "Cities: Skylines II"


def main():
    tmp = Path(tempfile.mkdtemp(prefix="skyline-tests-"))
    old_home = os.environ.get("HOME")
    test_home = tmp / "home"
    test_home.mkdir()
    os.environ["HOME"] = str(test_home)
    failures = 0
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        try:
            if "tmp" in fn.__code__.co_varnames[: fn.__code__.co_argcount]:
                fn(tmp / fn.__name__)
            else:
                fn()
            shutil.rmtree(tmp / fn.__name__, ignore_errors=True)
            print(f"  PASS  {fn.__name__}")
        except Exception as e:
            failures += 1
            print(f"  FAIL  {fn.__name__}: {type(e).__name__}: {e}")
    shutil.rmtree(tmp, ignore_errors=True)
    if old_home is None:
        os.environ.pop("HOME", None)
    else:
        os.environ["HOME"] = old_home
    print(f"\n{len(fns) - failures}/{len(fns)} test superati")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
