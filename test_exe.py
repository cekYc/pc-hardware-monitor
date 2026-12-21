"""
Derlenmiş dist/AIOps_System_Radar.exe dosyasını gerçekten açıp dener (yönetici izniyle, Windows'ta):

    pip install websocket-client
    python build_exe.py
    python test_exe.py
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import psutil
import websocket
from PIL import ImageGrab

EXE = os.path.abspath(os.path.join("dist", "AIOps_System_Radar.exe"))
API = "http://127.0.0.1:5000"
DEBUG_PORT = 9222


def call(path, body=None):
    request = urllib.request.Request(API + path, method="GET" if body is None else "POST",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        raise AssertionError(f"{path} {body}: {e.code} {e.read().decode(errors='replace')[:300]}") from e


def wait_for(description, check, timeout=60):
    deadline = time.time() + timeout
    error = None
    while time.time() < deadline:
        try:
            result = check()
            if result:
                return result
        except Exception as e:
            error = e
        time.sleep(0.5)
    raise AssertionError(f"{description}: {timeout} sn içinde olmadı ({error})")


def start(profile):
    env = {**os.environ, "SYSTEM_RADAR_DATA_DIR": profile, "SYSTEM_RADAR_DEBUG_PORT": str(DEBUG_PORT)}
    subprocess.Popen([EXE], env=env)
    return wait_for("İlk ölçüm", lambda: call("/api/state")["live"])


def stop():
    subprocess.run(["taskkill", "/F", "/T", "/IM", os.path.basename(EXE)], capture_output=True)
    time.sleep(2)


def report(title, text):
    # GitHub Actions'ta iş özetinde görünür, yerelde düz satır olarak okunur
    print(f"::notice title={title}::{text}" if os.environ.get("GITHUB_ACTIONS") else f"[{title}] {text}", flush=True)


def describe_failure():
    """Pencere açılmadıysa nedenini anlamaya yarayan bilgiler: alt süreçler ve masaüstü görüntüsü."""
    names = [f"{c.name()}<-{p.pid}" for p in psutil.process_iter(["name"]) if p.info["name"] == os.path.basename(EXE)
             for c in p.children()]
    report("Alt süreçler", ", ".join(names) or "yok")
    try:
        report("Sayfalar", "; ".join(f"{t['type']} {t['url']} {t['title']}" for t in targets()) or "yok")
    except OSError as e:
        report("Sayfalar", f"port kapalı: {e}")
    os.makedirs("screens", exist_ok=True)
    ImageGrab.grab().save(os.path.join("screens", "masaustu.png"))


class Page:
    """
    Penceredeki sayfaya hata ayıklama portundan bağlanan küçük istemci. pywebview pencereyi
    gizli modda açtığı için Playwright gibi araçlar bu sayfayı listelemez.
    """

    def __init__(self, target):
        self.socket = websocket.create_connection(target["webSocketDebuggerUrl"], suppress_origin=True, timeout=20)
        self.last_id = 0
        self.errors = []

    def send(self, method, **params):
        self.last_id += 1
        self.socket.send(json.dumps({"id": self.last_id, "method": method, "params": params}))
        while True:
            message = json.loads(self.socket.recv())
            if message.get("id") == self.last_id:
                assert "error" not in message, message
                return message["result"]
            if message.get("method") == "Runtime.exceptionThrown":
                self.errors.append(message["params"]["exceptionDetails"].get("exception", {}).get("description", "?"))
            elif message.get("method") == "Log.entryAdded" and message["params"]["entry"]["level"] == "error":
                self.errors.append(message["params"]["entry"]["text"])

    def js(self, expression):
        result = self.send("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        assert "exceptionDetails" not in result, result
        return result["result"].get("value")

    def screenshot(self, path):
        with open(path, "wb") as f:
            f.write(base64.b64decode(self.send("Page.captureScreenshot")["data"]))


def targets():
    with urllib.request.urlopen(f"http://127.0.0.1:{DEBUG_PORT}/json/list", timeout=5) as response:
        return json.load(response)


def check_window(live):
    page = Page(wait_for("Panel sayfası", lambda: next((t for t in targets() if ":5000" in t["url"]), None)))
    page.send("Runtime.enable")
    page.send("Log.enable")
    page.send("Page.reload")
    time.sleep(1)
    wait_for("İlk çizim", lambda: page.js("document.querySelector('.track-value strong')?.textContent"))
    heading = page.js("document.querySelector('h1').innerText")
    assert page.js("document.fonts.check('16px Archivo')"), "Yazı tipi yüklenmedi"
    os.makedirs("screens", exist_ok=True)
    for name in ("genel", "uygulamalar", "oyun", "gunluk", "ayarlar"):
        page.js(f"document.querySelector('.nav a[data-view={name}]').click()")
        time.sleep(0.7)
        assert page.js("document.querySelector('.nav a[aria-current=page]').dataset.view") == name, f"{name} sayfası açılmadı"
        page.screenshot(os.path.join("screens", f"{name}.png"))
    assert live["system_info"]["cpu_model"] in page.js("document.querySelector('.specs').innerText")
    assert not page.errors, f"Sayfada hata: {page.errors}"
    report("Pencere", f"Panel açıldı, başlık: {heading}, boyut: {page.js('innerWidth + \'x\' + innerHeight')}")


def main():
    stop()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        try:
            live = start(profile)
            info = live["system_info"]
            assert live["disk"]["partitions"], "Disk listesi boş"
            assert len(live["processes"]["top_list"]) > 10, "Uygulama listesi eksik"
            assert "Family" not in info["cpu_model"], f"İşlemci adı okunamadı: {info['cpu_model']}"
            report("Donanım", f"{info['os_name']} {info['os_release']}, {info['cpu_model']}, ekran kartı: {info['gpu_model'] or 'yok'}, "
                              f"{len(live['disk']['partitions'])} disk, sıcaklık: {live['thermal']}")
            try:
                check_window(live)
            except Exception:
                describe_failure()
                raise

            cleaned = call("/api/memory/clean", {})
            assert cleaned["apps"] > 0, "Bellek boşaltma hiçbir sürece ulaşamadı"
            assert call("/api/settings", {"startup": True})["startup"], "Windows ile başlatma açılamadı"
            assert not call("/api/settings", {"startup": False})["startup"], "Windows ile başlatma kapatılamadı"
            call("/api/settings", {"theme": "light", "mode": "REALTIME"})

            scans = []
            for _ in range(8):
                time.sleep(1.5)
                scans.append(call("/api/state")["live"]["meta"]["scan_duration_ms"])
            usage = call("/api/state")["live"]["own_usage"]
            report("Tarama", f"{max(scans):.0f} ms en uzun, {sorted(scans)[len(scans) // 2]:.0f} ms ortanca; "
                             f"kendi kullanımı: {usage}; bellek boşaltma: {cleaned}")
            assert max(scans) < 1500, f"Tarama canlı mod aralığından uzun: {scans}"

            stop()
            start(profile)
            settings = call("/api/settings")
            assert settings["theme"] == "light" and settings["mode"] == "REALTIME", f"Ayarlar yeniden açılışta kayboldu: {settings}"
            assert len(call("/api/history?range=1h")["points"]) > 0, "Geçmiş yeniden açılışta kayboldu"
            report("Kalıcılık", "Ayarlar ve geçmiş yeniden açılışta korundu")
        finally:
            stop()
    print("[OK] Derlenen uygulama çalışıyor.")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        report("BAŞARISIZ", str(e))
        sys.exit(1)
