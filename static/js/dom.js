/**
 * DOM düğümü üretir. Metinler her zaman textContent olarak eklenir; uygulama adları gibi
 * dışarıdan gelen veriler HTML olarak yorumlanamaz.
 */
export function h(tag, props = {}, ...children) {
    const el = document.createElement(tag);
    applyProps(el, props);
    el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
    return el;
}

const SVG = "http://www.w3.org/2000/svg";
export function s(tag, attrs = {}, ...children) {
    const el = document.createElementNS(SVG, tag);
    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
    el.append(...children);
    return el;
}

function applyProps(el, props) {
    for (const [key, value] of Object.entries(props)) {
        if (value === null || value === undefined || value === false) continue;
        if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
        else if (key === "class") el.className = value;
        else if (key === "style") el.style.cssText = value;
        else if (key in el && typeof value !== "string") el[key] = value;
        else el.setAttribute(key, value === true ? "" : value);
    }
}

export function icon(name) {
    const svg = s("svg", { class: "icon", "aria-hidden": "true" });
    svg.append(s("use", { href: `#i-${name}` }));
    return svg;
}

/** Yalnızca değiştiyse yazar; seçili metin ve ekran okuyucu her ölçümde bölünmez. */
export function setText(el, text) {
    if (el.textContent !== text) el.textContent = text;
}

/** Ölçüm çubuğu: seviye renginin yanında her zaman sayı da yazılır. */
export function meter(percent, level = "good") {
    const fill = h("i");
    const el = h("div", { class: "meter", "aria-hidden": "true" }, fill);
    el.update = (value, lvl = "good") => {
        fill.style.width = `${Math.max(0, Math.min(100, value))}%`;
        el.className = `meter is-${lvl}`;
    };
    el.update(percent, level);
    return el;
}

export function toggle(label, checked, onchange) {
    const input = h("input", { type: "checkbox", role: "switch", "aria-label": label, checked, onchange });
    return { el: h("span", { class: "switch" }, input, h("span")), input };
}

/** Birbirini dışlayan seçenekler. onselect yalnızca değer değiştiğinde çağrılır. */
export function segmented(label, options, value, onselect) {
    const el = h("div", { class: "seg", role: "group", "aria-label": label },
        options.map(([key, text, title]) => h("button", { type: "button", "data-value": key, title }, text)));
    bindSegmented(el, onselect);
    el.set(value);
    return el;
}

export function bindSegmented(el, onselect) {
    el.set = (value) => {
        el.value = value;
        for (const b of el.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.value === value));
    };
    el.addEventListener("click", (e) => {
        const value = e.target.closest("button")?.dataset.value;
        if (value && value !== el.value) {
            el.set(value);
            onselect(value);
        }
    });
}

export function toast(title, message = "", { error = false } = {}) {
    const el = h("div", { class: `toast${error ? " is-error" : ""}` }, h("b", {}, title), message && h("p", {}, message));
    document.getElementById("toasts").append(el);
    setTimeout(() => el.remove(), error ? 9000 : 5000);
}

/** Geri alınamayan işlemlerden önce sorar; onaylanırsa true döner. */
export function confirmDialog({ title, message, action }) {
    const dialog = document.getElementById("dialog");
    dialog.replaceChildren(h("form", { method: "dialog" },
        h("h2", { id: "dialogTitle" }, title),
        h("p", {}, message),
        h("div", { class: "dialog-actions" },
            h("button", { class: "btn", value: "" }, "Vazgeç"),
            h("button", { class: "btn btn-main", value: "ok" }, action))));
    dialog.returnValue = "";
    dialog.showModal();
    return new Promise((resolve) => {
        dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true });
    });
}
