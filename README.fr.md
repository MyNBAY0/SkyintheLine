# 🏙️ Skyline — Gestionnaire de mods pour Cities: Skylines II sur Linux
[English](README.md) | [Italiano](README.it.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | **Français** | [简体中文](README.zh-CN.md) | [Русский](README.ru.md)

Inspiré de **Skyve**, conçu pour **Fedora** (et toute distribution Linux) : gère les
mods **Thunderstore/BepInEx** et les playsets **Paradox Mods** pour Cities: Skylines II fonctionnant via
**Steam + Proton**, en gérant automatiquement les pièges de compatibilité Linux.

- **Zéro dépendance** : uniquement la bibliothèque standard de Python 3.9+ (déjà installé sur Fedora).
- **Interface web locale** : backend + UI dans le navigateur, pas d'Electron, pas de service externe.
- **Sûr** : ne touche jamais aux mods installés manuellement ; sauvegardes `.bak` avant toute écriture dans les fichiers Steam/Paradox.

> Non affilié à Colossal Order, Paradox Interactive ou Skyve, ni approuvé par eux.

---

## 📦 Installation

Prérequis : Linux, Python 3.9+ et Steam avec Cities: Skylines II (via Proton).

### Installation rapide (recommandée)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

Le script copie l'application dans `~/.local/share/skyline`, crée la commande `skyline` dans
`~/.local/bin` et une entrée dans le menu des applications. Si `~/.local/bin` n'est pas dans votre `PATH`,
le script vous l'indiquera.

Lancez ensuite :

```bash
skyline
```

### Depuis un dépôt local

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Sans installation

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

Vous voulez juste essayer l'interface sans CS2 installé ?

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

Options utiles : `--port 9000`, `--game-path "/path/Cities Skylines II"`,
`--steam-root /mnt/games/Steam`, `--prefix-path /path/pfx` (pour Lutris/Heroic).

### Mise à jour / désinstallation

Pour mettre à jour, relancez la même commande d'installation (la config dans `~/.config/skyline-mm` n'est pas
touchée). Pour désinstaller :

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Fonctionnalités

| Fonctionnalité | Détails |
|---|---|
| **Détection automatique** | Steam natif (RPM Fusion) et **Flatpak**, plusieurs bibliothèques via `libraryfolders.vdf`, jeu (appid 949230), préfixe Proton `compatdata/949230/pfx`, version de Proton depuis `CompatToolMapping` ; les options de lancement sont lues depuis l'installation Steam propriétaire du jeu |
| **BepInEx en un clic** | Télécharge le dernier **BepInEx 5 win_x64** depuis GitHub et l'installe dans le dossier du jeu (CS2 est sur Unity Mono : il faut la 5, PAS la 6 IL2CPP) |
| **Correctif winhttp automatique** | Le point critique sous Proton : sans `WINEDLLOVERRIDES="winhttp=n,b" %command%` les mods ne se chargent pas. Skyline l'écrit dans les options de lancement (Steam fermé) ou vous permet de le copier |
| **Catalogue Thunderstore** | Communauté `cities-skylines-ii` en direct, recherche/filtres/tri, cache de 10 min + snapshot hors ligne intégré |
| **Installation avec gestion des dépendances** | Résout l'arbre des dépendances, télécharge les zips, extrait en toute sécurité (anti-path traversal), gère `BepInExPack` |
| **Profils façon Skyve** | Plusieurs profils (Vanilla+, Modded, Test…), activer/dupliquer/supprimer, application synchronisée dans `BepInEx/plugins` |
| **Mises à jour** | Compare les versions installées ↔ dernières, mise à jour individuelle ou globale |
| **Paradox Mods** | Lit `playset_config.json` / `mod_directory.json` dans le préfixe, active les playsets, activation/désactivation par mod, nettoyage des anciennes versions, sauvegardes automatiques |
| **Diagnostic** | 18 vérifications de compatibilité avec correctifs automatiques + notes Linux/Proton (ProtonDB, journaux, patchs du jeu…) |
| **Lancement du jeu** | `steam -applaunch 949230` (ou via Flatpak) directement depuis l'interface |

## 🔎 Préflight CS2 et versions des mods

- **Journaux et crashs** : le Diagnostic lit uniquement la fin récente de `Player.log`, `Player-prev.log` et `Logs/*.log` et détecte boucles d'erreurs, vidages/rapports de crash, dépendances Paradox manquantes, versions Harmony mélangées et mods prévues pour une autre version du jeu. La visionneuse multi-journaux propose filtres et recherche.
- **Thunderstore** : jusqu'à 40 versions par mod ; depuis **Mes mods** → **Versions**, vous pouvez mettre à jour ou revenir à une version antérieure. L'état activé/désactivé est conservé et la version précédente n'est remplacée qu'après une extraction réussie.
- **Paradox** : le détail de la mod affiche l'historique des versions et le changelog. Si une version est déjà sur le disque (`pdx_mods`, `mods_subscribed`, dossiers `HOLD_*`), vous pouvez la restaurer jeu fermé : Skyline sauvegarde les dossiers actuels dans `.cache/Mods/.skyline-backups/`. Le lanceur Paradox peut retélécharger la dernière version au prochain démarrage ; Skyline ne télécharge jamais les mods Paradox directement.

