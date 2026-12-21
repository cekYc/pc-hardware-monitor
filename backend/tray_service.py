import webbrowser
from backend.formatting import tr_memory
from backend.user_settings import user_settings
import threading
import os

class SystemTrayService:
    """
    Windows Sistem Tepsisi (System Tray / Sağ Alt Saat Yanı) Yönetim Servisi.
    Tarayıcı kapatılsa bile uygulamanın arka planda sessizce yaşamasını ve
    tek tıkla paneline veya mod ayarlarına hızlıca erişilmesini sağlar.
    """
    def __init__(self, monitor_engine_ref):
        self.monitor_engine = monitor_engine_ref
        self.icon = None
        self.is_running = False
        self.window = None
        self.allow_exit = False

    def set_window_ref(self, win):
        self.window = win

    def _create_icon_image(self):
        try:
            from PIL import Image, ImageDraw
            width = 64
            height = 64
            image = Image.new('RGBA', (width, height), color=(0, 0, 0, 0))
            draw = ImageDraw.Draw(image)

            # Arayüzdeki işaretin aynısı: devre kartı üzerinde altın kaplama iki lehim noktasını bağlayan yol
            draw.rounded_rectangle([0, 0, 63, 63], radius=14, fill=(18, 40, 32))
            gold = (217, 186, 115)
            draw.line([(26, 38), (41, 23), (48, 23)], fill=gold, width=6, joint="curve")
            draw.ellipse([8, 28, 36, 56], fill=gold)
            draw.ellipse([17, 37, 27, 47], fill=(18, 40, 32))
            draw.ellipse([41, 14, 59, 32], fill=gold)
            return image
        except Exception as e:
            print(f"[TrayService] Icon oluşturma hatası: {e}")
            return None

    def send_toast(self, title, message):
        if self.icon and self.is_running:
            try:
                self.icon.notify(message, title)
            except Exception as e:
                print(f"[TrayService] Toast bildirim hatası: {e}")

    def trigger_ram_booster(self, icon, item):
        try:
            from backend.ram_booster import ram_booster
            res = ram_booster.optimize_memory()
            if res["freed_mb"] >= 50:
                self.send_toast("Bellek boşaltıldı", f"{tr_memory(res['freed_mb'])} yer açıldı.")
            else:
                self.send_toast("Boşaltılacak bellek yok", "Uygulamalar zaten yalnızca kullandıkları belleği tutuyor.")
        except Exception as e:
            print(f"[TrayService] RAM Boos hatası: {e}")

    def toggle_startup_menu(self, icon, item):
        try:
            from backend.startup_manager import startup_manager
            res = startup_manager.toggle_startup()
            self.send_toast("Windows ile başlat", res["message"])
        except Exception as e:
            print(f"[TrayService] Startup toggle hatası: {e}")

    def open_dashboard(self, icon, item):
        if self.window:
            try:
                self.window.show()
                self.window.restore()
                print("[TrayService] Native masaüstü penceresi geri yüklendi.")
                return
            except Exception as e:
                print(f"[TrayService] Pencere uyandırılırken hata: {e}")
        webbrowser.open("http://localhost:5000")

    def _choose_mode(self, mode):
        user_settings.update({"mode": mode})
        self.monitor_engine.mode_before_game = None  # Kullanıcının seçimi otopilotun önüne geçer
        self.monitor_engine.set_mode(mode)

    def set_eco_mode(self, icon, item):
        self._choose_mode("ECO_GAME")
        print("[TrayService] ECO / Oyun Modu'na geçildi.")
        self.send_toast("Tasarruf modu", "Ölçümler 5 saniyede bir yapılacak.")

    def set_realtime_mode(self, icon, item):
        self._choose_mode("REALTIME")
        print("[TrayService] TAM CANLI Analiz Modu'na geçildi.")
        self.send_toast("Canlı mod", "Ölçümler 1,5 saniyede bir yapılacak.")

    def exit_app(self, icon, item):
        print("\n[TrayService] Kullanıcı çıkış talebi verdi, servisler ve masaüstü penceresi kapatılıyor...")
        self.allow_exit = True
        self.is_running = False
        # Oyun sırasında çıkılırsa duraklatılmış uygulamalar donmuş kalmasın
        self.monitor_engine.release_optimizers()
        if self.window:
            try:
                self.window.destroy()
            except Exception:
                pass
        if self.icon:
            self.icon.stop()
        self.monitor_engine.stop()
        os._exit(0)


    def run_tray(self):
        try:
            import pystray
            from pystray import MenuItem as item
            
            image = self._create_icon_image()
            if not image:
                print("[TrayService] PIL/Pillow kurulu değil, sistem tepsisi atlanıyor.")
                return

            menu = pystray.Menu(
                item('Paneli aç', self.open_dashboard, default=True),
                item('Belleği boşalt', self.trigger_ram_booster),
                item('Windows ile başlat (aç/kapat)', self.toggle_startup_menu),
                pystray.Menu.SEPARATOR,
                item('Tasarruf modu (5 sn)', self.set_eco_mode),
                item('Canlı mod (1,5 sn)', self.set_realtime_mode),
                pystray.Menu.SEPARATOR,
                item('Çık', self.exit_app)
            )

            self.icon = pystray.Icon("AIOps_System_Radar", image, "AIOps System Radar", menu=menu)
            self.is_running = True
            print("[*] [System Tray] Sağ alt saatin yanına kalkan ikonu yerleştirildi!")
            self.icon.run()
        except Exception as e:
            print(f"[TrayService] Sistem tepsisi başlatılamadı: {e}")

    def start_in_background(self):
        t = threading.Thread(target=self.run_tray, daemon=True, name="TrayThread")
        t.start()
        return t

# Singleton ref helper will be attached in start_monitor.py
