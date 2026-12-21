import { cleanMemory, copyReport, cpuTempText, disks } from "../actions.js";
import { h, icon, meter, segmented, setText } from "../dom.js";
import { gb, memory, num, pct, temp } from "../format.js";
import { createTimeline } from "../timeline.js";

export function overviewView() {
    const title = h("h1", {}, "İlk ölçüm yapılıyor");
    const summary = h("p", { class: "lede" }, "Birkaç saniye içinde bilgisayarınızın durumu burada görünecek.");
    const score = h("strong");
    const scoreBox = h("div", { class: "score", hidden: true }, h("p", {}, score, h("small", {}, "/100")), h("span", {}, "sağlık puanı"));
    const cleanButton = h("button", { class: "btn btn-main", onclick: (e) => cleanMemory(e.currentTarget) }, "Belleği boşalt");
    const actions = h("div", { class: "head-actions", hidden: true },
        cleanButton,
        h("button", { class: "btn", onclick: copyReport, title: "Donanım ve durum özetini panoya kopyalar" }, "Raporu kopyala"));

    const findings = h("section", { class: "panel findings", "aria-label": "Dikkat isteyen konular", hidden: true });
    const timeline = createTimeline();
    const top = topApps();
    const machine = machinePanel();
    const body = h("div", { class: "duo", hidden: true }, top.el, machine.el);
    timeline.el.hidden = true;

    let findingsKey = "";

    function update({ live, connected }) {
        if (!connected) {
            setText(title, "Ölçüm servisine ulaşılamıyor");
            setText(summary, "Uygulama kapanmış olabilir. Bağlantı yeniden deneniyor; aşağıdaki değerler son ölçüme ait.");
        } else if (live) {
            setText(title, headline(live));
            setText(summary, summarize(live));
        }
        if (!live) return;

        for (const el of [scoreBox, actions, timeline.el, body]) el.hidden = false;
        setText(score, num(live.health.score));
        renderFindings(live.health.findings);
        timeline.update();
        top.update(live);
        machine.update(live);
    }

    function renderFindings(list) {
        // Yalnızca içerik değişince yeniden çizilir; aksi halde odaklanılan düğme her ölçümde kaybolur
        const key = JSON.stringify(list);
        if (key === findingsKey) return;
        findingsKey = key;
        findings.hidden = !list.length;
        // Aynı düğme bulgunun yanında zaten varsa başlıkta tekrarlanmaz
        cleanButton.hidden = list.some((f) => f.action === "clean_memory");
        const focused = findings.contains(document.activeElement);
        findings.replaceChildren(...list.map((f) => h("article", { class: `finding is-${f.level}` },
            icon(f.level),
            h("div", {}, h("h3", {}, f.title), h("p", {}, f.detail, f.advice ? ` ${f.advice}` : "")),
            f.action === "clean_memory" ? h("button", { class: "btn btn-main btn-small", onclick: (e) => cleanMemory(e.currentTarget) }, "Belleği boşalt")
                : f.action === "open_apps" ? h("button", { class: "btn btn-small", onclick: () => { location.hash = "uygulamalar"; } }, "Uygulamalara bak")
                    : h("span"),
            h("span", { class: "points" }, `−${f.points} puan`))));
        if (focused) findings.querySelector("button")?.focus();
    }

    return {
        el: [
            h("header", { class: "verdict" }, h("div", {}, title, summary), scoreBox, actions),
            findings,
            timeline.el,
            body,
        ],
        update,
        destroy: timeline.destroy,
    };
}

function headline(live) {
    const urgent = live.health.findings.filter((f) => f.level !== "info");
    if (urgent.length === 1) return urgent[0].title;
    if (urgent.length > 1) return `${urgent.length} konu dikkatinizi istiyor`;
    if (live.autopilot.is_gaming) return `${live.autopilot.active_game} açık, her şey yolunda`;
    return "Bilgisayarınız rahat çalışıyor";
}

