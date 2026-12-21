"""
Görev listesindeki .exe adlarını insanların tanıdığı adlara çevirir.

Her kayıt: exe adı -> (görünen ad, ne işe yaradığı, oyundan önce kapatılabilir mi)
"""

CATALOG = {
    # Tarayıcılar
    "chrome.exe": ("Google Chrome", "Web tarayıcısı", True),
    "msedge.exe": ("Microsoft Edge", "Web tarayıcısı", True),
    "firefox.exe": ("Firefox", "Web tarayıcısı", True),
    "brave.exe": ("Brave", "Web tarayıcısı", True),
    "opera.exe": ("Opera", "Web tarayıcısı", True),
    "vivaldi.exe": ("Vivaldi", "Web tarayıcısı", True),
    "zen.exe": ("Zen Browser", "Web tarayıcısı", True),
    # Sohbet, müzik, eşitleme
    "discord.exe": ("Discord", "Sesli ve yazılı sohbet", True),
    "spotify.exe": ("Spotify", "Müzik", True),
    "slack.exe": ("Slack", "Ekip sohbeti", True),
    "ms-teams.exe": ("Microsoft Teams", "Toplantı ve sohbet", True),
    "teams.exe": ("Microsoft Teams", "Toplantı ve sohbet", True),
    "whatsapp.exe": ("WhatsApp", "Mesajlaşma", True),
    "telegram.exe": ("Telegram", "Mesajlaşma", True),
    "onedrive.exe": ("OneDrive", "Dosya eşitleme", True),
    "googledrivefs.exe": ("Google Drive", "Dosya eşitleme", True),
    "dropbox.exe": ("Dropbox", "Dosya eşitleme", True),
    # Oyun başlatıcıları
    "steam.exe": ("Steam", "Oyun başlatıcı", False),
    "steamwebhelper.exe": ("Steam (mağaza ve sohbet)", "Steam'in web bölümü", False),
    "epicgameslauncher.exe": ("Epic Games Launcher", "Oyun başlatıcı", True),
    "riotclientservices.exe": ("Riot Client", "Oyun başlatıcı", False),
    "battle.net.exe": ("Battle.net", "Oyun başlatıcı", True),
    # Oyunlar
    "cs2.exe": ("Counter-Strike 2", "Oyun", False),
    "csgo.exe": ("CS:GO", "Oyun", False),
    "valorant-win64-shipping.exe": ("VALORANT", "Oyun", False),
    "fortniteclient-win64-shipping.exe": ("Fortnite", "Oyun", False),
    "league of legends.exe": ("League of Legends", "Oyun", False),
    "gta5.exe": ("GTA V", "Oyun", False),
    "cyberpunk2077.exe": ("Cyberpunk 2077", "Oyun", False),
    "r5apex.exe": ("Apex Legends", "Oyun", False),
    "dota2.exe": ("Dota 2", "Oyun", False),
    "witcher3.exe": ("The Witcher 3", "Oyun", False),
    "rdr2.exe": ("Red Dead Redemption 2", "Oyun", False),
    "eldenring.exe": ("Elden Ring", "Oyun", False),
    "overwatch.exe": ("Overwatch", "Oyun", False),
    "robloxplayerbeta.exe": ("Roblox", "Oyun", False),
    # Geliştirme
    "code.exe": ("Visual Studio Code", "Kod düzenleyici", False),
    "docker desktop.exe": ("Docker Desktop", "Konteyner yönetimi", False),
    "vmmem": ("WSL / sanal makine belleği", "Linux alt sistemi veya Hyper-V", False),
    "vmmemwsl": ("WSL belleği", "Windows için Linux alt sistemi", False),
    "aiops_system_radar.exe": ("System Radar", "Şu anda baktığınız uygulama", False),
    # Windows
    "explorer.exe": ("Dosya Gezgini", "Masaüstü, görev çubuğu ve klasörler", False),
    "dwm.exe": ("Masaüstü Pencere Yöneticisi", "Pencereleri ekrana çizen Windows bileşeni", False),
    "svchost.exe": ("Windows hizmetleri", "Arka plandaki Windows hizmetlerini barındırır", False),
    "msmpeng.exe": ("Windows Defender", "Virüs taraması", False),
    "searchindexer.exe": ("Windows Arama", "Dosya arama dizinini günceller", False),
    "searchhost.exe": ("Windows Arama", "Başlat menüsündeki arama", False),
    "startmenuexperiencehost.exe": ("Başlat menüsü", "Windows bileşeni", False),
    "runtimebroker.exe": ("Runtime Broker", "Mağaza uygulamalarının izinlerini yönetir", False),
    "taskmgr.exe": ("Görev Yöneticisi", "Windows bileşeni", False),
    "audiodg.exe": ("Windows ses motoru", "Ses efektlerini işler", False),
    "msedgewebview2.exe": ("Edge WebView2", "Uygulamaların içindeki web pencereleri", False),
    "tiworker.exe": ("Windows Update", "Güncelleme kurulumu", False),
    "registry": ("Windows kayıt defteri", "Windows bileşeni", False),
    "memory compression": ("Bellek sıkıştırma", "Windows'un RAM'i verimli kullanma yöntemi", False),
    "system": ("Windows çekirdeği", "İşletim sisteminin kendisi", False),
}

# Kapatılması Windows'u, oturumu veya bu uygulamanın kendi penceresini düşüren süreçler.
PROTECTED = {
    "system", "system idle process", "registry", "memory compression", "secure system",
    "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe", "lsaiso.exe",
    "winlogon.exe", "svchost.exe", "fontdrvhost.exe", "dwm.exe", "explorer.exe",
    "sihost.exe", "audiodg.exe", "msmpeng.exe", "nissrv.exe", "tiworker.exe",
    "trustedinstaller.exe", "spoolsv.exe", "msedgewebview2.exe", "vmmem", "vmmemwsl",
    "aiops_system_radar.exe",
}


def describe(exe_name):
    key = exe_name.lower()
    label, about, background = CATALOG.get(key, (None, "", False))
    if label is None:
        label = exe_name[:-4] if key.endswith(".exe") else exe_name
    return {
        "label": label,
        "about": about,
        "background": background,
        "protected": key in PROTECTED,
    }


def label_of(exe_name):
    return describe(exe_name)["label"]
