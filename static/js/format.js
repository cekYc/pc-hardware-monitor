const cache = {};
function nf(digits) {
    return (cache[digits] ??= new Intl.NumberFormat("tr-TR", { maximumFractionDigits: digits }));
}

export const num = (v, digits = 0) => nf(digits).format(v);
export const pct = (v, digits = 0) => `%${num(v, digits)}`;
export const temp = (v) => `${num(v)} °C`;
export const gb = (v) => `${num(v, v < 100 ? 1 : 0)} GB`;
export const memory = (mb) => (mb >= 1024 ? `${num(mb / 1024, 1)} GB` : `${num(mb)} MB`);

/** KB/sn cinsinden hız: 80 KB/sn, 1,2 MB/sn */
export function speed(kb) {
    if (kb === null || kb === undefined) return "yok";
    if (kb >= 1000) return `${num(kb / 1024, kb >= 102400 ? 0 : 1)} MB/sn`;
    return `${num(kb)} KB/sn`;
}

export function duration(seconds) {
    const minutes = Math.floor(seconds / 60);
    const hours = Math.floor(minutes / 60);
    if (hours) return `${hours} sa ${minutes % 60} dk`;
    return minutes ? `${minutes} dk` : `${Math.floor(seconds)} sn`;
}

const clockFormat = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit" });
const clockSecFormat = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
export const clock = (unix) => clockFormat.format(unix * 1000);
export const clockSec = (unix) => clockSecFormat.format(unix * 1000);

/** Sunucunun "2026-12-21 21:14:32" biçimi. Eski sürümlerin yalnızca saat içeren kayıtlarında tarih null olur. */
export function parseStamp(stamp) {
    const match = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})/.exec(stamp || "");
    if (!match) return { date: null, time: (stamp || "").slice(0, 5) };
    return { date: new Date(`${match[1]}T00:00:00`), time: match[2] };
}

const dayFormat = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", weekday: "long" });
export function dayName(date) {
    if (!date) return "Daha önce";
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const diff = Math.round((today - date) / 86400000);
    return diff === 0 ? "Bugün" : diff === 1 ? "Dün" : dayFormat.format(date);
}

/** "13th Gen Intel(R) Core(TM) i7-13700H CPU @ 2.40GHz" -> "Intel Core i7-13700H" */
export function shortModel(name) {
    return (name || "")
        .replace(/\((R|TM|C)\)/gi, "")
        .replace(/^\d+th Gen /i, "")
        .replace(/ (with|w\/) .*$/i, "")
        .replace(/ CPU| Processor| \d+-Core| @ .*$/gi, "")
        .replace(/^NVIDIA (GeForce )?/i, "")
        .replace(/ GPU$/i, "")
        .replace(/\s+/g, " ")
        .trim();
}
