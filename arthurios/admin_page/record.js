// The recording page (served over HTTPS, so the browser allows the microphone).
// Records mono 16-bit WAV in the browser (no converting needed on the laptop), then sends it.
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const params = new URLSearchParams(location.search);
const WORD = params.get("word") || "";          // "category/word-id"
let S = null, W = null;

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("on");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("on"), 2500);
}

async function api(path, body, raw) {
  const opts = body === undefined ? {} : { method: "POST", body: raw ? body : JSON.stringify(body),
    headers: raw ? {} : { "Content-Type": "application/json" } };
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({}));
  if (r.status === 401) throw new Error("not logged in here: go back to the page and press Record again");
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

// The page over plain HTTP (for "back"): same address, the HTTP port.
const back = params.get("back") || "";
$("#back").href = /^https?:\/\//.test(back) ? back : `http://${location.hostname}:8080/`;

async function load() {
  try { S = await api("/api/state"); } catch (e) { $("#title").textContent = e.message; return; }
  const [cat, id] = WORD.split("/");
  W = S.categories.find(c => c.name === cat)?.words.find(w => w.id === id);
  if (!W) { $("#title").textContent = "No such word: " + WORD; return; }
  $("#title").textContent = W.names.en || W.names.sv || W.names.fi || W.id;
  if (W.pictures[0]) $("#pic").src = `/img?p=${encodeURIComponent(W.pictures[0].path)}&w=320&v=${encodeURIComponent(S.v[W.pictures[0].path] || "")}`;
  if (!navigator.mediaDevices?.getUserMedia) {
    $("#nomic").hidden = false;
    $("#nomic").textContent = "This browser doesn't offer the microphone here. You can still upload a sound file.";
  }
  const langs = [...S.languages].sort((a, b) => b.on - a.on);
  $("#langs").innerHTML = langs.map(l => {
    const has = W.recordings.includes(l.code);
    return `<div class="lang" data-lang="${l.code}">
      <h3>${esc(l.name)}${l.on ? "" : ' <span class="muted">(off in the app)</span>'}</h3>
      <div class="say">${esc(W.says[l.code] || W.names[l.code] || "no name in this language yet")}</div>
      <div class="row">
        <button class="btn rec" data-rec>● Record</button>
        <audio data-preview controls hidden></audio>
        <button class="btn" data-save hidden>Save</button>
      </div>
      <div class="row" style="margin-top:.4rem">
        ${has ? `<span class="muted">Saved recording:</span> <audio controls preload="none" src="/rec?word=${encodeURIComponent(WORD)}&lang=${l.code}&n=${Date.now()}"></audio>
          <button class="btn" data-del>Delete</button>` : '<span class="muted">No recording yet: the voice says it.</span>'}
        <label class="btn">Upload a file <input type="file" accept="audio/*,.mp3,.ogg,.wav" data-upload hidden></label>
      </div>
    </div>`;
  }).join("");
}

// ---------- recording ----------

let rec = null;        // {ctx, stream, node, chunks, row}

async function start(row) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  await ctx.resume();
  const src = ctx.createMediaStreamSource(stream);
  const node = ctx.createScriptProcessor(4096, 1, 1);
  const chunks = [];
  node.onaudioprocess = e => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  src.connect(node);
  node.connect(ctx.destination);           // needed for the node to run; it outputs silence
  rec = { ctx, stream, node, chunks, row, rate: ctx.sampleRate };
  const b = $("[data-rec]", row);
  b.textContent = "■ Stop";
  b.classList.add("recording");
  rec.timer = setTimeout(() => stop(), 30000);  // 30 seconds at most
}

function wav(chunks, rate) {
  const n = chunks.reduce((k, c) => k + c.length, 0);
  const buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
  const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); str(8, "WAVE"); str(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true);
  v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, n * 2, true);
  let o = 44;
  for (const c of chunks) for (let i = 0; i < c.length; i++, o += 2)
    v.setInt16(o, Math.max(-1, Math.min(1, c[i])) * 0x7fff, true);
  return new Blob([buf], { type: "audio/wav" });
}

function stop() {
  if (!rec) return;
  clearTimeout(rec.timer);
  rec.node.disconnect();
  rec.stream.getTracks().forEach(t => t.stop());
  rec.ctx.close();
  const row = rec.row, blob = wav(rec.chunks, rec.rate);
  rec = null;
  const b = $("[data-rec]", row);
  b.textContent = "● Record again";
  b.classList.remove("recording");
  const audio = $("[data-preview]", row);
  audio.src = URL.createObjectURL(blob);
  audio.hidden = false;
  row.blob = blob;
  $("[data-save]", row).hidden = false;
}

async function save(row, blob, ext) {
  toast("Saving…");
  await api(`/api/recording?word=${encodeURIComponent(WORD)}&lang=${row.dataset.lang}&ext=${ext}`, blob, true);
  toast("Saved: the laptop plays it from now on");
  load();
}

$("#langs").addEventListener("click", async e => {
  const t = e.target, row = t.closest(".lang");
  if (!row) return;
  try {
    if ("rec" in t.dataset) {
      if (rec && rec.row === row) return stop();
      if (rec) stop();
      await start(row);
    } else if ("save" in t.dataset && row.blob) {
      await save(row, row.blob, "wav");
    } else if ("del" in t.dataset) {
      if (!confirm("Delete this recording? (It's kept in the archive.)")) return;
      await api("/api/recording/remove", { word: WORD, lang: row.dataset.lang });
      toast("Deleted: the voice says it again");
      load();
    }
  } catch (err) {
    toast(err.name === "NotAllowedError" ? "The microphone wasn't allowed" : "Error: " + err.message);
  }
});

$("#langs").addEventListener("change", async e => {
  const t = e.target;
  if (!("upload" in t.dataset) || !t.files[0]) return;
  const f = t.files[0], ext = (f.name.split(".").pop() || "").toLowerCase();
  try { await save(t.closest(".lang"), f, ext); } catch (err) { toast("Error: " + err.message); }
});

load();
