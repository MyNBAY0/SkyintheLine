"""Test di regressione per Skyline (solo stdlib).
Esegui: python3 tests/test_regressions.py
"""
import io
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Ctx
from app import bepinex, diagnostics, launch_options, paradox, profiles, steam, util, vdf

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
