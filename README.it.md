# 🏙️ Skyline — Mod manager per Cities: Skylines II su Linux

[English](README.md) | **Italiano** | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md) | [Русский](README.ru.md)

Ispirato a **Skyve**, pensato per **Fedora** (e qualunque distro Linux): gestisce le mod
**Thunderstore/BepInEx** e i **playset Paradox Mods** di Cities: Skylines II che gira via
**Steam + Proton**, risolvendo automaticamente le insidie di compatibilità Linux.

- **Zero dipendenze**: solo libreria standard di Python 3.9+ (su Fedora è già installato).
- **Interfaccia web locale**: backend + UI nel browser, nessun Electron, nessun servizio esterno.
- **Sicuro**: non tocca mai le mod aggiunte a mano; backup `.bak` prima di ogni scrittura nei file di Steam/Paradox.

> Progetto non affiliato né approvato da Colossal Order, Paradox Interactive o Skyve.

---

## 📦 Installazione

Requisiti: Linux, Python 3.9+ e Steam con Cities: Skylines II (via Proton).

### Installazione rapida (consigliata)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

Lo script copia l'app in `~/.local/share/skyline`, crea il comando `skyline` in
`~/.local/bin` e una voce nel menu applicazioni. Se `~/.local/bin` non è nel `PATH`,
lo script te lo segnala.

Poi avvia:

```bash
skyline
```

