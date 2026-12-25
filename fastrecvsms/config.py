import os
import sys
import tempfile
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

import tomli_w

CONFIG_DIR = Path.home() / ".config" / "fastrecvsms"
CONFIG_FILE = CONFIG_DIR / "config.toml"

_DEFAULT_CONFIG = {
    "default_provider": "5sim",
    "default_country": "any",
    "providers": {
        "5sim": {"api_key": ""},
        "sms-activate": {"api_key": ""},
    },
    "display": {
        "poll_interval": 5,
        "max_wait_time": 600,
    },
}


class Config:
    def __init__(self):
        self._data = self._load()

    def _load(self) -> dict:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "rb") as f:
                data = tomllib.load(f)
            merged = _deep_copy(_DEFAULT_CONFIG)
            merged.update(data)
            return merged
        return _deep_copy(_DEFAULT_CONFIG)

    def save(self):
        CONFIG_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=CONFIG_DIR, delete=False) as file:
                temporary = Path(file.name)
                tomli_w.dump(self._data, file)
            temporary.replace(CONFIG_FILE)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def _environment_key(self, provider: str) -> str:
        env_map = {
            "5sim": "FASTRECVSMS_5SIM_API_KEY",
            "sms-activate": "FASTRECVSMS_SMS_ACTIVATE_API_KEY",
        }
        env_key = env_map.get(provider, f"FASTRECVSMS_{provider.upper().replace('-', '_')}_API_KEY")
        return os.environ.get(env_key, "")

    def get_api_key(self, provider: str) -> str:
        return self._environment_key(provider) or self._stored_key(provider)

    def _stored_key(self, provider: str) -> str:
        return self._data.get("providers", {}).get(provider, {}).get("api_key", "")

    def key_status(self, provider: str) -> str:
        stored = bool(self._stored_key(provider))
        if self._environment_key(provider):
            return "Environment + saved" if stored else "Environment"
        return "Saved locally" if stored else "Not configured"

    def remove_saved_key(self, provider: str) -> bool:
        if not self._stored_key(provider):
            return False
        self.set_api_key(provider, "")
        return True

    def set_api_key(self, provider: str, key: str):
        if "providers" not in self._data:
            self._data["providers"] = {}
        if provider not in self._data["providers"]:
            self._data["providers"][provider] = {}
        self._data["providers"][provider]["api_key"] = key
        self.save()

    @property
    def default_provider(self) -> str:
        return self._data.get("default_provider", "5sim")

    @default_provider.setter
    def default_provider(self, value: str):
        self._data["default_provider"] = value
        self.save()

    @property
    def default_country(self) -> str:
        return self._data.get("default_country", "any")

    @property
    def poll_interval(self) -> int:
        return self._data.get("display", {}).get("poll_interval", 5)

    @property
    def max_wait_time(self) -> int:
        return self._data.get("display", {}).get("max_wait_time", 600)

    @property
    def data(self) -> dict:
        return self._data


def _deep_copy(d: dict) -> dict:
    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            result[k] = _deep_copy(v)
        else:
            result[k] = v
    return result
