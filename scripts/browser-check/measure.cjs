// Opens PAGE in TABS tabs. ENGINE: raw (DevTools only) or pw (Playwright).
const { spawn } = require("child_process");
const { ENGINE, PAGE, TABS, OUT } = process.env;
const driver = ENGINE;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const READY = "!!document.querySelector('.ag-center-cols-container [col-id]')";
(async () => {
  const args = process.env.BROWSER_CMD.replaceAll("{port}", "9333").split(" ");
  spawn(args[0], args.slice(1), { stdio: "ignore" });
  let info;
  for (let i = 0; i < 400 && !info; i++) { info = await fetch("http://127.0.0.1:9333/json/version").then((r) => r.json()).catch(() => null); if (!info) await sleep(25); }
  const states = [];
  if (driver === "pw") {
    const { chromium } = require("playwright");
    const b = await chromium.connectOverCDP("http://127.0.0.1:9333");
    const c = b.contexts()[0] || await b.newContext();
    for (let i = 0; i < TABS; i++) {
      const p = await c.newPage(); await p.goto(PAGE); await p.evaluate("GridView.bootScope(document)");
      let ok = false; for (let k = 0; k < 100 && !(ok = await p.evaluate(READY)); k++) await sleep(50);
      states.push(ok);
    }
  } else {
    const ws = new WebSocket(info.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
    let id = 0; const wait = new Map(); let loaded = () => {};
    ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id) wait.get(d.id)(d.result || d); else if (d.method === "Page.loadEventFired") loaded(); };
    const send = (method, params = {}, sessionId) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params, sessionId })); });
    for (let i = 0; i < TABS; i++) {
      const { targetId } = await send("Target.createTarget", { url: "about:blank" });
      const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
      await send("Page.enable", {}, sessionId);
      const load = new Promise((r) => (loaded = r));
      await send("Page.navigate", { url: PAGE }, sessionId); await load;
      const ev = async (expression) => (await send("Runtime.evaluate", { expression, returnByValue: true }, sessionId)).result?.value;
      await ev("GridView.bootScope(document)");
      let ok = false; for (let k = 0; k < 100 && !(ok = await ev(READY)); k++) await sleep(50);
      states.push(ok);
    }
  }
  console.log(JSON.stringify(states));
  setInterval(() => {}, 1000);
})().catch((e) => { console.log("ERR " + e.message); });
