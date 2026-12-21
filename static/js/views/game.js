import { closeApps } from "../actions.js";
import { h, icon, setText, toast, toggle } from "../dom.js";
import { dayName, duration, memory, parseStamp, pct, temp } from "../format.js";
import { request, saveSettings, store } from "../store.js";

export function gameView() {
    const lede = h("p", { class: "lede" });
    const switches = switchPanel();
    const cleanup = cleanupPanel();
    const games = knownGames();
    const sessions = sessionPanel();
    let wasGaming = null;

    function update(state) {
        const { live, settings } = state;
        if (!live) return;
        const { autopilot: pilot } = live;
        setText(lede, pilot.is_gaming ? playing(pilot) : settings.autopilot
            ? "Oyun bekleniyor. Tanınan bir oyun açtığınızda otopilot kendiliğinden devreye girer, kapattığınızda her şeyi eski haline getirir."
            : "Otopilot kapalı. Oyunlar yine kaydedilir ama sistemde bir değişiklik yapılmaz.");
        switches.update(settings);
        cleanup.update(live);
        games.update(live, settings);
        if (wasGaming !== pilot.is_gaming) sessions.load();
        wasGaming = pilot.is_gaming;
    }

    return { el: [h("header", {}, h("h1", {}, "Oyun"), lede), switches.el, cleanup.el, sessions.el, games.el], update };
}

function playing(pilot) {
    const applied = [
        pilot.cpu_applied && "işlemci önceliği oyunda",
        pilot.paused_apps > 0 && `${pilot.paused_apps} arka plan işlemi duraklatıldı`,
    ].filter(Boolean);
    return `${pilot.active_game} açık, ${duration(pilot.session_seconds)} oldu.${applied.length ? ` Otopilot: ${applied.join(", ")}.` : ""}`;
}

function switchPanel() {
    const defs = [
        ["autopilot", "Oyun otopilotu", "Oyun açılınca ölçümleri 5 saniyeye seyreltir ve aşağıda açık olan seçenekleri uygular."],
        ["cpu_turbo", "İşlemciyi oyuna ver", "Oyunun önceliğini yükseltir, diğer uygulamalarınkini düşürür. Windows bileşenlerine dokunmaz. Arkada yayın veya kayıt yapıyorsanız kapalı tutun."],
        ["ping_optimizer", "Arka plan indirmelerini duraklat", "OneDrive, Google Drive, Dropbox, Epic Games ve torrent programlarını oyun boyunca dondurur, DNS önbelleğini temizler. Steam mağazası ve sohbeti de duraklar."],
    ];
    const rows = defs.map(([key, name, text]) => {
        const { el, input } = toggle(name, false, async () => {
            try {
                await saveSettings({ [key]: input.checked });
            } catch (e) {
                input.checked = !input.checked;
                toast("Ayar değiştirilemedi", e.message, { error: true });
            }
        });
        return { key, input, el: h("div", { class: `setting${key === "autopilot" ? "" : " is-child"}` }, h("div", {}, h("h3", {}, name), h("p", {}, text)), el) };
    });
    function update(settings) {
        for (const row of rows) {
            row.input.checked = settings[row.key];
            if (row.key === "autopilot") continue;
            row.input.disabled = !settings.autopilot;
            row.el.classList.toggle("is-off", !settings.autopilot);
        }
    }
    return { el: h("section", { class: "panel", "aria-label": "Otopilot" }, rows.map((r) => r.el)), update };
}

function cleanupPanel() {
    const selected = new Set();
    const list = h("div", { class: "pick-list" });
    const total = h("span", { class: "muted small" });
    const button = h("button", { class: "btn btn-main", disabled: true, onclick: async () => {
        const chosen = candidates.filter((a) => selected.has(a.name));
        if (await closeApps(chosen)) selected.clear();
    } }, "Seçilenleri kapat");
    const empty = h("p", { class: "empty" }, "Arka planda kapatılabilecek bir tarayıcı, sohbet veya eşitleme uygulaması açık değil.");
    const foot = h("div", { class: "pick-foot" }, total, button);
    let candidates = [];
    let key = "";

    function update(live) {
        candidates = live.processes.top_list.filter((a) => a.background && !a.protected);
        for (const name of selected) if (!candidates.some((a) => a.name === name)) selected.delete(name);
        const nextKey = candidates.map((a) => a.name).sort().join();
        if (nextKey !== key) {
            key = nextKey;
            list.replaceChildren(...candidates.map((a) => h("label", { class: "pick", "data-name": a.name },
                h("input", { type: "checkbox", checked: selected.has(a.name), onchange: (e) => {
                    if (e.target.checked) selected.add(a.name); else selected.delete(a.name);
                    summarize();
                } }), h("span", {}, a.label), h("span"))));
        }
        for (const a of candidates) setText(list.querySelector(`[data-name="${CSS.escape(a.name)}"]`).lastChild, memory(a.memory_mb));
        empty.hidden = candidates.length > 0;
        list.hidden = foot.hidden = !candidates.length;
        summarize();
    }
    function summarize() {
        const mb = candidates.filter((a) => selected.has(a.name)).reduce((sum, a) => sum + a.memory_mb, 0);
        button.disabled = !selected.size;
        setText(total, selected.size ? `Seçilenler şu anda ${memory(mb)} bellek kullanıyor.` : "Kapatmak istediklerinizi seçin.");
    }

    return {
        el: h("section", { class: "panel" },
            h("div", { class: "panel-head" }, h("div", {}, h("h2", {}, "Oyundan önce yer açın"),
                h("p", {}, "Bellek ve ekran kartını oyunla paylaşan, açık uygulamalar."))),
            list, empty, foot),
        update,
    };
}

