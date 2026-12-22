import { clock, h, oven as degrees, span } from "./util.js";

/** Place overlapping steps of one dish side by side. */
function columns(tasks) {
  const ends = [];
  const at = new Map();
  for (const t of tasks) {
    let c = ends.findIndex((e) => e <= t.start);
    if (c < 0) c = ends.length;
    ends[c] = t.end;
    at.set(t.key, c);
  }
  return { count: Math.max(1, ends.length), at };
}

/**
 * Time runs down the page. Each stretch between two events gets a height that grows with its
 * length but stays between a readable minimum and a maximum, so a four-hour chill and a
 * two-minute stir both fit on one sheet.
 */
export function timeline(plan, dishes, kitchen, state = {}) {
  const marks = [...new Set([
    ...plan.tasks.flatMap((t) => [t.start, t.end]), ...plan.preheats.flatMap((p) => [p.start, p.end]), plan.serve,
  ])].sort((a, b) => a - b);
  const row = new Map(marks.map((m, i) => [m, i + 2]));
  const heights = marks.slice(1).map((m, i) => Math.round(Math.min(120, Math.max(30, (m - marks[i]) * 4))));
  const lanes = dishes.map((d) => ({ d, ...columns(plan.tasks.filter((t) => t.dish === d.id)) }));
  const cols = ["4.25rem", ...lanes.flatMap((l) => Array(l.count).fill(`minmax(7rem, 1fr)`)), "5.25rem", `${Math.max(3.5, kitchen.burners * 0.9 + 1)}rem`, "3.75rem"];
  const grid = h("div", { className: "grid", style: {
    "grid-template-columns": cols.join(" "),
    "grid-template-rows": `auto ${heights.map((x) => `minmax(${x}px, auto)`).join(" ")} auto`,
  } });
  const put = (el, r1, r2, c1, c2 = c1 + 1) => {
    el.style.gridArea = `${r1} / ${c1} / ${r2} / ${c2}`;
    grid.append(el);
  };
  const last = cols.length;
  marks.slice(0, -1).forEach((m, i) => {
    put(h("div", { className: "time" }, clock(m)), i + 2, i + 3, 1);
    put(h("div", { className: "rule" }), i + 2, i + 3, 2, last - 2);
  });

  let col = 2;
  lanes.forEach(({ d, count, at }) => {
    put(h("div", { className: "head", style: { "--c": d.color } }, d.name), 1, 2, col, col + count);
    for (const t of plan.tasks.filter((x) => x.dish === d.id)) {
      const c = col + at.get(t.key);
      const done = state.done?.has(t.key), running = state.running?.has(t.key);
      put(h("div", {
        className: `bar${t.hands_on ? " hands" : ""}${done ? " done" : ""}${running ? " running" : ""}`,
        style: { "--c": d.color }, title: `${clock(t.start)} to ${clock(t.end)}: ${t.title}`,
      }, h("b", {}, t.title), " ", h("span", {}, span(t.end - t.start))), row.get(t.start), row.get(t.end), c);
    }
    col += count;
  });

  put(h("div", { className: "head" }, "Oven"), 1, 2, col);
  put(h("div", { className: "head" }, "Stove"), 1, 2, col + 1);
  put(h("div", { className: "head" }, "Hands"), 1, 2, col + 2);
  marks.slice(0, -1).forEach((m, i) => {
    const on = plan.tasks.filter((t) => t.start <= m && m < t.end);
    const heat = plan.preheats.find((p) => p.start <= m && m < p.end);
    const oven = on.filter((t) => t.station === "oven");
    const dots = (n, total) => Array.from({ length: Math.max(n, total) }, (_, k) => h("i", { className: k < n ? "on" : "" }));
    const use = (text, label, ...content) => h("div", { className: "use", role: "img", ariaLabel: label }, ...(content.length ? content : [text]));
    const ovenText = oven.length ? degrees(oven[0].oven_c ?? 180) : heat ? `heat to ${degrees(heat.oven_c)}` : "";
    put(use(ovenText, ovenText ? `Oven: ${ovenText}` : "Oven off"), i + 2, i + 3, col);
    const b = on.filter((t) => t.station === "burner").length, w = on.filter((t) => t.hands_on).length;
    put(use("", `${b} of ${kitchen.burners} burners`, ...dots(b, kitchen.burners)), i + 2, i + 3, col + 1);
    put(use("", `${w} of ${kitchen.cooks} cooks busy`, ...dots(w, kitchen.cooks)), i + 2, i + 3, col + 2);
  });
  put(h("div", { className: "table-line" }, `${clock(plan.serve)} Dinner is on the table`), marks.length + 1, marks.length + 2, 1, last + 1);
  return grid;
}

export function runSheet(plan, dishes, state = {}) {
  const dish = new Map(dishes.map((d) => [d.id, d]));
  const items = [
    ...plan.preheats.map((p, i) => ({ start: p.start, preheat: i, title: `${i ? "Change the oven to" : "Preheat the oven to"} ${degrees(p.oven_c)}` })),
    ...plan.tasks,
  ].sort((a, b) => a.start - b.start);
  return h("ol", { className: "list" },
    items.map((t) => h("li", { className: state.done?.has(t.key) ? "done" : "", style: { "--c": dish.get(t.dish)?.color ?? "var(--soft)" } },
      h("time", {}, clock(t.start)), h("i"),
      h("div", {}, h("h3", {}, t.title),
        t.dish && h("p", {}, `${dish.get(t.dish).name}, ${span(t.end - t.start)}${t.hands_on ? ", you are busy" : ""}`)))),
    h("li", { className: "table-line", style: { display: "block" } }, `${clock(plan.serve)} Dinner is on the table`));
}
