/** Build an element. Text is always set as text, so recipe content can never become markup. */
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style") for (const [p, x] of Object.entries(v)) el.style.setProperty(p, x);
    else if (k in el && k !== "list") el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...present(children));
  return el;
}

const present = (children) => children.flat().filter((c) => c !== null && c !== undefined && c !== false);

/** Replace everything inside an element. */
export function fill(el, ...children) {
  el.replaceChildren(...present(children));
}

/** Minutes since midnight today, shown as a clock time. */
export function clock(min) {
  const m = ((Math.floor(min) % 1440) + 1440) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

export function day(min) {
  const d = Math.floor(min / 1440);
  return d === 0 ? "" : d === 1 ? "tomorrow" : d === -1 ? "yesterday" : `in ${d} days`;
}

export function span(min) {
  const m = Math.round(min);
  if (m < 60) return `${m} min`;
  return m % 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m / 60} h`;
}

export function nowMinutes() {
  const d = new Date();
  return d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60;
}

export async function api(path, body) {
  let res;
  try {
    res = await fetch(path, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Tischzeit is not running any more. Start it again in the terminal.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Check the steps and try again.");
  return data;
}

export const STATIONS = { counter: "Counter", burner: "Stove", oven: "Oven", none: "Left to stand" };
