"""Server HTTP basato solo sulla libreria standard: API JSON + file statici della UI."""
import json
import re
import shutil
import subprocess
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import bepinex, cs2logs, demo, diagnostics, paradox, profiles, steam, thunderstore
from . import __version__
from .i18n import normalize, t
from .util import LOCK, LOG, log_event

STATIC = Path(__file__).resolve().parent.parent / "static"
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json",
        ".woff2": "font/woff2",
        ".png": "image/png", ".ico": "image/x-icon"}


def make_handler(ctx):
    routes = []

    def route(method, pattern):
        def deco(fn):
            routes.append((method, re.compile(f"^{pattern}$"), fn))
            return fn
        return deco

    def state():
        d = steam.detect(ctx)
        b = bepinex.status(d.get("game_path"))
        profs = profiles.list_profiles(ctx)
        mods = profiles.load_mods(ctx, ctx.active_profile)
        pdx = paradox.overview(ctx, d)
        return {
            "mode": "demo" if ctx.demo else "live", "version": __version__,
            "detect": d, "bepinex": b, "profiles": profs,
            "active_profile": ctx.active_profile,
            "sync": profiles.sync_state(ctx, d),
            "mod_count": len(mods),
            "enabled_count": sum(1 for m in mods.values() if m.get("enabled", True)),
            "paradox": {k: pdx.get(k) for k in ("present", "active_id", "total_size_h", "path", "reason", "writable", "schema_mode", "cache_mods", "old_versions")},
            "paradox_playsets": len(pdx.get("playsets", [])),
            "catalog_meta": thunderstore._MEM.get("meta"),
            "auto_apply": ctx.config.get("auto_apply", True),
            "language": ctx.lang,
        }

    # ---------- API ----------
    @route("GET", r"/api/state")
    def api_state(q, body):
        return state()

    @route("GET", r"/api/diagnostics")
    def api_diag(q, body):
        return diagnostics.run(ctx, refresh=q.get("refresh") == "1")

    @route("GET", r"/api/runtime-logs")
    def api_runtime_logs(q, body):
        return cs2logs.scan(ctx, refresh=q.get("refresh") == "1")

    @route("GET", r"/api/runtime-logs/read")
    def api_runtime_log_read(q, body):
        return cs2logs.read(ctx, q.get("id"), refresh=q.get("refresh") == "1")

    @route("POST", r"/api/fix")
    def api_fix(q, body):
        return diagnostics.fix(ctx, body["id"])

    @route("GET", r"/api/catalog")
    def api_catalog(q, body):
        pkgs, meta = thunderstore.catalog(ctx, force=q.get("force") == "1")
        return {"packages": pkgs, "meta": meta}

    @route("POST", r"/api/catalog/refresh")
    def api_catalog_refresh(q, body):
        pkgs, meta = thunderstore.catalog(ctx, force=True)
        return {"meta": meta}

    @route("GET", r"/api/mods")
    def api_mods(q, body):
        slug = q.get("profile") or ctx.active_profile
        mods = profiles.load_mods(ctx, slug)
        latest = thunderstore.latest_map(ctx)
        out = []
        for fn, m in mods.items():
            lv = latest.get(fn)
            out.append({**m, "latest_version": lv,
                        "update_available": bool(lv and lv != m["version"])})
        out.sort(key=lambda m: m["name"].lower())
        return {"profile": slug, "mods": out,
                "updates": sum(1 for m in out if m["update_available"])}

    @route("POST", r"/api/mods/install")
    def api_install(q, body):
        slug = body.get("profile") or ctx.active_profile
        return thunderstore.install(ctx, slug, body["full_name"], body.get("version"))

    @route("POST", r"/api/mods/toggle")
    def api_toggle(q, body):
        slug = body.get("profile") or ctx.active_profile
        return thunderstore.set_enabled(ctx, slug, body["full_name"], body["enabled"])

    @route("POST", r"/api/mods/uninstall")
    def api_uninstall(q, body):
        slug = body.get("profile") or ctx.active_profile
        return thunderstore.remove(ctx, slug, body["full_name"])

    @route("POST", r"/api/mods/update")
    def api_update(q, body):
        slug = body.get("profile") or ctx.active_profile
        return thunderstore.update(ctx, slug, body["full_name"])

    @route("POST", r"/api/mods/update-all")
    def api_update_all(q, body):
        slug = body.get("profile") or ctx.active_profile
        mods = profiles.load_mods(ctx, slug)
        latest = thunderstore.latest_map(ctx)
        done, errors = [], []
        for fn, m in mods.items():
            lv = latest.get(fn)
            if lv and lv != m["version"]:
                try:
                    thunderstore.update(ctx, slug, fn)
                    done.append(f"{fn} → {lv}")
                except Exception as e:
                    errors.append(f"{fn}: {e}")
        return {"updated": done, "errors": errors}

    @route("GET", r"/api/profiles")
    def api_profiles(q, body):
        return {"profiles": profiles.list_profiles(ctx), "active": ctx.active_profile}

    @route("POST", r"/api/profiles/create")
    def api_prof_create(q, body):
        return {"slug": profiles.create(ctx, body["name"])}

    @route("POST", r"/api/profiles/activate")
    def api_prof_activate(q, body):
        return {"slug": body["slug"], "apply": profiles.activate(ctx, body["slug"])}

    @route("POST", r"/api/profiles/delete")
    def api_prof_delete(q, body):
        profiles.delete(ctx, body["slug"])
        return {"deleted": body["slug"]}

    @route("POST", r"/api/profiles/duplicate")
    def api_prof_dup(q, body):
        return {"slug": profiles.duplicate(ctx, body["slug"], body["name"])}

    @route("POST", r"/api/profiles/apply")
    def api_prof_apply(q, body):
        return profiles.apply(ctx)

    @route("GET", r"/api/paradox")
    def api_paradox(q, body):
        return paradox.overview(ctx, steam.detect(ctx))

    @route("POST", r"/api/paradox/activate")
    def api_pdx_activate(q, body):
        return paradox.set_active(ctx, steam.detect(ctx), body["id"])

    @route("POST", r"/api/paradox/toggle")
    def api_pdx_toggle(q, body):
        return paradox.toggle_mod(ctx, steam.detect(ctx), body["playset_id"], body["mod_id"])

    @route("POST", r"/api/paradox/cleanup")
    def api_pdx_cleanup(q, body):
        return paradox.cleanup(ctx, steam.detect(ctx))

    @route("GET", r"/api/paradox/versions")
    def api_pdx_versions(q, body):
        return paradox.get_mod_versions(ctx, q.get("id"))

    @route("POST", r"/api/paradox/version/install")
    def api_pdx_version_install(q, body):
        return paradox.install_local_version(ctx, body.get("mod_id"), body.get("version"))

    @route("POST", r"/api/launch")
    def api_launch(q, body):
        d = steam.detect(ctx)
        if ctx.demo:
            log_event("launch", "Avvio del gioco simulato (modalità demo)")
            return {"simulated": True, "msg": t(ctx.lang, "Avvio simulato: in modalità reale parte steam -applaunch 949230")}
        cmd = steam.launch_command(d)
        if cmd is None:
            raise RuntimeError(t(ctx.lang, "Comando steam non trovato nel PATH"))
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        log_event("launch", f"Avviato: {' '.join(cmd)}")
        return {"cmd": " ".join(cmd)}

    @route("GET", r"/api/settings")
    def api_settings(q, body):
        return {"config": ctx.config, "detect": steam.detect(ctx), "demo": ctx.demo}

    @route("POST", r"/api/settings")
    def api_settings_save(q, body):
        for k in ("steam_root", "game_path", "prefix_path"):
            if k in body:
                ctx.config[k] = (body[k] or "").strip() or None
        if "steam_account_id" in body:
            ctx.config["steam_account_id"] = (body["steam_account_id"] or "").strip() or None
        if "auto_apply" in body:
            ctx.config["auto_apply"] = bool(body["auto_apply"])
        if "language" in body:
            ctx.config["language"] = normalize(body["language"])
        ctx.save()
        log_event("settings", "Impostazioni salvate")
        return {"config": ctx.config, "detect": steam.detect(ctx)}

    @route("GET", r"/api/log")
    def api_log(q, body):
        return {"log": list(LOG)}

    @route("GET", r"/api/logs")
    def api_logs(q, body):
        return bepinex.read_log(steam.detect(ctx).get("game_path"))

    @route("POST", r"/api/reveal")
    def api_reveal(q, body):
        kind = str(body.get("kind") or "")
        d = steam.detect(ctx)
        targets = {
            "plugins": Path(d["game_path"]) / "BepInEx" / "plugins" if d.get("game_path") else None,
            "game": Path(d["game_path"]) if d.get("game_path") else None,
            "profile": ctx.profiles_dir / profiles.profile_dir(ctx, ctx.active_profile).name,
            "log": Path(d["game_path"]) / "BepInEx" / "LogOutput.log" if d.get("game_path") else None,
            "paradox": Path(paradox.overview(ctx, d).get("path") or "") if paradox.locate(d) else None,
            "cs2-logs": cs2logs.log_dir(ctx, d),
            "config": ctx.config_dir,
        }
        target = targets.get(kind)
        if target is None or not target.exists():
            raise RuntimeError(t(ctx.lang, "Percorso non disponibile"))
        if ctx.demo:
            log_event("info", f"Apri cartella (demo): {target}")
            return {"simulated": True, "path": str(target)}
        opener = shutil.which("xdg-open")
        if not opener:
            raise RuntimeError(t(ctx.lang, "Impossibile aprire la cartella"))
        subprocess.Popen([opener, str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return {"path": str(target)}

    @route("POST", r"/api/demo/reseed")
    def api_reseed(q, body):
        if not ctx.demo:
            raise RuntimeError(t(ctx.lang, "Disponibile solo in modalità demo"))
        demo.seed(ctx, force=True)
        return {"reseeded": True}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, payload, ctype="application/json"):
            data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _host_ok(self):
            host = (self.headers.get("Host") or "").strip().lower()
            if host.startswith("["):
                name = host.split("]", 1)[0] + "]"
            else:
                name = host.rsplit(":", 1)[0]
            if name not in ("localhost", "127.0.0.1", "[::1]", "::1"):
                return False
            origin = self.headers.get("Origin")
            if origin:
                op = urlparse(origin)
                ohost = (op.hostname or "").lower()
                if op.scheme not in ("http", "https") or ohost not in ("localhost", "127.0.0.1", "::1"):
                    return False
            return True

        def _dispatch(self, method):
            if not self._host_ok():
                return self._send(403, {"ok": False, "error": t(ctx.lang, "Origine non consentita")})
            parsed = urlparse(self.path)
            path = parsed.path
            q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            if path.startswith("/api/"):
                body = {}
                if method == "POST":
                    try:
                        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                            return self._send(400, {"ok": False, "error": t(ctx.lang, "JSON non valido")})
                        n = int(self.headers.get("Content-Length") or 0)
                        if n > 1_000_000:
                            raise ValueError("body troppo grande")
                        body = json.loads(self.rfile.read(n) or b"{}")
                        if not isinstance(body, dict):
                            raise ValueError("body non oggetto")
                    except Exception:
                        return self._send(400, {"ok": False, "error": t(ctx.lang, "JSON non valido")})
                for m, pat, fn in routes:
                    if m == method and pat.match(path):
                        try:
                            if method == "POST":
                                with LOCK:
                                    result = fn(q, body)
                            else:
                                result = fn(q, body)
                            return self._send(200, {"ok": True, "data": result})
                        except Exception as e:
                            traceback.print_exc()
                            return self._send(400, {"ok": False, "error": str(e)})
                return self._send(404, {"ok": False, "error": t(ctx.lang, "endpoint inesistente")})
            # statici
            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            f = (STATIC / rel).resolve()
            if STATIC.resolve() not in f.parents or not f.is_file():
                return self._send(404, b"Not found", "text/plain")
            self._send(200, f.read_bytes(), MIME.get(f.suffix, "application/octet-stream"))

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

    return Handler


def serve(ctx, port=8384):
    handler = make_handler(ctx)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"  Skyline in ascolto su http://localhost:{port}  (Ctrl+C per uscire)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Arrivederci!")
