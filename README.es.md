# 🏙️ Skyline — Gestor de mods para Cities: Skylines II en Linux
[English](README.md) | [Italiano](README.it.md) | **Español** | [Português](README.pt.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md) | [Русский](README.ru.md)

Inspirado en **Skyve**, creado para **Fedora** (y cualquier distro Linux): gestiona
mods de **Thunderstore/BepInEx** y playsets de **Paradox Mods** para Cities: Skylines II ejecutado mediante
**Steam + Proton**, y resuelve automáticamente los problemas de compatibilidad de Linux.

- **Cero dependencias**: solo la biblioteca estándar de Python 3.9+ (ya instalada en Fedora).
- **Interfaz web local**: backend + UI en el navegador, sin Electron, sin servicios externos.
- **Seguro**: nunca toca mods instaladas manualmente; copias `.bak` antes de escribir en archivos de Steam/Paradox.

> Sin afiliación ni respaldo de Colossal Order, Paradox Interactive o Skyve.

---

## 📦 Instalación

Requisitos: Linux, Python 3.9+ y Steam con Cities: Skylines II (mediante Proton).

### Instalación rápida (recomendada)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

El script copia la aplicación en `~/.local/share/skyline`, crea el comando `skyline` en
`~/.local/bin` y una entrada en el menú de aplicaciones. Si `~/.local/bin` no está en tu `PATH`,
el script te avisará.

Luego ejecuta:

```bash
skyline
```

### Desde un clon local

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Sin instalar

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

¿Solo quieres probar la interfaz sin CS2 instalado?

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

Opciones útiles: `--port 9000`, `--game-path "/path/Cities Skylines II"`,
`--steam-root /mnt/games/Steam`, `--prefix-path /path/pfx` (para Lutris/Heroic).

### Actualizar / desinstalar

Para actualizar, vuelve a ejecutar el mismo comando de instalación (la configuración en `~/.config/skyline-mm` no se
toca). Para desinstalar:

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Funciones

| Función | Detalles |
|---|---|
| **Detección automática** | Steam nativo (RPM Fusion) y **Flatpak**, múltiples bibliotecas mediante `libraryfolders.vdf`, juego (appid 949230), prefijo Proton `compatdata/949230/pfx`, versión de Proton desde `CompatToolMapping`; las opciones de inicio se leen de la instalación de Steam a la que pertenece el juego |
| **BepInEx en un clic** | Descarga la última **BepInEx 5 win_x64** desde GitHub y la instala en la carpeta del juego (CS2 es Unity Mono: necesita 5, NO 6 IL2CPP) |
| **Corrección automática de winhttp** | La parte crítica en Proton: sin `WINEDLLOVERRIDES="winhttp=n,b" %command%` las mods no se cargan. Skyline lo escribe en las opciones de inicio (con Steam cerrado) o te permite copiarlo |
| **Catálogo de Thunderstore** | Comunidad `cities-skylines-ii` en vivo, búsqueda/filtros/ordenación, caché de 10 min + snapshot offline incluido |
| **Instalación con dependencias** | Resuelve el árbol de dependencias, descarga archivos zip, extrae de forma segura (anti path-traversal), gestiona `BepInExPack` |
| **Perfiles al estilo Skyve** | Varios perfiles (Vanilla+, Modded, Test…), activar/duplicar/eliminar, aplicación sincronizada con `BepInEx/plugins` |
| **Actualizaciones** | Compara versiones instaladas ↔ últimas, actualización individual o masiva |
| **Paradox Mods** | Lee `playset_config.json` / `mod_directory.json` en el prefijo, activa playsets, activar/desactivar por mod, limpieza de versiones antiguas, copias de seguridad automáticas |
| **Diagnóstico** | 18 comprobaciones de compatibilidad con correcciones automáticas + notas de Linux/Proton (ProtonDB, registros, parches del juego…) |
| **Inicio del juego** | `steam -applaunch 949230` (o mediante Flatpak) directamente desde la interfaz |

## 🔎 Preflight de CS2 y versiones de mods

- **Registros y fallos**: Diagnóstico lee solo la cola reciente de `Player.log`, `Player-prev.log` y `Logs/*.log`, detectando bucles de errores, volcados/informes de fallos, dependencias de Paradox faltantes, versiones de Harmony mezcladas y mods creadas para otra versión del juego. El visor multilog tiene filtros y búsqueda.
- **Thunderstore**: hasta 40 versiones por mod; desde **Mis mods** → **Versiones** puedes actualizar o volver a una versión anterior. El estado activado/desactivado se conserva y la versión anterior solo se sustituye tras una extracción correcta.
- **Paradox**: el detalle de la mod muestra el historial de versiones y el changelog. Si una versión ya está en el disco (`pdx_mods`, `mods_subscribed`, carpetas `HOLD_*`) puedes restaurarla con el juego cerrado: Skyline guarda las carpetas actuales en `.cache/Mods/.skyline-backups/`. El launcher de Paradox puede volver a descargar la última versión al siguiente inicio; Skyline nunca descarga mods de Paradox directamente.

