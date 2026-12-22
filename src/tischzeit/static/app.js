import { startCooking } from "./cook.js";
import { runSheet, timeline } from "./timeline.js";
import { STATIONS, api, clock, day, fill, h, nowMinutes, span, toCelsius, toggleDegrees, unit, warm } from "./util.js";

const $ = (id) => document.getElementById(id);
const store = "tischzeit";
const state = { dishes: [], kitchen: { cooks: 1, burners: 4, oven_shelves: 2 }, serve: "19:00", view: innerWidth < 700 ? "list" : "timeline" };
try { Object.assign(state, JSON.parse(localStorage.getItem(store)) ?? {}); } catch { /* start empty */ }
let plan = null, ticket = 0;

const save = () => { try { localStorage.setItem(store, JSON.stringify(state)); } catch { /* private window */ } };
const estimates = (d) => d.steps.filter((s) => s.minutes_from === "guess").length;

function changed() {
  save();
  drawDishes();
  makePlan();
}

/* ---------- kitchen ---------- */
const SIZES = [["cooks", "People cooking", 1, 4], ["burners", "Burners", 0, 8], ["oven_shelves", "Oven shelves", 0, 4]];
function drawKitchen() {
  fill($("kitchen"), ...SIZES.map(([k, label, lo, hi]) => {
    const step = (by) => { state.kitchen[k] = Math.min(hi, Math.max(lo, state.kitchen[k] + by)); out.textContent = state.kitchen[k]; changed(); };
    const out = h("output", {}, String(state.kitchen[k]));
    return h("div", { className: "stepper" }, h("span", {}, label), h("div", {},
      h("button", { type: "button", ariaLabel: `Fewer: ${label}`, onclick: () => step(-1) }, "−"), out,
      h("button", { type: "button", ariaLabel: `More: ${label}`, onclick: () => step(1) }, "+")));
  }));
}

/* ---------- dishes ---------- */
function drawDishes() {
  state.dishes.forEach((d) => { d.color = `var(--d${d.hue})`; });
  $("empty").hidden = state.dishes.length > 0;
  $("sample").hidden = state.dishes.length > 0;
  fill($("dishes"), ...state.dishes.map((d) => {
    const n = estimates(d);
    return h("li", { className: "dish", style: { "--c": d.color } }, h("i"), h("h3", {}, d.name),
      h("p", {}, `${d.steps.length} steps. `, n > 0 && h("span", { className: "check" }, `${n} ${n === 1 ? "time is an estimate" : "times are estimates"}`)),
      h("div", { className: "row" },
        h("button", { className: "quiet", type: "button", ariaLabel: `Check steps of ${d.name}`, onclick: () => review(d) }, "Check steps"),
        h("button", { className: "quiet", type: "button", ariaLabel: `Remove ${d.name}`, onclick: () => { state.dishes = state.dishes.filter((x) => x !== d); changed(); } }, "Remove")));
  }));
}

function addDish(d) {
  const used = new Set(state.dishes.map((x) => x.hue));
  d.hue = [0, 1, 2, 3, 4, 5, 6, 7].find((i) => !used.has(i)) ?? 7;
  state.dishes.push(d);
}

/* ---------- reading ---------- */
async function readText() {
  const text = $("text").value.trim();
  if (!text) { $("reading").textContent = "Paste a recipe first, or use a photo."; return; }
  if (state.dishes.length >= 8) { $("reading").textContent = "Eight dishes is the limit. Remove one first."; return; }
  $("read").disabled = true;
  $("reading").textContent = "Reading the recipe. This can take a minute or two.";
  try {
    const id = `d${Date.now().toString(36)}`;
    const res = await fetch("api/read", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, dish_id: id }) });
    if (!res.ok) throw new Error("The recipe could not be sent. Check that it is plain text.");
    let dish = null, rest = "";
    const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const lines = (rest + value).split("\n");
      rest = lines.pop();
      for (const line of lines.filter(Boolean)) {
        const e = JSON.parse(line);
        if (e.error) throw new Error(e.error);
        if (e.title) $("reading").textContent = `Step ${e.found}: ${e.title}`;
        if (e.dish) dish = e.dish;
      }
    }
    if (!dish) throw new Error("Reading stopped early. Try again.");
    addDish(dish);
    $("text").value = "";
    $("reading").textContent = "";
    $("adder").close();
    changed();
    review(dish);
  } catch (e) {
    $("reading").textContent = e.message;
  } finally {
    $("read").disabled = false;
  }
}

