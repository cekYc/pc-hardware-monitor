import psutil
import os

from backend.app_catalog import PROTECTED

class CpuOptimizer:
    def __init__(self):
        self.is_enabled = False
        self.game_pid = None
        self.optimized = False
        self.original_priorities = {}  # pid -> (süreç, değiştirmeden önceki öncelik)
        
        # Sadece bilinen oyun dışı (veya Windows kritik olmayan) process'leri düşürürüz
        # Windows kritik servislerine (System, svchost, csrss vb.) dokunmak risklidir.
        self.critical_processes = PROTECTED | {"taskmgr.exe"}

    def toggle(self, state: bool):
        self.is_enabled = state
        print(f"[CpuOptimizer] CPU Turbo Durumu: {'AÇIK' if state else 'KAPALI'}")
        if not state and self.optimized:
            self.restore_all()

    def optimize_for_game(self, game_process_name):
        if not self.is_enabled or self.optimized:
            return

        print(f"[CpuOptimizer] '{game_process_name}' için işlemci odaklanıyor...")
        self.game_pid = None

        # 1. Oyunu bul ve High Priority yap
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if proc.info['name'] and proc.info['name'].lower() == game_process_name.lower():
                    self.game_pid = proc.info['pid']
                    p = psutil.Process(self.game_pid)
                    # Yüksek Öncelik atama (psutil.HIGH_PRIORITY_CLASS Windows'a özeldir)
                    try:
                        previous = p.nice()
                        p.nice(psutil.HIGH_PRIORITY_CLASS)
                        self.original_priorities[p.pid] = (p, previous)
                        print(f"  -> {game_process_name} (PID: {self.game_pid}) YÜKSEK önceliğe alındı.")
                    except AttributeError:
                        # Fallback for non-windows (though this is a windows app)
                        pass
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        if not self.game_pid:
            print(f"[CpuOptimizer] Oyun process'i bulunamadı.")
            return

        # 2. Diğer arka plan uygulamalarını (Tarayıcı, Discord vb.) Idle/Below Normal yap
        count_lowered = 0
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                p_name = proc.info['name']
                if not p_name:
                    continue
                p_name_lower = p_name.lower()
                p_pid = proc.info['pid']

                # Kendi process'imiz, oyun process'i veya kritik Windows process'i ise DOKUNMA
                if p_pid == self.game_pid or p_pid == os.getpid() or p_name_lower in self.critical_processes:
                    continue

                p = psutil.Process(p_pid)
                # İzin verilmeyen processlerde AccessDenied alınır (normaldir)
                try:
                    previous = p.nice()
                    p.nice(psutil.IDLE_PRIORITY_CLASS)
                    self.original_priorities[p_pid] = (p, previous)
                    count_lowered += 1
                except (psutil.AccessDenied, AttributeError):
                    continue
            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                continue

        print(f"[CpuOptimizer] {count_lowered} adet arka plan süreci (process) BEKLEME (Idle) moduna alındı.")
        self.optimized = True

    def restore_all(self):
        if not self.optimized:
            return

        count_restored = 0
        for p, previous in self.original_priorities.values():
            try:
                # psutil, pid başka bir sürece geçtiyse NoSuchProcess verir; yanlış sürece dokunulmaz
                p.nice(previous)
                count_restored += 1
            except psutil.Error:
                continue

        print(f"[CpuOptimizer] {count_restored} sürecin önceliği eski haline getirildi.")
        self.original_priorities.clear()
        self.optimized = False
        self.game_pid = None

cpu_optimizer = CpuOptimizer()
