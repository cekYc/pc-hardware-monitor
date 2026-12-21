import json
import os
import threading

from backend.paths import data_dir

DEFAULTS = {
    "theme": "system",          # system | light | dark
    "mode": "ECO_GAME",         # ECO_GAME | REALTIME
    "autopilot": True,
    "cpu_turbo": False,
    "ping_optimizer": False,
    "auto_ram": False,
    "extra_games": [],          # Kullanıcının oyun olarak işaretlediği .exe adları
}


def _is_valid(key, value):
    if key == "theme":
        return value in ("system", "light", "dark")
    if key == "mode":
        return value in ("ECO_GAME", "REALTIME")
    if key == "extra_games":
        return (isinstance(value, list) and len(value) <= 100
                and all(isinstance(v, str) and 0 < len(v) <= 120 for v in value))
    return key in DEFAULTS and isinstance(value, bool)


class UserSettings:
    """Arayüz tercihlerini yeniden başlatmalar arasında saklayan küçük JSON dosyası."""

    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "settings.json")
        self.lock = threading.Lock()
        self.values = dict(DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as f:
                stored = json.load(f)
            self.values.update({k: v for k, v in stored.items() if _is_valid(k, v)})
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as e:
            print(f"[UserSettings] Ayar dosyası okunamadı, varsayılanlar kullanılıyor: {e}")

    def get(self, key):
        return self.values[key]

    def all(self):
        with self.lock:
            return dict(self.values)

    def update(self, changes):
        """Geçerli alanları kaydeder; tanınmayan veya hatalı alan varsa ValueError verir."""
        for key, value in changes.items():
            if not _is_valid(key, value):
                raise ValueError(f"Geçersiz ayar: {key}")
        with self.lock:
            self.values.update(changes)
            tmp = self.path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.values, f, ensure_ascii=False, indent=2)
                os.replace(tmp, self.path)
            except OSError as e:
                print(f"[UserSettings] Ayarlar kaydedilemedi: {e}")


user_settings = UserSettings()