async function readPhoto(file) {
  if (!file) return;
  $("reading").textContent = "Copying the text from your photo…";
  $("read").disabled = true;
  try {
    const body = new FormData();
    body.append("file", file);
    const res = await fetch("api/photo", { method: "POST", body });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail);
    $("text").value = data.text;
    $("reading").textContent = "Compare the text with your photo, then read the recipe.";
  } catch (e) {
    $("reading").textContent = e.message || "The photo could not be read. Paste the text instead.";
  } finally {
    $("read").disabled = false;
    $("photo").value = "";
  }
}

/* ---------- review ---------- */
function review(d) {
  const titles = new Map(d.steps.map((s) => [s.id, s.title]));
  const source = { recipe: "from the recipe", you: "set by you", guess: "estimate" };
  fill($("review"), 
    h("h2", { id: "review-title" }, d.name),
    h("p", { className: "facts" }, "Each step shows the recipe line it came from. Correct whatever is wrong."),
    ...d.notes.map((n) => h("p", { className: "check" }, n)),
    h("label", { className: "row" }, h("input", { type: "checkbox", checked: d.serve_hot, onchange: (e) => { d.serve_hot = e.target.checked; } }), "Served hot"),
    h("ol", { className: "steps" }, d.steps.map((s) => {
      const tag = h("span", { className: `tag ${s.minutes_from}` }, source[s.minutes_from]);
      const mine = () => { s.minutes_from = "you"; tag.className = "tag you"; tag.textContent = source.you; };
      const temp = h("label", { hidden: s.station !== "oven" }, h("input", { type: "number", min: warm(50), max: warm(300), value: s.oven_c ? warm(s.oven_c) : "", onchange: (e) => {
        s.oven_c = Math.min(300, Math.max(50, Math.round(toCelsius(Number(e.target.value) || warm(180))))); e.target.value = warm(s.oven_c);
      } }), unit());
      return h("li", { className: "step" },
        h("h3", {}, s.title),
        s.lines.length > 0 && h("blockquote", {}, s.lines.map((n) => d.lines[n - 1]).join(" ")),
        ...s.flags.map((f) => h("p", { className: "check" }, f)),
        h("div", { className: "edit" },
          h("label", {}, h("input", { type: "number", min: 1, max: 1440, value: s.minutes, onchange: (e) => {
            s.minutes = Math.min(1440, Math.max(1, Math.round(Number(e.target.value)) || 1)); e.target.value = s.minutes; mine();
          } }), "min"), tag,
          h("select", { ariaLabel: "Place", onchange: (e) => { s.station = e.target.value; s.oven_c = s.station === "oven" ? s.oven_c ?? 180 : null; temp.hidden = s.station !== "oven"; temp.firstChild.value = s.oven_c ? warm(s.oven_c) : ""; } },
            Object.entries(STATIONS).map(([v, label]) => h("option", { value: v, selected: v === s.station }, label))),
          temp,
          h("label", {}, h("input", { type: "checkbox", checked: s.hands_on, onchange: (e) => { s.hands_on = e.target.checked; } }), "Keeps me busy")),
        s.after.length > 0 && h("p", { className: "hint" }, `After: ${s.after.map((a) => titles.get(a)).join(", ")}`));
    })),
    h("button", { className: "primary", type: "button", onclick: () => $("review").close() }, "Use these steps"));
  $("review").showModal();
  $("review").scrollTop = 0;
}

const showUnit = () => { $("degrees").textContent = `Oven in ${unit()}`; };
$("degrees").onclick = () => { toggleDegrees(); showUnit(); if (plan) drawPlan(); };
showUnit();