## 🧭 Configuration initiale recommandée

1. Dans Steam : **Propriétés de CS2 → Compatibilité → Proton Experimental** (ou un GE-Proton récent).
2. **Lancez le jeu une fois** (crée le préfixe Proton) et ouvrez **Paradox Mods** en jeu (initialise le cache local).
3. Ouvrez Skyline → **Diagnostic** : cliquez sur *Installer BepInEx*, puis sur *Configurer automatiquement* pour la surcharge winhttp (fermez Steam avant le correctif automatique, ou copiez le texte dans les options de lancement à la main).
4. Allez dans **Thunderstore**, installez des mods, gérez-les dans **Mes mods** et **Profils**.
5. **Lancez le jeu** depuis Skyline. Si un mod ne se charge pas : `BepInEx/LogOutput.log` dans le dossier du jeu.

## 📁 Emplacements de stockage

| Élément | Chemin (mode réel) |
|---|---|
| Config | `~/.config/skyline-mm/config.json` |
| Profils et mods | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| Cache du catalogue | `~/.cache/skyline-mm/catalog.json` |
| Application installée | `~/.local/share/skyline/` |
| Mods appliqués au jeu | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Manifeste des dossiers gérés | `BepInEx/plugins/.skyline-managed.json` |
| Playset Paradox | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Garantie de sécurité** : appliquer un profil ne supprime que les dossiers listés dans le
manifeste `.skyline-managed.json`. Tout mod ajouté manuellement n'est pas touché.
Chaque écriture dans les fichiers Steam/Paradox crée d'abord une sauvegarde `.bak-<timestamp>`.

## ⚠️ Remarques importantes

- **Playsets Paradox** : ils sont synchronisés avec le serveur Paradox au démarrage du jeu ; les
  modifications locales faites dans Skyline peuvent être écrasées par la synchro en jeu (les sauvegardes `.bak` vous couvrent).
  Le schéma JSON peut évoluer avec les patchs : s'il n'est pas reconnu, Skyline l'affiche en lecture seule
  plutôt que d'écrire à l'aveugle.
- **Fermez Steam** lorsque vous utilisez le correctif automatique des options de lancement : Steam réécrit
  `localconfig.vdf` à la fermeture et annulerait la modification.
- **Après un patch de CS2**, mettez à jour les mods de code : les anciennes DLL peuvent faire planter le jeu.
- Évitez les doublons entre Thunderstore et Paradox Mods pour un même mod.

## 🗂️ Structure du projet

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

## 🆕 Nouveautés de la v0.2.0

- **Détection correcte des options de lancement multi-comptes** : lit `userdata/<SteamID64>/config/localconfig.vdf` (la config par compte qui compte vraiment) avec repli sur le `config/config.vdf` global ; les comptes sans bloc propre héritent du bloc global. Correction du faux positif « surcharge winhttp MANQUANTE » lorsque la surcharge était déjà configurée sur un autre compte.
- **Correctif automatique fiable** : crée le bloc `apps/949230` s'il manque, met à jour la clé existante sans toucher aux autres applications (bug : le correctif échouait toujours quand la clé existait déjà), sauvegarde `.bak` et relecture vérifiée.
- **Diagnostic winhttp** : nouveau résumé par source — quel compte/fichier a quelle valeur, avec un badge « utilisé par Skyline » et une explication du pourquoi.
- **Sélecteur de compte Steam** dans Paramètres (options de lancement) : laissez « Automatique » ou forcez un compte précis.
- **Config Steam isolée par installation** : RPM et Flatpak ne se contaminent pas mutuellement ; les blocs WebStorage et shader cache de même nom ne sont pas confondus avec les paramètres de lancement du jeu.
- **Interface responsive** : mise en page utilisable à partir de 375px, cibles tactiles ≥44px, focus visible, `prefers-reduced-motion` respecté.
- Version de l'application visible dans l'interface ; diagnostic Paradox : résumé JSON brut fonctionnel ; démarrage de la démo plus robuste.

## 🔧 Dépannage

| Problème | Solution |
|---|---|
| Les mods ne se chargent pas | Options de lancement : `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Diagnostic → correctif) |
| BepInEx ne démarre pas | Il faut **5.x win_x64**, pas la 6. Réinstallez depuis Diagnostic |
| Plantage après un patch du jeu | Mettez à jour les mods (Mes mods → Tout mettre à jour) ou désactivez-les un par un |
| Le jeu ne démarre pas avec Proton | Essayez Proton Experimental / GE-Proton ; vérifiez les fichiers du jeu ; consultez ProtonDB |
| Journal des mods | `BepInEx/LogOutput.log` dans le dossier du jeu |
| Journal Proton | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Bibliothèque sur un autre disque | Paramètres → chemins de surcharge (ou `--steam-root`) |
| Commande `skyline` introuvable | `~/.local/bin` n'est pas dans votre PATH : utilisez `~/.local/bin/skyline` ou ajoutez-le au PATH |

## 🤝 Contribution

Utilisez les **GitHub Issues** pour signaler des problèmes ou proposer des fonctionnalités. Les traductions de cette page sont bienvenues.
Lancez les tests avec :

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — conçu pour jouer sur Fedora sans se battre avec Wine. 🐧*
