import { runSheet, timeline } from "./timeline.js";
import { api, clock, fill, h, nowMinutes, oven as degrees, span } from "./util.js";

/**
 * Cooking: what to do now, and a new plan whenever the kitchen does not follow the old one.
 * A rehearsal runs the same code on a fast clock.
 */
export function startCooking(root, { plan, dishes, kitchen, rehearse, list, onStop }) {
  const wished = plan.serve;
  const started = new Map(); // key -> start
  const finished = new Map(); // key -> end
  const extra = new Map(); // key -> minutes added by the cook
  const steps = new Map(dishes.flatMap((d) => d.steps.map((s) => [`${d.id}/${s.id}`, { d, s }])));
  let sim = plan.start, paused = false, busy = false, message = "", shown = "";
  let last = performance.now();

  const now = () => (rehearse ? sim : nowMinutes() + (plan.serve >= 1440 && nowMinutes() < plan.serve - 1440 ? 1440 : 0));
  const planned = (key) => plan.tasks.find((t) => t.key === key);
  const endOf = (key) => started.get(key) + steps.get(key).s.minutes + (extra.get(key) ?? 0);
  const running = () => [...started.keys()].filter((k) => !finished.has(k)).sort((a, b) => endOf(a) - endOf(b));

  async function replan(why) {
    if (busy) return;
    busy = true;
    draw(true);
    const t = Math.floor(now());
    const fixed = [...started].map(([key, start]) => {
      const end = finished.get(key) ?? Math.max(Math.ceil(endOf(key)), t + 1);
      return { key, start: Math.floor(start), minutes: Math.max(1, Math.ceil(end) - Math.floor(start)) };
    });
    const old = plan.serve;
    try {
      const next = await api("api/plan", { dishes, kitchen, serve: wished, now: t, fixed });
      plan = next;
      const moved = next.serve - old;
      message = `${why} ${moved === 0 ? "Dinner stays at" : moved > 0 ? "Dinner moves to" : "Dinner is back at"} ${clock(next.serve)}.`;
    } catch (e) {
      message = e.message;
    }
    busy = false;
    draw(true);
  }

  function start(key) {
    const t = now();
    started.set(key, t);
    if (Math.abs(planned(key).start - t) >= 2) replan("Plan updated.");
    else draw(true);
  }
  function finish(key) {
    const t = now(), was = planned(key).end;
    finished.set(key, t);
    if (finished.size === steps.size) return draw(true);
    if (Math.abs(was - t) >= 2) replan(t > was ? "That took a little longer." : "Done early.");
    else draw(true);
  }
  function longer(key) {
    extra.set(key, Math.max(extra.get(key) ?? 0, Math.ceil(now() - started.get(key) - steps.get(key).s.minutes)) + 5);
    replan("Five more minutes.");
  }

  function job(key) {
    const { d, s } = steps.get(key);
    const left = endOf(key) - now();
    return h("article", { className: `job${left < 0 ? " over" : ""}`, style: { "--c": d.color } },
      h("p", {}, d.name), h("h3", {}, s.title),
      h("p", { className: "left" }, left >= 1 ? span(left) : left >= 0 ? "Almost done" : `${span(-left)} over`),
      s.lines.length > 0 && h("blockquote", {}, s.lines.map((n) => d.lines[n - 1]).join(" ")),
      h("div", { className: "row" },
        h("button", { className: "primary", type: "button", disabled: busy, onclick: () => finish(key) }, "Done"),
        h("button", { type: "button", disabled: busy, onclick: () => longer(key) }, "5 more minutes")));
  }

  function due(t) {
    const { d, s } = steps.get(t.key);
    const waits = s.after.some((a) => !finished.has(`${d.id}/${a}`));
    return h("article", { className: "job", style: { "--c": d.color } },
      h("p", {}, `${d.name}, ${span(t.end - t.start)}`), h("h3", {}, t.title),
      h("p", {}, waits ? "Finish the step before it first." : now() - t.start >= 2 ? `Planned for ${clock(t.start)}` : "Start now"),
      s.lines.length > 0 && h("blockquote", {}, s.lines.map((n) => d.lines[n - 1]).join(" ")),
      h("div", { className: "row" }, h("button", { className: "primary", type: "button", disabled: waits || busy, onclick: () => start(t.key) }, "Start")));
  }

  function draw(force) {
    const t = now();
    const waiting = plan.tasks.filter((x) => !started.has(x.key));
    const ready = waiting.filter((x) => x.start <= t + 0.5);
    const next = waiting.find((x) => x.start > t + 0.5);
    const oven = plan.preheats.find((p) => p.start <= t && t < p.end);
    const stamp = [Math.floor(t), running(), ready.map((x) => x.key), busy, message, paused].join("|");
    if (!force && stamp === shown) return;
    shown = stamp;
    const focus = document.activeElement?.closest(".cook") ? document.activeElement.textContent : null;
    const all = finished.size === steps.size;
    const late = ready.some((x) => t - x.start >= 3);
    fill(root, 
      h("header", {},
        h("div", {}, h("h2", {}, all ? "Everything is ready" : rehearse ? "Rehearsal, one minute per second" : "Cooking"),
          h("p", { className: "clock" }, clock(t))),
        h("div", { className: "row" },
          rehearse && !all && h("button", { type: "button", onclick: () => { paused = !paused; draw(true); } }, paused ? "Continue" : "Pause"),
          h("button", { type: "button", onclick: stop }, "Stop cooking"))),
      h("p", { role: "status" }, busy ? "Planning again…" : message),
      all ? h("p", { className: "empty" }, "Take it to the table. Guten Appetit!") : h("div", { className: "now" },
        oven && h("article", { className: "job", style: { "--c": "var(--soft)" } }, h("p", {}, "Oven"), h("h3", {}, `Set it to ${degrees(oven.oven_c)}`), h("p", {}, `Needed at ${clock(oven.end)}`)),
        running().map(job), ready.map(due),
        !ready.length && !running().length && h("p", {}, "Nothing to do right now.")),
      late && !busy && h("div", { className: "row" }, h("p", {}, "You are a little behind."), h("button", { type: "button", onclick: () => replan("Plan updated.") }, "Plan again from now")),
      !all && next && h("p", { className: "facts" }, `Next at ${clock(next.start)}: ${next.title} (${steps.get(next.key).d.name}).`),
      h("div", { className: "sheet", style: { "margin-top": "1.25rem" } }, list ? runSheet(plan, dishes, { done: finished }) : timeline(plan, dishes, kitchen, { done: finished, running: new Set(running()) })));
    if (focus) [...root.querySelectorAll("button")].find((b) => b.textContent === focus && !b.disabled)?.focus();
  }

  const timer = setInterval(() => {
    const t = performance.now();
    if (rehearse && !paused && !busy && finished.size < steps.size) sim += (t - last) / 1000;
    last = t;
    draw(false);
  }, 200);
  function stop() {
    clearInterval(timer);
    root.hidden = true;
    root.replaceChildren();
    onStop();
  }
  root.hidden = false;
  draw(true);
  root.scrollIntoView({ block: "start" });
}