/* ---------- plan ---------- */
function serveMinutes() {
  const [a, b] = state.serve.split(":").map(Number);
  const t = a * 60 + b;
  return t < nowMinutes() ? t + 1440 : t;
}

async function makePlan() {
  const mine = ++ticket;
  const root = $("plan");
  if (!state.dishes.length) { plan = null; root.hidden = true; return; }
  try {
    const next = await api("api/plan", { dishes: state.dishes, kitchen: state.kitchen, serve: serveMinutes(), now: Math.ceil(nowMinutes()) });
    if (mine !== ticket) return;
    plan = next;
    drawPlan();
  } catch (e) {
    if (mine !== ticket) return;
    plan = null;
    root.hidden = false;
    fill(root, h("h2", {}, "No plan yet"), h("p", { className: "check" }, e.message));
  }
}

function drawPlan() {
  const root = $("plan");
  const busy = plan.tasks.filter((t) => t.hands_on).reduce((a, t) => a + t.end - t.start, 0);
  const guesses = state.dishes.reduce((a, d) => a + estimates(d), 0);
  const show = (view) => { state.view = view; save(); drawPlan(); };
  const cook = (rehearse) => {
    document.querySelector(".setup").hidden = true;
    root.hidden = true;
    startCooking($("cook"), { plan, dishes: state.dishes, kitchen: state.kitchen, rehearse, list: state.view === "list", onStop: () => {
      document.querySelector(".setup").hidden = false; root.hidden = false; makePlan();
    } });
  };
  root.hidden = false;
  fill(root, 
    h("header", {},
      h("div", {}, h("h2", {}, `Start at ${clock(plan.start)} ${day(plan.start)}`.trim()),
        h("p", { className: "facts" }, `${span(plan.serve - plan.start)} in total, ${span(busy)} of it hands-on. `,
          plan.problems.length ? "" : `Checked: no clash of hands, burners or oven.${plan.status === "optimal" ? " No better order exists for these times." : ""}`)),
      h("div", { className: "row" },
        h("button", { type: "button", onclick: () => show(state.view === "list" ? "timeline" : "list") }, state.view === "list" ? "Show timeline" : "Show list"),
        h("button", { type: "button", onclick: () => cook(true) }, "Rehearse"),
        h("button", { className: "primary", type: "button", onclick: () => cook(false) }, "Start cooking"))),
    h("ul", { className: "notes" },
      plan.problems.map((p) => h("li", { className: "bad" }, `This plan breaks a rule: ${p}`)),
      plan.warnings.map((w) => h("li", {}, w)),
      guesses > 0 && h("li", {}, `${guesses} ${guesses === 1 ? "time is an estimate" : "times are estimates"}, not from your recipes. Check them under “Check steps”.`)),
    state.view === "timeline" && h("p", { className: "key" }, h("span", {}, h("i", { className: "full" }), "you are busy"), h("span", {}, h("i"), "cooks on its own")),
    h("div", { className: "sheet", tabIndex: 0, role: "region", ariaLabel: "Timeline" },
      state.view === "list" ? runSheet(plan, state.dishes) : timeline(plan, state.dishes, state.kitchen)));
}

/* ---------- start ---------- */
$("serve").value = state.serve;
$("serve").addEventListener("change", (e) => { if (e.target.value) { state.serve = e.target.value; changed(); } });
$("add").addEventListener("click", () => { $("adder").showModal(); $("text").focus(); });
$("read").addEventListener("click", readText);
$("photo").addEventListener("change", (e) => readPhoto(e.target.files[0]));
$("sample").addEventListener("click", async () => { (await api("api/sample")).forEach(addDish); changed(); });
$("review").addEventListener("close", changed);
drawKitchen();
drawDishes();
makePlan();
api("api/status").then((s) => {
  $("model").textContent = s.ready ? "" : `Reading new recipes needs the local model. ${s.reason} The sample dinner works without it.`;
}).catch(() => {});