function summarize(live) {
    const parts = [`İşlemci ${pct(live.cpu.avg_30s)}`, `bellek ${pct(live.memory.percent)} dolu`];
    if (live.gpu.has_data) parts.push(`ekran kartı ${temp(live.gpu.temperature)}`);
    else if (cpuTempText(live)) parts.push(`işlemci ${cpuTempText(live)}`);
    return `${parts.join(", ")}.`;
}

function topApps() {
    let sortKey = "cpu";
    let latest = null;
    const list = h("div", { class: "top-list" });
    const rows = Array.from({ length: 6 }, () => {
        const name = h("b");
        const about = h("span");
        const cpu = h("span");
        const ram = h("span");
        const cpuBar = meter(0);
        const ramBar = meter(0);
        const el = h("div", { class: "top-row" },
            h("div", { class: "app-name" }, name, about),
            h("div", { class: "metric" }, cpu, cpuBar),
            h("div", { class: "metric" }, ram, ramBar));
        list.append(el);
        return { el, name, about, cpu, ram, cpuBar, ramBar };
    });

    function update(live) {
        latest = live;
        const apps = [...live.processes.top_list].sort((a, b) => b[sortKey] - a[sortKey]);
        const totalMb = live.memory.total_gb * 1024;
        rows.forEach((row, i) => {
            const app = apps[i];
            row.el.hidden = !app;
            if (!app) return;
            setText(row.name, app.label);
            row.name.title = app.name;
            setText(row.about, app.about || (app.label === app.name ? "" : app.name));
            setText(row.cpu, `İşlemci ${pct(app.cpu, 1)}`);
            setText(row.ram, `Bellek ${memory(app.memory_mb)}`);
            row.cpuBar.update(app.cpu);
            row.ramBar.update((app.memory_mb / totalMb) * 100);
        });
    }

    const el = h("section", { class: "panel" },
        h("div", { class: "panel-head" }, h("h2", {}, "En çok kullananlar"),
            segmented("Sıralama", [["cpu", "İşlemci"], ["memory_mb", "Bellek"]], sortKey, (key) => { sortKey = key; update(latest); })),
        list,
        h("div", { class: "panel-foot" }, h("a", { class: "link", href: "#uygulamalar" }, "Bütün uygulamalar")));
    return { el, update };
}

function machinePanel() {
    const diskBox = h("div", { class: "stack", style: "padding: 0" });
    const facts = h("dl", { class: "facts" });
    let diskRows = [];

    function update(live) {
        const list = disks(live);
        if (diskRows.length !== list.length) {
            diskRows = list.map(() => {
                const name = h("b");
                const free = h("span");
                const bar = meter(0);
                return { el: h("div", {}, h("div", { class: "disk-line" }, name, free), bar), name, free, bar };
            });
            diskBox.replaceChildren(...diskRows.map((r) => r.el));
        }
        list.forEach((d, i) => {
            const row = diskRows[i];
            setText(row.name, d.mountpoint.replace(/\\$/, ""));
            setText(row.free, `${gb(d.free_gb)} boş / ${gb(d.total_gb)}`);
            row.bar.update(d.percent, d.percent >= 96 ? "critical" : d.percent >= 90 ? "attention" : "good");
        });

        const { battery, network } = live;
        const entries = [
            battery.present && ["Pil", battery.power_plugged ? `${pct(battery.percent)}, fişe takılı`
                : `${pct(battery.percent)}${battery.minutes_left ? `, yaklaşık ${num(battery.minutes_left)} dk` : ""}`],
            ["Açık kalma süresi", live.uptime],
            ["Açılıştan beri indirilen", gb(network.total_rx_gb)],
            ["Açılıştan beri yüklenen", gb(network.total_tx_gb)],
            ["Açık ağ bağlantısı", num(network.active_connections)],
        ].filter(Boolean);
        if (facts.children.length !== entries.length * 2) facts.replaceChildren(...entries.flatMap(([k]) => [h("dt", {}, k), h("dd")]));
        entries.forEach(([, v], i) => setText(facts.children[i * 2 + 1], v));
    }

    const el = h("section", { class: "panel" },
        h("div", { class: "panel-head" }, h("h2", {}, "Diskler ve oturum")),
        h("div", { class: "stack" }, diskBox, facts));
    return { el, update };
}