function sessionPanel() {
    const box = h("div");
    async function load() {
        let sessions;
        try {
            ({ sessions } = await request("/api/games"));
        } catch {
            return box.replaceChildren(h("p", { class: "empty" }, "Oyun geçmişi okunamadı."));
        }
        if (!sessions.length) {
            return box.replaceChildren(h("p", { class: "empty" }, "Henüz kayıtlı oyun yok. Oynadığınız oyunların süresi ve ulaştığı en yüksek sıcaklıklar burada birikir."));
        }
        // Hiçbir oturumda okunamamış bir ölçüm için boş sütun gösterilmez
        const peaks = [["max_gpu_temp", "En yüksek ekran kartı", temp], ["max_cpu_temp", "En yüksek işlemci", temp], ["max_ram_percent", "En yüksek bellek", (v) => pct(v)]]
            .filter(([key]) => sessions.some((g) => g[key]));
        box.replaceChildren(h("div", { class: "table-wrap" }, h("table", {},
            h("thead", {}, h("tr", {}, ["Oyun", "Ne zaman", "Süre", ...peaks.map((p) => p[1])].map((t) => h("th", { scope: "col" }, t)))),
            h("tbody", {}, sessions.map((g) => h("tr", {}, h("td", {}, g.game_name), h("td", {}, when(g.timestamp)), h("td", {}, duration(g.duration_seconds)),
                peaks.map(([key, , format]) => h("td", {}, g[key] ? format(g[key]) : h("span", { class: "dim" }, "okunamadı")))))))));
    }
    return { el: h("section", { class: "panel" }, h("div", { class: "panel-head" }, h("h2", {}, "Oyun geçmişi")), box), load };
}

function when(stamp) {
    const { date, time } = parseStamp(stamp);
    return date ? `${dayName(date)}, ${time}` : stamp;
}

function knownGames() {
    const select = h("select", { class: "select", "aria-label": "Açık uygulamalar" });
    const chips = h("div", { class: "chips" });
    const add = h("button", { class: "btn", onclick: async () => {
        if (!select.value) return;
        await save([...store.settings.extra_games, select.value]);
    } }, "Oyun olarak ekle");
    let key = "";

    async function save(list) {
        try {
            await saveSettings({ extra_games: list });
        } catch (e) {
            toast("Oyun listesi kaydedilemedi", e.message, { error: true });
        }
    }

    function update(live, settings) {
        const extra = settings.extra_games;
        const apps = live.processes.top_list
            .filter((a) => !a.is_game && !a.protected && !a.background && !extra.includes(a.name))
            .sort((a, b) => b.memory_mb - a.memory_mb);
        const nextKey = `${apps.map((a) => a.name).sort()}|${extra}`;
        if (nextKey === key || document.activeElement === select) return;
        key = nextKey;
        const previous = select.value;
        select.replaceChildren(h("option", { value: "" }, "Açık uygulamalardan seçin"),
            ...apps.map((a) => h("option", { value: a.name }, a.label === a.name ? a.label : `${a.label} (${a.name})`)));
        select.value = apps.some((a) => a.name === previous) ? previous : "";
        chips.hidden = !extra.length;
        chips.replaceChildren(...extra.map((name) => h("span", { class: "chip" }, name,
            h("button", { type: "button", "aria-label": `${name} listeden çıkar`, onclick: () => save(store.settings.extra_games.filter((n) => n !== name)) }, icon("close")))));
    }

    return {
        el: h("section", { class: "panel" },
            h("div", { class: "panel-head" }, h("div", {}, h("h2", {}, "Oyununuz tanınmıyor mu?"),
                h("p", {}, "Yaygın oyunlar kendiliğinden tanınır. Diğerleri için oyunu açın, buradan seçip ekleyin."))),
            h("div", { class: "add-game" }, select, add), chips),
        update,
    };
}
