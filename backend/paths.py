import os
import sys

APP_DIR_NAME = "AIOps System Radar"


def data_dir():
    """
    Kalıcı dosyaların (geçmiş veritabanı, ayarlar) yazılacağı klasör.

    Tek dosyalık .exe her açılışta geçici bir klasöre açılır ve kapanınca silinir;
    bu yüzden paketlenmiş sürümde veriler %LOCALAPPDATA% altında tutulur.
    """
    override = os.environ.get("SYSTEM_RADAR_DATA_DIR")
    if override:
        path = override
    elif getattr(sys, "frozen", False):
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        path = os.path.join(base, APP_DIR_NAME)
    else:
        path = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(path, exist_ok=True)
    return path
