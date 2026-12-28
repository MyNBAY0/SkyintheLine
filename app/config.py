"""Contesto applicativo: percorsi (reali o demo), config persistente, profilo attivo."""
from pathlib import Path

from .i18n import normalize
from .util import read_json, write_json

DEFAULTS = {
    "steam_root": None,
    "game_path": None,
    "prefix_path": None,
    "steam_account_id": None,
    "auto_apply": True,
    "active_profile": "default",
    "language": "it",
}


class Ctx:
    def __init__(self, demo=False, project_root=None, overrides=None):
        self.demo = demo
        self.project_root = Path(project_root or ".").resolve()
        if demo:
            self.base = self.project_root / "demo-root"
            self.config_dir = self.base / "config"
            self.data_dir = self.base / "data"
            self.cache_dir = self.base / "cache"
        else:
            self.base = Path.home()
            self.config_dir = Path.home() / ".config" / "skyline-mm"
            self.data_dir = Path.home() / ".local" / "share" / "skyline-mm"
            self.cache_dir = Path.home() / ".cache" / "skyline-mm"
        self.profiles_dir = self.data_dir / "profiles"
        self.config_path = self.config_dir / "config.json"
        self.config = dict(DEFAULTS)
        self.config.update(read_json(self.config_path, {}) or {})
        for k, v in (overrides or {}).items():
            if v:
                self.config[k] = v
        for p in (self.config_dir, self.data_dir, self.cache_dir, self.profiles_dir):
            p.mkdir(parents=True, exist_ok=True)

    def save(self):
        write_json(self.config_path, self.config)

    @property
    def active_profile(self):
        return self.config.get("active_profile") or "default"

    @property
    def lang(self):
        return normalize(self.config.get("language"))
