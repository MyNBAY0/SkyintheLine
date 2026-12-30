# 🏙️ Skyline — Mod manager for Cities: Skylines II on Linux

**English** | [Italiano](README.it.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md) | [Русский](README.ru.md)

Inspired by **Skyve**, built for **Fedora** (and any Linux distro): manages
**Thunderstore/BepInEx** mods and **Paradox Mods** playsets for Cities: Skylines II running via
**Steam + Proton**, automatically handling the Linux compatibility pitfalls.

- **Zero dependencies**: Python 3.9+ standard library only (already installed on Fedora).
- **Local web interface**: backend + UI in the browser, no Electron, no external service.
- **Safe**: never touches manually installed mods; `.bak` backups before any write to Steam/Paradox files.

> Not affiliated with or endorsed by Colossal Order, Paradox Interactive, or Skyve.

---

## 📦 Installation

Requirements: Linux, Python 3.9+ and Steam with Cities: Skylines II (via Proton).

### Quick install (recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

The script copies the app to `~/.local/share/skyline`, creates the `skyline` command in
`~/.local/bin` and an applications menu entry. If `~/.local/bin` is not in your `PATH`,
the script will tell you.

Then run:

```bash
skyline
```

### From a local checkout

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Without installing

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

Just want to try the UI without CS2 installed?

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

Useful options: `--port 9000`, `--game-path "/path/Cities Skylines II"`,
`--steam-root /mnt/games/Steam`, `--prefix-path /path/pfx` (for Lutris/Heroic).

### Update / uninstall

To update, re-run the same install command (the config in `~/.config/skyline-mm` is
untouched). To uninstall:

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Features

| Feature | Details |
|---|---|
| **Automatic detection** | Native Steam (RPM Fusion) and **Flatpak**, multiple libraries via `libraryfolders.vdf`, game (appid 949230), Proton prefix `compatdata/949230/pfx`, Proton version from `CompatToolMapping`; launch options are read from the Steam installation that owns the game |
| **One-click BepInEx** | Downloads the latest **BepInEx 5 win_x64** from GitHub and installs it into the game folder (CS2 is Unity Mono: it needs 5, NOT 6 IL2CPP) |
| **Automatic winhttp fix** | The critical bit on Proton: without `WINEDLLOVERRIDES="winhttp=n,b" %command%` mods don't load. Skyline writes it into the launch options (with Steam closed) or lets you copy it |
| **Thunderstore catalog** | Live `cities-skylines-ii` community, search/filters/sorting, 10 min cache + bundled offline snapshot |
| **Dependency-aware install** | Resolves the dependency tree, downloads zips, extracts safely (anti path-traversal), handles `BepInExPack` |
| **Skyve-style profiles** | Multiple profiles (Vanilla+, Modded, Test…), enable/duplicate/delete, application synced to `BepInEx/plugins` |
| **Updates** | Compares installed versions ↔ latest, single or bulk update |
| **Paradox Mods** | Reads `playset_config.json` / `mod_directory.json` in the prefix, activates playsets, per-mod on/off, old version cleanup, automatic backups |
| **Diagnostics** | 18 compatibility checks with automatic fixes + Linux/Proton notes (ProtonDB, logs, game patches…) |
| **Game launch** | `steam -applaunch 949230` (or via Flatpak) straight from the UI |

## 🔎 CS2 preflight and mod versions

- **Logs and crashes**: Diagnostics reads only the recent tail of `Player.log`, `Player-prev.log` and `Logs/*.log`, detecting error loops, crash dumps/reports, missing Paradox dependencies, mixed Harmony versions and mods built for a different game version. The multi-log viewer has filters and search.
- **Thunderstore**: up to 40 versions per mod; from **My mods** → **Versions** you can update or switch back to an older one. The enabled/disabled state is preserved and the previous version is replaced only after successful extraction.
- **Paradox**: the mod detail shows version history and changelog. If a version is already on disk (`pdx_mods`, `mods_subscribed`, `HOLD_*` folders) you can restore it with the game closed: Skyline backs up current folders to `.cache/Mods/.skyline-backups/`. The Paradox launcher may re-download the latest version on next launch; Skyline never downloads Paradox mods directly.

## 🧭 Recommended first-time setup

1. In Steam: **CS2 Properties → Compatibility → Proton Experimental** (or a recent GE-Proton).
2. **Launch the game once** (creates the Proton prefix) and open **Paradox Mods** in-game (initializes the local cache).
3. Open Skyline → **Diagnostics**: click *Install BepInEx*, then *Configure automatically* for the winhttp override (close Steam before the automatic fix, or copy the text into the launch options by hand).
4. Go to **Thunderstore**, install mods, manage them in **My mods** and **Profiles**.
5. **Launch game** from Skyline. If a mod doesn't load: `BepInEx/LogOutput.log` in the game folder.

