// эмулируем окружение Surge для скриптов Maasea, обмен - построчный JSON через stdin/stdout
const fs = require("fs");
const path = require("path");
const readline = require("readline");

const dir = path.join(__dirname, "scripts");
const storeFile = process.env.STORE || path.join(__dirname, "store.json");

// $loon и $task не добавляем, иначе скрипт поймет, что он не в Surge
const names = ["$request", "$response", "$argument", "$persistentStore",
  "$notification", "$httpClient", "$done", "console", "TextDecoder"];

// protobuf-ts дергает TextDecoder с fatal: true, и Node падает на битом UTF-8
// (так ломался ответ config), а Surge такие байты просто заменяет
class SoftDecoder extends TextDecoder {
  constructor(label, opts) { super(label, { ...opts, fatal: false }); }
}

const scripts = {};
for (const f of ["response", "request", "ump"]) {
  scripts[f] = new Function(...names, fs.readFileSync(path.join(dir, `youtube.${f}.js`), "utf8"));
}

let store = {};
try { store = JSON.parse(fs.readFileSync(storeFile, "utf8")); } catch {}
const persistentStore = {
  read: (k) => store[k] ?? null,
  write: (v, k) => {
    store[k] = v;
    fs.writeFileSync(storeFile + ".tmp", JSON.stringify(store));
    fs.renameSync(storeFile + ".tmp", storeFile);
    return true;
  },
};

const log = { log: (...a) => process.stderr.write(a.join(" ") + "\n") };
log.debug = log.info = log.warn = log.error = log.log;

const fromB64 = (s) => (s == null ? undefined : new Uint8Array(Buffer.from(s, "base64")));
const toB64 = (u) => Buffer.from(u.buffer, u.byteOffset, u.byteLength).toString("base64");

function pack(r) {
  if (r == null) return { reject: true };
  const out = {};
  for (const [k, v] of Object.entries(r)) {
    if (k === "body" || k === "bodyBytes") out.body = v instanceof Uint8Array ? toB64(v) : Buffer.from(String(v)).toString("base64");
    else if (k === "response") out.response = pack(v);
    else out[k] = v;
  }
  return out;
}

function run(job) {
  return new Promise((resolve) => {
    const timer = setTimeout(() => resolve({ timeout: true }), 5000);
    const done = (r) => { clearTimeout(timer); resolve(pack(r)); };
    const req = { url: job.url, method: job.method, headers: job.reqHeaders, body: fromB64(job.reqBody) };
    const resp = job.respHeaders ? { status: job.status, headers: job.respHeaders, body: fromB64(job.respBody) } : undefined;
    const http = { get: (_, cb) => cb("no network"), post: (_, cb) => cb("no network") };
    try {
      scripts[job.script](req, resp, job.argument, persistentStore, { post() {} }, http, done, log, SoftDecoder);
    } catch (e) {
      clearTimeout(timer);
      resolve({ error: String(e) });
    }
  });
}

readline.createInterface({ input: process.stdin }).on("line", async (line) => {
  const job = JSON.parse(line);
  const result = await run(job);
  process.stdout.write(JSON.stringify({ id: job.id, ...result }) + "\n");
});
