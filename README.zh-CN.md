# 🏙️ Skyline — Linux 版 Cities: Skylines II 模组管理器
[English](README.md) | [Italiano](README.it.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | **简体中文** | [Русский](README.ru.md)

灵感来自 **Skyve**，专为 **Fedora**（以及任何 Linux 发行版）打造：为通过 **Steam + Proton** 运行的 Cities: Skylines II 管理 **Thunderstore/BepInEx** 模组和 **Paradox Mods** playset，并自动处理 Linux 下的各种兼容性问题。

- **零依赖**：仅使用 Python 3.9+ 标准库（Fedora 已自带）。
- **本地 Web 界面**：后端 + 浏览器 UI，无需 Electron，无外部服务。
- **安全**：绝不触碰手动安装的模组；写入任何 Steam/Paradox 文件前都会先创建 `.bak` 备份。

> 与 Colossal Order、Paradox Interactive 或 Skyve 无关联，也未获其认可。

---

## 📦 安装

要求：Linux、Python 3.9+ 以及安装了 Cities: Skylines II 的 Steam（通过 Proton 运行）。

### 快速安装（推荐）

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

该脚本会将应用复制到 `~/.local/share/skyline`，在 `~/.local/bin` 中创建 `skyline` 命令，并添加应用菜单项。如果 `~/.local/bin` 不在你的 `PATH` 中，脚本会给出提示。

然后运行：

```bash
skyline
```

### 从本地检出运行

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### 免安装运行

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

只想在未安装 CS2 的情况下体验界面？

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

实用选项：`--port 9000`、`--game-path "/path/Cities Skylines II"`、`--steam-root /mnt/games/Steam`、`--prefix-path /path/pfx`（用于 Lutris/Heroic）。

### 更新 / 卸载

要更新，请重新运行相同的安装命令（`~/.config/skyline-mm` 中的配置不受影响）。要卸载：

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ 功能

| 功能 | 详情 |
|---|---|
| **自动检测** | 原生 Steam（RPM Fusion）和 **Flatpak**，通过 `libraryfolders.vdf` 支持多个库、游戏（appid 949230）、Proton 前缀 `compatdata/949230/pfx`、从 `CompatToolMapping` 读取 Proton 版本；launch options 从拥有该游戏的 Steam 安装中读取 |
| **一键安装 BepInEx** | 从 GitHub 下载最新的 **BepInEx 5 win_x64** 并安装到游戏文件夹（CS2 使用 Unity Mono：需要 5，而不是 6 IL2CPP） |
| **自动修复 winhttp** | Proton 上的关键问题：没有 `WINEDLLOVERRIDES="winhttp=n,b" %command%`，模组就不会加载。Skyline 会将其写入 launch options（需关闭 Steam），或让你手动复制 |
| **Thunderstore 目录** | 实时 `cities-skylines-ii` 社区，支持搜索/筛选/排序，10 分钟缓存 + 内置离线快照 |
| **依赖感知安装** | 解析依赖树，下载 zip，安全解压（防路径穿越），处理 `BepInExPack` |
| **Skyve 风格配置档** | 多个配置档（Vanilla+、Modded、Test…），启用/复制/删除，应用时同步到 `BepInEx/plugins` |
| **更新** | 比较已安装版本 ↔ 最新版本，支持单个或批量更新 |
| **Paradox Mods** | 读取前缀中的 `playset_config.json` / `mod_directory.json`，激活 playset，逐个模组开/关，清理旧版本，自动备份 |
| **诊断** | 18 项兼容性检查及自动修复 + Linux/Proton 说明（ProtonDB、日志、游戏更新…） |
| **启动游戏** | 直接从界面执行 `steam -applaunch 949230`（或通过 Flatpak） |

## 🔎 CS2 预检与模组版本

- **日志与崩溃**：诊断仅读取 `Player.log`、`Player-prev.log` 和 `Logs/*.log` 的最近尾部，检测错误循环、崩溃转储/报告、缺失的 Paradox 依赖项、混用的 Harmony 版本以及面向不同游戏版本的模组。多日志查看器支持筛选和搜索。
- **Thunderstore**：每个模组最多保留 40 个版本；在**我的模组** → **版本**中可更新或回退到旧版本。启用/禁用状态会被保留，只有解压成功后才替换旧版本。
- **Paradox**：模组详情显示版本历史和更新日志。如果某个版本已存在于本地磁盘（`pdx_mods`、`mods_subscribed`、`HOLD_*` 文件夹），可以在关闭游戏后恢复：Skyline 会将当前文件夹备份到 `.cache/Mods/.skyline-backups/`。Paradox 启动器下次启动时可能会重新下载最新版本；Skyline 不会直接下载 Paradox 模组。

## 🧭 推荐首次设置

1. 在 Steam 中：**CS2 属性 → 兼容性 → Proton Experimental**（或较新的 GE-Proton）。
2. **先启动一次游戏**（创建 Proton 前缀），并在游戏内打开 **Paradox Mods**（初始化本地缓存）。
3. 打开 Skyline → **诊断**：先点击 *安装 BepInEx*，再点击 *自动配置* 设置 winhttp 覆盖（自动修复前请关闭 Steam，或手动将文本复制到 launch options）。
4. 前往 **Thunderstore**，安装模组，并在 **我的模组** 和 **配置档** 中管理它们。
5. 从 Skyline 点击 **启动游戏**。如果模组未加载：查看游戏文件夹中的 `BepInEx/LogOutput.log`。

## 📁 文件存放位置

| 项目 | 路径（真实模式） |
|---|---|
| 配置 | `~/.config/skyline-mm/config.json` |
| 配置档与模组 | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| 目录缓存 | `~/.cache/skyline-mm/catalog.json` |
| 已安装的应用 | `~/.local/share/skyline/` |
| 应用到游戏的模组 | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| 托管文件夹清单 | `BepInEx/plugins/.skyline-managed.json` |
| Paradox playset | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**安全保证**：应用配置档时只会移除 `.skyline-managed.json` 清单中列出的文件夹。任何手动添加的模组都不会被改动。每次写入 Steam/Paradox 文件前都会先创建 `.bak-<timestamp>` 备份。

## ⚠️ 重要说明

- **Paradox playset**：它们会在游戏启动时与 Paradox 服务器同步；Skyline 在本地所做的修改可能会被游戏内同步覆盖（`.bak` 备份会为你兜底）。JSON 结构可能随游戏更新而变化：如果无法识别，Skyline 会以只读方式显示，而不会盲目写入。
- **使用自动 launch options 修复时请关闭 Steam**：Steam 会在退出时重写 `localconfig.vdf`，从而还原更改。
- **CS2 更新后**请更新代码模组：旧的 DLL 可能导致游戏崩溃。
- 避免在 Thunderstore 和 Paradox Mods 中重复安装同一个模组。

## 🗂️ 项目结构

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

## 🆕 v0.2.0 新特性

- **正确的多账户 launch options 检测**：读取 `userdata/<SteamID64>/config/localconfig.vdf`（真正起作用的每账户配置），并回退到全局 `config/config.vdf`；没有独立配置块的账户继承全局配置。修复了覆盖项已配置在其他账户时误报 "winhttp override MISSING" 的问题。
- **可靠的自动修复**：缺少 `apps/949230` 块时会创建它，更新现有键时不触碰其他应用（修复了键已存在时修复总是失败的 bug），创建 `.bak` 备份并重读验证。
- **winhttp 诊断**：新增按来源汇总——哪个账户/文件具有哪个值，附带“Skyline 使用中”标记及原因说明。
- **Steam 账户选择器**（设置 → launch options）：可保留“自动”或强制指定账户。
- **Steam 配置按安装隔离**：RPM 与 Flatpak 互不干扰；同名的 WebStorage 和着色器缓存块不会被误认为游戏的启动设置。
- **响应式 UI**：从 375px 宽度起即可使用，触控目标 ≥44px，焦点可见，尊重 `prefers-reduced-motion`。
- 界面中显示应用版本；Paradox 诊断：可用的原始 JSON 摘要；更稳健的演示启动。

## 🔧 故障排查

| 问题 | 解决方法 |
|---|---|
| 模组不加载 | launch options：`WINEDLLOVERRIDES="winhttp=n,b" %command%`（诊断 → 修复） |
| BepInEx 不启动 | 需要 **5.x win_x64**，不是 6。请从诊断重新安装 |
| 游戏更新后崩溃 | 更新模组（我的模组 → 全部更新）或逐个禁用排查 |
| 使用 Proton 时游戏无法启动 | 尝试 Proton Experimental / GE-Proton；验证游戏文件；查看 ProtonDB |
| 模组日志 | 游戏文件夹中的 `BepInEx/LogOutput.log` |
| Proton 日志 | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| 库位于其他磁盘 | 设置 → 路径覆盖（或 `--steam-root`） |
| 找不到 `skyline` 命令 | `~/.local/bin` 不在你的 PATH 中：使用 `~/.local/bin/skyline` 或将其加入 PATH |

## 🤝 参与贡献

使用 **GitHub Issues** 报告问题或建议功能。欢迎翻译此页面。
运行测试：

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — 为在 Fedora 上无需与 Wine 较劲而打造。🐧*
