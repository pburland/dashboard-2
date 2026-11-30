// Training app Home Screen widget for Scriptable (https://scriptable.app).
// Shows the status light, today's sessions, fuel and the next race. Tap it to open the app.
// First run (in the Scriptable app, not the widget): it asks for your phone key once and keeps
// it in the iPhone Keychain. This file holds no secrets.
const BASE = "__BASE__";
const KEY_NAME = "training_phone_key";

async function phoneKey() {
  if (Keychain.contains(KEY_NAME)) return Keychain.get(KEY_NAME);
  if (config.runsInWidget) return null;
  const a = new Alert();
  a.title = "Phone key";
  a.message = "Paste the phone key from the training app (footer → Phone).";
  a.addSecureTextField("key");
  a.addAction("Save");
  a.addCancelAction("Cancel");
  if ((await a.presentAlert()) === -1) return null;
  const k = a.textFieldValue(0).trim();
  if (k) Keychain.set(KEY_NAME, k);
  return k || null;
}

async function load(key) {
  const r = new Request(BASE + "/phone/widget");
  r.headers = {"X-Phone-Key": key};
  r.timeoutInterval = 20;
  const data = await r.loadJSON();
  if (r.response.statusCode === 401) throw new Error("Phone key not accepted: run the script in Scriptable to re-enter it.");
  if (r.response.statusCode !== 200) throw new Error("Server " + r.response.statusCode);
  return data;
}

function text(stack, s, size, color, bold) {
  const t = stack.addText(s);
  t.font = bold ? Font.boldSystemFont(size) : Font.systemFont(size);
  t.textColor = color || Color.white();
  t.lineLimit = 2;
  return t;
}

function build(d, family) {
  const w = new ListWidget();
  w.backgroundColor = new Color("#1c1c1e");
  w.url = BASE + "/";
  w.setPadding(12, 12, 12, 12);
  const head = w.addStack();
  head.centerAlignContent();
  const dot = head.addText("●");
  dot.font = Font.systemFont(14);
  dot.textColor = new Color(d.color);
  head.addSpacer(6);
  text(head, d.status, 13, Color.white(), true);
  if (d.why && family !== "small") { w.addSpacer(2); text(w, d.why, 10, Color.gray()); }
  w.addSpacer(6);
  const sessions = d.allowed ? d.sessions : [];
  if (!sessions.length) text(w, d.allowed ? "Rest day" : "No workout today", 13, Color.white());
  for (const s of sessions.slice(0, family === "small" ? 2 : 3)) {
    const line = (s.done ? "✓ " : "") + s.title + (s.min ? ` · ${s.min}′` : "") + (s.time && family !== "small" ? ` · ${s.time}` : "");
    text(w, line, 12, s.done ? Color.gray() : Color.white());
  }
  w.addSpacer();
  const foot = [];
  if (d.fuel && d.fuel.kcal) foot.push(`${d.fuel.kcal} kcal · ${d.fuel.protein_g} g protein`);
  if (d.race) foot.push(`${d.race.name}: ${d.race.days} days`);
  if (d.reminders) foot.push(`${d.reminders} reminder${d.reminders > 1 ? "s" : ""}`);
  for (const f of foot.slice(0, family === "small" ? 2 : 3)) text(w, f, 10, Color.gray());
  w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);
  return w;
}

function errorWidget(msg) {
  const w = new ListWidget();
  w.backgroundColor = new Color("#1c1c1e");
  w.url = BASE + "/";
  text(w, "Training", 13, Color.white(), true);
  w.addSpacer(4);
  text(w, msg, 11, Color.gray());
  return w;
}

const key = await phoneKey();
let widget;
try {
  widget = key ? build(await load(key), config.widgetFamily || "medium")
               : errorWidget("Open Scriptable and run this script once to enter your phone key.");
} catch (e) {
  widget = errorWidget(String(e.message || e));
}
if (config.runsInWidget) Script.setWidget(widget);
else await widget.presentMedium();
Script.complete();