## 📁 Where it stores things

| Item | Path (real mode) |
|---|---|
| Config | `~/.config/skyline-mm/config.json` |
| Profiles and mods | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| Catalog cache | `~/.cache/skyline-mm/catalog.json` |
| Installed app | `~/.local/share/skyline/` |
| Mods applied to the game | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Managed folders manifest | `BepInEx/plugins/.skyline-managed.json` |
| Paradox playset | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Safety guarantee**: applying a profile only removes folders listed in the
`.skyline-managed.json` manifest. Any manually added mod is untouched.
Every write to Steam/Paradox files first creates a `.bak-<timestamp>` backup.

## ⚠️ Important notes

- **Paradox playsets**: they are synced with the Paradox server when the game starts; local
  Skyline changes may be overwritten by in-game sync (the `.bak` backups have you covered).
  The JSON schema may change with patches: if unrecognized, Skyline shows it read-only
  instead of writing blindly.
- **Close Steam** when using the automatic launch options fix: Steam rewrites
  `localconfig.vdf` on exit and would revert the change.
- **After a CS2 patch** update code mods: old DLLs can crash the game.
- Avoid duplicates between Thunderstore and Paradox Mods of the same mod.

## 🗂️ Project structure

```
SkyintheLine/
├── skyline.py              # entrypoint
├── start-fedora.sh         # quick start from source
├── install.sh              # installer (copies to ~/.local/share/skyline + `skyline` command)
├── assets/icon.svg         # icon
├── app/
│   ├── server.py           # HTTP server + JSON API (stdlib only)
│   ├── config.py           # context/config (real or demo)
│   ├── steam.py            # Steam/Proton/launch options detection
│   ├── vdf.py              # Valve KeyValues parser + surgical writes
│   ├── bepinex.py          # BepInEx install from GitHub
│   ├── thunderstore.py     # catalog, dependencies, install/update
│   ├── profiles.py         # profiles + manifest-tracked application
│   ├── paradox.py          # Paradox playsets and cache in the prefix
│   ├── diagnostics.py      # compatibility checks + fixes
│   ├── demo.py             # realistic demo environment
│   └── util.py
├── static/                 # web UI (vanilla JS, no dependencies)
├── tests/test_regressions.py  # tests (stdlib only): python3 tests/test_regressions.py
└── data/catalog_snapshot.json  # offline fallback catalog (real data)
```

## 🆕 What's new in v0.2.0

- **Correct multi-account launch options detection**: reads `userdata/<SteamID64>/config/localconfig.vdf` (the per-account config that actually matters) with fallback to the global `config/config.vdf`; accounts without their own block inherit the global one. Fixed the false positive "winhttp override MISSING" when the override was already configured on another account.
- **Reliable automatic fix**: creates the `apps/949230` block if missing, updates the existing key without touching other apps (bug: the fix always failed when the key already existed), `.bak` backup and verified re-read.
- **winhttp diagnostics**: new per-source summary — which account/file has which value, with a "used by Skyline" badge and an explanation of why.
- **Steam account selector** in Settings (launch options): leave "Automatic" or force a specific account.
- **Steam config isolated per installation**: RPM and Flatpak don't contaminate each other; same-named WebStorage and shader cache blocks are not mistaken for the game's launch settings.
- **Responsive UI**: layout usable from 375px up, touch targets ≥44px, visible focus, `prefers-reduced-motion` respected.
- App version visible in the UI; Paradox diagnostics: working raw JSON summary; more robust demo startup.

## 🔧 Troubleshooting

| Problem | Solution |
|---|---|
| Mods don't load | Launch options: `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Diagnostics → fix) |
| BepInEx doesn't start | It needs **5.x win_x64**, not 6. Reinstall from Diagnostics |
| Crash after a game patch | Update mods (My mods → Update all) or disable them one by one |
| Game won't start with Proton | Try Proton Experimental / GE-Proton; verify game files; check ProtonDB |
| Mod log | `BepInEx/LogOutput.log` in the game folder |
| Proton log | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Library on another drive | Settings → path overrides (or `--steam-root`) |
| `skyline` command not found | `~/.local/bin` is not in your PATH: use `~/.local/bin/skyline` or add it to PATH |

## 🤝 Contributing

Use **GitHub Issues** to report problems or suggest features. Translations of this page are welcome.
Run the tests with:

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — made to play on Fedora without fighting Wine. 🐧*
