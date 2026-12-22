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

/** 7:05 pm or 19:05, whichever the browser's language uses. */
const twelve = new Intl.DateTimeFormat(navigator.language, { hour: "numeric" }).resolvedOptions().hour12;

/** Minutes since midnight today, shown as a clock time. */
export function clock(min) {
  const m = ((Math.floor(min) % 1440) + 1440) % 1440;
  if (twelve) return `${Math.floor(m / 60) % 12 || 12}:${String(m % 60).padStart(2, "0")} ${m < 720 ? "am" : "pm"}`;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

// The plan always counts in Celsius. Only the page translates.
const saved = () => { try { return localStorage.getItem("tischzeit-degrees"); } catch { return null; } };
let degrees = saved() ?? (/-(US|BS|BZ|KY|LR|PW|FM|MH)$/i.test(navigator.language) ? "F" : "C");

export function toggleDegrees() {
  degrees = degrees === "C" ? "F" : "C";
  try { localStorage.setItem("tischzeit-degrees", degrees); } catch { /* the choice lasts until the page closes */ }
}

export const unit = () => `°${degrees}`;

/** A temperature as a number in the chosen unit. Ovens in Fahrenheit are set in steps of 25. */
export function warm(c) {
  if (degrees === "C") return c;
  const f = c * 1.8 + 32;
  return f < 275 ? Math.round(f / 5) * 5 : Math.round(f / 25) * 25;
}

/** Back to Celsius, in the steps of 5 the planner uses for recipes in Fahrenheit. */
export const toCelsius = (value) => (degrees === "C" ? value : Math.round((value - 32) / 1.8 / 5) * 5);

export const oven = (c) => `${warm(c)} ${unit()}`;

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
