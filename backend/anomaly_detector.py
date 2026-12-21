import time

from backend.ai_checkup import ai_doctor
from backend.app_catalog import label_of
from backend.formatting import tr_memory, tr_number
from backend.local_storage import storage_engine


class AnomalyDetector:
    """
    Her ölçümde sağlık puanını hesaplar ve kayda değer olayları günlüğe yazar.
    Aynı olay, bekleme süresi dolmadan günlüğe ikinci kez yazılmaz.
    """

    def __init__(self):
        self.last_cpu_pct = None
        self.last_logged = {}

    def _log(self, key, cooldown_sec, severity, title, details, recommendation=""):
        now = time.time()
        if now - self.last_logged.get(key, 0.0) < cooldown_sec:
            return
        self.last_logged[key] = now
        storage_engine.log_anomaly(severity, title, details, recommendation)

    def analyze(self, snapshot):
        report = ai_doctor.run_checkup(snapshot)
        snapshot["health"] = report

        # Dikkat isteyen her bulgu günlüğe de düşer. Sıcaklık uyarısını bildirimle
        # birlikte monitor_engine yazdığı için burada tekrarlanmaz.
        for f in report["findings"]:
            if f["level"] == "info" or f["key"] == "temp":
                continue
            cooldown = 6 * 3600 if f["key"].startswith("disk:") else 900
            self._log(f"{f['key']}:{f['level']}", cooldown,
                      "CRITICAL" if f["level"] == "critical" else "WARNING",
                      f["title"], f["detail"], f["advice"])

        procs = snapshot.get("processes", {}).get("top_list", [])
        cpu_total = snapshot.get("cpu", {}).get("total_percent", 0.0)
        if self.last_cpu_pct is not None and cpu_total - self.last_cpu_pct > 65.0 and cpu_total > 75.0:
            busiest = max(procs, key=lambda p: p["cpu"], default=None)
            cause = f" O sırada en çok kullanan: {label_of(busiest['name'])}." if busiest and busiest["cpu"] >= 1.0 else ""
            self._log("cpu_spike", 300, "WARNING", "İşlemci yükü aniden yükseldi",
                      f"Kullanım %{tr_number(self.last_cpu_pct, 0)} seviyesinden %{tr_number(cpu_total, 0)} seviyesine çıktı.{cause}",
                      "Kısa sürdüyse önemsizdir. Sık oluyorsa bu uygulamanın açılış veya güncelleme ayarlarına bakın.")
        self.last_cpu_pct = cpu_total

        hungriest = max(procs, key=lambda p: p["memory_mb"], default=None)
        if hungriest and hungriest["memory_mb"] > 2800.0:
            self._log(f"ram_app:{hungriest['name']}", 3600, "INFO",
                      f"{label_of(hungriest['name'])} çok bellek kullanıyor",
                      f"Toplam {tr_memory(hungriest['memory_mb'])}.",
                      "Zamanla sürekli artıyorsa uygulamayı kapatıp yeniden açmak belleği geri kazandırır.")

        connections = snapshot.get("network", {}).get("active_connections", 0)
        if connections > 180:
            self._log("connections", 3600, "INFO", "Çok sayıda açık ağ bağlantısı",
                      f"Şu anda {connections} bağlantı açık.",
                      "İndirme veya torrent programları oyunlarda gecikmeyi artırabilir.")

        return report["score"]


anomaly_analyzer = AnomalyDetector()
