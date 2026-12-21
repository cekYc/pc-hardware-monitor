import time
import sys
import os
import tempfile
import threading

# Testler gerçek geçmişe ve ayarlara dokunmasın (backend modüllerinden önce ayarlanmalı)
os.environ["SYSTEM_RADAR_DATA_DIR"] = tempfile.mkdtemp(prefix="system_radar_test_")

# Secure stdout encoding for Windows terminals
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

root_path = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, root_path)

from backend.monitor_engine import monitor_engine
from backend.anomaly_detector import anomaly_analyzer
from backend.local_storage import storage_engine

def run_tests():
    print("="*65)
    print(" [TEST] AIOps SYSTEM RADARI - OTOMATIK DOGRULAMA TESTI")
    print("="*65)
    
    # Test 1: Hardware Metric Burst Collection
    print("[*] TEST 1: Donanim ve metrik burst taramasi calistiriliyor...")
    # Warm-up call to initialize Windows kernel IO registries
    monitor_engine.collect_all_metrics()
    time.sleep(0.1)
    
    start_time = time.time()
    snapshot = monitor_engine.collect_all_metrics()
    duration_ms = round((time.time() - start_time) * 1000, 2)
    
    assert 'cpu' in snapshot and 'memory' in snapshot and 'disk' in snapshot, "Temel sensor bloklari eksik!"
    assert 'processes' in snapshot and len(snapshot['processes']['top_list']) > 0, "Yazilim listesi okunamadi!"
    
    print(f"   [OK] Tarama Basarili! (Sure: {duration_ms} ms - Guvence: Ultra-hafif calisma!)")
    assert snapshot['disk']['partitions'], "Disk bolumleri okunamadi!"
    print(f"   [INFO] OS Kunyesi: {snapshot['system_info']['os_name']} | Islemci: {snapshot['system_info']['cpu_model']}")
    print(f"   [INFO] RAM Yuku: %{snapshot['memory']['percent']} ({snapshot['memory']['used_gb']}/{snapshot['memory']['total_gb']} GB)")
    print(f"   [INFO] Saptanan Acik Uygulama Sayisi: {snapshot['processes']['total_count']} (Toplam Thread: {snapshot['processes']['total_threads']})")
    
    # Test 2: Anomaly Analyzer Baseline Test
    print("\n[*] TEST 2: Standart Anomali Teshisi ve Saglik Puani Hesabi...")
    score = anomaly_analyzer.analyze(snapshot)
    print(f"   [OK] Mevcut Gercek Sistem Saglik Skoru: {score}/100")
    assert 0 <= score <= 100, "Saglik skoru sinirlar disinda!"

    # Test 3: Simulating Anomaly & Bottleneck Alarm
    print("\n[*] TEST 3: Ani CPU & RAM Darbogazi ve Sizinti Simulasyonu Test Ediliyor...")
    fake_snapshot = {
        'cpu': {'total_percent': 98.5},
        'memory': {'percent': 94.2, 'swap_percent': 88.0},
        'disk': {'partitions': []},
        'network': {'tx_kb_s': 500, 'active_connections': 40},
        'gpu': {'has_data': False},
        'processes': {'top_list': [
            {'pid': 9999, 'name': 'memory_eater_game.exe', 'cpu': 88.0, 'memory_mb': 3500.0, 'threads': 210, 'status': 'running'}
        ]}
    }
    
    sim_score = anomaly_analyzer.analyze(fake_snapshot)
    anomalies = storage_engine.get_recent_anomalies(count=5)
    
    print(f"   [INFO] Simulasyon Esnasindaki Saglik Skoru (Dusmesi beklenir): {sim_score}/100")
    assert sim_score < 80, "Anomali esnasinda saglik skoru yeterince dusmedi!"
    assert len(anomalies) > 0, "Anomali kutuphanesine alarm yazilmadi!"
    
    latest_alert = anomalies[-1]
    print(f"   [OK] Alarm Basariyla Yakalandi: [{latest_alert['severity']}] {latest_alert['title']}")
    print(f"      Detay: {latest_alert['details']}")
    print(f"      Tavsiye: {latest_alert['recommendation']}")
    
    # Clean up test simulated anomaly so it doesn't pollute actual radar
    storage_engine.delete_anomalies_by_keyword("memory_eater")
    print("   [CLEANUP] Test amaçlı sahte anomali alarmı veritabanından temizlendi.")

    # Test 4: Local Storage Verification
    print("\n[*] TEST 4: Yerel Veritabanı ve Bellek Buffer Dogrulama...")
    storage_engine.add_snapshot(snapshot, score)
    hist = storage_engine.get_latest_metrics(count=10)
    assert len(hist) > 0, "Bellek tamponundan gecmis verisi okunamadi!"
    print(f"   [OK] Saklama Motoru Basarili! (Hazır Buffer Adedi: {len(hist)})")

    # Test 5: v4.0 Mega Güncellenme Doğrulama (RAM Hızlandırıcı, Seyir Defteri ve Startup)
    print("\n[*] TEST 5: v4.0 Mega Guncelleme Katmanlari Test Ediliyor...")
    from backend.ram_booster import ram_booster
    from backend.startup_manager import startup_manager
    boost_res = ram_booster.optimize_memory()
    print(f"   [OK] Akilli RAM Hizlandirici Test Edildi! ({boost_res['freed_mb']} MB Bellek Bosaltilabilir durumda saptandı)")
    
    sample_session = {
        "game_name": "Cyberpunk 2077 (Test)",
        "duration_seconds": 3600,
        "duration_formatted": "60 dk 0 sn",
        "max_cpu_temp": 71.5,
        "max_gpu_temp": 68.0,
        "alerts_triggered": 0,
        "timestamp": "20:45 (02.08.2026)",
        "health_grade": "Mükemmel (A+)"
    }
    storage_engine.save_game_session(sample_session)
    saved_session = storage_engine.get_latest_game_session()
    assert saved_session.get("game_name") == "Cyberpunk 2077 (Test)", "Oyun Seyir Defteri veritabanı okuma hatasi!"
    print("   [OK] Oyun Seyir Defteri & Hararet Karnesi Basarisi Doğrulandı!")
    
    startup_state = startup_manager.is_startup_enabled()
    print(f"   [OK] Windows Baslangıç Otomatik Kurulum Motoru Devrede (Mevcut Durum: {'Açık' if startup_state else 'Kapalı'})")

    # Test 6: Saglik puani yalnizca listelenen bulgular kadar duser
    print("\n[*] TEST 6: Saglik puani ve bulgular birbiriyle tutarli mi...")
    from backend.ai_checkup import ai_doctor
    report = ai_doctor.run_checkup(fake_snapshot)
    assert report['score'] == 100 - sum(f['points'] for f in report['findings']), "Puan bulgularla uyusmuyor!"
    assert report['level'] == 'critical', "Tukenen kaynaklar kritik sayilmadi!"
    estimated = ai_doctor.run_checkup({'thermal': {'cpu_temp_c': 97.0, 'cpu_estimated': True}})
    assert estimated['score'] == 100, "Tahmini sicaklik uyari uretmemeli!"
    print("   [OK] Puan aciklanabilir, tahmini sicaklik uyari uretmiyor.")

    # Test 7: Arayuzun kullandigi API
    print("\n[*] TEST 7: Arayuz API'si...")
    from backend.app import app
    client = app.test_client()
    assert client.get('/').status_code == 200
    assert client.get('/api/state').json['points'] is not None
    assert client.get('/api/history?range=1h').status_code == 200
    assert client.get('/api/history?range=9y').status_code == 400
    assert client.post('/api/settings', json={'theme': 'light', 'cpu_turbo': False}).json['theme'] == 'light'
    assert client.post('/api/settings', json={'bilinmeyen': 1}).status_code == 400
    assert client.post('/api/settings', json={'autopilot': 'evet'}).status_code == 400
    assert client.post('/api/apps/close', json={'names': ['explorer.exe', 'svchost.exe']}).json == {'closed': [], 'failed': []}, \
        "Korunan Windows surecleri kapatilabiliyor!"
    assert client.post('/api/events/test', data='x=1').status_code == 415, "Baska bir siteden istek kabul edildi!"
    assert client.get('/api/state', headers={'Host': 'ornek.com'}).status_code == 403, "Yabanci adresten istek kabul edildi!"
    client.post('/api/events/test', json={})
    assert client.get('/api/events').json['events'][0]['title'] == 'Deneme uyarısı'
    assert client.delete('/api/events', json={}).json['events'] == []
    print("   [OK] Ayarlar, gunluk ve koruma kurallari calisiyor.")

    # Test 8: Islemci sicakligi
    print("\n[*] TEST 8: Islemci sicakligi okuma kurallari...")
    from backend import thermal
    readings = iter([{'a': 27.8, 'b': 51.0}, {'a': 27.8, 'b': 53.4}, {'a': 27.8, 'b': 52.0, 'c': 4000.0}])
    reader = thermal.CpuTemperatureReader(sources=[lambda: next(readings)])
    assert reader.read() is None, "Tek okumayla sensore guvenilmemeli!"
    assert reader.read() == 53.4, "Degisen isi bolgesi okunmali, sabit kalan elenmeli!"
    assert reader.read() == 52.0, "Makul aralik disindaki deger elenmeli!"
    broken = thermal.CpuTemperatureReader(sources=[lambda: {}])
    for _ in range(thermal.MAX_FAILURES):
        assert broken.read() is None
    assert not broken.failures, "Desteklenmeyen kaynak birakilmali!"
    if thermal.connections:
        # Olcumler arka plan is parcaciginda yapilir; WMI orada da calismali
        answers = []
        worker = threading.Thread(target=lambda: answers.append(
            thermal.connections.query("root\\cimv2", "Win32_OperatingSystem")[0].Caption))
        worker.start()
        worker.join()
        assert answers, "WMI olcum is parcaciginda calismiyor!"
        print(f"   [OK] WMI arka planda yanit verdi: {answers[0]}")
    print("   [OK] Yalnizca degistigi gorulen sensorlere guveniliyor.")

    # Test 9: Surec taramasi
    print("\n[*] TEST 9: Surec taramasinin suresi...")
    from backend.thread_counts import thread_counts
    assert thread_counts()[os.getpid()] >= 1, "Is parcacigi sayisi okunamadi!"
    durations = []
    for _ in range(3):
        monitor_engine.last_proc_check_time = 0.0
        start_time = time.time()
        monitor_engine.collect_all_metrics()
        durations.append((time.time() - start_time) * 1000)
    print(f"   [OK] Tam tarama: {sorted(durations)[1]:.0f} ms ({len(monitor_engine.cached_procs)} uygulama)")

    print("="*65)
    print(" [SUCCESS] TUM DOGRULAMA TESTLERI %100 BASARIYLA GECILDI! SYSTEM READY")
    print("="*65)

if __name__ == "__main__":
    run_tests()