## 🧭 Configuración inicial recomendada

1. En Steam: **Propiedades de CS2 → Compatibilidad → Proton Experimental** (o un GE-Proton reciente).
2. **Inicia el juego una vez** (crea el prefijo Proton) y abre **Paradox Mods** en el juego (inicializa la caché local).
3. Abre Skyline → **Diagnóstico**: haz clic en *Instalar BepInEx* y luego en *Configurar automáticamente* para el override de winhttp (cierra Steam antes de la corrección automática o copia el texto en las opciones de inicio a mano).
4. Ve a **Thunderstore**, instala mods y gestiónalas en **Mis mods** y **Perfiles**.
5. **Inicia el juego** desde Skyline. Si alguna mod no se carga: `BepInEx/LogOutput.log` en la carpeta del juego.

## 📁 Dónde guarda los datos

| Elemento | Ruta (modo real) |
|---|---|
| Configuración | `~/.config/skyline-mm/config.json` |
| Perfiles y mods | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| Caché del catálogo | `~/.cache/skyline-mm/catalog.json` |
| Aplicación instalada | `~/.local/share/skyline/` |
| Mods aplicadas al juego | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Manifiesto de carpetas gestionadas | `BepInEx/plugins/.skyline-managed.json` |
| Playset de Paradox | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Garantía de seguridad**: aplicar un perfil solo elimina las carpetas listadas en el
manifiesto `.skyline-managed.json`. Cualquier mod añadida a mano queda intacta.
Cada escritura en archivos de Steam/Paradox crea primero una copia `.bak-<timestamp>`.

## ⚠️ Notas importantes

- **Playsets de Paradox**: se sincronizan con el servidor de Paradox al iniciar el juego; los cambios
  locales de Skyline pueden ser sobrescritos por la sincronización del juego (las copias `.bak` te cubren).
  El esquema JSON puede cambiar con los parches: si no se reconoce, Skyline lo muestra en solo lectura
  en lugar de escribir a ciegas.
- **Cierra Steam** al usar la corrección automática de las opciones de inicio: Steam reescribe
  `localconfig.vdf` al salir y revertiría el cambio.
- **Después de un parche de CS2**, actualiza las mods de código: las DLL antiguas pueden provocar fallos en el juego.
- Evita duplicados de la misma mod entre Thunderstore y Paradox Mods.

## 🗂️ Estructura del proyecto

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

## 🆕 Novedades de la v0.2.0

- **Detección correcta de las opciones de inicio con varias cuentas**: lee `userdata/<SteamID64>/config/localconfig.vdf` (la configuración por cuenta que realmente importa) con respaldo en el `config/config.vdf` global; las cuentas sin bloque propio heredan el global. Corregido el falso positivo "winhttp override MISSING" cuando el override ya estaba configurado en otra cuenta.
- **Corrección automática fiable**: crea el bloque `apps/949230` si falta, actualiza la clave existente sin tocar otras apps (error: la corrección fallaba siempre cuando la clave ya existía), copia `.bak` y relectura verificada.
- **Diagnóstico de winhttp**: nuevo resumen por origen — qué cuenta/archivo tiene qué valor, con una insignia "usado por Skyline" y una explicación de por qué.
- **Selector de cuenta de Steam** en Ajustes (opciones de inicio): deja "Automático" o fuerza una cuenta concreta.
- **Configuración de Steam aislada por instalación**: RPM y Flatpak no se contaminan entre sí; los bloques WebStorage y shader cache con el mismo nombre no se confunden con los ajustes de inicio del juego.
- **Interfaz adaptable**: diseño utilizable desde 375px, áreas táctiles ≥44px, foco visible, `prefers-reduced-motion` respetado.
- Versión de la aplicación visible en la interfaz; diagnóstico de Paradox: resumen JSON sin procesar funcional; inicio del modo demo más robusto.

## 🔧 Solución de problemas

| Problema | Solución |
|---|---|
| Las mods no se cargan | Opciones de inicio: `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Diagnóstico → corregir) |
| BepInEx no arranca | Necesita **5.x win_x64**, no 6. Reinstálalo desde Diagnóstico |
| Cierre inesperado tras un parche del juego | Actualiza las mods (Mis mods → Actualizar todas) o desactívalas una a una |
| El juego no arranca con Proton | Prueba Proton Experimental / GE-Proton; verifica los archivos del juego; consulta ProtonDB |
| Registro de mods | `BepInEx/LogOutput.log` en la carpeta del juego |
| Registro de Proton | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Biblioteca en otro disco | Ajustes → overrides de rutas (o `--steam-root`) |
| Comando `skyline` no encontrado | `~/.local/bin` no está en tu PATH: usa `~/.local/bin/skyline` o añádelo al PATH |

## 🤝 Contribuir

Usa **GitHub Issues** para informar de problemas o proponer funciones. Las traducciones de esta página son bienvenidas.
Ejecuta las pruebas con:

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — hecho para jugar en Fedora sin pelearse con Wine. 🐧*
