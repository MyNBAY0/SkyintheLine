# 🏙️ Skyline — Mod-Manager für Cities: Skylines II unter Linux
[English](README.md) | [Italiano](README.it.md) | [Español](README.es.md) | [Português](README.pt.md) | **Deutsch** | [Français](README.fr.md) | [简体中文](README.zh-CN.md) | [Русский](README.ru.md)

Inspiriert von **Skyve**, gebaut für **Fedora** (und jede Linux-Distribution): verwaltet
**Thunderstore/BepInEx**-Mods und **Paradox Mods**-Playsets für Cities: Skylines II unter
**Steam + Proton** und kümmert sich automatisch um die typischen Linux-Kompatibilitätsfallen.

- **Keine Abhängigkeiten**: nur die Standardbibliothek von Python 3.9+ (unter Fedora bereits installiert).
- **Lokale Weboberfläche**: Backend + UI im Browser, kein Electron, kein externer Dienst.
- **Sicher**: fasst manuell installierte Mods nie an; `.bak`-Backups vor jedem Schreiben in Steam-/Paradox-Dateien.

> Nicht mit Colossal Order, Paradox Interactive oder Skyve verbunden oder von ihnen unterstützt.

---

## 📦 Installation

Voraussetzungen: Linux, Python 3.9+ und Steam mit Cities: Skylines II (über Proton).

### Schnellinstallation (empfohlen)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

Das Skript kopiert die App nach `~/.local/share/skyline`, legt den Befehl `skyline` in
`~/.local/bin` und einen Eintrag im Anwendungsmenü an. Ist `~/.local/bin` nicht in deinem `PATH`,
weist das Skript dich darauf hin.

Dann ausführen:

```bash
skyline
```

### Aus einem lokalen Checkout

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Ohne Installation

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

Du möchtest die Oberfläche nur testen, ohne CS2 installiert zu haben?

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

Nützliche Optionen: `--port 9000`, `--game-path "/path/Cities Skylines II"`,
`--steam-root /mnt/games/Steam`, `--prefix-path /path/pfx` (für Lutris/Heroic).

### Aktualisieren / Deinstallieren

Zum Aktualisieren denselben Installationsbefehl erneut ausführen (die Konfiguration in
`~/.config/skyline-mm` bleibt unangetastet). Zum Deinstallieren:

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Funktionen

| Funktion | Details |
|---|---|
| **Automatische Erkennung** | Natives Steam (RPM Fusion) und **Flatpak**, mehrere Bibliotheken über `libraryfolders.vdf`, Spiel (AppID 949230), Proton-Präfix `compatdata/949230/pfx`, Proton-Version aus `CompatToolMapping`; Launch Options werden aus der Steam-Installation gelesen, der das Spiel gehört |
| **BepInEx per Klick** | Lädt das neueste **BepInEx 5 win_x64** von GitHub herunter und installiert es in den Spielordner (CS2 ist Unity Mono: Es braucht 5, NICHT 6 IL2CPP) |
| **Automatischer winhttp-Fix** | Der kritische Punkt unter Proton: Ohne `WINEDLLOVERRIDES="winhttp=n,b" %command%` laden Mods nicht. Skyline schreibt es in die Launch Options (bei geschlossenem Steam) oder lässt dich den Text kopieren |
| **Thunderstore-Katalog** | Live-Community `cities-skylines-ii`, Suche/Filter/Sortierung, 10-Min.-Cache + mitgelieferter Offline-Snapshot |
| **Installation inkl. Abhängigkeiten** | Löst den Abhängigkeitsbaum auf, lädt ZIPs herunter, entpackt sicher (Schutz vor Path Traversal), behandelt `BepInExPack` |
| **Profile im Skyve-Stil** | Mehrere Profile (Vanilla+, Modded, Test…), aktivieren/duplizieren/löschen, Anwendung mit `BepInEx/plugins` synchronisiert |
| **Updates** | Vergleicht installierte Versionen ↔ neueste, Einzel- oder Sammelupdate |
| **Paradox Mods** | Liest `playset_config.json` / `mod_directory.json` im Präfix, aktiviert Playsets, Ein/Aus pro Mod, Bereinigung alter Versionen, automatische Backups |
| **Diagnose** | 18 Kompatibilitätsprüfungen mit automatischen Korrekturen + Linux-/Proton-Hinweise (ProtonDB, Logs, Spiel-Patches…) |
| **Spielstart** | `steam -applaunch 949230` (oder über Flatpak) direkt aus der UI |

## 🔎 CS2-Preflight und Mod-Versionen

- **Protokolle und Abstürze**: Die Diagnose liest nur den neuesten Abschnitt von `Player.log`, `Player-prev.log` und `Logs/*.log` und erkennt Fehlerschleifen, Absturz-Dumps/-Berichte, fehlende Paradox-Abhängigkeiten, gemischte Harmony-Versionen und Mods für eine andere Spielversion. Der Multi-Log-Viewer bietet Filter und Suche.
- **Thunderstore**: bis zu 40 Versionen pro Mod; unter **Meine Mods** → **Versionen** kannst du aktualisieren oder zu einer älteren Version zurückkehren. Der Aktiv-/Inaktiv-Status bleibt erhalten und die vorherige Version wird erst nach erfolgreichem Entpacken ersetzt.
- **Paradox**: Die Mod-Details zeigen Versionsverlauf und Changelog. Ist eine Version bereits auf der Festplatte (`pdx_mods`, `mods_subscribed`, `HOLD_*`-Ordner), kannst du sie bei geschlossenem Spiel wiederherstellen: Skyline sichert die aktuellen Ordner nach `.cache/Mods/.skyline-backups/`. Der Paradox-Launcher kann beim nächsten Start die neueste Version erneut herunterladen; Skyline lädt Paradox-Mods nie direkt herunter.

