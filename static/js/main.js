import { bindSegmented, setText, toast } from "./dom.js";
import { memory, pct } from "./format.js";
import { saveSettings, startPolling, store, subscribe } from "./store.js";
import { appsView } from "./views/apps.js";
import { gameView } from "./views/game.js";
import { logView } from "./views/log.js";
import { overviewView } from "./views/overview.js";
import { settingsView } from "./views/settings.js";

const VIEWS = { genel: overviewView, uygulamalar: appsView, oyun: gameView, gunluk: logView, ayarlar: settingsView };
const container = document.getElementById("view");
let current = null;
let currentName = "";

function open(name) {
    current?.destroy?.();
    currentName = name;
    current = VIEWS[name]();
    container.replaceChildren(...current.el);
    for (const link of document.querySelectorAll(".nav a")) {
        if (link.dataset.view === name) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    }
    window.scrollTo(0, 0);
    update();
}

const nameFromHash = () => (location.hash.slice(1) in VIEWS ? location.hash.slice(1) : "genel");
window.addEventListener("hashchange", () => {
    if (location.hash === "#view") return; // "İçeriğe geç" bağlantısı
    open(nameFromHash());
    container.focus({ preventScroll: true });
});

// ---------- Kenar çubuğu ----------

const modeSwitch = document.getElementById("modeSwitch");
bindSegmented(modeSwitch, async (mode) => {
    try {
        await saveSettings({ mode });
    } catch (e) {
        toast("Ölçüm hızı değiştirilemedi", e.message, { error: true });
    }
});

let seenEventId = null;   // Günlük sayfasında görülen son kayıt
let toastedEventId = null;

function updateRail() {
    const { live, settings, events } = store;
    if (settings) {
        modeSwitch.set(settings.mode);
        document.documentElement.dataset.theme = settings.theme;
    }
    document.getElementById("navGame").hidden = !live?.autopilot.is_gaming;
    if (live) {
        setText(document.getElementById("ownUsage"),
            `System Radar şu anda işlemcinin ${pct(live.own_usage.cpu, 1)} kadarını ve ${memory(live.own_usage.memory_mb)} bellek kullanıyor.`);
    }

    if (!events) return;
    const newest = events[0]?.id ?? 0;
    seenEventId ??= newest;
    toastedEventId ??= newest;
    if (currentName === "gunluk") seenEventId = newest;

    const alerts = events.filter((e) => e.severity !== "INFO");
    const unseen = alerts.filter((e) => e.id > seenEventId).length;
    const badge = document.getElementById("navLog");
    badge.hidden = !unseen;
    setText(badge, String(unseen));
    badge.setAttribute("aria-label", `${unseen} yeni uyarı`);

    for (const e of alerts.filter((a) => a.id > toastedEventId).slice(0, 2)) toast(e.title, e.details);
    toastedEventId = Math.max(toastedEventId, newest);
}

function update() {
    updateRail();
    current.update(store);
}

// ---------- Klavye ----------

document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey || e.target.closest("input, select, textarea, dialog")) return;
    const name = Object.keys(VIEWS)[Number(e.key) - 1];
    if (name) location.hash = name;
    if (e.key === "/") {
        e.preventDefault();
        if (currentName !== "uygulamalar") {
            history.pushState(null, "", "#uygulamalar");
            open("uygulamalar");
        }
        current.focusSearch();
    }
});

open(nameFromHash());
subscribe(update);
startPolling();
