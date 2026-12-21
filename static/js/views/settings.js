import { copyReport, disks } from "../actions.js";
import { h, segmented, setText, toast, toggle } from "../dom.js";
import { gb, num } from "../format.js";
import { refresh, request, saveSettings } from "../store.js";

export function settingsView() {
    const save = async (changes, undo) => {
        try {
            return await saveSettings(changes);
        } catch (e) {
            undo?.();
            toast("Ayar kaydedilemedi", e.message, { error: true });
        }
    };

    const theme = segmented("Görünüm", [["system", "Windows ile aynı"], ["light", "Açık"], ["dark", "Koyu"]], "system", (value) => save({ theme: value }));
    const mode = segmented("Ölçüm hızı", [["ECO_GAME", "Tasarruf (5 sn)"], ["REALTIME", "Canlı (1,5 sn)"]], "", (value) => save({ mode: value }));
    const autoRam = toggle("Belleği kendiliğinden boşalt", false, () => save({ auto_ram: autoRam.input.checked }, () => { autoRam.input.checked = !autoRam.input.checked; }));
    const startup = toggle("Windows ile başlat", false, () => save({ startup: startup.input.checked }, () => { startup.input.checked = !startup.input.checked; }));
    startup.input.disabled = true;
    request("/api/settings").then((s) => {
        startup.input.checked = s.startup;
        startup.input.disabled = false;
    }).catch(() => {});

    const row = (name, text, control) => h("div", { class: "setting" }, h("div", {}, h("h3", {}, name), h("p", {}, text)), control);
    const specs = h("dl", { class: "specs" });

    function update({ live, settings }) {
        if (!settings) return;
        theme.set(settings.theme);
        mode.set(settings.mode);
        autoRam.input.checked = settings.auto_ram;
        if (!live) return;
        const info = live.system_info;
        const entries = [
            ["System Radar", `Sürüm ${document.documentElement.dataset.version}`],
            ["İşletim sistemi", `${info.os_name} ${info.os_release} (${info.os_version})`],
            ["Bilgisayar adı", info.hostname],
            ["İşlemci", `${info.cpu_model}, ${num(info.physical_cores)} çekirdek, ${num(info.logical_cores)} iş parçacığı`],
            ["Ekran kartı", `${info.gpu_model || "Model okunamadı"}${live.gpu.vram_total_mb ? `, ${gb(live.gpu.vram_total_mb / 1024)}` : ""}`],
            ["Bellek", gb(live.memory.total_gb)],
            ["Diskler", disks(live).map((d) => `${d.mountpoint.replace(/\\$/, "")} ${gb(d.total_gb)}`).join(", ") || "Bulunamadı"],
        ];
        if (!specs.children.length) specs.replaceChildren(...entries.flatMap(([k]) => [h("dt", {}, k), h("dd")]));
        entries.forEach(([, v], i) => setText(specs.children[i * 2 + 1], v));
    }

    return {
        el: [
            h("header", {}, h("h1", {}, "Ayarlar")),
            h("section", { class: "panel", "aria-label": "Tercihler" },
                row("Görünüm", "Açık veya koyu renkler.", theme),
                row("Ölçüm hızı", "Canlı mod ani sıçramaları daha iyi yakalar, Tasarruf modu arka planda en az yükü bindirir.", mode),
                row("Belleği kendiliğinden boşalt", "Kullanım %82'yi geçince uygulamaların kullanmadığı bellek geri alınır; en fazla 3 dakikada bir.", autoRam.el),
                row("Windows ile başlat", "Bilgisayar açıldığında System Radar da açılır.", startup.el),
                row("Bildirimleri dene", "Bir deneme uyarısı oluşturur ve günlüğe yazar.",
                    h("button", { class: "btn", onclick: async () => {
                        try {
                            await request("/api/events/test", { method: "POST" });
                            await refresh();
                        } catch (e) {
                            toast("Deneme uyarısı oluşturulamadı", e.message, { error: true });
                        }
                    } }, "Uyarı oluştur"))),
            h("section", { class: "panel" },
                h("div", { class: "panel-head" }, h("h2", {}, "Bilgisayarınız"),
                    h("button", { class: "btn btn-small", onclick: copyReport }, "Raporu kopyala")),
                specs),
        ],
        update,
    };
}
