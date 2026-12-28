#!/usr/bin/env python3
r"""Skyline — mod manager per Cities: Skylines II su Linux (stile Skyve).
Solo libreria standard di Python 3.9+: nessuna dipendenza da installare.

Uso:
  python3 skyline.py                 # modalità reale (rileva Steam/Proton)
  python3 skyline.py --demo          # ambiente demo per provare la UI
  python3 skyline.py --port 9000     # porta personalizzata
  python3 skyline.py --game-path "/percorso/Cities Skylines II"
"""
import argparse
import json
import socket
import threading
import urllib.request
import webbrowser
from pathlib import Path

from app import __version__, demo, profiles
from app.config import Ctx
from app.server import serve


def _port_free(port):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def _skyline_mode(port):
    """Restituisce la modalità ('demo'/'live') se sulla porta gira già Skyline, altrimenti None."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=1.2) as r:
            data = json.loads(r.read().decode("utf-8"))
        state = data.get("data") if isinstance(data, dict) and data.get("ok") else None
        if isinstance(state, dict) and "bepinex" in state:
            return state.get("mode")
    except Exception:
        pass
    return None


def main():
    ap = argparse.ArgumentParser(description="Skyline — mod manager CS2 per Linux")
    ap.add_argument("--port", type=int, default=8384)
    ap.add_argument("--demo", action="store_true", help="ambiente demo (Steam finto, mod vere)")
    ap.add_argument("--reseed", action="store_true", help="ricrea l'ambiente demo da zero")
    ap.add_argument("--no-browser", action="store_true", help="non aprire il browser all'avvio")
    ap.add_argument("--steam-root", help="override radice Steam")
    ap.add_argument("--game-path", help="override cartella del gioco")
    ap.add_argument("--prefix-path", help="override prefisso Proton (cartella pfx)")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent
    ctx = Ctx(demo=args.demo, project_root=root, overrides={
        "steam_root": args.steam_root, "game_path": args.game_path,
        "prefix_path": args.prefix_path,
    })
    print(f"\n  ╔══════════════════════════════════════════╗")
    print(f"  ║  SKYLINE {__version__} — CS2 mod manager per Linux ║")
    print(f"  ╚══════════════════════════════════════════╝")
    if args.demo:
        print("  Modalità DEMO: creo l'ambiente di prova (mod e BepInEx reali)...")
        demo.seed(ctx, force=args.reseed)
    else:
        profiles.ensure_default(ctx)
        print(f"  Config:   {ctx.config_path}")
        print(f"  Profili:  {ctx.profiles_dir}")
    mode = "demo" if args.demo else "live"
    port = None
    for candidate in range(args.port, args.port + 20):
        if _port_free(candidate):
            port = candidate
            break
        if _skyline_mode(candidate) == mode:
            url = f"http://localhost:{candidate}"
            print(f"  Skyline è già in esecuzione su {url}")
            if not args.no_browser:
                webbrowser.open(url)
            return
    if port is None:
        raise SystemExit(f"  Nessuna porta libera tra {args.port} e {args.port + 19}")
    if port != args.port:
        print(f"  Porta {args.port} occupata: uso la porta {port}")
    url = f"http://localhost:{port}"
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    serve(ctx, port)


if __name__ == "__main__":
    main()
