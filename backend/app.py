import mimetypes
import os
import sys

import psutil
from flask import Flask, abort, jsonify, render_template, request

from backend.anomaly_detector import anomaly_analyzer
from backend.app_catalog import describe
from backend.local_storage import storage_engine
from backend.monitor_engine import cpu_optimizer, monitor_engine, ping_optimizer
from backend.ram_booster import ram_booster
from backend.startup_manager import startup_manager
from backend.user_settings import user_settings
from backend.version import VERSION

# Windows bu türleri kayıt defterinden okur; bazı bilgisayarlarda .js "text/plain" olarak
# kayıtlıdır ve tarayıcı modülleri çalıştırmayı reddeder.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("font/woff2", ".woff2")

# Ensure Flask loads templates and static files from top-level folders (or PyInstaller sys._MEIPASS bundle)
if getattr(sys, 'frozen', False):
    root_path = getattr(sys, '_MEIPASS', os.path.abspath(os.path.dirname(__file__)))
else:
    root_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

app = Flask(__name__,
            template_folder=os.path.join(root_path, 'templates'),
            static_folder=os.path.join(root_path, 'static'))
app.json.ensure_ascii = False

HISTORY_RANGES = {'1h': 3600, '24h': 24 * 3600}

# Automatically start background monitoring thread on app boot
monitor_engine.start(anomaly_detector_func=anomaly_analyzer.analyze)


@app.before_request
def allow_only_this_app():
    """
    Uygulama yönetici yetkisiyle çalışır ve uygulama kapatabilir. Tarayıcıda açık bir
    web sitesinin bu adrese gizlice istek göndermesini engeller.
    """
    if request.host.split(':')[0] not in ('localhost', '127.0.0.1'):
        abort(403)
    if request.method != 'GET' and request.mimetype != 'application/json':
        abort(415)


@app.route('/')
def index():
    return render_template('dashboard.html', theme=user_settings.get('theme'), version=VERSION)


# ---------- Canlı durum ve geçmiş ----------

@app.route('/api/state')
def get_state():
    """Son ölçüm, ayarlar ve grafiğin henüz almadığı yeni noktalar (?since=<unix zamanı>)."""
    return jsonify({
        'live': monitor_engine.latest_snapshot or None,
        'settings': current_settings(),
        'interval_sec': monitor_engine.get_interval(),
        'points': storage_engine.get_live_points(since=request.args.get('since', 0.0, type=float))
    })


@app.route('/api/history')
def get_history():
    range_sec = HISTORY_RANGES.get(request.args.get('range'))
    if not range_sec:
        abort(400)
    return jsonify({'points': storage_engine.get_range_points(range_sec), 'range_sec': range_sec})


# ---------- Ayarlar ----------

def current_settings():
    settings = user_settings.all()
    settings['mode'] = monitor_engine.mode  # Otopilot oyun sırasında geçici olarak değiştirebilir
    return settings


@app.route('/api/settings', methods=['GET', 'POST'])
def settings_endpoint():
    if request.method == 'GET':
        return jsonify({**current_settings(), 'startup': startup_manager.is_startup_enabled()})

    changes = request.get_json()
    if not isinstance(changes, dict):
        abort(400)

    if 'startup' in changes:
        result = startup_manager.toggle_startup(bool(changes.pop('startup')))
        if result['status'] != 'success':
            return jsonify({'error': result['message']}), 500

    try:
        user_settings.update(changes)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    apply_settings(changes)
    return jsonify({**current_settings(), 'startup': startup_manager.is_startup_enabled()})


def apply_settings(changes):
    if 'mode' in changes:
        monitor_engine.mode_before_game = None  # Kullanıcının seçimi otopilotun önüne geçer
        monitor_engine.set_mode(changes['mode'])
    if 'autopilot' in changes:
        monitor_engine.autopilot_enabled = changes['autopilot']
        if not changes['autopilot']:
            monitor_engine.release_optimizers()
    if 'auto_ram' in changes:
        monitor_engine.auto_ram_cleaner = changes['auto_ram']
    if 'cpu_turbo' in changes:
        monitor_engine.cpu_optimizer_enabled = changes['cpu_turbo']
        if cpu_optimizer:
            cpu_optimizer.toggle(changes['cpu_turbo'])
    if 'ping_optimizer' in changes:
        monitor_engine.ping_optimizer_enabled = changes['ping_optimizer']
        if ping_optimizer:
            ping_optimizer.toggle(changes['ping_optimizer'])
    if 'extra_games' in changes:
        monitor_engine.set_extra_games(changes['extra_games'])


# ---------- İşlemler ----------

@app.route('/api/memory/clean', methods=['POST'])
def clean_memory():
    result = ram_booster.optimize_memory()
    return jsonify({'freed_mb': result['freed_mb'], 'apps': result['trimmed_processes']})


@app.route('/api/apps/close', methods=['POST'])
def close_apps():
    names = (request.get_json() or {}).get('names')
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        abort(400)
    wanted = {n.lower() for n in names if not describe(n)['protected']}
    own_pids = monitor_engine.own_pids()

    closed, failed = set(), set()
    for proc in psutil.process_iter(['pid', 'name']):
        name = proc.info['name'] or ''
        if name.lower() not in wanted or proc.info['pid'] in own_pids:
            continue
        try:
            proc.kill()
            closed.add(describe(name)['label'])
        except psutil.NoSuchProcess:
            closed.add(describe(name)['label'])
        except psutil.Error:
            failed.add(describe(name)['label'])
    closed -= failed

    if closed:
        storage_engine.log_anomaly("INFO", "Uygulama kapatıldı", f"Kapatılan: {', '.join(sorted(closed))}.")
        monitor_engine.last_proc_check_time = 0.0
    return jsonify({'closed': sorted(closed), 'failed': sorted(failed)})


# ---------- Günlük ----------

@app.route('/api/events', methods=['GET', 'DELETE'])
def events():
    if request.method == 'DELETE':
        storage_engine.clear_anomalies()
    return jsonify({'events': list(reversed(storage_engine.get_recent_anomalies(count=100)))})


@app.route('/api/events/test', methods=['POST'])
def test_event():
    storage_engine.log_anomaly(
        "WARNING", "Deneme uyarısı", "Uyarılar bu şekilde görünür.",
        "Bilgisayarınızda bir sorun yok; bu kaydı Ayarlar sayfasından siz oluşturdunuz.")
    if monitor_engine.tray_service_ref:
        monitor_engine.tray_service_ref.send_toast("Deneme uyarısı", "Bildirimler çalışıyor.")
    return jsonify({'status': 'ok'})


@app.route('/api/games')
def games():
    return jsonify({'sessions': storage_engine.get_game_sessions()})


if __name__ == '__main__':
    print("[System] http://localhost:5000 adresinde çalışıyor")
    app.run(debug=False, host='127.0.0.1', port=5000, threaded=True)