### Da checkout locale

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Senza installare

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# oppure: python3 skyline.py
```

Vuoi solo provare l'interfaccia senza avere CS2 installato?

```bash
./start-fedora.sh --demo --no-browser   # ambiente demo: Steam finto, BepInEx e mod VERE
```

Opzioni utili: `--port 9000`, `--game-path "/percorso/Cities Skylines II"`,
`--steam-root /mnt/giochi/Steam`, `--prefix-path /percorso/pfx` (per Lutris/Heroic).

### Aggiornare / disinstallare

Per aggiornare riesegui lo stesso comando di installazione (la configurazione in
`~/.config/skyline-mm` non viene toccata). Per disinstallare:

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Cosa fa

| Funzione | Dettagli |
|---|---|
| **Rilevamento automatico** | Steam nativo (RPM Fusion) e **Flatpak**, librerie multiple via `libraryfolders.vdf`, gioco (appid 949230), prefisso Proton `compatdata/949230/pfx`, versione Proton da `CompatToolMapping`; le launch options sono lette dall'installazione Steam che gestisce il gioco |
| **BepInEx con un clic** | Scarica l'ultima **BepInEx 5 win_x64** da GitHub e la installa nella cartella del gioco (CS2 è Unity Mono: serve la 5, NON la 6 IL2CPP) |
| **Fix winhttp automatico** | Il punto critico su Proton: senza `WINEDLLOVERRIDES="winhttp=n,b" %command%` le mod non si caricano. Skyline lo scrive nelle launch options (a Steam chiuso) o te lo fa copiare |
| **Catalogo Thunderstore** | Community `cities-skylines-ii` in tempo reale, ricerca/filtri/ordinamenti, cache 10 min + snapshot offline incluso |
| **Installazione con dipendenze** | Risolve l'albero delle dipendenze, scarica gli zip, estrae in modo sicuro (anti path-traversal), gestisce `BepInExPack` |
| **Profili stile Skyve** | Profili multipli (Vanilla+, Moddato, Test…), attiva/duplica/elimina, applicazione sincronizzata a `BepInEx/plugins` |
| **Aggiornamenti** | Confronto versioni installate ↔ latest, aggiornamento singolo o massivo |
| **Paradox Mods** | Legge `playset_config.json` / `mod_directory.json` nel prefisso, attiva playset, on/off per mod, pulizia versioni vecchie, backup automatici |
| **Diagnostica** | 18 controlli di compatibilità con fix automatici + note Linux/Proton (ProtonDB, log, patch del gioco…) |
| **Avvio gioco** | `steam -applaunch 949230` (o via Flatpak) direttamente dalla UI |

## 🔎 Preflight CS2 e versioni delle mod

- **Log e crash**: la Diagnostica legge solo la coda recente di `Player.log`, `Player-prev.log` e `Logs/*.log`, rilevando loop di errori, dump/report di crash, dipendenze Paradox mancanti, versioni Harmony miste e mod costruite per una versione diversa del gioco. Il viewer multi-log ha filtri e ricerca.
- **Thunderstore**: fino a 40 versioni per mod; da **Le mie mod** → **Versioni** puoi aggiornare o tornare a una versione precedente. Lo stato attivo/disattivato resta invariato e la versione precedente viene sostituita solo dopo un'estrazione riuscita.
- **Paradox**: il dettaglio mod mostra storico versioni e changelog. Se una versione è già presente su disco (`pdx_mods`, `mods_subscribed`, cartelle `HOLD_*`) puoi ripristinarla con il gioco chiuso: Skyline salva le cartelle attuali in `.cache/Mods/.skyline-backups/`. Il launcher Paradox può riscaricare la versione più recente al prossimo avvio; Skyline non scarica mai mod Paradox direttamente.

## 🧭 Prima configurazione consigliata

1. In Steam: **Proprietà di CS2 → Compatibilità → Proton Experimental** (o GE-Proton recente).
2. **Avvia il gioco una volta** (crea il prefisso Proton) e apri **Paradox Mods** in-game (inizializza la cache locale).
3. Apri Skyline → **Diagnostica**: premi *Installa BepInEx*, poi *Configura automaticamente* per l'override winhttp (chiudi Steam prima del fix automatico, oppure copia il testo nelle launch options a mano).
4. Vai su **Thunderstore**, installa le mod, gestiscile in **Le mie mod** e **Profili**.
5. **Avvia gioco** da Skyline. Se una mod non parte: `BepInEx/LogOutput.log` nella cartella del gioco.

## 📁 Dove mette le cose

| Cosa | Percorso (modalità reale) |
|---|---|
| Config | `~/.config/skyline-mm/config.json` |
| Profili e mod | `~/.local/share/skyline-mm/profiles/<profilo>/plugins/` |
| Cache catalogo | `~/.cache/skyline-mm/catalog.json` |
| App installata | `~/.local/share/skyline/` |
| Mod applicate al gioco | `<libreria>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Manifest cartelle gestite | `BepInEx/plugins/.skyline-managed.json` |
| Playset Paradox | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Garanzia di sicurezza**: l'applicazione di un profilo rimuove *solo* le cartelle elencate
nel manifest `.skyline-managed.json`. Qualsiasi mod aggiunta manualmente è intoccabile.
Ogni scrittura su file Steam/Paradox crea prima un backup `.bak-<timestamp>`.

## ⚠️ Note importanti

- **Playset Paradox**: sono sincronizzati col server Paradox all'avvio del gioco; le modifiche
  locali di Skyline possono essere sovrascritte dalla sync in-game (i backup `.bak` ti coprono).
  Lo schema dei JSON può cambiare con le patch: se non viene riconosciuto, Skyline lo mostra
  in sola lettura invece di scrivere alla cieca.
- **Steam chiuso** quando usi il fix automatico delle launch options: Steam riscrive
  `localconfig.vdf` all'uscita e annullerebbe la modifica.
- **Dopo una patch di CS2** aggiorna le mod codice: DLL vecchie possono crashare il gioco.
- Evita doppioni tra Thunderstore e Paradox Mods della stessa mod.

## 🗂️ Struttura del progetto

```
SkyintheLine/
├── skyline.py              # entrypoint
├── start-fedora.sh         # avvio rapido dal sorgente
├── install.sh              # installer (copia in ~/.local/share/skyline + comando `skyline`)
├── assets/icon.svg         # icona
├── app/
│   ├── server.py           # HTTP server + API JSON (solo stdlib)
│   ├── config.py           # contesto/config (reale o demo)
│   ├── steam.py            # rilevamento Steam/Proton/launch options
│   ├── vdf.py              # parser Valve KeyValues + scrittura chirurgica
│   ├── bepinex.py          # installazione BepInEx da GitHub
│   ├── thunderstore.py     # catalogo, dipendenze, install/update
│   ├── profiles.py         # profili + applicazione manifest-tracked
│   ├── paradox.py          # playset e cache Paradox nel prefisso
│   ├── diagnostics.py      # controlli compatibilità + fix
│   ├── demo.py             # ambiente demo realistico
│   └── util.py
├── static/                 # UI web (vanilla JS, nessuna dipendenza)
├── tests/test_regressions.py  # test (solo stdlib): python3 tests/test_regressions.py
└── data/catalog_snapshot.json  # catalogo offline di fallback (dati reali)
```

## 🆕 Novità v0.2.0

- **Rilevamento launch options multi-account corretto**: legge `userdata/<SteamID64>/config/localconfig.vdf` (configurazione per-account, quella che conta davvero) con fallback a `config/config.vdf` globale; gli account senza blocco proprio ereditano quello globale. Risolto il falso positivo «Override winhttp MANCANTE» quando l'override era già configurato su un altro account.
- **Fix automatico affidabile**: crea il blocco `apps/949230` se manca, aggiorna la chiave esistente senza toccare le altre app (bug: prima il fix falliva sempre su chiave già presente), backup `.bak` e rilettura verificata.
- **Diagnostica winhttp**: nuovo riepilogo per sorgente — quale account/file ha quale valore, con badge «usato da Skyline» e spiegazione del perché.
- **Selettore account Steam** in Impostazioni (launch options): lascia «Automatico» o forza un account specifico.
- **Config Steam isolata per installazione**: RPM e Flatpak non si contaminano; i blocchi omonimi di WebStorage e shader cache non vengono scambiati per le impostazioni di avvio del gioco.
- **UI responsive**: layout utilizzabile da 375px in su, target touch ≥44px, focus visibile, rispetto di `prefers-reduced-motion`.
- Versione dell'app visibile in interfaccia; diagnostica Paradox: riepilogo JSON grezzo funzionante; avvio demo più robusto.

## 🔧 Troubleshooting

| Problema | Soluzione |
|---|---|
| Le mod non si caricano | Launch options: `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Diagnostica → fix) |
| BepInEx non parte | Serve la **5.x win_x64**, non la 6. Reinstalla dalla Diagnostica |
| Crash dopo patch del gioco | Aggiorna le mod (Le mie mod → Aggiorna tutte) o disattivale una a una |
| Gioco non parte con Proton | Prova Proton Experimental / GE-Proton; verifica i file di gioco; guarda ProtonDB |
| Log delle mod | `BepInEx/LogOutput.log` nella cartella del gioco |
| Log di Proton | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Libreria su altro disco | Impostazioni → override percorsi (o `--steam-root`) |
| Comando `skyline` non trovato | `~/.local/bin` non è nel PATH: usa `~/.local/bin/skyline` o aggiungilo al PATH |

## 🤝 Contribuire

Usa le **GitHub Issues** per segnalare problemi o proporre funzionalità. Le traduzioni di questa pagina sono benvenute.
I test si eseguono con:

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — fatto per giocare su Fedora senza impazzire con Wine. 🐧*
