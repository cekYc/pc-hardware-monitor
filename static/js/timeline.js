/*
 * Zaman çizelgesi ve grafik kurallarımız
 *
 * 1. Tek zaman ekseni. Bütün parçalar aynı ekseni paylaşır; bir sıçramanın hangi parçalarda
 *    aynı anda olduğu alt alta görülür. İmleç hepsini birden keser.
 * 2. "Ne oldu" kadar "kim yaptı". Her an, o sırada işlemciyi en çok kullanan uygulamayla
 *    birlikte okunur; aralığın zirvesi üzerine gelmeden de yazılıdır.
 * 3. Renk kimlik değil durum anlatır. Çizgiler sakin yeşildir, yalnızca eşiği aşan kısım
 *    turuncuya döner. Eşik çizgisi, sağlık puanının kullandığı sınırla aynıdır.
 * 4. Yüzdeler her zaman 0-100 ölçeğinde çizilir; %3'lük oynama büyütülüp sorun gibi gösterilmez.
 * 5. Çift yönlü ölçümler (okuma/yazma, indirme/yükleme) tek ölçekte çizilir: gelen yukarı,
 *    giden aşağı. Yön ve etiket sayesinde ayrım renge bağlı kalmaz.
 * 6. Ölçüm yoksa çizgi de yoktur. Bilgisayarın kapalı olduğu süre birleştirilmez, sıfır çizilmez.
 * 7. Sürekli animasyon yoktur; grafik yalnızca yeni ölçüm geldiğinde çizilir.
 */
import { h, s, segmented, setText } from "./dom.js";
import { clock, clockSec, gb, memory, pct, shortModel, speed, temp } from "./format.js";
import { request, store } from "./store.js";

const HEIGHT = 76;
const PAD = 9;
const RANGES = {
    live: { label: "5 dk", sec: 300, tick: 60, gap: 20, phrase: "Son 5 dakikanın" },
    "1h": { label: "1 saat", sec: 3600, tick: 600, gap: 150, phrase: "Son 1 saatin" },
    "24h": { label: "24 saat", sec: 86400, tick: 10800, gap: 1500, phrase: "Son 24 saatin" },
};

const TRACKS = [
    { key: "cpu", name: "İşlemci", limit: 80 },
    { key: "gpu", name: "Ekran kartı" },
    { key: "ram", name: "Bellek", limit: 82 },
    { key: "disk", name: "Disk", up: "disk_r", down: "disk_w", upName: "Okuma", downName: "Yazma", scale: 1024, floor: 5120 },
    { key: "net", name: "Ağ", up: "rx", down: "tx", upName: "İndirme", downName: "Yükleme", scale: 1, floor: 100 },
];