## 🧭 Empfohlenes Erst-Setup

1. In Steam: **CS2-Eigenschaften → Kompatibilität → Proton Experimental** (oder ein aktuelles GE-Proton).
2. **Das Spiel einmal starten** (erstellt das Proton-Präfix) und **Paradox Mods** im Spiel öffnen (initialisiert den lokalen Cache).
3. Skyline öffnen → **Diagnose**: auf *BepInEx installieren* klicken, dann auf *Automatisch konfigurieren* für den winhttp-Override (Steam vor der automatischen Korrektur schließen oder den Text von Hand in die Launch Options kopieren).
4. Zu **Thunderstore** gehen, Mods installieren und sie unter **Meine Mods** und **Profile** verwalten.
5. **Spiel starten** aus Skyline. Lädt eine Mod nicht: `BepInEx/LogOutput.log` im Spielordner prüfen.

## 📁 Wo es Daten speichert

| Element | Pfad (echter Modus) |
|---|---|
| Konfiguration | `~/.config/skyline-mm/config.json` |
| Profile und Mods | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| Katalog-Cache | `~/.cache/skyline-mm/catalog.json` |
| Installierte App | `~/.local/share/skyline/` |
| Aufs Spiel angewendete Mods | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Manifest verwalteter Ordner | `BepInEx/plugins/.skyline-managed.json` |
| Paradox-Playset | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Sicherheitsgarantie**: Das Anwenden eines Profils entfernt nur Ordner, die im Manifest
`.skyline-managed.json` aufgeführt sind. Jede manuell hinzugefügte Mod bleibt unangetastet.
Vor jedem Schreiben in Steam-/Paradox-Dateien wird zuerst ein `.bak-<timestamp>`-Backup erstellt.

## ⚠️ Wichtige Hinweise

- **Paradox-Playsets**: Sie werden beim Spielstart mit dem Paradox-Server synchronisiert; lokale
  Skyline-Änderungen können vom In-Game-Sync überschrieben werden (die `.bak`-Backups fangen das auf).
  Das JSON-Schema kann sich mit Patches ändern: Wird es nicht erkannt, zeigt Skyline es schreibgeschützt
  an, statt blind zu schreiben.
- **Steam schließen** bei der automatischen Korrektur der Launch Options: Steam schreibt
  `localconfig.vdf` beim Beenden neu und würde die Änderung rückgängig machen.
- **Nach einem CS2-Patch** Code-Mods aktualisieren: Alte DLLs können das Spiel zum Absturz bringen.
- Doppelte Mods zwischen Thunderstore und Paradox Mods derselben Mod vermeiden.

## 🗂️ Projektstruktur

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

## 🆕 Neu in v0.2.0

- **Korrekte Multi-Account-Erkennung der Launch Options**: liest `userdata/<SteamID64>/config/localconfig.vdf` (die accountbezogene Konfiguration, auf die es tatsächlich ankommt) mit Fallback auf die globale `config/config.vdf`; Accounts ohne eigenen Block erben die globale. Behebt das falsche Ergebnis „winhttp-Override FEHLT“, wenn der Override bereits bei einem anderen Account konfiguriert war.
- **Zuverlässige automatische Korrektur**: legt den Block `apps/949230` bei Bedarf an, aktualisiert den vorhandenen Schlüssel ohne Änderungen an anderen Apps (Bug: Die Korrektur schlug immer fehl, wenn der Schlüssel bereits existierte), `.bak`-Backup und verifiziertes erneutes Lesen.
- **winhttp-Diagnose**: neue Zusammenfassung pro Quelle – welcher Account/welche Datei welchen Wert hat, mit dem Badge „von Skyline verwendet“ und einer Erklärung, warum.
- **Steam-Account-Auswahl** in den Einstellungen (Launch Options): auf „Automatisch“ lassen oder einen bestimmten Account erzwingen.
- **Steam-Konfiguration pro Installation getrennt**: RPM und Flatpak vermischen sich nicht; gleichnamige WebStorage- und Shader-Cache-Blöcke werden nicht mit den Starteinstellungen des Spiels verwechselt.
- **Responsive UI**: Layout ab 375 px nutzbar, Touch-Ziele ≥44 px, sichtbarer Fokus, `prefers-reduced-motion` wird respektiert.
- App-Version in der Oberfläche sichtbar; Paradox-Diagnose: funktionierende Zusammenfassung des rohen JSON; robusterer Demo-Start.

## 🔧 Fehlerbehebung

| Problem | Lösung |
|---|---|
| Mods laden nicht | Launch Options: `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Diagnose → Korrektur) |
| BepInEx startet nicht | Braucht **5.x win_x64**, nicht 6. In der Diagnose neu installieren |
| Absturz nach einem Spiel-Patch | Mods aktualisieren (Meine Mods → Alle aktualisieren) oder einzeln deaktivieren |
| Spiel startet nicht mit Proton | Proton Experimental / GE-Proton versuchen; Spieldateien überprüfen; ProtonDB prüfen |
| Mod-Log | `BepInEx/LogOutput.log` im Spielordner |
| Proton-Log | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Bibliothek auf anderem Laufwerk | Einstellungen → Pfad-Overrides (oder `--steam-root`) |
| Befehl `skyline` nicht gefunden | `~/.local/bin` ist nicht in deinem PATH: `~/.local/bin/skyline` verwenden oder zu PATH hinzufügen |

## 🤝 Mitwirken

Nutze **GitHub Issues**, um Probleme zu melden oder Funktionen vorzuschlagen. Übersetzungen dieser Seite sind willkommen.
Tests ausführen mit:

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — gemacht, um auf Fedora zu spielen, ohne mit Wine zu kämpfen. 🐧*
