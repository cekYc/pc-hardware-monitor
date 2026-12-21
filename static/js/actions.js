import { confirmDialog, toast } from "./dom.js";
import { clockSec, gb, memory, num, pct, temp } from "./format.js";
import { refresh, request, store } from "./store.js";

export async function cleanMemory(button) {
    button.disabled = true;
    try {
        const result = await request("/api/memory/clean", { method: "POST" });
        if (result.freed_mb >= 50) toast(`${memory(result.freed_mb)} yer açıldı`, `${num(result.apps)} uygulamanın kullanmadığı bellek geri alındı.`);
        else toast("Boşaltılacak bellek yok", "Uygulamalar zaten yalnızca kullandıkları belleği tutuyor. Yer açmak için uygulama kapatın.");
        await refresh();
    } catch (e) {
        toast("Bellek boşaltılamadı", e.message, { error: true });
    } finally {
        button.disabled = false;
    }
}

export async function closeApps(apps) {
    const single = apps.length === 1;
    const processes = apps.reduce((sum, a) => sum + a.count, 0);
    const confirmed = await confirmDialog({
        title: single ? `${apps[0].label} kapatılsın mı?` : `${apps.length} uygulama kapatılsın mı?`,
        message: `${single ? "" : `${apps.map((a) => a.label).join(", ")}. `}`
            + `${processes > 1 ? `${processes} işlem birden sonlandırılır. ` : ""}Kaydedilmemiş işler kaybolur.`,
        action: "Kapat",
    });
    if (!confirmed) return false;
    try {
        const result = await request("/api/apps/close", { method: "POST", body: { names: apps.map((a) => a.name) } });
        if (result.closed.length) toast(`${result.closed.join(", ")} kapatıldı`);
        if (result.failed.length) toast(`${result.failed.join(", ")} kapatılamadı`, "Windows bu işleme izin vermedi.", { error: true });
        if (!result.closed.length && !result.failed.length) toast("Uygulama zaten kapanmış");
        await refresh();
        return true;
    } catch (e) {
        toast("Uygulama kapatılamadı", e.message, { error: true });
        return false;
    }
}

/** Foruma veya destek ekibine yapıştırılacak düz metin özet. */
export async function copyReport() {
    const { live } = store;
    if (!live) return;
    const info = live.system_info;
    const lines = [
        `System Radar ${document.documentElement.dataset.version} raporu, ${new Date().toLocaleDateString("tr-TR")} ${clockSec(Date.now() / 1000)}`,
        "",
        `İşletim sistemi: ${info.os_name} ${info.os_release} (${info.os_version})`,
        `İşlemci: ${info.cpu_model}, ${info.physical_cores} çekirdek / ${info.logical_cores} iş parçacığı`,
        `Ekran kartı: ${info.gpu_model || "bilinmiyor"}`,
        `Bellek: ${gb(live.memory.total_gb)}`,
        ...disks(live).map((d) => `Disk ${d.mountpoint} ${gb(d.total_gb)}, ${gb(d.free_gb)} boş`),
        "",
        `Sağlık puanı: ${live.health.score}/100`,
        `İşlemci kullanımı: ${pct(live.cpu.avg_30s)} (30 sn ortalama)${cpuTempText(live) ? `, ${cpuTempText(live)}` : ""}`,
        live.gpu.has_data ? `Ekran kartı kullanımı: ${pct(live.gpu.percent)}, ${temp(live.gpu.temperature)}` : null,
        `Bellek kullanımı: ${pct(live.memory.percent)}`,
        ...live.health.findings.map((f) => `- ${f.title}: ${f.detail}`),
        "",
        "En çok bellek kullananlar:",
        ...[...live.processes.top_list].sort((a, b) => b.memory_mb - a.memory_mb).slice(0, 5)
            .map((p) => `- ${p.label}: ${memory(p.memory_mb)}, işlemci ${pct(p.cpu, 1)}`),
    ].filter((line) => line !== null);
    try {
        await navigator.clipboard.writeText(lines.join("\n"));
        toast("Rapor kopyalandı", "Foruma veya destek mesajına yapıştırabilirsiniz.");
    } catch {
        toast("Rapor kopyalanamadı", "Pano erişimine izin verilmedi.", { error: true });
    }
}

export const disks = (live) => live.disk.partitions.filter((d) => d.total_gb >= 1);

export function cpuTempText(live) {
    const { cpu_temp_c: value, cpu_estimated: estimated } = live.thermal;
    if (!value) return "";
    return estimated ? `yaklaşık ${temp(value)}` : temp(value);
}
