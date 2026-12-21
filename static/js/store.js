/** Sunucuyla konuşan tek yer: durum burada tutulur, görünümler değişiklikleri buradan dinler. */

const LIVE_WINDOW_SEC = 300;

export const store = {
    live: null,        // Son ölçüm
    settings: null,
    points: [],        // Son 5 dakikanın grafik noktaları
    connected: true,
    events: null,      // Günlük; ilk yanıta kadar null
};

const listeners = new Set();
export function subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
}
const notify = () => listeners.forEach((fn) => fn(store));

export async function request(path, { method = "GET", body } = {}) {
    const response = await fetch(path, {
        method,
        headers: method === "GET" ? {} : { "Content-Type": "application/json" },
        body: method === "GET" ? undefined : JSON.stringify(body ?? {}),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || `Sunucu ${response.status} yanıtı verdi.`);
    return data;
}

let timer = null;
let failures = 0;

async function poll() {
    clearTimeout(timer);
    let nextSec = 3;
    try {
        const since = store.points.at(-1)?.t ?? 0;
        const data = await request(`/api/state?since=${since}`);
        const cutoff = Date.now() / 1000 - LIVE_WINDOW_SEC;
        const last = store.points.at(-1)?.t ?? 0; // Bu arada başka bir istek daha sonuçlanmış olabilir
        store.points = [...store.points, ...data.points.filter((p) => p.t > last)].filter((p) => p.t > cutoff);
        store.live = data.live;
        store.settings = data.settings;
        store.events = (await request("/api/events")).events;
        store.connected = true;
        failures = 0;
        nextSec = data.live ? data.interval_sec : 0.7;
    } catch {
        failures += 1;
        if (failures >= 2) store.connected = false;
    }
    notify();
    if (!document.hidden) {
        clearTimeout(timer);
        timer = setTimeout(poll, nextSec * 1000);
    }
}

export const refresh = poll;

export function startPolling() {
    // Pencere görünmüyorken hiç istek atılmaz; ölçümler arka planda birikmeye devam eder
    document.addEventListener("visibilitychange", () => (document.hidden ? clearTimeout(timer) : poll()));
    poll();
}

export async function saveSettings(changes) {
    store.settings = { ...store.settings, ...(await request("/api/settings", { method: "POST", body: changes })) };
    notify();
    if ("mode" in changes) poll();
    return store.settings;
}