export function createTimeline() {
    let range = "live";
    let history = [];
    let historyTimer = null;
    let hover = null;      // Üzerine gelinen nokta
    let view = null;       // Son çizimin noktaları ve ölçekleri

    const readout = h("p", { class: "readout" });
    const cursor = h("div", { class: "cursor", hidden: true });
    const rows = TRACKS.map(createRow);
    const axis = s("svg", { "aria-hidden": "true" });
    const tracks = h("div", {
        class: "tracks", tabindex: "0", role: "group",
        "aria-label": "Zaman çizelgesi. Sol ve sağ ok tuşlarıyla geçmişteki anlar arasında gezinin.",
    }, rows.map((r) => r.el), h("div", { class: "axis" }, axis), cursor);

    const el = h("section", { class: "panel timeline" },
        h("div", { class: "panel-head" },
            h("h2", {}, "Zaman çizelgesi"),
            readout,
            segmented("Zaman aralığı", Object.entries(RANGES).map(([k, r]) => [k, r.label]), range, setRange)),
        tracks);

    const resize = new ResizeObserver(() => draw());
    resize.observe(tracks);

    tracks.addEventListener("pointermove", (e) => {
        const box = rows[0].plot.getBoundingClientRect();
        if (e.clientX < box.left || e.clientX > box.right) return setHover(null);
        setHover(nearest(e.clientX - box.left));
    });
    tracks.addEventListener("pointerleave", () => setHover(null));
    tracks.addEventListener("blur", () => setHover(null));
    tracks.addEventListener("keydown", (e) => {
        const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (e.key === "Escape") return setHover(null);
        if (!step || !view?.points.length) return;
        e.preventDefault();
        const index = hover ? view.points.indexOf(hover) + step : view.points.length - 1;
        setHover(view.points[Math.max(0, Math.min(view.points.length - 1, index))]);
    });

    async function setRange(next) {
        range = next;
        clearTimeout(historyTimer);
        hover = null;
        if (range === "live") return draw();
        tracks.classList.add("is-stale");
        await loadHistory();
        tracks.classList.remove("is-stale");
    }

    async function loadHistory() {
        const wanted = range;
        try {
            const data = await request(`/api/history?range=${wanted}`);
            if (range !== wanted) return;
            history = data.points;
        } catch {
            if (range !== wanted) return;
            history = [];
        }
        draw();
        historyTimer = setTimeout(loadHistory, 60000);
    }

    function nearest(px) {
        if (!view?.points.length) return null;
        const t = view.from + (px / view.width) * (view.to - view.from);
        return view.points.reduce((best, p) => (Math.abs(p.t - t) < Math.abs(best.t - t) ? p : best));
    }

    function setHover(point) {
        hover = point;
        updateValues();
    }

    function draw() {
        const { live } = store;
        const width = rows[0].plot.clientWidth;
        if (!live || !width) return;

        const { sec, tick, gap } = RANGES[range];
        const source = range === "live" ? store.points : history;
        const to = range === "live" ? (source.at(-1)?.t ?? Date.now() / 1000) : Date.now() / 1000;
        const from = to - sec;
        const points = source.filter((p) => p.t >= from);
        const x = (t) => ((t - from) / sec) * width;
        view = { points, from, to, width, x };
        if (hover) hover = points.find((p) => p.t === hover.t) ?? null;

        for (const row of rows) row.draw(points, x, width, gap, live);
        drawAxis(from, to, tick, x, width);
        updateValues();
    }

    function drawAxis(from, to, tick, x, width) {
        const offset = new Date().getTimezoneOffset() * 60;
        const labels = [s("text", { class: "plot-text", x: width, y: 20, "text-anchor": "end" }, range === "live" ? "şimdi" : clock(to))];
        for (let t = Math.ceil((from - offset) / tick) * tick + offset; t < to; t += tick) {
            const px = x(t);
            if (px > 18 && px < width - 62) labels.push(s("text", { class: "plot-text", x: px, y: 20, "text-anchor": "middle" }, clock(t)));
        }
        axis.replaceChildren(...labels);
    }

    function updateValues() {
        const { live } = store;
        if (!live || !view) return;
        cursor.hidden = !hover;
        if (hover) {
            const box = rows[0].plot;
            cursor.style.left = `${box.offsetLeft + view.x(hover.t)}px`;
        }
        for (const row of rows) row.values(hover, live);

        if (hover) {
            const time = range === "live" ? clockSec(hover.t) : clock(hover.t);
            readout.replaceChildren(h("b", {}, time), hover.top
                ? ` itibarıyla işlemciyi en çok kullanan: ${hover.top} (${pct(hover.top_cpu)})`
                : " itibarıyla öne çıkan bir uygulama yok");
            return;
        }
        const peak = view.points.reduce((best, p) => ((p.cpu_max ?? p.cpu) > (best ? best.cpu_max ?? best.cpu : 0) ? p : best), null);
        if (!peak) return setText(readout, range === "live" ? "" : "Bu aralık için henüz kayıt yok");
        readout.replaceChildren(`${RANGES[range].phrase} işlemci zirvesi: `, h("b", {}, pct(peak.cpu_max ?? peak.cpu)),
            `, saat ${clock(peak.t)}${peak.top ? `, en çok kullanan ${peak.top}` : ""}`);
    }

    return { el, update: () => range === "live" ? draw() : updateValues(), destroy: () => { clearTimeout(historyTimer); resize.disconnect(); } };
}

