# 🏙️ Skyline — менеджер модов для Cities: Skylines II на Linux
[English](README.md) | [Italiano](README.it.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md) | **Русский**

Вдохновлён **Skyve**, создан для **Fedora** (и любого дистрибутива Linux): управляет
модами **Thunderstore/BepInEx** и плейсетами **Paradox Mods** для Cities: Skylines II, работающей через
**Steam + Proton**, автоматически решая типичные проблемы совместимости Linux.

- **Без зависимостей**: только стандартная библиотека Python 3.9+ (уже установлена в Fedora).
- **Локальный веб-интерфейс**: бэкенд + интерфейс в браузере, без Electron и внешних сервисов.
- **Безопасность**: никогда не трогает установленные вручную моды; резервные копии `.bak` перед любой записью в файлы Steam/Paradox.

> Не связан с Colossal Order, Paradox Interactive или Skyve и не одобрен ими.

---

## 📦 Установка

Требования: Linux, Python 3.9+ и Steam с Cities: Skylines II (через Proton).

### Быстрая установка (рекомендуется)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

Скрипт копирует приложение в `~/.local/share/skyline`, создаёт команду `skyline` в
`~/.local/bin` и пункт меню приложений. Если `~/.local/bin` отсутствует в вашем `PATH`,
скрипт сообщит об этом.

Затем запустите:

```bash
skyline
```

### Из локальной копии

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Без установки

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

Хотите просто попробовать интерфейс без установленной CS2?

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

Полезные параметры: `--port 9000`, `--game-path "/path/Cities Skylines II"`,
`--steam-root /mnt/games/Steam`, `--prefix-path /path/pfx` (для Lutris/Heroic).

### Обновление / удаление

Для обновления повторно запустите ту же команду установки (конфигурация в `~/.config/skyline-mm` не
затрагивается). Для удаления:

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Возможности

| Возможность | Подробности |
|---|---|
| **Автоопределение** | Нативный Steam (RPM Fusion) и **Flatpak**, несколько библиотек через `libraryfolders.vdf`, игра (appid 949230), префикс Proton `compatdata/949230/pfx`, версия Proton из `CompatToolMapping`; параметры запуска читаются из установки Steam, которой принадлежит игра |
| **BepInEx в один клик** | Загружает последний **BepInEx 5 win_x64** с GitHub и устанавливает его в папку игры (CS2 — Unity Mono: нужен 5, NOT 6 IL2CPP) |
| **Автоматическое исправление winhttp** | Критический момент в Proton: без `WINEDLLOVERRIDES="winhttp=n,b" %command%` моды не загружаются. Skyline записывает его в параметры запуска (при закрытом Steam) или позволяет скопировать |
| **Каталог Thunderstore** | Живое сообщество `cities-skylines-ii`, поиск/фильтры/сортировка, кэш на 10 мин + встроенный офлайн-снимок |
| **Установка с учётом зависимостей** | Разрешает дерево зависимостей, скачивает архивы, безопасно распаковывает (защита от path traversal), обрабатывает `BepInExPack` |
| **Профили в стиле Skyve** | Несколько профилей (Vanilla+, Modded, Test…), включение/дублирование/удаление, применение синхронизируется с `BepInEx/plugins` |
| **Обновления** | Сравнивает установленные версии ↔ последние, обновление по одной или все сразу |
| **Paradox Mods** | Читает `playset_config.json` / `mod_directory.json` в префиксе, активирует плейсеты, включение/отключение модов, очистка старых версий, автоматические резервные копии |
| **Диагностика** | 18 проверок совместимости с автоматическими исправлениями + примечания по Linux/Proton (ProtonDB, журналы, патчи игры…) |
| **Запуск игры** | `steam -applaunch 949230` (или через Flatpak) прямо из интерфейса |

## 🔎 Предварительная проверка CS2 и версии модов

- **Логи и сбои**: диагностика читает только недавний хвост `Player.log`, `Player-prev.log` и `Logs/*.log`, выявляя циклы ошибок, дампы/отчёты о сбоях, отсутствующие зависимости Paradox, смешанные версии Harmony и моды для другой версии игры. Просмотрщик нескольких логов поддерживает фильтры и поиск.
- **Thunderstore**: до 40 версий на мод; в разделе **Мои моды** → **Версии** можно обновить мод или вернуться к более старой версии. Состояние включения/выключения сохраняется, а предыдущая версия заменяется только после успешного распаковывания.
- **Paradox**: в деталях мода показаны история версий и журнал изменений. Если версия уже есть на диске (`pdx_mods`, `mods_subscribed`, папки `HOLD_*`), её можно восстановить при закрытой игре: Skyline сохраняет текущие папки в `.cache/Mods/.skyline-backups/`. Paradox Launcher может снова загрузить последнюю версию при следующем запуске; Skyline никогда не загружает моды Paradox напрямую.

## 🧭 Рекомендуемая настройка при первом запуске

