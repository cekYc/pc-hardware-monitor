from backend.app_catalog import label_of
from backend.formatting import tr_memory, tr_number

# (dikkat, kritik) °C. Güncel dizüstü işlemcileri tam yükte 90 °C'nin üzerinde çalışmak üzere
# tasarlanır ve hızlarını 95-100 °C'de kendileri düşürür; ekran kartları daha serin kalmalıdır.
TEMP_LIMITS = {"İşlemci": (95.0, 100.0), "Ekran kartı": (83.0, 88.0)}


class AICheckupDoctor:
    """
    Anlık ölçümden sağlık puanını ve açıklamalı bulgu listesini çıkarır.

    Puan 100'den başlar ve yalnızca listelenen bulgular kadar düşer; böylece arayüz
    "puanım neden 88?" sorusuna her zaman eksiksiz cevap verebilir.
    """

    def run_checkup(self, snapshot):
        findings = []

        def add(key, level, points, title, detail, advice="", action=None):
            findings.append({
                "key": key, "level": level, "points": points, "title": title,
                "detail": detail, "advice": advice, "action": action,
            })

        cpu = snapshot.get("cpu", {})
        mem = snapshot.get("memory", {})
        procs = snapshot.get("processes", {}).get("top_list", [])
        gaming = snapshot.get("autopilot", {}).get("is_gaming", False)

        # --- İşlemci: anlık sıçramalar değil, son 30 saniyenin ortalaması ---
        load = cpu.get("avg_30s", cpu.get("total_percent", 0.0))
        if load > 65.0:
            detail = f"Son 30 saniyenin ortalaması %{tr_number(load, 0)}."
            busiest = max(procs, key=lambda p: p["cpu"], default=None)
            if busiest and busiest["cpu"] >= 1.0:
                detail += f" En çok kullanan: {label_of(busiest['name'])} (%{tr_number(busiest['cpu'], 0)})."
            if gaming:
                add("cpu", "info", 5, "İşlemci oyun yükü altında", detail, "Oyun sırasında beklenen bir durum.")
            elif load >= 92.0:
                add("cpu", "critical", 25, "İşlemci tam yükte", detail,
                    "Bilerek ağır bir iş çalıştırmıyorsanız listenin başındaki uygulamayı kapatın.", "open_apps")
            elif load > 80.0:
                add("cpu", "attention", 12, "İşlemci yoğun", detail,
                    "Yavaşlık hissediyorsanız en çok kullanan uygulamaya bakın.", "open_apps")
            else:
                add("cpu", "info", 5, "İşlemci orta yükte", detail)

        # --- Bellek ---
        ram = mem.get("percent", 0.0)
        if ram > 82.0:
            detail = f"%{tr_number(ram, 0)} dolu"
            if mem.get("total_gb"):
                detail += f", {tr_number(mem.get('available_gb', 0.0))} GB boş"
            detail += "."
            hungriest = sorted(procs, key=lambda p: p["memory_mb"], reverse=True)[:3]
            if hungriest:
                detail += " En çok kullananlar: " + ", ".join(
                    f"{label_of(p['name'])} ({tr_memory(p['memory_mb'])})" for p in hungriest) + "."
            if ram >= 92.0:
                add("ram", "critical", 25, "Bellek neredeyse tükendi", detail,
                    "Bu noktada Windows diski bellek gibi kullanır ve takılmalar başlar. Kullanmadığınız uygulamaları kapatın.",
                    "clean_memory")
            else:
                add("ram", "attention", 12, "Bellek dolmaya yaklaşıyor", detail,
                    "Ağır bir oyun veya program açmadan önce yer açmak iyi olur.", "clean_memory")

        # --- Diskler ---
        for part in snapshot.get("disk", {}).get("partitions", []):
            if part.get("percent", 0) < 90.0 or part.get("total_gb", 0) < 1.0:
                continue
            critical = part["percent"] >= 96.0
            drive = part["mountpoint"].rstrip("\\") or part["mountpoint"]
            add(f"disk:{part['mountpoint']}", "critical" if critical else "attention", 20 if critical else 8,
                f"{drive} sürücüsü {'dolmak üzere' if critical else 'doluyor'}",
                f"%{tr_number(part['percent'], 0)} dolu, {tr_number(part['free_gb'])} GB boş yer kaldı.",
                "Windows'ta Ayarlar > Sistem > Depolama > Temizleme önerileri yolundan gereksiz dosyaları silebilirsiniz.")

        # --- Sıcaklık: yalnızca sensörden okunan değerler ---
        hot = overheated_part(measured_temps(snapshot))
        if hot:
            part_name, celsius, critical = hot
            add("temp", "critical" if critical else "attention", 20 if critical else 12,
                f"{part_name} {'aşırı ısındı' if critical else 'ısınıyor'}",
                f"{'Son 10 saniyenin ortalaması' if part_name == 'İşlemci' else 'Ekran kartı sıcaklığı'} {tr_number(celsius, 0)} °C.",
                "Hava çıkışlarının açık olduğundan emin olun; sürekli böyleyse fan ve toz temizliği gerekebilir. "
                "Donanım kendini korumak için hızını düşürebilir.")

        # --- Ağ ---
        upload = snapshot.get("network", {}).get("tx_kb_s", 0.0)
        if upload > 12000.0:
            add("upload", "info", 5, "Yoğun yükleme trafiği",
                f"Şu anda {tr_number(upload / 1024)} MB/sn veri gönderiliyor.",
                "Bulut eşitlemesi veya yedekleme olabilir.")

        order = {"critical": 0, "attention": 1, "info": 2}
        findings.sort(key=lambda f: (order[f["level"]], -f["points"]))
        levels = {f["level"] for f in findings}
        return {
            "score": max(0, 100 - sum(f["points"] for f in findings)),
            "level": "critical" if "critical" in levels else "attention" if "attention" in levels else "good",
            "findings": findings,
        }


def measured_temps(snapshot):
    """
    Uyarıya esas sıcaklıklar: ekran kartında son okuma, işlemcide son 10 saniyenin ortalaması.
    Tahmini işlemci sıcaklığının ortalaması olmadığı için dahil edilmez.
    """
    temps = {}
    if snapshot.get("thermal", {}).get("cpu_avg_10s"):
        temps["İşlemci"] = snapshot["thermal"]["cpu_avg_10s"]
    gpu = snapshot.get("gpu", {})
    if gpu.get("has_data") and gpu.get("temperature"):
        temps["Ekran kartı"] = float(gpu["temperature"])
    return temps


def overheated_part(temps):
    """Kendi sınırını en çok aşan parça: (ad, °C, kritik mi). Sınırı aşan yoksa None."""
    over = [(celsius - TEMP_LIMITS[part][0], part, celsius) for part, celsius in temps.items()
            if celsius >= TEMP_LIMITS[part][0]]
    if not over:
        return None
    _, part, celsius = max(over)
    return part, celsius, celsius >= TEMP_LIMITS[part][1]


ai_doctor = AICheckupDoctor()
