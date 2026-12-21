# AIOps System Radar

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-1c4a38?style=flat-square)
![License](https://img.shields.io/badge/lisans-MIT-1c4a38?style=flat-square)

**Bilgisayarınız yavaşladığında "ne oldu, kim yaptı, ne yapmalıyım?" sorularını tek ekranda yanıtlayan Windows uygulaması.**

<p align="center">
  <img src="yeni_hali.png" alt="Genel bakış: durum cümlesi, sağlık puanı ve ortak zaman çizelgesi" width="100%">
</p>

Kurulum gerektirmez, hesap istemez, internete veri göndermez. Tek bir `.exe` dosyasıdır; kapatınca saatin yanındaki simgesinde çalışmaya devam eder.

## Ne işe yarar?

### Yavaşlamanın suçlusunu gösterir
İşlemci, ekran kartı, bellek, disk ve ağ aynı zaman ekseninde alt alta durur. Grafikte bir ana geldiğinizde o saniyede işlemciyi en çok hangi uygulamanın kullandığı yazar. Son 5 dakikaya, 1 saate veya 24 saate bakabilirsiniz; yani takılma geçtikten sonra da nedenini bulursunuz.

### Durumu düz cümleyle söyler
"Bellek dolmaya yaklaşıyor", "C: sürücüsü doluyor". Her konunun yanında ne yapabileceğiniz ve sağlık puanını kaç puan düşürdüğü yazar. Puan yalnızca listede gördükleriniz kadar düşer.

<p align="center">
  <img src="docs/uyarilar.png" alt="Açık temada iki uyarı: bellek dolmaya yaklaşıyor, C sürücüsü doluyor" width="100%">
</p>

### `svchost.exe` yerine "Windows hizmetleri" yazar
Uygulamalar tanıdığınız adlarıyla ve ne işe yaradıklarıyla listelenir. Kapatılması Windows'u bozacak olanlar korunur, diğerleri tek düğmeyle kapanır.

### Oyuna yer açar, bitince geri verir
Oyun otopilotu bilinen oyunları kendiliğinden tanır; tanımadıklarını siz eklersiniz. İsterseniz oyunun işlemci önceliğini yükseltir ve OneDrive gibi eşitleme programlarını duraklatır. Oyun kapanınca hepsi eski haline döner; süre ve en yüksek sıcaklıklar oyun geçmişine yazılır.

<p align="center">
  <img src="docs/oyun.png" alt="Oyun sayfası: otopilot ayarları, oyundan önce kapatılabilecek uygulamalar ve oyun geçmişi" width="100%">
</p>

### Kendi yükünü de gösterir
System Radar'ın o anda ne kadar işlemci ve bellek kullandığı kenar çubuğunda sürekli yazar.

<sub>Ekran görüntülerindeki değerler örnek veridir.</sub>

## Diğer özellikler

- **Belleği boşalt:** Uygulamaların elinde tutup kullanmadığı belleği geri alır (`EmptyWorkingSet`) ve gerçekten ne kadar yer açıldığını yazar. İsterseniz kullanım %82'yi geçince kendiliğinden çalışır.
- **Raporu kopyala:** Donanım ve durum özetini foruma veya destek mesajına yapıştırılacak metin olarak panoya alır.
- **Günlük:** Siz bakmıyorken olan uyarıları tarihiyle saklar.
- **Görünüm:** Açık, koyu veya Windows ile aynı.
- **Klavye:** `1`-`5` sayfalar arasında geçer, `/` uygulama arar, zaman çizelgesinde ok tuşları geçmişte gezinir.

## Bilmeniz gerekenler

- Ekran kartı kullanımı ve sıcaklığı şimdilik yalnızca **NVIDIA** kartlarda okunur.
- Birçok bilgisayar işlemci sıcaklığını Windows'a vermez. Bu durumda ekran kartından yaklaşık bir değer hesaplanır, "tahmini" olarak işaretlenir ve uyarı üretmek için kullanılmaz.
- Uygulama kapatma ve öncelik değiştirme için **yönetici izni** ister.
- Panel yalnızca kendi bilgisayarınızdan açılır (`127.0.0.1`), ağdaki diğer cihazlara kapalıdır.

## Kurulum

### Hazır uygulama
[Releases](https://github.com/cekYc/pc-hardware-monitor/releases) sayfasından `AIOps_System_Radar.exe` dosyasını indirip çalıştırın.

### Kaynak koddan
```bash
git clone https://github.com/cekYc/pc-hardware-monitor.git
cd pc-hardware-monitor
pip install -r requirements.txt
python start_monitor.py
```

Yalnızca paneli tarayıcıda açmak için `python -m backend.app` çalıştırıp `http://localhost:5000` adresine gidin. Testler için `python test_engine.py`, tek dosyalık `.exe` üretmek için `python build_exe.py`.

## Proje yapısı

| Dosya | Görevi |
| :--- | :--- |
| `start_monitor.py` | Yönetici izniyle açılır, pencereyi ve sistem tepsisi simgesini başlatır. |
| `backend/monitor_engine.py` | Ölçümleri toplar, oyunları algılar, otopilotu yönetir. |
| `backend/ai_checkup.py` | Ölçümden sağlık puanını ve bulguları çıkarır. Bütün eşikler buradadır. |
| `backend/anomaly_detector.py` | Kayda değer olayları günlüğe yazar. |
| `backend/app_catalog.py` | Uygulama adları, açıklamaları ve korunan süreçler. |
| `backend/local_storage.py` | Son dakikaları bellekte, 24 saatlik geçmişi SQLite'ta tutar. |
| `backend/user_settings.py` | Tercihleri saklar. |
| `backend/cpu_optimizer.py`, `ping_optimizer.py`, `ram_booster.py` | Oyun önceliği, arka plan duraklatma ve bellek boşaltma. |
| `backend/app.py` | Arayüzün kullandığı yerel API. |
| `static/js/timeline.js` | Zaman çizelgesi ve grafik kuralları. |
| `static/js/views/` | Sayfalar: genel bakış, uygulamalar, oyun, günlük, ayarlar. |

Arayüzün derleme adımı yoktur ve dışarıdan hiçbir dosya yüklemez. Yazı tipi [Archivo](https://github.com/Omnibus-Type/Archivo), SIL Open Font License ile dağıtılır (`static/fonts/OFL.txt`).

---

## 👨‍💻 Geliştirici (Developer)
**Ceky** — Software Developer & System Architecture Enthusiast  
*Bu proje otonom sistem takibi ve oyuncu performansı odağıyla tamamen Ceky tarafından tasarlanıp geliştirilmiştir.* 🛡️🚀