1. В Steam: **Свойства CS2 → Совместимость → Proton Experimental** (или свежий GE-Proton).
2. **Запустите игру один раз** (создастся префикс Proton) и откройте **Paradox Mods** в игре (инициализируется локальный кэш).
3. Откройте Skyline → **Диагностика**: нажмите *Установить BepInEx*, затем *Настроить автоматически* для переопределения winhttp (закройте Steam перед автоматическим исправлением или скопируйте текст в параметры запуска вручную).
4. Перейдите в **Thunderstore**, установите моды, управляйте ими в **Мои моды** и **Профили**.
5. **Запустите игру** из Skyline. Если мод не загружается: `BepInEx/LogOutput.log` в папке игры.

## 📁 Где хранятся данные

| Элемент | Путь (реальный режим) |
|---|---|
| Конфигурация | `~/.config/skyline-mm/config.json` |
| Профили и моды | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| Кэш каталога | `~/.cache/skyline-mm/catalog.json` |
| Установленное приложение | `~/.local/share/skyline/` |
| Моды, применённые к игре | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Манифест управляемых папок | `BepInEx/plugins/.skyline-managed.json` |
| Плейсет Paradox | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Гарантия безопасности**: применение профиля удаляет только папки, перечисленные в
манифесте `.skyline-managed.json`. Любой добавленный вручную мод остаётся нетронутым.
Перед каждой записью в файлы Steam/Paradox сначала создаётся резервная копия `.bak-<timestamp>`.

## ⚠️ Важные примечания

- **Плейсеты Paradox**: они синхронизируются с сервером Paradox при запуске игры; локальные
  изменения Skyline могут быть перезаписаны внутриигровой синхронизацией (резервные копии `.bak` вас
  выручат). Схема JSON может меняться с патчами: если она не распознана, Skyline показывает файл
  только для чтения, а не записывает вслепую.
- **Закройте Steam** при использовании автоматического исправления параметров запуска: Steam перезаписывает
  `localconfig.vdf` при выходе и отменил бы изменение.
- **После патча CS2** обновляйте моды с кодом: старые DLL могут привести к падению игры.
- Избегайте дублирования одного и того же мода из Thunderstore и Paradox Mods.

## 🗂️ Структура проекта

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

## 🆕 Что нового в v0.2.0

- **Корректное определение параметров запуска для нескольких аккаунтов**: читает `userdata/<SteamID64>/config/localconfig.vdf` (конфигурацию конкретного аккаунта, которая действительно важна) с откатом к глобальному `config/config.vdf`; аккаунты без собственного блока наследуют глобальный. Исправлено ложное срабатывание «winhttp override MISSING», когда переопределение уже было настроено на другом аккаунте.
- **Надёжное автоматическое исправление**: создаёт блок `apps/949230`, если его нет, обновляет существующий ключ, не затрагивая другие приложения (ошибка: исправление всегда завершалось неудачей, если ключ уже существовал), резервная копия `.bak` и проверенное повторное чтение.
- **Диагностика winhttp**: новая сводка по источникам — в каком аккаунте/файле какое значение, со значком «используется Skyline» и объяснением почему.
- **Выбор аккаунта Steam** в настройках (параметры запуска): оставьте «Автоматически» или укажите конкретный аккаунт.
- **Конфигурация Steam изолирована по установкам**: RPM и Flatpak не смешиваются; блоки WebStorage и кэша шейдеров с одинаковыми именами не принимаются за параметры запуска игры.
- **Адаптивный интерфейс**: вёрстка пригодна для использования от 375px, сенсорные цели ≥44px, видимый фокус, поддержка `prefers-reduced-motion`.
- Версия приложения видна в интерфейсе; диагностика Paradox: работающая сводка исходного JSON; более надёжный запуск деморежима.

## 🔧 Устранение неполадок

| Проблема | Решение |
|---|---|
| Моды не загружаются | Параметры запуска: `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Диагностика → исправить) |
| BepInEx не запускается | Нужен **5.x win_x64**, а не 6. Переустановите из Диагностики |
| Падение после патча игры | Обновите моды (Мои моды → Обновить все) или отключайте их по одному |
| Игра не запускается с Proton | Попробуйте Proton Experimental / GE-Proton; проверьте целостность файлов игры; посмотрите ProtonDB |
| Журнал модов | `BepInEx/LogOutput.log` в папке игры |
| Журнал Proton | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Библиотека на другом диске | Настройки → переопределение путей (или `--steam-root`) |
| Команда `skyline` не найдена | `~/.local/bin` отсутствует в PATH: используйте `~/.local/bin/skyline` или добавьте его в PATH |

## 🤝 Участие в проекте

Используйте **GitHub Issues** для сообщений о проблемах или предложений возможностей. Переводы этой страницы приветствуются.
Запустите тесты:

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — создан, чтобы играть на Fedora без борьбы с Wine. 🐧*
