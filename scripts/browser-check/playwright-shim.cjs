// Preload: chromium.launch() of Playwright starts BROWSER_CMD and connects over CDP.
const Module = require("module");
const { spawn } = require("child_process");
const net = require("net");
const http = require("http");
const port = () => new Promise((r) => { const s = net.createServer().listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => r(p)); }); });
const up = (p) => new Promise((r) => http.get(`http://127.0.0.1:${p}/json/version`, (x) => { x.resume(); r(true); }).on("error", () => r(false)));
const load = Module._load;
let done = false;
Module._load = function (name, ...rest) {
  const m = load.call(this, name, ...rest);
  if (/^playwright(-core)?$/.test(name) && !done) {
    done = true;
    m.chromium.launch = async () => {
      const p = await port();
      const [exe, ...args] = process.env.BROWSER_CMD.replaceAll("{port}", String(p)).split(" "); const child = spawn(exe, args, { stdio: "ignore" });
      process.on("exit", () => child.kill("SIGKILL"));
      for (let i = 0; i < 200 && !(await up(p)); i++) await new Promise((r) => setTimeout(r, 50));
      const browser = await m.chromium.connectOverCDP(`http://127.0.0.1:${p}`);
      const close = browser.close.bind(browser);
      browser.close = async () => { await close().catch(() => {}); child.kill("SIGKILL"); };
      return browser;
    };
  }
  return m;
};
