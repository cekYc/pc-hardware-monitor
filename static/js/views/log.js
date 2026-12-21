import { confirmDialog, h, icon, segmented, toast } from "../dom.js";
import { dayName, parseStamp } from "../format.js";
import { refresh, request, store } from "../store.js";

const ICONS = { CRITICAL: "critical", WARNING: "attention", INFO: "info" };
const NAMES = { CRITICAL: "Kritik", WARNING: "Uyarı", INFO: "Bilgi" };

export function logView() {
    let filter = "all";
    let key = null;
    const list = h("section", { class: "panel", "aria-label": "Olaylar" });
    const clear = h("button", { class: "btn", onclick: clearLog }, "Günlüğü temizle");

    async function clearLog() {
        const ok = await confirmDialog({ title: "Günlük temizlensin mi?", message: "Bütün olay kayıtları silinir. Oyun geçmişi ve ayarlar kalır.", action: "Temizle" });
        if (!ok) return;
        try {
            await request("/api/events", { method: "DELETE" });
            await refresh();
        } catch (e) {
            toast("Günlük temizlenemedi", e.message, { error: true });
        }
    }

    function update({ events }) {
        if (!events) return;
        const shown = events.filter((e) => filter === "all" || (filter === "alerts") === (e.severity !== "INFO"));
        const nextKey = `${filter}|${shown.map((e) => e.id)}`;
        if (nextKey === key) return;
        key = nextKey;
        clear.disabled = !events.length;
        if (!shown.length) {
            const message = filter === "alerts" && events.length
                ? "Kayıtlı bir uyarı yok."
                : "Henüz kayıt yok. Uyarılar, algılanan oyunlar ve kapattığınız uygulamalar burada listelenir.";
            return list.replaceChildren(h("p", { class: "empty" }, message));
        }
        const out = [];
        let lastDay = null;
        for (const e of shown) {
            const { date, time } = parseStamp(e.timestamp);
            const day = dayName(date);
            if (day !== lastDay) out.push(h("h2", { class: "day" }, day));
            lastDay = day;
            const mark = icon(ICONS[e.severity]);
            mark.removeAttribute("aria-hidden");
            mark.setAttribute("role", "img");
            mark.setAttribute("aria-label", NAMES[e.severity]);
            out.push(h("article", { class: `event is-${e.severity}` }, h("time", {}, time), mark,
                h("div", {}, h("h3", {}, e.title), h("p", {}, e.details), e.recommendation && h("p", {}, e.recommendation))));
        }
        list.replaceChildren(...out);
    }

    return {
        el: [
            h("header", { class: "head" },
                h("div", {}, h("h1", {}, "Günlük"), h("p", { class: "lede" }, "Siz bakmıyorken olanlar.")),
                h("div", { class: "head-actions" },
                    segmented("Süzgeç", [["all", "Tümü"], ["alerts", "Uyarılar"], ["info", "Bilgi"]], filter, (v) => { filter = v; update(store); }), clear)),
            list,
        ],
        update,
    };
}
