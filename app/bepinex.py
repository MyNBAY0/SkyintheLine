"""BepInEx 5 installation and file/runtime diagnostics (never equates files with loading)."""
import configparser
import io
import json
import re
import struct
import zipfile
from pathlib import Path
from .i18n import t
from .util import backup_file, download, log_event, read_json, safe_extract_zip, write_json

GH_LATEST = "https://api.github.com/repos/BepInEx/BepInEx/releases/latest"
MARKER = ".skyline-bepinex.json"


def pe_architecture(path):
    try:
        with open(path, "rb") as f:
            if f.read(2) != b"MZ":
                return None
            f.seek(60)
            offset = struct.unpack("<I", f.read(4))[0]
            f.seek(offset)
            if f.read(4) != b"PE\0\0":
                return None
            machine = struct.unpack("<H", f.read(2))[0]
            return {0x8664: "x64", 0x14c: "x86", 0xaa64: "arm64"}.get(machine, hex(machine))
    except (OSError, struct.error):
        return None


def status(game_path):
    out = {"installed": False, "version": None, "version_source": "non verificata",
           "winhttp": False, "doorstop": False, "doorstop_enabled": None,
           "doorstop_target_ok": None, "core_ok": False, "plugins_dir": None,
           "architecture": None, "runtime": "unknown", "runtime_detail": "Nessun log BepInEx disponibile"}
    if not game_path:
        return out
    g = Path(game_path)
    out["winhttp"] = (g / "winhttp.dll").is_file()
    out["doorstop"] = (g / "doorstop_config.ini").is_file()
    out["core_ok"] = (g / "BepInEx" / "core" / "BepInEx.dll").is_file()
    out["plugins_dir"] = str(g / "BepInEx" / "plugins")
    out["installed"] = out["winhttp"] and out["core_ok"]
    out["architecture"] = pe_architecture(g / "winhttp.dll")
    marker = read_json(g / MARKER)
    if isinstance(marker, dict) and marker.get("version"):
        out.update(version=str(marker["version"]), version_source="installazione Skyline")
    if out["doorstop"]:
        cfg = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cfg.read_string(g.joinpath("doorstop_config.ini").read_text(encoding="utf-8-sig"))
            section = next((s for s in cfg.sections() if s.casefold() == "unitydoorstop"), None)
            if section:
                out["doorstop_enabled"] = cfg.get(section, "enabled", fallback="true").strip().casefold() == "true"
                target = cfg.get(section, "targetAssembly", fallback="BepInEx/core/BepInEx.Preloader.dll")
                out["doorstop_target_ok"] = (g / target.replace("\\", "/")).is_file()
        except (OSError, configparser.Error, UnicodeError):
            out["doorstop_enabled"] = None
    log = g / "BepInEx" / "LogOutput.log"
    if log.is_file():
        try:
            # Bound memory use even if a broken mod produces a huge log.
            with log.open("rb") as f:
                f.seek(max(0, log.stat().st_size - 1024 * 1024))
                text = f.read().decode("utf-8", errors="replace")
            version = re.search(r'BepInEx\s+(\d+\.\d+\.\d+(?:\.\d+)?)', text)
            if version and not marker:
                out.update(version=version.group(1), version_source="ultimo log")
            loaded = re.search(r'Chainloader initialization complete|Loading \d+ plugin|BepInEx.*startup', text, re.I)
            errors = re.findall(r'^\[(?:Error|Fatal)[^\]]*\].*$', text, re.M)
            if loaded:
                out.update(runtime="loaded", runtime_detail="Il log registra l'avvio di BepInEx; non certifica l'esito dell'ultima sessione di gioco")
            elif errors:
                out.update(runtime="error", runtime_detail=f"Errori nel log: {errors[-1][:220]}")
            else:
                out["runtime_detail"] = "Log presente, ma senza conferma di caricamento leggibile"
        except OSError:
            pass
    return out


def install(game_path, lang="it"):
    g = Path(game_path).resolve()
    if not g.is_dir():
        raise RuntimeError(t(lang, "Cartella del gioco non trovata"))
    rel = json.loads(download(GH_LATEST, timeout=30))
    tag = str(rel.get("tag_name", "")).lstrip("v")
    if not re.match(r"^5\.\d+\.\d+", tag) or rel.get("prerelease"):
        raise RuntimeError(t(lang, "Release BepInEx 5 stabile non disponibile; installazione annullata"))
    asset = next((a for a in rel.get("assets", []) if re.fullmatch(r'BepInEx_win_x64_5\.[\d.]+\.zip', a.get("name", ""))), None)
    if not asset:
        raise RuntimeError(t(lang, "Asset BepInEx 5 win_x64 non trovato"))
    data = download(asset["browser_download_url"], timeout=120)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        bad = zf.testzip()
        if bad:
            raise RuntimeError(t(lang, "Archivio BepInEx corrotto: {bad}", bad=bad))
        # Validate the entire archive BEFORE overwriting any game file.
        for name in zf.namelist():
            target = (g / name).resolve()
            if target != g and g not in target.parents:
                raise RuntimeError(t(lang, "Percorso non sicuro nell'archivio BepInEx"))
        if (g / "doorstop_config.ini").exists():
            backup_file(g / "doorstop_config.ini")
        safe_extract_zip(zf, g)
    (g / "BepInEx" / "plugins").mkdir(parents=True, exist_ok=True)
    (g / "BepInEx" / "config").mkdir(parents=True, exist_ok=True)
    write_json(g / MARKER, {"version": tag, "asset": asset["name"]})
    log_event("bepinex", f"Installato BepInEx {tag}; caricamento da verificare avviando il gioco")
    return tag


def ensure(ctx, d):
    st = status(d.get("game_path"))
    if st["installed"]:
        return st["version"], False
    return install(d["game_path"], lang=ctx.lang), True
