import { closeApps } from "../actions.js";
import { h, icon, setText } from "../dom.js";
import { memory, num, pct } from "../format.js";

const COLUMNS = [
    { key: "label", text: "Uygulama", first: "ascending" },
    { key: "cpu", text: "İşlemci" },
    { key: "memory_mb", text: "Bellek" },
    { key: "count", text: "İşlem" },
    { key: "threads", text: "İş parçacığı" },
    { key: "pid", text: "PID", first: "ascending" },
];

export function appsView() {
    let sort = { key: "memory_mb", dir: "descending" };
    let apps = [];
    const rows = new Map();   // exe adı -> satır

    const lede = h("p", { class: "lede" });
    const search = h("input", { type: "search", placeholder: "Ad veya PID ara", "aria-label": "Uygulama ara", oninput: () => render(true) });
    const headers = COLUMNS.map((c) => h("th", { scope: "col" }, h("button", { type: "button", onclick: () => sortBy(c) }, c.text)));
    const tbody = h("tbody");
    const none = h("p", { class: "empty", hidden: true });

    function sortBy(column) {
        const first = column.first ?? "descending";
        const flipped = sort.dir === "ascending" ? "descending" : "ascending";
        sort = { key: column.key, dir: sort.key === column.key ? flipped : first };
        render(true);
    }

    function visibleApps() {
        const query = search.value.trim().toLocaleLowerCase("tr");
        const sign = sort.dir === "ascending" ? 1 : -1;
        return apps
            .filter((a) => !query || `${a.label} ${a.name} ${a.about}`.toLocaleLowerCase("tr").includes(query) || String(a.pid).startsWith(query))
            .sort((a, b) => sign * (typeof a[sort.key] === "string" ? a[sort.key].localeCompare(b[sort.key], "tr") : a[sort.key] - b[sort.key]));
    }

    function createRow(app) {
        const cells = { cpu: h("td"), memory_mb: h("td"), count: h("td"), threads: h("td", { class: "dim" }), pid: h("td", { class: "dim" }) };
        const row = {
            app, cells,
            el: h("tr", {},
                h("td", { class: "app-cell" }, h("div", { class: "app-name", title: app.name },
                    h("b", {}, app.label),
                    h("span", {}, [app.about, app.label === app.name ? "" : app.name].filter(Boolean).join(", ")))),
                ...Object.values(cells),
                h("td", {}, app.protected
                    ? h("span", { class: "dim", title: "Kapatılması Windows'u veya bu pencereyi etkiler" }, "Korunuyor")
                    : h("button", { class: "btn btn-small", "aria-label": `${app.label} uygulamasını kapat`, onclick: () => closeApps([row.app]) }, "Kapat"))),
        };
        return row;
    }

    function render(force = false) {
        const list = visibleApps();
        for (const app of list) {
            if (!rows.has(app.name)) rows.set(app.name, createRow(app));
            const row = rows.get(app.name);
            row.app = app;
            setText(row.cells.cpu, pct(app.cpu, 1));
            row.cells.cpu.classList.toggle("hot", app.cpu >= 25);
            setText(row.cells.memory_mb, memory(app.memory_mb));
            setText(row.cells.count, num(app.count));
            setText(row.cells.threads, num(app.threads));
            setText(row.cells.pid, String(app.pid));
        }

        // Fare veya klavye odağı tablodayken satırlar yer değiştirmez: "Kapat" düğmesi elin altından kaymasın
        const busy = !force && (tbody.matches(":hover") || tbody.contains(document.activeElement));
        const wanted = list.map((a) => rows.get(a.name).el);
        if (busy) {
            const keep = new Set(wanted);
            for (const el of [...tbody.children]) if (!keep.has(el)) el.remove();
            for (const el of wanted) if (!el.isConnected) tbody.append(el);
        } else if (wanted.length !== tbody.children.length || wanted.some((el, i) => tbody.children[i] !== el)) {
            tbody.replaceChildren(...wanted);
        }

        COLUMNS.forEach((c, i) => {
            if (c.key === sort.key) headers[i].setAttribute("aria-sort", sort.dir);
            else headers[i].removeAttribute("aria-sort");
        });
        none.hidden = list.length > 0 || !apps.length;
        setText(none, `"${search.value.trim()}" ile eşleşen açık uygulama yok.`);
    }

    function update({ live }) {
        if (!live) return setText(lede, "Uygulama listesi alınıyor.");
        apps = live.processes.top_list;
        setText(lede, `${num(apps.length)} uygulama ve hizmet açık. Aynı uygulamanın işlemleri tek satırda toplanır.`);
        const open = new Set(apps.map((a) => a.name));
        for (const name of rows.keys()) if (!open.has(name)) rows.delete(name);
        render();
    }

    return {
        el: [
            h("header", { class: "head" }, h("div", {}, h("h1", {}, "Uygulamalar"), lede),
                h("label", { class: "search" }, icon("search"), search)),
            h("section", { class: "panel" }, h("div", { class: "table-wrap" }, h("table", { class: "apps-table" },
                h("thead", {}, h("tr", {}, headers, h("th", { scope: "col" }, h("span", { "aria-label": "İşlem" })))), tbody)), none),
        ],
        update,
        focusSearch: () => search.focus(),
    };
}
