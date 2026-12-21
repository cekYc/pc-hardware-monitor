"""
Derlenmiş dist/AIOps_System_Radar.exe dosyasını gerçekten açıp dener (yönetici izniyle, Windows'ta):

    pip install playwright
    python build_exe.py
    python test_exe.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import psutil
from PIL import ImageGrab
from playwright.sync_api import sync_playwright

EXE = os.path.abspath(os.path.join("dist", "AIOps_System_Radar.exe"))
API = "http://127.0.0.1:5000"
DEBUG_PORT = 9222


def call(path, body=None):
    request = urllib.request.Request(API + path, method="GET" if body is None else "POST",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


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
    os.makedirs("screens", exist_ok=True)
    ImageGrab.grab().save(os.path.join("screens", "masaustu.png"))


def check_window(live):
    with sync_playwright() as p:
        browser = wait_for("WebView2 penceresi", lambda: p.chromium.connect_over_cdp(f"http://127.0.0.1:{DEBUG_PORT}"))
        page = wait_for("Panel sayfası", lambda: next(
            (pg for ctx in browser.contexts for pg in ctx.pages if "5000" in pg.url), None))
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.reload()
        page.wait_for_selector(".track-value strong")
        heading = page.inner_text("h1")
        assert page.evaluate("document.fonts.check('16px Archivo')"), "Yazı tipi yüklenmedi"
        os.makedirs("screens", exist_ok=True)
        for name in ("genel", "uygulamalar", "oyun", "gunluk", "ayarlar"):
            page.click(f".nav a[data-view={name}]")
            page.wait_for_timeout(700)
            assert page.inner_text("h1"), f"{name} sayfası boş"
            page.screenshot(path=os.path.join("screens", f"{name}.png"))
        assert live["system_info"]["cpu_model"] in page.inner_text(".specs")
        assert not errors, f"Sayfada hata: {errors}"
        report("Pencere", f"WebView2 açıldı, başlık: {heading}")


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
            call("/api/settings", {"theme": "light", "mode": "REALTIME", "startup": False})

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