function createRow(track) {
    const isPair = Boolean(track.up);
    const model = h("p");
    const cores = track.key === "cpu" ? h("div", { class: "cores", role: "img" }) : null;
    const svg = s("svg", { "aria-hidden": "true" });
    const none = h("div", { class: "none", hidden: true });
    const plot = h("div", { class: "track-plot" }, svg, none);

    const main = h("strong");
    const sub = h("small");
    const upValue = h("b");
    const downValue = h("b");
    const value = isPair
        ? h("div", { class: "track-value" }, h("div", { class: "pair" },
            h("i"), h("span", {}, track.upName), upValue,
            h("i", { class: "b" }), h("span", {}, track.downName), downValue))
        : h("div", { class: "track-value" }, main, sub);

    const el = h("div", { class: "track" }, h("div", { class: "track-name" }, h("h3", {}, track.name), model, cores), plot, value);

    function draw(points, x, width, gap, live) {
        describe(live);
        const unavailable = track.key === "gpu" && !live.gpu.has_data;
        svg.style.display = unavailable ? "none" : "";
        none.hidden = !unavailable;
        if (unavailable) {
            setText(none, "Bu ekran kartının kullanım verisi okunamıyor. Şimdilik yalnızca NVIDIA kartlar destekleniyor.");
            return;
        }
        svg.replaceChildren(...(isPair ? drawPair(points, x, width, gap) : drawPercent(points, x, width, gap)));
    }

    function drawPercent(points, x, width, gap) {
        const y = (v) => HEIGHT - 1 - (v / 100) * (HEIGHT - PAD - 1);
        const line = (key) => segments(points, key, gap).map((run) => path(run, x, (p) => y(p[key]))).join("");
        const area = (key) => segments(points, key, gap).map((run) => areaPath(run, x, (p) => y(p[key]), HEIGHT)).join("");
        const areaKey = points.some((p) => p[`${track.key}_max`] !== undefined) ? `${track.key}_max` : track.key;

        const shapes = () => [s("path", { class: "plot-area", d: area(areaKey) }), s("path", { class: "plot-line", d: line(track.key) })];
        const out = [s("line", { class: "plot-grid", x1: 0, x2: width, y1: y(50), y2: y(50) })];
        const last = points.at(-1);
        const lastOver = last && track.limit && last[track.key] > track.limit;

        if (!track.limit) {
            out.push(...shapes());
        } else {
            // Aynı çizgi iki kez çizilir: eşiğin altı sakin renkte, üstü uyarı renginde kırpılır
            const id = track.key;
            const edge = y(track.limit);
            out.push(
                s("clipPath", { id: `under-${id}` }, s("rect", { x: 0, y: edge, width, height: HEIGHT - edge })),
                s("clipPath", { id: `over-${id}` }, s("rect", { x: 0, y: -4, width, height: edge + 4 })),
                s("g", { "clip-path": `url(#under-${id})` }, ...shapes()),
                s("g", { class: "plot-over", "clip-path": `url(#over-${id})` }, ...shapes()));
            if (points.some((p) => (p[areaKey] ?? 0) > track.limit - 15)) {
                // Yazı, çizginin sol uçta bulunmadığı tarafa konur
                const labelY = points[0][track.key] > track.limit ? edge + 13 : edge - 4;
                out.push(
                    s("line", { class: "plot-limit", x1: 0, x2: width, y1: edge, y2: edge }),
                    s("text", { class: "plot-text", x: 2, y: labelY }, `uyarı sınırı ${pct(track.limit)}`));
            }
        }
        if (last && last[track.key] !== null) out.push(s("circle", { class: `plot-dot${lastOver ? " over" : ""}`, r: 4, cx: x(last.t), cy: y(last[track.key]) }));
        return out;
    }

    function drawPair(points, x, width, gap) {
        const mid = HEIGHT / 2;
        const top = niceCeil(Math.max(track.floor, ...points.map((p) => Math.max(p[track.up] ?? 0, p[track.down] ?? 0) * track.scale)));
        const yUp = (p) => mid - ((p[track.up] * track.scale) / top) * (mid - PAD);
        const yDown = (p) => mid + ((p[track.down] * track.scale) / top) * (mid - PAD);
        const runs = segments(points, track.up, gap);
        const out = [
            s("line", { class: "plot-grid", x1: 0, x2: width, y1: mid, y2: mid }),
            s("path", { class: "plot-area", d: runs.map((r) => areaPath(r, x, yUp, mid)).join("") }),
            s("path", { class: "plot-line", d: runs.map((r) => path(r, x, yUp)).join("") }),
            s("path", { class: "plot-area b", d: runs.map((r) => areaPath(r, x, yDown, mid)).join("") }),
            s("path", { class: "plot-line b", d: runs.map((r) => path(r, x, yDown)).join("") }),
            s("text", { class: "plot-text", x: 2, y: 13 }, `ölçek ${speed(top)}`),
        ];
        return out;
    }

    function describe(live) {
        const text = {
            cpu: shortModel(live.system_info.cpu_model),
            gpu: shortModel(live.gpu.model) || "Model okunamadı",
            ram: `${gb(live.memory.total_gb)} toplam`,
            disk: "↑ okuma, ↓ yazma",
            net: "↑ indirme, ↓ yükleme",
        }[track.key];
        setText(model, text);
        model.title = { cpu: live.system_info.cpu_model, gpu: live.gpu.model }[track.key] ?? "";
        if (cores) {
            const loads = live.cpu.per_core_percent;
            if (cores.children.length !== loads.length) cores.replaceChildren(...loads.map(() => h("i")));
            loads.forEach((v, i) => { cores.children[i].style.setProperty("--load", `${v}%`); });
            const label = `Çekirdek yükleri: ${loads.map((v) => pct(v)).join(", ")}`;
            cores.title = label;
            cores.setAttribute("aria-label", label);
        }
    }

    function values(point, live) {
        if (isPair) {
            const now = track.key === "disk"
                ? { disk_r: live.disk.read_mb_s, disk_w: live.disk.write_mb_s }
                : { rx: live.network.rx_kb_s, tx: live.network.tx_kb_s };
            const source = point ?? now;
            setText(upValue, speed(source[track.up] * track.scale));
            setText(downValue, speed(source[track.down] * track.scale));
            return;
        }
        const details = {
            cpu: () => {
                if (point) return [point.cpu, point.cpu_temp ? temp(point.cpu_temp) : ""];
                const { cpu_temp_c: t, cpu_estimated: estimated } = live.thermal;
                return [live.cpu.total_percent, t ? `${temp(t)}${estimated ? " (tahmini)" : ""}` : "sıcaklık okunamıyor"];
            },
            gpu: () => {
                if (!live.gpu.has_data) return ["", ""];   // Nedeni grafiğin yerinde yazıyor
                if (point) return [point.gpu, point.gpu_temp ? temp(point.gpu_temp) : ""];
                return [live.gpu.percent, `${temp(live.gpu.temperature)}, ${memory(live.gpu.vram_used_mb)} VRAM`];
            },
            ram: () => {
                if (point) return [point.ram, `${gb((point.ram / 100) * live.memory.total_gb)} dolu`];
                return [live.memory.percent, `${gb(live.memory.available_gb)} boş`];
            },
        }[track.key]();
        setText(main, details[0] === "" ? "" : details[0] === null || details[0] === undefined ? "Veri yok" : pct(details[0]));
        setText(sub, point && point[`${track.key}_max`] ? `en yüksek ${pct(point[`${track.key}_max`])}` : details[1]);
    }

    return { el, plot, draw, values };
}

/** Ölçümü olmayan yerlerde çizgiyi böler. */
function segments(points, key, gap) {
    const runs = [];
    let run = null;
    let previous = null;
    for (const p of points) {
        const missing = p[key] === null || p[key] === undefined;
        if (missing || !run || p.t - previous.t > gap) run = null;
        if (!missing) {
            if (!run) runs.push((run = []));
            run.push(p);
        }
        previous = p;
    }
    return runs;
}

function path(run, x, y) {
    if (run.length === 1) return `M${x(run[0].t).toFixed(1)} ${y(run[0]).toFixed(1)}h0.1`;
    return run.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)} ${y(p).toFixed(1)}`).join("");
}

function areaPath(run, x, y, base) {
    return `${path(run, x, y)}V${base}H${x(run[0].t).toFixed(1)}Z`;
}

/** 1, 2, 5 basamaklarına yuvarlanmış üst sınır. 1000 KB'nin üstünde MB cinsinden yuvarlanır. */
function niceCeil(kb) {
    const unit = kb > 1000 ? 1024 : 1;
    const v = kb / unit;
    const power = 10 ** Math.floor(Math.log10(v));
    const step = [1, 2, 5, 10].find((m) => m * power >= v) ?? 10;
    return step * power * unit;
}
