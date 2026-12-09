// The grown-ups' page. Talks to arthurios/admin.py.
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const SWATCH = { red: "#de2929", yellow: "#fac814", blue: "#2460dc", green: "#28a53c", orange: "#f5821e",
  purple: "#8c3cc8", brown: "#8c5a32", black: "#232323", white: "#ffffff" };
let S = null;                    // the state from /api/state
const openNodes = new Set();     // which tree nodes are open, kept across redraws

async function api(path, body, raw) {
  const opts = body === undefined ? {} : {
    method: "POST",
    body: raw ? body : JSON.stringify(body),
    headers: raw ? {} : { "Content-Type": "application/json" },
  };
  const r = await fetch(path, opts);
  if (r.status === 401) { showLogin(); throw new Error("login"); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 2600);
}

function fail(e) {
  if (e.message === "login") return;
  toast(tr("Error: {msg}", { msg: tmsg(e.message) }));
  if (/reloads/.test(e.message)) load();      // the page was out of date: show what's there now
}

// ---------- logging in ----------

function showLogin() {
  $("#app").classList.add("hidden");
  $("#login").classList.remove("hidden");
  $("#code").focus();
}

async function login() {
  try {
    await api("/api/login", { code: $("#code").value.trim() });
    $("#login").classList.add("hidden");
    load();
  } catch (e) {
    $("#loginmsg").textContent = e.message === "wrong code" ? tr("Wrong code.") : tmsg(e.message);
  }
}
$("#go").onclick = login;
$("#code").addEventListener("keydown", e => { if (e.key === "Enter") login(); });

// ---------- loading ----------

async function load() {
  try {
    S = await api("/api/state");
  } catch (e) { return fail(e); }
  $("#app").classList.remove("hidden");
  drawInbox();
  drawUnnamed();
  drawTodo();
  drawTree();
  drawWords();
  drawSettings();
  drawLangNow();
  drawGames();
  drawShots();
  drawCommonsTarget();
  if (!load.done) { load.done = true; restoreSpot(); }
  fitHeader();
}

const langOn = code => S.languages.find(l => l.code === code)?.on;
const gameName = g => (g.names && g.names[PAGE_LANG]) || g.name;          // in the page's language

// The page's own language (Settings, and the login box): kept in this browser.
for (const sel of document.querySelectorAll("select.pagelang")) {
  sel.innerHTML = Object.entries(PAGE_LANGS).map(([c, n]) => `<option value="${c}">${n}</option>`).join("");
  sel.value = PAGE_LANG;
  sel.onchange = () => setPageLang(sel.value);
}
// "Joakim [[Yo-ah-kim]]": the part in [[ ]] is only for the voice (content.split_say)
const noHint = v => (v || "").replace(/\s*\[\[.*?\]\]\s*/g, " ").trim();
const label = w => noHint(w.names[PAGE_LANG] || w.names.en || w.names.sv || w.names.fi) || w.id;   // in the page's language first

function allWords() {
  const out = [];
  for (const c of S.categories) for (const w of c.words) out.push({ cat: c.name, w });
  return out;
}

// ---------- pictures tree ----------

function badges(w) {
  return S.languages.map(l =>
    `<span class="badge ${w.ok[l.code] ? "" : "no"} ${l.on ? "" : "offlang"}" title="${esc(l.name)}">${l.code}</span>`
  ).join("");
}

// ▶ plays the phrase through the laptop's speakers (a new phrase takes a moment to make).
// Where ▶ plays: "laptop" (its speakers) or "here" (this phone or computer). Kept in this browser.
const playWhere = () => localStorage.getItem("arthurios-play") || "laptop";
$("#playwhere").value = playWhere();
$("#playwhere").onchange = e => {
  localStorage.setItem("arthurios-play", e.target.value);
  toast(e.target.value === "laptop" ? tr("▶ plays on the laptop") : tr("▶ plays on this device"));
};

async function play(lang, text) {
  if (!text) return;
  if (playWhere() === "laptop") {
    toast(tr("Playing on the laptop…"));
    try { await api("/api/say", { lang, text }); } catch (e) { fail(e); }
    return;
  }
  // On this device. The sound is fetched first, so any problem shows as a message.
  toast(tr("Playing…"));
  try {
    const r = await fetch(`/api/say?lang=${encodeURIComponent(lang)}&text=${encodeURIComponent(text)}`);
    if (r.status === 401) return showLogin();
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
    const audio = new Audio(URL.createObjectURL(await r.blob()));
    await audio.play();
  } catch (e) {
    toast(tr("Could not play here ({why})", { why: e.name === "NotAllowedError" ? tr("the browser blocked the sound") : tmsg(e.message) }));
  }
}

// Every name a word has (all languages, and its id), for the type-to-find pickers.
const allNames = w => [...Object.values(w.names), w.id].filter(Boolean).join("|");
const namesById = () => Object.fromEntries(allWords().map(({ w }) => [w.id, allNames(w)]));

function moveOptions(current) {
  let html = `<option value="">${tr("Move to…")}</option>`;
  for (const c of S.categories) {
    html += `<optgroup label="${esc(c.name)}">`;
    for (const w of c.words) {
      const key = c.name + "/" + w.id;
      if (key !== current) html += `<option value="${esc(key)}" data-s="${esc(allNames(w))}">${esc(label(w))}</option>`;
    }
    html += `</optgroup>`;
  }
  return html;
}

// Every word (id -> label), for "also shows".
function wordLabels() {
  const out = {};
  for (const id of S.all_words) out[id] = id;
  for (const { w } of allWords()) out[w.id] = label(w);
  return out;
}

function alsoOptions(p, ownId) {
  const labels = wordLabels();
  const ids = Object.keys(labels).filter(id => id !== ownId && !p.also.includes(id))
    .sort((a, b) => labels[a].localeCompare(labels[b]));
  return `<option value="">${tr("+ Also shows…")}</option>` +
    ids.map(id => `<option value="${esc(id)}" data-s="${esc(namesById()[id] || id)}">${esc(labels[id])}</option>`).join("");
}

// The on/off switch: green dot = comes up in the app, red ✕ = switched off.
const switchButton = (off, title) => `<button class="switch" data-act="hide" data-hidden="${off ? 1 : 0}"
  title="${title || (off ? tr("Switched off: tap to switch on") : tr("Comes up in the app: tap to switch off"))}">${off ? '<span class="x">✕</span>' : '<span class="dot ok"></span>'}</button>`;

// The version in the address changes when the file does, so a cached thumbnail is never stale.
const imgUrl = (rel, w) => `/img?p=${encodeURIComponent(rel)}&w=${w}&v=${encodeURIComponent(S.v[rel] || "")}`;

function picCard(p, wordKey) {
  const name = p.path.split("/").pop();
  const labels = p.also.length ? wordLabels() : {};
  return `<div class="pic ${p.hidden ? "off" : ""}" data-path="${esc(p.path)}" data-word="${esc(wordKey.split("/")[1])}">
    <div class="picimg"><img loading="lazy" src="${imgUrl(p.path, 320)}" alt="${esc(name)}" title="${tr("Open")}">
      <button class="showlaptop" data-showlaptop title="${tr("Show it on the laptop now")}">💻</button></div>
    <div class="row">${switchButton(p.hidden)}<span class="fname">${esc(name)}</span>
      ${p.colour ? `<span class="swatch" style="background:${SWATCH[p.colour]}" title="${esc(p.colour)}"></span>` : ""}
      ${p.source === "private" ? `<span class="own" title="${tr("From a pasted link: never copied to GitHub")}">${tr("private")}</span>`
        : p.source ? "" : `<span class="own" title="${tr("Your own photo (no source): never copied to GitHub")}">${tr("own")}</span>`}</div>
    ${p.also.length ? `<div class="row">${p.also.map(id => `<span class="chip">${esc(labels[id] || id)}</span>`).join("")}</div>` : ""}
  </div>`;
}

// A picture filed under another word that also shows this one.
function elsewhereCard(rel, wordId) {
  return `<div class="pic elsewhere" data-path="${esc(rel)}" data-word="${esc(wordId)}">
    <div class="picimg"><img loading="lazy" src="${imgUrl(rel, 320)}" alt="" title="${tr("Open")}">
      <button class="showlaptop" data-showlaptop title="${tr("Show it on the laptop now, as this word")}">💻</button></div>
    <div class="row muted">${tr("Filed under {where}", { where: esc(rel.split("/").slice(0, 2).join("/")) })}</div>
    <div class="row"><button class="btn small" data-unalso="${esc(wordId)}">${tr("Not for this word")}</button></div>
  </div>`;
}

// A photo in the colours view: the word it's filed under instead of the file name.
function colourCard(p, key) {
  return picCard(p, key).replace(/<span class="fname">[^<]*<\/span>/,
    `<span class="fname">${esc(label(findWord(key)))}</span>`);
}

// The colours game's colours, as a category of their own: every photo with that colour.
const COLOURS_NODE = "#colours";
const colourName = (c, code) => S.lang_info?.[code]?.colours?.[c] || "";
const colourLabel = c => (PAGE_LANG !== "en" && colourName(c, PAGE_LANG)) || c;     // in the page's language
function colourPics(c) {
  const out = [];
  for (const { cat, w } of allWords()) for (const p of w.pictures)
    if (p.colour === c && (picView !== "off" || p.hidden)) out.push({ p, key: cat + "/" + w.id });
  return out;
}
const colourGrid = c => colourPics(c).map(({ p, key }) => colourCard(p, key)).join("");

function drawColours(q, opened) {
  const isOpen = n => opened(n) || !!q || picView === "off";
  const langs = S.languages.filter(l => l.on);
  drawColours.found = 0;
  const rows = S.colours.map(c => {
    const pics = colourPics(c), node = COLOURS_NODE + "/" + c;
    const names = langs.map(l => colourName(c, l.code)).filter(Boolean);
    if (q && ![c, ...names].some(n => fold(n).includes(q))) return "";
    if (picView === "off" && !pics.length) return "";
    const on = pics.filter(x => !x.p.hidden).length;
    drawColours.found++;
    return `<details data-node="${esc(node)}" ${isOpen(node) ? "open" : ""}>
      <summary><span class="swatch big" style="background:${SWATCH[c]}"></span>
        <span class="wordname">${esc(c)}</span>
        <span class="count">${esc([...new Set(names)].filter(n => n !== c).join(" · "))}</span>
        <span class="count">${trn(pics.length, "{n} picture", "{n} pictures")}${pics.length > on ? tr(", {n} switched off", { n: pics.length - on }) : ""}</span>
        ${on ? "" : `<span class="badge no">${tr("not in the game")}</span>`}</summary>
      <div class="grid">${isOpen(node) ? colourGrid(c) : ""}</div>
    </details>`;
  }).join("");
  if (!rows) return "";
  const total = S.colours.reduce((n, c) => n + colourPics(c).length, 0);
  return `<details data-node="${COLOURS_NODE}" class="coloursnode" ${isOpen(COLOURS_NODE) ? "open" : ""}>
    <summary><b>🎨 ${tr("colours")}</b> <span class="count">${tr("{n} colours, {total} pictures · the colours game", { n: S.colours.length, total })}</span></summary>
    <div class="says"><span>${tr("Every photo that has a colour, by colour. The photos stay filed under their own words; open one to change its colour. A colour with no pictures doesn't come up in the game.")}</span></div>
    ${rows}
  </details>`;
}

const gridFor = (w, key) => picView === "off"
  ? w.pictures.filter(p => p.hidden).map(p => picCard(p, key)).join("")
  : w.pictures.map(p => picCard(p, key)).join("") + w.also_from.map(rel => elsewhereCard(rel, w.id)).join("");

function findPic(rel) {
  for (const { w } of allWords()) for (const p of w.pictures) if (p.path === rel) return p;
  return null;
}

async function setAlso(rel, words) {
  await api("/api/also", { path: rel, words });
  load();
}

const named = w => S.languages.some(l => l.on && w.ok[l.code]);
const allOff = w => w.pictures.length > 0 && w.pictures.every(p => p.hidden);

function wordSwitch(w) {
  if (!named(w)) return `<span class="switch" title="${tr("No name in a language that's on, so it doesn't show")}"><span class="dot"></span></span>`;
  if (!w.pictures.length) return `<span class="switch"><span class="dot ${w.also_from.length ? "ok" : ""}"></span></span>`;
  return switchButton(allOff(w), allOff(w) ? tr("All its pictures are switched off: tap to switch them all on")
    : tr("Tap to switch off all its pictures")).replace('data-act="hide"', `data-act="hideword" data-id="${esc(w.id)}"`);
}

// The search box: words whose name (in any language), id or category contains the text,
// ignoring case and accents. While searching, the matches are opened (not remembered).
const fold = s => (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const searchText = () => fold($("#picsearch").value.trim());
const wordMatches = (w, cat, q) => [w.id.replace(/-/g, " "), cat, ...Object.values(w.names)].some(t => fold(t).includes(q));

let picView = "all";             // all | off | removed (the switch at the top of Pictures)

function drawTree() {
  const onlyOff = picView === "off";
  const offCount = allWords().reduce((n, { w }) => n + w.pictures.filter(p => p.hidden).length, 0);
  $("#n-off").textContent = offCount || "";
  $("#n-removed").textContent = (S.removed || []).length || "";
  $("#tree").classList.toggle("hidden", picView === "removed");
  $("#removedview").classList.toggle("hidden", picView !== "removed");
  drawTodo();
  drawRecent();
  if (picView === "removed") drawRemoved();
  const q = searchText();
  const tree = $("#tree");
  let found = 0;
  const matches = q ? S.categories.flatMap(c => c.words.filter(w => wordMatches(w, c.name, q))).length : 0;
  const isOpen = key => openNodes.has(key) || (q && (!key.includes("/") || matches <= 6));
  tree.innerHTML = S.categories.map(c => {
    const nPics = c.words.reduce((n, w) => n + w.pictures.length, 0);
    let shownWords = onlyOff ? c.words.filter(w => w.pictures.some(p => p.hidden)) : c.words;
    if (q) shownWords = shownWords.filter(w => wordMatches(w, c.name, q));
    if ((onlyOff || q) && !shownWords.length) return "";
    found += shownWords.length;
    const words = shownWords.map(w => {
      const key = c.name + "/" + w.id;
      if (onlyOff) { openNodes.add(key); openNodes.add(c.name); }
      const says = S.languages.filter(l => w.says[l.code]).map(l =>
        `<span><button title="${tr("Play")}" data-say="${l.code}" data-text="${esc(w.says[l.code])}">▶</button>${esc(w.says[l.code])}</span>`).join("");
      return `<details data-node="${esc(key)}" ${isOpen(key) ? "open" : ""}>
        <summary>${wordSwitch(w)}
          <span class="wordname">${esc(label(w))}</span><span class="badges">${badges(w)}</span>
          <span class="count">${trn(w.pictures.length, "{n} picture", "{n} pictures")}${w.also_from.length ? tr(" (+ {n} filed elsewhere)", { n: w.also_from.length }) : ""}${w.pictures.some(p => p.hidden) ? tr(", {n} hidden", { n: w.pictures.filter(p => p.hidden).length }) : ""}</span>
          ${w.in_list ? "" : `<span class="badge no">${tr("not in words list")}</span>`}
          ${w.recordings.length ? `<span class="count">🎤 ${w.recordings.join(", ")}</span>` : ""}
          <button class="more" data-wmenu="${esc(key)}" title="${tr("More for this word")}">⋯</button></summary>
        <div class="says">${says || `<span>${tr("No name in any language yet: add one under Words.")}</span>`}</div>
        <div class="grid">${isOpen(key) ? gridFor(w, key) : ""}</div>
      </details>`;
    }).join("");
    return `<details data-node="${esc(c.name)}" ${isOpen(c.name) ? "open" : ""}>
      <summary><b>${esc(c.name)}</b> <span class="count">${trn(c.words.length, "{n} word", "{n} words")}, ${trn(nPics, "{n} picture", "{n} pictures")}</span>
        ${c.private ? `<span class="count">${tr("(private: never copied to GitHub)")}</span>` : ""}
        <button class="more" data-cmenu="${esc(c.name)}" title="${tr("More for this category")}">⋯</button></summary>
      ${words}
    </details>`;
  }).join("") + drawColours(q, isOpen);
  const nc = q ? drawColours.found : 0;
  $("#picfound").textContent = !q ? "" : !found && !nc ? tr("Nothing found")
    : found && nc ? tr("{words} and {colours} found", { words: trn(found, "{n} word", "{n} words"), colours: trn(nc, "{n} colour", "{n} colours") })
    : found ? trn(found, "{n} word found", "{n} words found") : trn(nc, "{n} colour found", "{n} colours found");
  const loose = S.loose_pictures.length + S.unfiled_words.length;
  $("#loose").innerHTML = !loose ? "" : `<div class="help">
    ${S.loose_pictures.length ? `<p>${tr("Pictures not in a word folder (they don't show):")} ${S.loose_pictures.map(esc).join(", ")}</p>` : ""}
    ${S.unfiled_words.length ? `<p>${tr("Words in the list without a folder:")} ${S.unfiled_words.map(esc).join(", ")}</p>` : ""}</div>`;
}

$("#tree").addEventListener("toggle", e => {
  const d = e.target;
  if (!d.dataset || !d.dataset.node) return;
  if (d.open) {
    if (!searchText()) openNodes.add(d.dataset.node);     // opened by a search: not remembered
    const grid = $(".grid", d);
    if (grid && !grid.children.length && d.dataset.node.startsWith(COLOURS_NODE + "/")) {
      grid.innerHTML = colourGrid(d.dataset.node.split("/")[1]);
    } else if (grid && !grid.children.length) {          // draw a word's pictures when it's opened
      const [cat, id] = d.dataset.node.split("/");
      const w = S.categories.find(c => c.name === cat)?.words.find(x => x.id === id);
      if (w) grid.innerHTML = gridFor(w, d.dataset.node);
    }
  } else openNodes.delete(d.dataset.node);
}, true);

// ---------- the ⋯ menus ----------

function openMenu(anchor, items, head) {
  const m = $("#menu");
  m.innerHTML = (head ? `<div class="menuhead">${esc(head)}</div>` : "") + items.map((it, i) =>
    `<button data-mi="${i}" class="${it.danger ? "danger" : ""}">${it.label}</button>`).join("");
  m.classList.remove("hidden");
  const r = anchor.getBoundingClientRect();
  const left = Math.max(8, Math.min(r.right - m.offsetWidth, document.documentElement.clientWidth - m.offsetWidth - 8));
  m.style.left = left + scrollX + "px";
  m.style.top = r.bottom + scrollY + 4 + "px";
  m.onclick = e => {
    const b = e.target.closest("[data-mi]");
    if (!b) return;
    e.stopPropagation();          // an item may open a second menu here (Move to…): this click mustn't close it
    closeMenu();
    items[+b.dataset.mi].run();
  };
}
const closeMenu = () => $("#menu").classList.add("hidden");
document.addEventListener("click", e => { if (!e.target.closest("#menu, .more")) closeMenu(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") closeMenu(); });

// A file picker opened from a menu item (the tap on the item counts as the user's choice).
function pickFiles(then) {
  const i = document.createElement("input");
  i.type = "file"; i.accept = "image/*"; i.multiple = true;
  i.onchange = () => { if (i.files.length) then(i.files); };
  i.click();
}

const findWord = key => {
  const [cat, id] = key.split("/");
  return S.categories.find(c => c.name === cat)?.words.find(w => w.id === id);
};

async function newWord(cat) {
  try {
    const r = await api("/api/word", { category: cat, names: {} });
    toast(tr("New word: give it its names at the top"));
    await load();
    const card = [...document.querySelectorAll("#unnamed .namecard")].find(c => c.dataset.id === r.id);
    if (card) { card.scrollIntoView({ behavior: "smooth", block: "center" }); $("input", card)?.focus(); }
  } catch (err) { fail(err); }
}

async function removeEmpty(word, cat) {
  const ask = word ? tr('Remove the word "{word}" (it has no pictures)?', { word: word.split("/")[1] })
    : tr('Remove the category "{cat}" (it has no words)?', { cat });
  if (!confirm(ask)) return;
  try {
    await api(word ? "/api/word/remove" : "/api/category/remove", word ? { word } : { name: cat });
    openNodes.delete(word || cat);
    toast(tr("Removed"));
    load();
  } catch (err) { fail(err); }
}

async function moveWord(key, cat) {
  if (cat === "+") cat = (prompt(tr("Name of the new category (e.g. toys):")) || "").trim();
  if (!cat) return;
  try {
    const r = await api("/api/word/move", { word: key, category: cat });
    openNodes.delete(key);
    openNodes.add(r.word.split("/")[0]);
    toast(tr("Moved to {where}", { where: r.word.split("/")[0] }));
    load();
  } catch (err) { fail(err); }
}

function wordMenu(btn, key) {
  const w = findWord(key), cat = key.split("/")[0];
  const items = [
    { label: tr("📷 Add photos of this…"), run: () => pickFiles(f => uploadFiles(key, f).catch(fail)) },
    { label: tr("🔎 Find photos of it"), run: () => findOnCommons(key) },
    { label: tr("✏️ Edit names"), run: () => editNames(w.id) },
    { label: tr("🎤 Record your own voice"), run: () => goRecord(`word=${encodeURIComponent(key)}`) },
    { label: tr("↪ Move to another category…"), run: () => openMenu(btn, S.categories.filter(c => c.name !== cat)
        .map(c => ({ label: esc(c.name), run: () => moveWord(key, c.name) }))
        .concat([{ label: tr("+ New category…"), run: () => moveWord(key, "+") }]), tr("Move the word, with its photos, to")) },
  ];
  if (!w.pictures.length && !w.also_from.length)
    items.push({ label: tr("🗑 Remove this empty word"), danger: true, run: () => removeEmpty(key) });
  openMenu(btn, items, label(w));
}

function categoryMenu(btn, cat) {
  const c = S.categories.find(x => x.name === cat);
  const items = [
    { label: tr("📷 Add new photos (each its own new word)…"), run: () => pickFiles(f => uploadFiles(cat, f, true).catch(fail)) },
    { label: tr("+ New word (no photos yet)"), run: () => newWord(cat) },
  ];
  if (!c.words.length) items.push({ label: tr("🗑 Remove this empty category"), danger: true, run: () => removeEmpty(null, cat) });
  openMenu(btn, items, cat);
}

function editNames(id) {
  showTab("words");
  const i = $(`#wordtable input[data-id="${CSS.escape(id)}"]`);
  if (i) { i.scrollIntoView({ block: "center" }); i.focus(); }
}

$("#tree").addEventListener("click", async e => {
  const t = e.target;
  const menuBtn = t.closest("[data-wmenu], [data-cmenu]");
  if (menuBtn) {
    e.preventDefault();                       // don't open or close the word
    return menuBtn.dataset.wmenu ? wordMenu(menuBtn, menuBtn.dataset.wmenu) : categoryMenu(menuBtn, menuBtn.dataset.cmenu);
  }
  if (t.dataset.say) { e.preventDefault(); return play(t.dataset.say, t.dataset.text); }
  const card = t.closest(".pic");
  if (t.closest("[data-showlaptop]") && card) {   // 💻 on the photo: straight to the laptop
    e.preventDefault();
    try {
      await api("/api/show", { path: card.dataset.path, word: card.dataset.word });
      toast(tr("Showing it on the laptop"));
    } catch (err) { fail(err); }
    return;
  }
  if (t.tagName === "IMG" && card)          // ‹ › then go through the photos beside it (that word, that colour)
    return openPhoto(card.dataset.path, [...card.closest(".grid").querySelectorAll(".pic[data-path]")].map(c => c.dataset.path));
  const sw = t.closest("[data-act=hide], [data-act=hideword]");
  if (sw) {
    e.preventDefault();                       // a switch in a word's title shouldn't open or close it
    const hidden = sw.dataset.hidden !== "1";
    let paths = [card?.dataset.path];
    if (sw.dataset.act === "hideword") {
      const w = allWords().find(x => x.w.id === sw.dataset.id)?.w;
      paths = w.pictures.filter(p => p.hidden !== hidden).map(p => p.path);
    }
    try {
      for (const path of paths) await api("/api/hidden", { path, hidden, v: S.v[path] });
      toast(hidden ? tr("Switched off ({n})", { n: paths.length }) : tr("Switched on ({n})", { n: paths.length }));
      load();
    } catch (err) { fail(err); }
    return;
  }
  if (t.dataset.unalso) {
    const rel = t.closest(".pic").dataset.path, p = findPic(rel);
    if (p) try { await setAlso(rel, p.also.filter(x => x !== t.dataset.unalso)); toast(tr("Removed")); } catch (err) { fail(err); }
    return;
  }
});
// The full-screen picture: one, or a row of them with ‹ › (← →, or a swipe) between them.
// bar(i), if given, returns the html for a strip under the picture (buttons in it don't close it).
let bigList = [], bigAt = 0, bigBar = null;
function showBig(list, at = 0, bar = null) {
  bigList = list; bigAt = at; bigBar = bar;
  drawBig();
  $("#big").classList.remove("hidden");
}
function drawBig() {
  const big = $("#big"), n = bigList.length;
  $("img", big).src = bigList[bigAt];
  for (const b of big.querySelectorAll(".pnav, .pcount")) b.classList.toggle("hidden", n < 2);
  $(".pcount", big).textContent = `${bigAt + 1} / ${n}`;
  $(".bigbar", big).innerHTML = bigBar ? bigBar(bigAt) : "";
  $(".bigbar", big).classList.toggle("hidden", !bigBar);
  big.classList.toggle("withbar", !!bigBar);
  for (const k of [-1, 1]) if (n > 1) new Image().src = bigList[(bigAt + k + n) % n];
}
function stepBig(k) {
  const n = bigList.length;
  if (n < 2) return;
  bigAt = (bigAt + k + n) % n;
  drawBig();
}
const bigOpen = () => !$("#big").classList.contains("hidden");
$("#big").onclick = e => {
  const nav = e.target.closest(".pnav");
  if (nav) return stepBig(nav.classList.contains("next") ? 1 : -1);
  if (e.target.closest(".bigbar")) return;
  $("#big").classList.add("hidden");
};
document.addEventListener("keydown", e => {
  if (!bigOpen()) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); stepBig(-1); }
  else if (e.key === "ArrowRight") { e.preventDefault(); stepBig(1); }
  else if (e.key === "Escape") $("#big").classList.add("hidden");
});
let bigWheel = 0;                // the mouse wheel or a trackpad steps too, once per flick
$("#big").addEventListener("wheel", e => {
  e.preventDefault();
  const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
  if (Math.abs(d) < 4 || Date.now() - bigWheel < 350) return;
  bigWheel = Date.now();
  stepBig(d > 0 ? 1 : -1);
}, { passive: false });
let bigSwipe = null;
$("#big").addEventListener("touchstart", e => { bigSwipe = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
$("#big").addEventListener("touchend", e => {
  if (bigSwipe === null) return;
  const dx = e.changedTouches[0].clientX - bigSwipe;
  bigSwipe = null;
  if (Math.abs(dx) > 50) { e.preventDefault(); stepBig(dx < 0 ? 1 : -1); }   // a swipe isn't a tap that closes it
});

// ---------- one photo, opened ----------

let photoOpen = null;            // the path of the photo in the panel

let photoList = [];               // the photos ‹ › go through

function openPhoto(rel, list) {
  photoOpen = rel;
  if (list) photoList = [...new Set(list)];
  if (!photoList.includes(rel)) photoList = [rel];
  drawPhoto();
  const d = $("#photo");
  if (!d.open) d.showModal();
}

function photoWord(rel) {
  for (const { cat, w } of allWords()) if (w.pictures.some(p => p.path === rel)) return { cat, w };
  return null;
}

function drawPhoto() {
  const rel = photoOpen, p = findPic(rel), where = photoWord(rel);
  if (!p || !where) { $("#photo").close(); return; }
  const key = where.cat + "/" + where.w.id;
  const labels = wordLabels();
  const colours = [`<option value="">${tr("none")}</option>`]
    .concat(S.colours.map(c => `<option value="${c}" ${p.colour === c ? "selected" : ""}>${esc(colourLabel(c))}</option>`)).join("");
  const at = photoList.indexOf(rel), n = photoList.length;
  $("#photo").innerHTML = `<div class="photo-body">
    <div class="photo-img"><img src="${imgUrl(rel, 1280)}" alt="">
      ${n > 1 ? `<button class="pnav prev" data-pact="prev" title="${tr("Previous (←)")}">‹</button>
        <button class="pnav next" data-pact="next" title="${tr("Next (→)")}">›</button>
        <span class="pcount">${at + 1} / ${n}</span>` : ""}</div>
    <div class="photo-side">
      <h3>${esc(label(where.w))} <span class="muted small">${esc(where.cat)} · ${esc(rel.split("/").pop())}</span></h3>
      <div class="btnrow">
        <button class="btn primary" data-pact="show">${tr("▶ Show on the laptop")}</button>
        <button class="btn" data-pact="hide">${p.hidden ? `<span class="dot ok"></span> ${tr("Switch on")}` : `<b style="color:#c62828">✕</b> ${tr("Switch off")}`}</button>
      </div>
      ${p.hidden ? `<div class="small" style="color:#c62828">${tr("Switched off: it doesn't come up in the app.")}</div>` : ""}
      <label class="field"><span>${tr("Colour (colours game)")}</span>
        <select data-pact="colour">${colours}</select>
        <span class="small muted">${tr("Only for plain things (a car), not ones with an owner or a name (Grandpa's car).")}</span></label>
      <div class="field"><span>${tr("Also shows")}</span>
        <div>${p.also.map(id => `<span class="chip">${esc(labels[id] || id)}<button data-pact="unalso" data-id="${esc(id)}" title="${tr("Not for this word")}">×</button></span>`).join(" ") || `<span class="small muted">${tr("Nothing else.")}</span>`}</div>
        <select class="pick" data-pact="also">${alsoOptions(p, where.w.id)}</select></div>
      <label class="field"><span>${tr("Move to another word")}</span><select class="pick" data-pact="move">${moveOptions(key)}</select></label>
      <div class="field"><span>${tr("Credit")}</span><span class="small muted" id="photocredit">…</span></div>
      <div class="btnrow bottom">
        <button class="btn danger" data-pact="remove">${tr("🗑 Remove")}</button>
        <button class="btn" data-pact="close">${tr("Close")}</button>
      </div>
    </div></div>`;
  drawCredit(rel);
  for (const k of [-1, 1]) if (n > 1) new Image().src = imgUrl(photoList[(at + k + n) % n], 1280);
}

// Who made the photo and its license, as the credits list on GitHub has it.
async function drawCredit(rel) {
  let html;
  try {
    const c = await api(`/api/source?p=${encodeURIComponent(rel)}`);
    const lic = c.license_url
      ? `<a href="${esc(c.license_url)}" target="_blank" rel="noopener noreferrer">${esc(c.license)}</a>` : esc(c.license);
    html = !c.license ? tr("Your own photo: it stays on the laptop (never copied to GitHub).")
      : c.private ? tr("From {link} (pasted link). Private: it stays on the laptop, never copied to GitHub.", {
          link: `<a href="${esc(c.page)}" target="_blank" rel="noopener noreferrer">${esc(c.author || tr("a link"))}</a>` })
      : `<a href="${esc(c.page)}" target="_blank" rel="noopener noreferrer">${esc(c.title)}</a><br>
         ${tr("by {author}, {license}", { author: esc(c.author || tr("unknown")), license: lic })}${c.via ? " · " + tr("via {where}", { where: esc(c.via) }) : ""}`;
  } catch { html = tr("(couldn't read the source details)"); }
  if (photoOpen === rel && $("#photocredit")) $("#photocredit").innerHTML = html;
}

async function refreshPhoto() {
  S = await api("/api/state");
  drawTree(); drawWords(); drawPhoto();
}

$("#photo").addEventListener("click", async e => {
  const t = e.target.closest("[data-pact]");
  if (e.target === $("#photo")) return $("#photo").close();          // a tap on the dark backdrop
  if (!t || t.tagName === "SELECT") return;
  const rel = photoOpen, p = findPic(rel);
  try {
    switch (t.dataset.pact) {
      case "close": return $("#photo").close();
      case "prev": return stepPhoto(-1);
      case "next": return stepPhoto(1);
      case "show":
        await api("/api/show", { path: rel, word: photoWord(rel).w.id });
        return toast(tr("Showing it on the laptop"));
      case "hide":
        await api("/api/hidden", { path: rel, hidden: !p.hidden, v: S.v[rel] });
        toast(p.hidden ? tr("Switched on") : tr("Switched off"));
        return refreshPhoto();
      case "unalso":
        await api("/api/also", { path: rel, words: p.also.filter(x => x !== t.dataset.id) });
        return refreshPhoto();
      case "remove":
        if (!confirm(tr("Remove this photo?") + "\n\n" + tr("It goes to the archive on the laptop (Removed, at the top), and can be put back."))) return;
        await api("/api/remove", { path: rel, v: S.v[rel] });
        toast(tr("Removed"));
        {                                       // carry on with the next one, if there is one
          const i = photoList.indexOf(rel);
          photoList.splice(i, 1);
          await load();
          if (photoList.length) openPhoto(photoList[Math.min(i, photoList.length - 1)]);
          else $("#photo").close();
        }
        return;
    }
  } catch (err) { fail(err); }
});

$("#photo").addEventListener("change", async e => {
  const t = e.target, rel = photoOpen, p = findPic(rel);
  try {
    if (t.dataset.pact === "colour") {
      await api("/api/colour", { path: rel, colour: t.value });
      toast(t.value ? tr("Colour: {colour}", { colour: colourLabel(t.value) }) : tr("No colour"));
      return refreshPhoto();
    }
    if (t.dataset.pact === "also" && t.value) {
      await api("/api/also", { path: rel, words: [...p.also, t.value] });
      toast(tr("Also shows {word}", { word: wordLabels()[t.value] || t.value }));
      return refreshPhoto();
    }
    if (t.dataset.pact === "move" && t.value) {
      const r = await api("/api/move", { path: rel, word: t.value, v: S.v[rel] });
      openNodes.add(t.value); openNodes.add(t.value.split("/")[0]);
      toast(tr("Moved to {where}", { where: t.value.split("/")[1] }));
      photoOpen = r.path || rel;
      photoList = photoList.map(x => x === rel ? photoOpen : x);
      return refreshPhoto();
    }
  } catch (err) { fail(err); }
});
$("#photo").addEventListener("close", () => { photoOpen = null; });

function stepPhoto(k) {
  const n = photoList.length;
  if (n < 2 || !photoOpen) return;
  openPhoto(photoList[(photoList.indexOf(photoOpen) + k + n) % n]);
}
// ← → on the keyboard (not while typing or choosing in a list)
document.addEventListener("keydown", e => {
  if (!$("#photo").open || picking || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.target.matches("input, select, textarea")) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); stepPhoto(-1); }
  if (e.key === "ArrowRight") { e.preventDefault(); stepPhoto(1); }
});
// A swipe across the photo, on a phone
let swipeX = null;
$("#photo").addEventListener("touchstart", e => {
  swipeX = e.target.closest(".photo-img") && e.touches.length === 1 ? e.touches[0].clientX : null;
}, { passive: true });
$("#photo").addEventListener("touchend", e => {
  if (swipeX === null) return;
  const dx = e.changedTouches[0].clientX - swipeX;
  swipeX = null;
  if (Math.abs(dx) > 50) stepPhoto(dx < 0 ? 1 : -1);
});

// ---------- removed photos (the archive) ----------

function drawRemoved() {
  const list = S.removed || [];
  $("#removedview").innerHTML = !list.length ? `<p class="muted">${tr("Nothing has been removed.")}</p>` :
    `<p class="small muted">${tr("Removed photos, newest first. They're in the archive on the laptop (not in the app); put one back into the word it came from, or into another.")}</p>
    <div class="grid removed">${list.map(r => `<div class="pic" data-rpath="${esc(r.path)}">
      <img loading="lazy" src="/img?removed=1&w=320&p=${encodeURIComponent(r.path)}" alt="" title="${tr("See it big")}">
      <div class="row">${esc(r.path.split("/").slice(0, -1).join("/") || "?")}</div>
      <div class="row small">${new Date(r.when * 1000).toLocaleString(PAGE_LANG)}</div>
      <div class="row">${r.word ? `<button class="btn small" data-restore>${tr("Put back")}</button>` : ""}
        <select class="pick" data-restoreto>${moveOptions("").replace(tr("Move to…"), r.word ? tr("…or into:") : tr("Put it into…"))}</select></div>
    </div>`).join("")}</div>`;
}

$("#removedview").addEventListener("click", async e => {
  const t = e.target, card = t.closest("[data-rpath]");
  if (!card) return;
  if (t.tagName === "IMG") {
    const imgs = [...document.querySelectorAll("#removedview img")];
    showBig(imgs.map(i => i.src.replace(/w=\d+/, "w=1280")), imgs.indexOf(t));
  } else if ("restore" in t.dataset) {
    try { const r = await api("/api/restore", { path: card.dataset.rpath }); toast(tr("Put back: {where}", { where: r.path })); load(); }
    catch (err) { fail(err); }
  }
});
$("#removedview").addEventListener("change", async e => {
  const t = e.target, card = t.closest("[data-rpath]");
  if (!card || !("restoreto" in t.dataset) || !t.value) return;
  try { const r = await api("/api/restore", { path: card.dataset.rpath, word: t.value }); toast(tr("Put back: {where}", { where: r.path })); load(); }
  catch (err) { fail(err); }
});

for (const b of document.querySelectorAll("#picview button")) b.onclick = () => {
  picView = b.dataset.view;
  for (const x of document.querySelectorAll("#picview button")) x.classList.toggle("on", x === b);
  drawTree();
};

// Photos are made smaller on the phone before sending (quicker, and turns HEIC into JPEG).
async function shrink(file) {
  const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
  const f = Math.min(1, 1280 / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.round(bmp.width * f); c.height = Math.round(bmp.height * f);
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#fff";                      // transparent parts: white, not black (JPEG has no transparency)
  ctx.fillRect(0, 0, c.width, c.height);
  ctx.drawImage(bmp, 0, 0, c.width, c.height);
  return new Promise(res => c.toBlob(res, "image/jpeg", 0.9));
}

// To a word, or (asNew) each photo as a new word of its own in a category, waiting for names.
async function uploadFiles(key, files, asNew) {
  let n = 0;
  for (const file of files) {
    toast(tr("Sending {n} of {total}…", { n: ++n, total: files.length }));
    let blob;
    try { blob = await shrink(file); } catch { blob = file; }
    await api(`/api/upload?${asNew ? "category" : "word"}=${encodeURIComponent(key)}`, blob, true);
  }
  if (!asNew) openNodes.add(key);
  toast(asNew ? trn(n, "Added {n} picture: give it a name at the top", "Added {n} pictures: give them names at the top")
    : trn(n, "Added {n} picture", "Added {n} pictures"));
  await load();
  if (asNew) $("#unnamed").scrollIntoView({ behavior: "smooth" });
}

// ---------- new photos waiting for names ----------

// Examples in the empty name boxes, and how each language writes its words (language files).
const EXAMPLE = new Proxy({}, { get: (_, code) => S.lang_info?.[code]?.example || "" });
const wordHelp = () => S.languages.filter(l => S.lang_info?.[l.code]?.help)
  .map(l => `${esc(l.name)}: ${esc(S.lang_info[l.code].help)}`).join(" ");

const unnamed = () => allWords().filter(({ w }) => !Object.values(w.names).some(v => v && v.trim()));

function wordSelect(excludeId) {
  let html = `<option value="">${tr("…or it's a photo of:")}</option>`;
  for (const c of S.categories) {
    const ws = c.words.filter(w => w.id !== excludeId && Object.values(w.names).some(v => v));
    if (!ws.length) continue;
    html += `<optgroup label="${esc(c.name)}">` +
      ws.map(w => `<option value="${esc(c.name + "/" + w.id)}" data-s="${esc(allNames(w))}">${esc(label(w))}</option>`).join("") + `</optgroup>`;
  }
  return html;
}

// ---------- naming a photo: is it a word we have already? ----------
// While a name is typed (To sort, Needs names), a line under the boxes says so if a word already
// has that name, with "Put it there", so the photo joins it instead of making a second word.

const ARTICLE = /^(en|ett|der|die|das)\s+/i;
const plain = v => noHint(v).replace(ARTICLE, "").toLocaleLowerCase();

function sameWords(card, excludeId) {
  const found = new Map();
  for (const i of card.querySelectorAll("input[data-lang]")) {
    const typed = plain(i.value);
    if (!typed) continue;
    for (const { cat, w } of allWords())
      if (w.id !== excludeId && plain(w.names[i.dataset.lang]) === typed) found.set(cat + "/" + w.id, { cat, w });
  }
  return [...found.values()];
}

function drawSameHint(card) {
  const box = $(".samehint", card);
  if (!box) return;
  const list = sameWords(card, card.dataset.id);
  box.innerHTML = list.map(({ cat, w }) => `<div>${tr("{word} is already a word ({where})", { word: `<b>${esc(label(w))}</b>`,
    where: esc(cat) + ", " + trn(w.pictures.length, "{n} picture", "{n} pictures") })} · <button class="btn small primary" data-putthere="${esc(cat + "/" + w.id)}">${tr("Put it there")}</button></div>`).join("");
  box.classList.toggle("hidden", !list.length);
}

// The word the last photo from To sort went to, for "Is this a … too?" on the next ones.
let lastFiled = null;

// ---------- importing many photos: the "To sort" list ----------

const inboxDrafts = {};          // photo path -> what's typed in its card, kept across redraws
let lastCategory = localStorage.getItem("arthurios-lastcat") || "";

function saveInboxDrafts() {
  for (const card of document.querySelectorAll("#inbox .namecard")) {
    const d = {};
    for (const el of card.querySelectorAll("input[data-lang], select[data-icat]")) d[el.dataset.lang || "cat"] = el.value;
    inboxDrafts[card.dataset.path] = d;
  }
}

function drawInbox() {
  saveInboxDrafts();
  const list = S.inbox || [];
  const on = S.languages.filter(l => l.on), off = S.languages.filter(l => !l.on);
  const cats = S.categories.map(c => c.name);
  const inputs = (i, ls, d) => ls.map(l => `<label for="in-${i}-${l.code}">${esc(l.name)}</label>
      <input id="in-${i}-${l.code}" data-lang="${l.code}" autocomplete="off" value="${esc(d[l.code] || "")}"
        placeholder="${esc(EXAMPLE[l.code] || "")}">${rowButtons()}`).join("");
  $("#inbox").innerHTML = !list.length ? "" : `<h3>${tr("To sort ({n})", { n: list.length })}</h3>
    <p class="muted small">${tr("Pick a category and type a name (Enter saves and goes to the next), or choose the word it's another photo of.")}</p>` + list.map((path, i) => {
    const d = inboxDrafts[path] || {};
    const cat = d.cat ?? (cats.includes(lastCategory) ? lastCategory : "");
    const again = lastFiled && findWord(lastFiled);
    return `<div class="namecard" data-path="${esc(path)}">
      ${again ? `<div class="again">${tr("Is this a {word} too?", { word: `<b>${esc(label(again))}</b>` })}
        <button class="btn small primary" data-putthere="${esc(lastFiled)}">${tr("Yes, put it there")}</button></div>` : ""}
      <img src="${imgUrl(path, 320)}" alt="">
      <div class="names">
        <label>${tr("Category")}</label>
        <select data-icat><option value="">${tr("choose…")}</option>
          ${cats.map(c => `<option ${c === cat ? "selected" : ""}>${esc(c)}</option>`).join("")}
          ${d.cat && !cats.includes(d.cat) ? `<option selected>${esc(d.cat)}</option>` : ""}
          <option value="+new">${tr("+ New category…")}</option></select>
        <span></span>
        ${inputs(i, on, d)}
        ${off.length ? `<details class="more"><summary class="small muted">${tr("Languages switched off in the app")}</summary>
          <div class="names">${inputs(i, off, d)}</div></details>` : ""}
      </div>
      <div class="samehint hidden"></div>
      <div class="actions" style="flex-basis:100%">
        <button class="btn" data-isave>${tr("Save")}</button>
        <select class="pick" data-iword>${wordSelect("")}</select>
        <button class="btn small" data-iremove>${tr("Remove")}</button>
      </div>
    </div>`;
  }).join("");
  for (const p of Object.keys(inboxDrafts)) if (!list.includes(p)) delete inboxDrafts[p];
  if (!list.length) lastFiled = null;
  for (const card of document.querySelectorAll("#inbox .namecard")) drawSameHint(card);
}

async function fileInbox(card, body) {
  const path = card.dataset.path;
  const next = card.nextElementSibling?.dataset.path;
  const r = await api("/api/inbox/file", { path, ...body });
  lastFiled = r.path.split("/").slice(0, 2).join("/");
  delete inboxDrafts[path];
  card.remove();
  saveInboxDrafts();
  S = await api("/api/state");
  drawInbox(); drawUnnamed(); drawTodo(); drawTree(); drawWords();
  const nextCard = next && $(`#inbox .namecard[data-path="${CSS.escape(next)}"]`);
  const box = nextCard ? $("input[data-lang]", nextCard) : null;
  if (box) { box.focus(); nextCard.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
  return r;
}

async function saveInboxCard(card) {
  const names = {};
  for (const i of card.querySelectorAll("input[data-lang]")) if (i.value.trim()) names[i.dataset.lang] = i.value.trim();
  const category = $("[data-icat]", card).value;
  if (!category || category === "+new") return toast(tr("Choose a category first"));
  if (!Object.keys(names).length) return toast(tr("Type a name (or pick the word it's a photo of)"));
  try {
    const r = await fileInbox(card, { category, names });
    lastCategory = category; localStorage.setItem("arthurios-lastcat", category);
    toast(r.category && r.category !== category
      ? tr("Saved with the word already in {where}: {name}", { where: r.category, name: Object.values(names)[0] })    // not a second word of the same name
      : tr("Saved: {name}", { name: Object.values(names)[0] }));
  } catch (e) { fail(e); }
}

$("#importfiles").onchange = async e => {
  const files = [...e.target.files];
  e.target.value = "";
  let n = 0;
  for (const f of files) {
    toast(tr("Importing {n} of {total}…", { n: n + 1, total: files.length }));
    try {
      let blob;
      try { blob = await shrink(f); } catch { blob = f; }   // smaller before sending, as elsewhere
      await api("/api/upload?inbox=1", blob, true);
      n++;
    } catch (err) { toast(`${f.name}: ${tmsg(err.message)}`); }
  }
  toast(trn(n, 'Imported {n} photo: sort it under "To sort"', 'Imported {n} photos: sort them under "To sort"'));
  await load();
  $("#inbox").scrollIntoView({ behavior: "smooth" });
  $("#inbox input[data-lang]")?.focus({ preventScroll: true });
};

$("#inbox").addEventListener("click", async e => {
  const t = e.target, card = t.closest(".namecard");
  if (!card) return;
  if (t.dataset.putthere) {
    try { await fileInbox(card, { word: t.dataset.putthere }); toast(tr("Added to {word}", { word: label(findWord(t.dataset.putthere)) })); } catch (err) { fail(err); }
  } else if (t.tagName === "IMG") {
    showBig([t.src.replace(/w=\d+/, "w=1280")]);
  } else if ("isave" in t.dataset) {
    saveInboxCard(card);
  } else if ("iremove" in t.dataset) {
    if (!confirm(tr("Remove this photo?") + "\n\n" + tr("It's moved to the archive, not deleted."))) return;
    try {
      const path = card.dataset.path;
      await api("/api/remove", { path, v: S.v[path] });
      card.remove(); saveInboxDrafts(); toast(tr("Removed")); load();
    } catch (err) { fail(err); }
  }
});

$("#inbox").addEventListener("change", async e => {
  const t = e.target, card = t.closest(".namecard");
  if (!card) return;
  if ("icat" in t.dataset && t.value === "+new") {
    const name = (prompt(tr("Name of the new category (e.g. vehicles, animals, food):")) || "").trim().toLowerCase();
    if (!name) { t.value = ""; return; }
    t.insertAdjacentHTML("afterbegin", `<option>${esc(name)}</option>`);
    t.value = name;
  } else if ("iword" in t.dataset && t.value) {
    try { await fileInbox(card, { word: t.value }); toast(tr("Added to {word}", { word: t.value.split("/")[1] })); } catch (err) { fail(err); }
  }
});

$("#inbox").addEventListener("input", e => {
  if (e.target.dataset.lang) drawSameHint(e.target.closest(".namecard"));
});
$("#inbox").addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.dataset.lang) { e.preventDefault(); saveInboxCard(e.target.closest(".namecard")); }
});

// Beside each name box: ⇅ copies the name into the card's other boxes, 🌐 translates it (offline
// dictionary from Wiktionary). Both fill only boxes that are empty or still hold an earlier fill.
const rowButtons = () => `<span class="rowbtns"><button type="button" class="rowbtn" data-copyrow tabindex="-1"
    title="${tr("Copy this name into the other empty boxes (names, brands…)")}">⇅</button>${S.can_translate ? `<button
    type="button" class="rowbtn" data-translate tabindex="-1"
    title="${tr("Translate this name into the other languages (offline dictionary, from Wiktionary)")}">🌐</button>` : ""}</span>`;

function fillCard(card, from, names) {
  let n = 0;
  for (const i of card.querySelectorAll("input[data-lang]")) {
    const v = typeof names === "string" ? names : names[i.dataset.lang];
    if (i === from || !v || (i.value.trim() && i.value !== i.dataset.copied)) continue;
    i.value = i.dataset.copied = v;
    i.classList.add("suggested");
    n++;
  }
  saveInboxDrafts();
  return n;
}

async function translateRow(btn) {
  const card = btn.closest(".namecard"), from = btn.closest(".rowbtns").previousElementSibling;
  const text = noHint(from.value);
  if (!text) return toast(tr("Type a name in this box first"));
  card.querySelector(".choices")?.remove();
  let r;
  try { r = await api("/api/translate", { lang: from.dataset.lang, text }); } catch (err) { return fail(err); }
  if (!r.choices.length) return toast(tr('"{text}" isn\'t in the dictionary: type the others, or use ⇅', { text }));
  const use = c => {
    const n = fillCard(card, from, c.names);
    toast(n ? tr("Filled {n} (a suggestion: check it, and der/die/das, en/ett)", { n }) : tr("The other boxes already have names"));
  };
  if (r.choices.length === 1) return use(r.choices[0]);
  const box = document.createElement("div");
  box.className = "choices";
  box.innerHTML = `<div class="small muted">${tr("Which one?")}</div>` + r.choices.map((c, k) =>
    `<button type="button" data-choice="${k}"><b>${esc(c.en)}</b>${c.sense ? ` <span class="muted">(${esc(c.sense)})</span>` : ""}<br>
      <span class="small">${Object.entries(c.names).filter(([l]) => l !== "en").map(([, v]) => esc(noHint(v))).join(" · ")}</span></button>`).join("") +
    `<button type="button" data-choice="-1" class="muted">${tr("None of these")}</button>`;
  box.addEventListener("click", e => {
    const b = e.target.closest("[data-choice]");
    if (!b) return;
    box.remove();
    if (+b.dataset.choice >= 0) use(r.choices[+b.dataset.choice]);
  });
  card.querySelector(".names").after(box);
}

for (const id of ["#inbox", "#unnamed"]) {
  $(id).addEventListener("click", e => {
    const t = e.target.closest("button");
    if (!t) return;
    if ("copyrow" in t.dataset) {
      const from = t.closest(".rowbtns").previousElementSibling, text = noHint(from.value);
      if (!text) return toast(tr("Type a name in this box first"));
      const n = fillCard(t.closest(".namecard"), from, text);
      toast(n ? tr("Copied to {n} more (check the words that need der/die/das, en/ett…)", { n }) : tr("The other boxes already have names"));
    } else if ("translate" in t.dataset) translateRow(t);
  });
  $(id).addEventListener("input", e => e.target.classList.remove("suggested"));
}

const drawTodo = () => $("#todo").classList.toggle("hidden",
  picView === "removed" || (!$("#inbox").innerHTML && !$("#unnamed").innerHTML));

function drawUnnamed() {
  const list = unnamed();
  const on = S.languages.filter(l => l.on), off = S.languages.filter(l => !l.on);
  const inputs = (w, ls) => ls.map(l => `<label for="nm-${esc(w.id)}-${l.code}">${esc(l.name)}</label>
          <input id="nm-${esc(w.id)}-${l.code}" data-lang="${l.code}" autocomplete="off"
            placeholder="${esc(EXAMPLE[l.code] || "")}">${rowButtons()}`).join("");
  $("#unnamed").innerHTML = !list.length ? "" : `<h3>${tr("Needs names ({n})", { n: list.length })}</h3>
    <p class="muted small">${tr("Not in the app until named. A language left empty just doesn't use the word.")}</p>` + list.map(({ cat, w }) => {
    const pic = w.pictures[0];
    return `<div class="namecard" data-id="${esc(w.id)}" data-cat="${esc(cat)}">
      ${pic ? `<img src="${imgUrl(pic.path, 320)}" alt="">` : `<div class="muted">${tr("no photo")}</div>`}
      <div class="names">
        ${inputs(w, on)}
        ${off.length ? `<details class="more"><summary class="small muted">${tr("Languages switched off in the app")} (${off.map(l => esc(l.name)).join(", ")})</summary>
          <div class="names">${inputs(w, off)}</div></details>` : ""}
        <div class="hint">${esc(cat)}${w.pictures.length > 1 ? " · " + trn(w.pictures.length, "{n} photo", "{n} photos") : ""}</div>
      </div>
      <div class="samehint hidden"></div>
      <div class="actions" style="flex-basis:100%">
        <button class="btn" data-savenames>${tr("Save")}</button>
        ${pic ? `<select class="pick" data-fileunder>${wordSelect(w.id)}</select>
        <button class="btn small" data-removenew="${esc(pic.path)}">${tr("Remove")}</button>` : ""}
      </div>
    </div>`;
  }).join("");
}

$("#unnamed").addEventListener("click", async e => {
  const t = e.target, card = t.closest(".namecard");
  if (!card) return;
  if (t.dataset.putthere) {
    fileUnnamedUnder(card, t.dataset.putthere);
  } else if (t.tagName === "IMG") {
    showBig([t.src.replace(/w=\d+/, "w=1280")]);
  } else if ("savenames" in t.dataset) {
    const names = {};
    for (const i of card.querySelectorAll("input[data-lang]")) names[i.dataset.lang] = i.value.trim();
    if (!Object.values(names).some(v => v)) return toast(tr("Type a name in at least one language"));
    try {
      const r = await api("/api/word", { id: card.dataset.id, names });
      openNodes.add(card.dataset.cat);
      toast(tr("Saved: {name}", { name: r.id }));
      load();
    } catch (err) { fail(err); }
  } else if (t.dataset.removenew) {
    if (!confirm(tr("Remove this photo?") + "\n\n" + tr("It's moved to the archive, not deleted."))) return;
    try { await api("/api/remove", { path: t.dataset.removenew, v: S.v[t.dataset.removenew] }); toast(tr("Removed")); load(); } catch (err) { fail(err); }
  }
});

$("#unnamed").addEventListener("change", async e => {
  const t = e.target;
  if (!("fileunder" in t.dataset) || !t.value) return;
  fileUnnamedUnder(t.closest(".namecard"), t.value);
});

// A word still waiting for its names is really another photo of `key`: move its photos there,
// and take away the empty word.
async function fileUnnamedUnder(card, key) {
  const w = allWords().find(x => x.w.id === card.dataset.id)?.w;
  if (!w) return;
  try {
    for (const p of w.pictures) await api("/api/move", { path: p.path, word: key, v: S.v[p.path] });
    await api("/api/word/remove", { word: card.dataset.cat + "/" + w.id }).catch(() => {});
    openNodes.add(key); openNodes.add(key.split("/")[0]);
    toast(tr("Added to {word}", { word: label(findWord(key)) }));
    load();
  } catch (err) { fail(err); }
}
$("#unnamed").addEventListener("input", e => {
  if (e.target.dataset.lang) drawSameHint(e.target.closest(".namecard"));
});

// Enter in a name box saves the card.
$("#unnamed").addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.dataset.lang) $("[data-savenames]", e.target.closest(".namecard")).click();
});

$("#newcat").onclick = async () => {
  const name = prompt(tr("Name of the new category (e.g. family, toys)"));
  if (!name) return;
  try { await api("/api/category", { name }); toast(tr("Added")); load(); } catch (e) { fail(e); }
};

// ---------- words table ----------

// Which language columns the Words table shows (kept in this browser): with many languages, a
// translator picks the one they're filling in, plus one to translate from.
// The Words tab's columns: every language, minus the ones unticked in this browser (so a newly
// added language shows up by itself).
function wordLangs() {
  let hidden;
  try { hidden = JSON.parse(localStorage.getItem("arthurios-wordlangs-hidden")); } catch { hidden = null; }
  if (!Array.isArray(hidden)) hidden = [];
  const shown = S.languages.filter(l => !hidden.includes(l.code));
  return shown.length ? shown : S.languages;
}

function drawWordLangs() {
  const shown = wordLangs().map(l => l.code), all = allWords();
  $("#wordlangs").innerHTML = `<b>${tr("Show columns for:")}</b> ` + S.languages.map(l => {
    const named = all.filter(({ w }) => w.ok[l.code]).length;
    return `<label class="check" title="${tr("{n} of {total} words have a name in {lang}", { n: named, total: all.length, lang: esc(l.name) })}">
      <input type="checkbox" data-wordlang="${l.code}" ${shown.includes(l.code) ? "checked" : ""}>
      ${esc(l.name)} <span class="muted">${named}/${all.length}${l.on ? "" : tr(", off in the app")}</span></label>`;
  }).join(" ");
}

$("#wordlangs").addEventListener("change", () => {
  const hidden = [...document.querySelectorAll("#wordlangs input:not(:checked)")].map(i => i.dataset.wordlang);
  localStorage.setItem("arthurios-wordlangs-hidden", JSON.stringify(hidden));
  drawWords();
});

function drawWords() {
  drawWordLangs();
  $("#wordhelp").innerHTML = wordHelp();
  const langs = wordLangs();
  const only = $("#onlymissing").checked;
  let rows = allWords();
  if (only) rows = rows.filter(({ w }) => langs.some(l => !w.ok[l.code]));
  // sorted by the column whose header was clicked (again: the other way); empty names last
  const val = ({ cat, w }) => wordSort.col === "id" ? w.id : wordSort.col === "cat" ? cat + "/" + w.id
    : noHint(w.names[wordSort.col]).replace(/^(der|die|das|en|ett|a|an|the)\s+/i, "");
  rows = [...rows].sort((a, b) => {
    if (wordSort.col === "n") return ((picCount(a.w).shown - picCount(b.w).shown) || a.w.id.localeCompare(b.w.id)) * wordSort.dir;
    const x = val(a), y = val(b);
    if (!x !== !y) return x ? -1 : 1;
    return x.localeCompare(y, undefined, { sensitivity: "base" }) * wordSort.dir;
  });
  const head = (col, text) => `<th data-sort="${col}" title="${tr("Sort by this column")}">${text}
    <span class="arrow">${wordSort.col === col ? (wordSort.dir > 0 ? "▲" : "▼") : "↕"}</span></th>`;
  $("#wordtable").innerHTML = `<thead><tr><th></th>${head("id", tr("Word"))}${head("n", tr("Pictures"))}${head("cat", tr("Category"))}${langs.map(l => head(l.code, esc(l.name))).join("")}</tr></thead><tbody>` +
    rows.map(({ cat, w }) => `<tr><td class="thumb">${w.pictures[0] ? `<img loading="lazy" src="${imgUrl(w.pictures[0].path, 120)}" alt="">` : ""}</td><td>${esc(w.id)}</td>${countCell(w)}<td class="muted">${esc(cat)}</td>${langs.map(l => `
      <td><div class="cell"><input data-id="${esc(w.id)}" data-lang="${l.code}" value="${esc(w.names[l.code] || "")}"
        class="${w.ok[l.code] ? "" : "missing"}"><button title="${tr("Play")}" data-say="${l.code}" data-id="${esc(w.id)}">▶</button></div></td>`).join("")}</tr>`).join("") + "</tbody>";
}
const wordSort = { col: "cat", dir: 1 };

// How many pictures the app shows for a word: its own (not hidden) and those filed under another word
// that "also show" it.
function picCount(w) {
  const own = w.pictures.filter(p => !p.hidden).length, also = (w.also_from || []).length;
  return { shown: own + also, own, also, hidden: w.pictures.length - own };
}
function countCell(w) {
  const c = picCount(w);
  const tip = [tr("{n} own", { n: c.own }), c.also && tr("{n} from other words", { n: c.also }), c.hidden && tr("{n} hidden", { n: c.hidden })].filter(Boolean).join(", ");
  return `<td class="count" title="${tip}">${c.shown}${c.hidden ? ` <span class="muted small">${tr("+{n} hidden", { n: c.hidden })}</span>` : ""}</td>`;
}
$("#onlymissing").onchange = drawWords;

$("#wordtable").addEventListener("change", async e => {
  const t = e.target;
  if (!t.dataset.id) return;
  const names = {};
  for (const i of document.querySelectorAll(`#wordtable input[data-id="${CSS.escape(t.dataset.id)}"]`)) names[i.dataset.lang] = i.value;
  try {
    const r = await api("/api/word", { id: t.dataset.id, names });
    if (r.id !== t.dataset.id) { toast(tr("Saved as {name}", { name: r.id })); return load(); }   // a new word got its real id
    S = await api("/api/state");
    const w = allWords().find(x => x.w.id === t.dataset.id)?.w;
    t.classList.toggle("missing", !(w && w.ok[t.dataset.lang]));
    t.classList.add("saved");
    setTimeout(() => t.classList.remove("saved"), 1200);
    drawTree();
  } catch (err) { fail(err); }
});

$("#wordtable").addEventListener("click", e => {
  const th = e.target.closest("th[data-sort]");
  if (th) {
    const col = th.dataset.sort;
    wordSort.dir = wordSort.col === col ? -wordSort.dir : 1;
    wordSort.col = col;
    return drawWords();
  }
  const b = e.target;
  if (!b.dataset.say) return;
  const w = allWords().find(x => x.w.id === b.dataset.id)?.w;
  if (w && w.says[b.dataset.say]) play(b.dataset.say, w.says[b.dataset.say]);
  else toast(tr("No name to say yet"));
});

$("#csvfile").onchange = async e => {
  const f = e.target.files[0];
  if (!f || !confirm(tr("Replace the words list with {file}?", { file: f.name }) + "\n" + tr("(The old one is kept as .words.csv.before-upload.)"))) return;
  try { await api("/api/words.csv", await f.arrayBuffer(), true); toast(tr("Words list replaced")); load(); } catch (err) { fail(err); }
  e.target.value = "";
};

// The microphone needs HTTPS: a one-time link to the recording page over HTTPS, logged in.
// Going to the recording page (another address) and back loads this page afresh: where you were
// (tab, what was open, how far down) is kept for this browser tab and put back.
const SPOT = "arthurios-spot";
function saveSpot() {
  sessionStorage.setItem(SPOT, JSON.stringify({
    tab: document.querySelector("nav button.on")?.dataset.tab || "pictures",
    nodes: [...openNodes], games: [...openGameLangs], y: scrollY, at: Date.now()}));
}
function restoreSpot() {
  let s;
  try { s = JSON.parse(sessionStorage.getItem(SPOT)); } catch { s = null; }
  sessionStorage.removeItem(SPOT);
  if (!s || Date.now() - s.at > 6 * 3600e3) return;      // not from long ago
  for (const n of s.nodes || []) openNodes.add(n);
  for (const g of s.games || []) openGameLangs.add(g);
  showTab(s.tab);
  drawTree(); drawGames();
  // once the pictures above have their size
  for (const ms of [50, 400, 1200]) setTimeout(() => scrollTo(0, s.y), ms);
}

async function goRecord(query) {
  saveSpot();
  try {
    const then = `/record.html?${query}&pl=${PAGE_LANG}&back=${encodeURIComponent(location.href)}`;
    const r = await api(`/api/handoff?then=${encodeURIComponent(then)}`);
    if (!localStorage.getItem("arthurios-https-explained")) {
      alert(tr("The recording page is on a secure (https) address, with a certificate the laptop made itself. The browser will warn that it's not trusted: that's expected here. Choose \"Advanced\" / \"Show details\", then \"Proceed\" / \"Visit this website\". You only need to do this once per phone or computer."));
      localStorage.setItem("arthurios-https-explained", "1");
    }
    location.href = r.url;
  } catch (err) { fail(err); }
}

// ---------- games: what they say ----------

const openGameLangs = new Set();

function gameOptions(g) {
  return g.options.map(o => {
    const id = `opt-${g.key}-${o.name}`;
    const input = o.kind === "bool"
      ? `<input type="checkbox" id="${id}" ${o.value ? "checked" : ""}>`
      : `<select id="${id}">${Array.from({ length: o.high - o.low + 1 }, (_, i) => o.low + i)
          .map(n => `<option ${n === o.value ? "selected" : ""}>${n}</option>`).join("")}</select>`;
    return `<label class="gopt" data-game="${g.key}" data-opt="${esc(o.name)}" data-kind="${o.kind}">
      <span>${esc(tr(o.label))}</span> ${input}</label>`;
  }).join("");
}

// ---------- the icon row: games on/off, and their order (drag the handle) ----------

function drawGameRows() {
  $("#gamerows").innerHTML = S.games.map(g =>
    `<div class="grow ${g.on ? "" : "off"}" data-game="${g.key}">
      <button class="grip" title="${tr("Drag to move (or use the arrow keys)")}" aria-label="${tr("Drag to move (or use the arrow keys)")}">⠿</button>
      <input type="checkbox" data-game="${g.key}" ${g.on ? "checked" : ""} ${g.key === "abc" ? "disabled" : ""}
        aria-label="${esc(gameName(g))}">
      <div><span class="gname">${esc(gameName(g))}</span>${g.age ? `<span class="gage">${esc(tr("age {age}", { age: g.age }))}</span>` : ""}
        ${g.addon ? `<span class="badge">${tr("add-on")}</span>` : ""}
        ${g.about ? `<div class="gabout">${esc(tr(g.about))}</div>` : ""}</div>
    </div>`).join("");
}

const gameRowKeys = () => [...document.querySelectorAll("#gamerows .grow")].map(r => r.dataset.game);

async function saveGameOrder() {
  const order = gameRowKeys();
  if (order.join() === S.games.map(g => g.key).join()) return;
  await saveSetting("game_order", order);
  drawGames();
}

$("#gamerows").addEventListener("change", async e => {
  const games = [...document.querySelectorAll("#gamerows input:checked")].map(i => i.dataset.game);
  await saveSetting("games", games);
  drawGames();
});

// Dragging works with a mouse and with a finger (pointer events, page coordinates so the page
// can scroll while dragging); the arrow keys move a row too.
let gameDrag = null;
$("#gamerows").addEventListener("pointerdown", e => {
  const grip = e.target.closest(".grip");
  if (!grip || e.button > 0) return;
  e.preventDefault();
  const row = grip.closest(".grow");
  grip.setPointerCapture(e.pointerId);
  gameDrag = { row, grip, y: e.pageY };
  row.classList.add("dragging");
});
$("#gamerows").addEventListener("pointermove", e => {
  if (!gameDrag) return;
  const { row } = gameDrag;
  const mid = r => r.getBoundingClientRect().top + window.scrollY + r.offsetHeight / 2;
  const prev = row.previousElementSibling, next = row.nextElementSibling;
  const before = row.offsetTop;
  if (prev && e.pageY < mid(prev)) row.parentNode.insertBefore(row, prev);
  else if (next && e.pageY > mid(next)) row.parentNode.insertBefore(next, row);
  gameDrag.y += row.offsetTop - before;
  row.style.transform = `translateY(${e.pageY - gameDrag.y}px)`;
  if (e.clientY < 60) window.scrollBy(0, -14);
  else if (e.clientY > window.innerHeight - 60) window.scrollBy(0, 14);
});
const endGameDrag = () => {
  if (!gameDrag) return;
  gameDrag.row.style.transform = "";
  gameDrag.row.classList.remove("dragging");
  gameDrag = null;
  saveGameOrder();
};
$("#gamerows").addEventListener("pointerup", endGameDrag);
$("#gamerows").addEventListener("pointercancel", endGameDrag);
$("#gamerows").addEventListener("keydown", e => {
  const grip = e.target.closest(".grip");
  if (!grip || !["ArrowUp", "ArrowDown"].includes(e.key)) return;
  e.preventDefault();
  const row = grip.closest(".grow");
  if (e.key === "ArrowUp" && row.previousElementSibling) row.parentNode.insertBefore(row, row.previousElementSibling);
  else if (e.key === "ArrowDown" && row.nextElementSibling) row.parentNode.insertBefore(row.nextElementSibling, row);
  grip.focus();
  clearTimeout(saveGameOrder.timer);
  saveGameOrder.timer = setTimeout(async () => {
    const key = row.dataset.game;
    await saveGameOrder();
    $(`#gamerows .grow[data-game="${key}"] .grip`)?.focus();
  }, 700);
});

function drawGames() {
  drawGameRows();
  const L = S.game_lines || {};
  const langs = [...S.languages].sort((a, b) => b.on - a.on);
  const shown = S.games.filter(g => g.options.length || L[g.key]);
  $("#gamelines").innerHTML = shown.map(g => {
    const lines = L[g.key];
    const perLang = !lines ? "" : langs.map(l => {
      const key = g.key + "/" + l.code;
      const open = openGameLangs.has(key);          // closed until opened (kept open across redraws)
      const body = Object.entries(lines.lines).map(([line, what]) => {
        const d = lines.langs[l.code][line];
        const q = `data-game="${g.key}" data-lang="${l.code}" data-line="${line}"`;
        // The dot switches a version off (✕) or on again, keeping it; × removes it.
        const off = new Set(d.off || []);
        const sw = id => `<button class="switch" data-goff="${esc(id)}" ${q} title="${off.has(id)
          ? tr("Switched off: tap to switch on") : tr("Said in the game: tap to switch off")}">${off.has(id)
          ? '<span class="x">✕</span>' : '<span class="dot ok"></span>'}</button>`;
        const chips = d.texts.map((t, i) => `<span class="chip ${d.own ? "" : "muted"} ${off.has("text:" + t) ? "off" : ""}">
            ${sw("text:" + t)}<button class="link" data-gplay="${esc(t)}" ${q}>▶</button> ${esc(t)}
            ${d.own ? `<button class="link" data-gdel="${i}" ${q} title="${tr("Remove")}">×</button>` : `<span class="small">${tr("(standard)")}</span>`}
          </span>`).join(" ");
        const recs = d.recordings.map(n => `<span class="chip ${off.has("file:" + n) ? "off" : ""}">
            ${sw("file:" + n)}<button class="link" data-grecplay="${esc(n)}" ${q}>▶</button> 🎤 ${esc(n)}
            <button class="link" data-grecdel="${esc(n)}" ${q} title="${tr("Remove")}">×</button></span>`).join(" ");
        const nOn = d.texts.filter(t => !off.has("text:" + t)).length + d.recordings.filter(n => !off.has("file:" + n)).length;
        return `<div class="gline" ${q}>
          <div><b>${esc(tr(what))}</b>${nOn ? "" : ` <span class="small" style="color:#c62828">· ${tr("all switched off: the game says nothing here")}</span>`}</div>
          <div>${chips} ${recs}</div>
          <div class="actions">
            <input data-gnew placeholder="${tr("Another version…")}" maxlength="100">
            <button class="btn small" data-gadd ${q}>${tr("Add")}</button>
            <button class="btn small" data-grec ${q}>${tr("🎤 Record")}</button>
            <label class="btn small">${tr("Upload sound")} <input type="file" data-gupload ${q} accept=".wav,.mp3,.ogg,audio/*" hidden></label>
          </div></div>`;
      }).join("");
      return `<details data-gkey="${esc(key)}" ${open ? "open" : ""}>
        <summary><b>${esc(l.name)}</b> ${l.on ? "" : `<span class="muted small">${tr("(language off)")}</span>`}</summary>${body}</details>`;
    }).join("");
    return `<fieldset><legend>${esc(gameName(g))} ${g.addon ? `<span class="badge">${tr("add-on")}</span>` : ""}
        ${g.on ? "" : `<span class="muted small">${tr("(not in the icon row)")}</span>`}
        <span class="savedmark" id="saved-opt-${g.key}"></span></legend>
      ${g.about ? `<p class="muted small">${esc(tr(g.about))}</p>` : ""}
      ${g.options.length ? `<div class="gopts">${gameOptions(g)}</div>` : ""}
      ${perLang}
    </fieldset>`;
  }).join("");
  const addons = S.games.filter(g => g.addon).map(gameName);
  $("#gameaddons").innerHTML = (addons.length ? tr("Add-on games: {list}.", { list: addons.map(esc).join(", ") }) + " " : "") +
    (S.game_problems.length ? `<br><b>${tr("Not loaded:")}</b> ${S.game_problems.map(esc).join("<br>")}` : "") +
    " " + tr("How to make a game: docs/making-a-game.md in the ArthuriOS repository.");
}

$("#gamelines").addEventListener("change", async e => {
  const box = e.target.closest(".gopt");
  if (!box) return;
  const { game, opt, kind } = box.dataset;
  const value = kind === "bool" ? e.target.checked : +e.target.value;
  try {
    S.games = await api("/api/game-option", { game, name: opt, value });
    const mark = $("#saved-opt-" + game);
    mark.textContent = tr("✓ Saved"); mark.style.opacity = 1;
    clearTimeout(mark.timer);
    mark.timer = setTimeout(() => { mark.style.opacity = 0; }, 2500);
  } catch (err) { fail(err); load(); }
});

$("#gamelines").addEventListener("toggle", e => {
  const k = e.target.dataset?.gkey;
  if (k) e.target.open ? openGameLangs.add(k) : openGameLangs.delete(k);
}, true);

async function setGameTexts(game, lang, line, texts) {
  S.game_lines = await api("/api/game-lines", { game, lang, line, texts });
  drawGames();
}

async function addGameText(row) {
  const input = $("[data-gnew]", row), text = input.value.trim();
  if (!text) return;
  const { game, lang, line } = row.dataset, d = S.game_lines[game].langs[lang][line];
  try {
    await setGameTexts(game, lang, line, [...(d.own ? d.texts : []), text]);
    toast(tr("Added: the laptop makes the speech in a moment"));
  } catch (e) { fail(e); }
}

$("#gamelines").addEventListener("keydown", e => {
  if (e.key === "Enter" && "gnew" in e.target.dataset) addGameText(e.target.closest(".gline"));
});

$("#gamelines").addEventListener("click", async e => {
  const t = e.target, { game, lang, line } = t.dataset;
  try {
    const goff = t.closest("[data-goff]");
    if (goff) {
      const g = goff.dataset, d = S.game_lines[g.game].langs[g.lang][g.line];
      const turnOff = !(d.off || []).includes(g.goff);
      S.game_lines = await api("/api/game-line-off", { game: g.game, lang: g.lang, line: g.line, id: g.goff, off: turnOff });
      drawGames();
      toast(turnOff ? tr("Switched off (kept)") : tr("Switched on"));
    } else if (t.dataset.gplay !== undefined) play(lang, t.dataset.gplay);
    else if ("gadd" in t.dataset) addGameText(t.closest(".gline"));
    else if (t.dataset.gdel !== undefined) {
      const d = S.game_lines[game].langs[lang][line];
      await setGameTexts(game, lang, line, d.texts.filter((_, i) => i !== +t.dataset.gdel));
      toast(tr("Removed"));
    } else if (t.dataset.grecplay) {
      const name = t.dataset.grecplay;
      if (playWhere() === "laptop") { await api("/api/game-recording/play", { game, lang, line, name }); toast(tr("Playing on the laptop")); }
      else await new Audio(`/gamerec?game=${game}&lang=${lang}&line=${line}&name=${encodeURIComponent(name)}`).play();
    } else if (t.dataset.grecdel) {
      if (!confirm(tr("Remove this recording? It's moved to the archive, not deleted."))) return;
      await api("/api/game-recording/remove", { game, lang, line, name: t.dataset.grecdel });
      toast(tr("Removed")); load();
    } else if ("grec" in t.dataset) {
      goRecord(`game=${game}&lang=${lang}&line=${line}`);
    }
  } catch (err) { fail(err); }
});

$("#gamelines").addEventListener("change", async e => {
  const t = e.target;
  if (!("gupload" in t.dataset) || !t.files.length) return;
  const f = t.files[0], { game, lang, line } = t.dataset;
  const ext = (f.name.split(".").pop() || "wav").toLowerCase();
  try {
    await api(`/api/game-recording?game=${game}&lang=${lang}&line=${line}&ext=${encodeURIComponent(ext)}`, f, true);
    toast(tr("Uploaded")); load();
  } catch (err) { fail(err); }
});

// ---------- settings ----------

function drawSettings() {
  const all = allWords();
  $("#setlangs").innerHTML = S.languages.map(l =>
    `<label class="check"><input type="checkbox" data-lang="${l.code}" ${l.on ? "checked" : ""}> ${esc(l.name)}
      <span class="muted small">(${tr("{n} of {total} words named", { n: all.filter(({ w }) => w.ok[l.code]).length, total: all.length })})</span></label>`).join("");
  drawVoices();
  $("#maxvol").value = S.max_volume;
  $("#showmotion").checked = !!S.show_motion;
  $("#browsehidden").checked = S.browse_hidden !== false;
  $("#arrowsctrl").checked = S.arrows_need_ctrl === true;
  fillMinutes("#dimmin", [0, 5, 10, 15, 20, 30, 45, 60, 90, 120], S.dim_minutes);
  fillMinutes("#quitmin", [0, 15, 30, 45, 60, 90, 120, 180, 240, 360, 480], S.quit_minutes);
  $("#maxvoltxt").textContent = Math.round(S.max_volume * 100) + " %";
}
// ---------- voices ----------

function drawVoices() {
  const V = S.voices, jobs = V._jobs || {};
  $("#setvoices").innerHTML = S.languages.map(l => {
    const v = V[l.code];
    const opts = v.installed.map(n => `<option value="${esc(n)}" ${n === v.voice ? "selected" : ""}>${esc(n)}${n === v.default_voice ? " " + tr("(standard)") : ""}</option>`).join("");
    const busy = Object.entries(jobs).filter(([n, st]) => v.installed.indexOf(n) < 0 && n.split("-")[0] && (st.endsWith("%") || st.startsWith("failed")))
      .filter(([n]) => (n.startsWith(l.code + "_")))
      .map(([n, st]) => `<span class="small muted">${esc(n)}: ${esc(st)}</span>`).join(" ");
    return `<div class="voicerow" data-lang="${l.code}">
      <b>${esc(l.name)}</b>
      <select data-voice>${opts}</select>
      <label class="small">${tr("speed")} <input type="range" data-speed min="0.6" max="2.5" step="0.05" value="${v.speed}">
        <span data-speedtxt>${Number(v.speed).toFixed(2)}</span></label>
      <div class="vbtns"><button class="btn small" data-sample title="${tr("Hear a sample")}">▶</button>
        <button class="btn small primary" data-savevoice>${tr("Use this")}</button>
        ${v.chosen ? `<button class="btn small" data-resetvoice title="${tr("Back to {voice}, {speed}", { voice: esc(v.default_voice), speed: v.default_speed })}">${tr("Standard")}</button>` : ""}
        <button class="btn small" data-morevoices>${tr("Get another voice…")}</button></div>
      <div class="vextra"><span data-available></span>${busy}</div>
    </div>`;
  }).join("");
  if (Object.values(jobs).some(st => st.endsWith("%"))) setTimeout(async () => {   // a download running
    try { S = await api("/api/state"); drawVoices(); } catch (e) { fail(e); }
  }, 2000);
}

$("#setvoices").addEventListener("input", e => {
  if ("speed" in e.target.dataset) $("[data-speedtxt]", e.target.closest(".voicerow")).textContent = Number(e.target.value).toFixed(2);
});

$("#setvoices").addEventListener("click", async e => {
  const t = e.target, row = t.closest(".voicerow");
  if (!row) return;
  const lang = row.dataset.lang, voice = $("[data-voice]", row).value, speed = $("[data-speed]", row).value;
  try {
    if ("sample" in t.dataset) {
      toast(tr("Making a sample…"));
      if (playWhere() === "laptop") { await api("/api/voice-sample", { lang, voice, speed }); toast(tr("Playing on the laptop")); }
      else {
        const r = await fetch(`/api/voice-sample?lang=${lang}&voice=${encodeURIComponent(voice)}&speed=${speed}`);
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
        await new Audio(URL.createObjectURL(await r.blob())).play();
      }
    } else if ("savevoice" in t.dataset) {
      await api("/api/voice", { lang, voice, speed: parseFloat(speed) });
      toast(tr("Saved: the laptop is making the new speech in the background"));
      load();
    } else if ("resetvoice" in t.dataset) {
      const v = S.voices[lang];
      await api("/api/voice", { lang, voice: v.default_voice, speed: v.default_speed });
      toast(tr("Back to the standard voice"));
      load();
    } else if ("morevoices" in t.dataset) {
      const box = $("[data-available]", row);
      box.textContent = tr("fetching the list…");
      const list = await api("/api/voices/available?lang=" + lang);
      box.innerHTML = !list.length ? tr("no others for this language") :
        `<select data-pick>${list.map(v => `<option value="${esc(v.name)}">${esc(v.name)} (${esc(v.quality)}, ${v.size_mb} MB${v.license ? ", " + esc(v.license) : ""})</option>`).join("")}</select>
         <button class="btn small" data-download>${tr("Download")}</button>`;
    } else if ("download" in t.dataset) {
      const name = $("[data-pick]", row).value;
      await api("/api/voice/install", { name });
      toast(tr("Downloading {name}…", { name }));
      S = await api("/api/state"); drawVoices();
    }
  } catch (err) { fail(err); }
});

$("#maxvol").oninput = e => { $("#maxvoltxt").textContent = Math.round(e.target.value * 100) + " %"; };

// Settings are saved as soon as they change, with a "✓ Saved" next to the box that changed.
async function saveSetting(key, value) {
  const mark = $("#saved-" + key);
  try {
    await api("/api/settings", { [key]: value });
    mark.textContent = tr("✓ Saved"); mark.style.opacity = 1;
    clearTimeout(mark.timer);
    mark.timer = setTimeout(() => { mark.style.opacity = 0; }, 2500);
    S = await api("/api/state");
    drawWords(); drawTree(); drawUnnamed(); drawTodo();
  } catch (e) { fail(e); load(); }
}

$("#setlangs").addEventListener("change", e => {
  const languages = [...document.querySelectorAll("#setlangs input:checked")].map(i => i.dataset.lang);
  if (!languages.length) { e.target.checked = true; return toast(tr("Keep at least one language")); }
  saveSetting("languages", languages);
});
$("#maxvol").addEventListener("change", e => saveSetting("max_volume", parseFloat(e.target.value)));
$("#showmotion").addEventListener("change", e => saveSetting("show_motion", e.target.checked));
$("#browsehidden").addEventListener("change", e => saveSetting("browse_hidden", e.target.checked));
$("#arrowsctrl").addEventListener("change", e => saveSetting("arrows_need_ctrl", e.target.checked));
$("#dimmin").addEventListener("change", e => saveSetting("dim_minutes", parseInt(e.target.value)));
$("#quitmin").addEventListener("change", e => saveSetting("quit_minutes", parseInt(e.target.value)));

function fillMinutes(sel, choices, value) {
  if (!choices.includes(value)) choices = [...choices, value].sort((a, b) => a - b);
  $(sel).innerHTML = choices.map(m => `<option value="${m}"${m === value ? " selected" : ""}>` +
    (m === 0 ? tr("never") : m < 60 || m % 60 ? trn(m, "{n} minute", "{n} minutes") : trn(m / 60, "{n} hour", "{n} hours")) +
    "</option>").join("");
}

// ---------- screenshots ----------

function drawShots() {
  const shots = S.screenshots || [];
  $("#shotgrid").innerHTML = !shots.length ? `<p class="muted">${tr("No screenshots yet.")}</p>` : shots.map(s => {
    const when = new Date(s.time * 1000).toLocaleString(PAGE_LANG);
    const src = `/shot?n=${encodeURIComponent(s.name)}`;
    return `<div class="pic" data-shot="${esc(s.name)}">
      <img loading="lazy" src="${src}&w=480&t=${s.time}" data-full="${src}" alt="${esc(s.name)}" title="${tr("See it big")}">
      <div class="row"><b>${esc(when)}</b></div>
      <div class="row"><a class="btn small" href="${src}&dl=1" download="${esc(s.name)}">${tr("Download")}</a>
        <button class="btn small" data-delshot="${esc(s.name)}">${tr("Delete")}</button></div>
    </div>`;
  }).join("");
}

$("#shotgrid").addEventListener("click", async e => {
  const t = e.target;
  if (t.tagName === "IMG") {
    const imgs = [...document.querySelectorAll("#shotgrid img[data-full]")];
    showBig(imgs.map(i => i.dataset.full), imgs.indexOf(t));
  } else if (t.dataset.delshot) {
    if (!confirm(tr("Delete this screenshot? It can't be undone."))) return;
    try { await api("/api/screenshot/remove", { name: t.dataset.delshot }); toast(tr("Deleted")); load(); } catch (err) { fail(err); }
  }
});

$("#takeshot").onclick = async () => {
  try {
    await api("/api/screenshot", {});
    toast(tr("Taking a screenshot…"));
    setTimeout(load, 1500);          // the app takes it on its next frame
  } catch (e) { fail(e); }
};
$("#reloadshots").onclick = load;

// ---------- recently on the laptop (top of Pictures) ----------
// The pictures that came up on the laptop lately, newest first, so one that just went by can be
// switched off or moved without searching for it. The app keeps them in memory only.

const ago = s => s < 60 ? tr("just now") : s < 3600 ? tr("{n} min ago", { n: Math.floor(s / 60) })
  : s < 86400 ? tr("{n} h ago", { n: Math.floor(s / 3600) }) : tr("{n} d ago", { n: Math.floor(s / 86400) });

function recentItems() {
  return (S.recent?.items || []).filter(r => findPic(r.path));     // moved or removed since: left out
}
function drawRecent() {
  const items = recentItems(), box = $("#recent");
  box.classList.toggle("hidden", picView !== "all" || !items.length);
  if (!items.length) return;
  if (!drawRecent.set) { drawRecent.set = true; box.open = localStorage.getItem("arthurios-recent") !== "closed"; }
  $("#recentn").textContent = `(${items.length})`;
  $("#recentrow").innerHTML = items.map(r => {
    const p = findPic(r.path);
    return `<button class="rcard ${p.hidden ? "off" : ""}" data-rpath="${esc(r.path)}"
        title="${esc(r.text)} (${esc(r.lang)}), ${esc(r.path)}">
      <img loading="lazy" src="${imgUrl(r.path, 240)}" alt="">
      <div class="rword">${esc(r.text)}${p.hidden ? " · " + tr("off") : ""}</div><div class="rwhen">${ago(r.ago)}</div></button>`;
  }).join("");
}
$("#recent").addEventListener("toggle", () =>
  localStorage.setItem("arthurios-recent", $("#recent").open ? "open" : "closed"));
$("#recentrow").addEventListener("click", e => {
  const c = e.target.closest("[data-rpath]");
  if (c) openPhoto(c.dataset.rpath, recentItems().map(r => r.path));
});
// Keep it up to date while the Pictures tab is in view (a small request every few seconds).
setInterval(async () => {
  if (!S || document.hidden || $("#pictures").classList.contains("hidden")) return;
  try {
    const r = await api("/api/recent");
    const changed = r.n !== S.recent?.n;
    S.recent = r;
    if (changed || $("#recent").open) drawRecent();        // also refreshes the "min ago"
  } catch (e) { /* the page may have been closed: the next full load says so */ }
}, 4000);

// ---------- the language on the laptop (top bar) ----------

function drawLangNow() {
  const now = S.lang_now, small = innerWidth < 1400;   // the full name only where the top bar has room
  const langs = S.languages.filter(l => l.on || l.code === now);
  $("#langnow").innerHTML = langs.map(l =>
    `<option value="${l.code}" title="${esc(l.name)}">${esc(small ? l.code.toUpperCase() : l.name)}</option>`).join("");
  $("#langnow").value = now || "";
  $("#langnowbox").classList.toggle("hidden", !now || langs.length < 2);
}
$("#langnow").onchange = async e => {
  const code = e.target.value;
  try {
    await api("/api/language", { code });
    S.lang_now = code;
    toast(tr("The laptop now speaks {lang}", { lang: S.languages.find(l => l.code === code).name }));
  } catch (err) { fail(err); drawLangNow(); }
};
addEventListener("resize", () => { if (S) drawLangNow(); fitHeader(); });

// The top bar in one row: where it doesn't fit (a narrow screen, or longer words in another
// language), Restart and Shut down keep only their icons (their tooltips still say what they do).
function fitHeader() {
  const h = $("header");
  h.classList.remove("tight");
  if (h.offsetHeight > 70) h.classList.add("tight");
}

// ---------- restart / shut down the laptop ----------

async function power(action) {
  const ask = action === "reboot"
    ? tr("Restart the laptop now? Whatever is on the screen stops.")
    : tr("Shut the laptop down now?") + "\n\n" + tr("Someone at home will need to press the power button to start it again. Until then it can't be reached from outside.");
  if (!confirm(ask)) return;
  try {
    await api("/api/power", { action });
    $("main").innerHTML = `<section><h2>${action === "reboot" ? tr("The laptop is restarting") : tr("The laptop is shutting down")}</h2>
      <p>${action === "reboot" ? tr("It will be back at the login screen in a minute or two. Switch the page on again from the laptop (Ctrl + Shift + Insert).")
        : tr("You can close this page.")}</p></section>`;
  } catch (e) { fail(e); }
}
$("#powerreboot").onclick = () => power("reboot");
$("#poweroff").onclick = () => power("poweroff");

// ---------- tabs, done ----------

function showTab(name) {
  for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.tab === name);
  for (const s of ["pictures", "commons", "words", "games", "settings", "shots"]) $("#" + s).classList.toggle("hidden", s !== name);
}
for (const b of document.querySelectorAll("nav button")) b.onclick = () => showTab(b.dataset.tab);

$("#done").onclick = async () => {
  try {
    const r = await api("/api/done", {});
    document.body.innerHTML = `<div id="login"><h2>${tr("Page closed")}</h2><p>${r.changed
      ? tr("Your changes are already showing on the laptop.")
      : tr("Nothing was changed.")} ${tr("The page is switched off; press Ctrl+Shift+Insert on the laptop to open it again. This phone stays logged in: you only need the code again after a day without using the page.")}</p></div>`;
  } catch (e) { fail(e); }
};

pageLangReady.then(load);

let searchTimer;
$("#picsearch").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(drawTree, 150); });
$("#picsearch").addEventListener("keydown", e => { if (e.key === "Escape") { e.target.value = ""; drawTree(); } });

// ---------- type-to-find for the long word lists (select.pick) ----------
// The <select> stays (so its change handlers work as before) but a tap on it opens this instead:
// a box to type in and every matching word, from every category. A word matches when each typed
// word is the start of one of its names, in any language, or of its category.

const pickTokens = s => fold(s).split(/[\s\-\/,.()'"|]+/).filter(Boolean);
const pickMatch = (q, s) => q.every(t => pickTokens(s).some(w => w.startsWith(t)));

function wrapPickers(root) {
  for (const sel of root.querySelectorAll("select.pick:not([data-wrapped])")) {
    sel.dataset.wrapped = 1;
    sel.tabIndex = 0;
    const wrap = document.createElement("span");
    wrap.className = "pickwrap";
    sel.replaceWith(wrap);
    wrap.append(sel);
  }
}
new MutationObserver(() => wrapPickers(document.body)).observe(document.body, { childList: true, subtree: true });

let picking = null;              // the <select> the picker is open for
let pickedAt = 0;                // when it opened

function openPicker(sel, typed = "") {
  closePicker();
  picking = sel;
  pickedAt = Date.now();
  const items = [];
  for (const o of sel.options) {
    if (!o.value) continue;
    const group = o.parentElement.tagName === "OPTGROUP" ? o.parentElement.label : "";
    items.push({ value: o.value, text: o.textContent, group, names: (o.dataset.s || "").split("|"),
                 tokens: pickTokens([o.textContent, o.dataset.s, group].join(" ")) });
  }
  const box = document.createElement("div");
  box.id = "picker";
  box.innerHTML = `<span class="clearable"><input type="search" autocomplete="off" placeholder="${tr("Type to find…")}" value="${esc(typed)}"><button type="button" class="clear" title="${tr("Clear")}" tabindex="-1">✕</button></span>
    <div class="plist"></div>`;
  (sel.closest("dialog") || document.body).append(box);
  const input = $("input", box), list = $(".plist", box);
  let shown = [], at = 0;
  const draw = () => {
    const q = pickTokens(input.value);
    shown = items.filter(it => q.every(t => it.tokens.some(w => w.startsWith(t))));
    at = Math.min(at, Math.max(0, shown.length - 1));
    let last = null;
    list.innerHTML = !shown.length ? `<div class="pnone">${tr("Nothing found")}</div>` : shown.map((it, i) => {
      const head = it.group && it.group !== last ? `<div class="pgroup">${esc(it.group)}</div>` : "";
      last = it.group;
      // Found by a name in another language: show which.
      const via = q.length && !pickMatch(q, it.text) && !pickMatch(q, it.group) ? it.names.find(n => pickMatch(q, n)) : "";
      return head + `<button type="button" data-i="${i}" class="${i === at ? "on" : ""}">${esc(it.text)}${
        via && fold(via) !== fold(it.text) ? ` <span class="via">${esc(via)}</span>` : ""}</button>`;
    }).join("");
    list.querySelector(".on")?.scrollIntoView({ block: "nearest" });
  };
  const choose = it => {
    closePicker();
    sel.value = it.value;
    sel.dispatchEvent(new Event("change", { bubbles: true }));
  };
  input.oninput = () => { at = 0; draw(); };
  input.onkeydown = e => {
    if (e.key === "ArrowDown") { at = Math.min(at + 1, shown.length - 1); draw(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { at = Math.max(at - 1, 0); draw(); e.preventDefault(); }
    else if (e.key === "Enter") { e.preventDefault(); if (shown[at]) choose(shown[at]); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closePicker(); sel.focus(); }
  };
  list.onclick = e => { const b = e.target.closest("[data-i]"); if (b) choose(shown[+b.dataset.i]); };
  // Under the list it belongs to (or above it, when there's more room there); on a phone, near the top.
  const r = sel.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = innerHeight;
  if (vw < 600) Object.assign(box.style, { left: "8px", right: "8px", top: "8px", width: "auto" });
  else {
    box.style.width = Math.max(r.width, 280) + "px";
    box.style.left = Math.min(r.left, vw - Math.max(r.width, 280) - 8) + "px";
    if (r.bottom + 320 > vh && r.top > vh - r.bottom) box.style.bottom = (vh - r.top + 4) + "px";
    else box.style.top = (r.bottom + 4) + "px";
  }
  draw();
  input.focus({ preventScroll: true });
  if (typed) input.setSelectionRange(typed.length, typed.length);
}

function closePicker() {
  $("#picker")?.remove();
  picking = null;
}

document.addEventListener("click", e => {
  const wrap = e.target.closest(".pickwrap");
  if (wrap) { e.preventDefault(); return openPicker($("select", wrap)); }
  if (picking && !e.target.closest("#picker")) closePicker();
});
document.addEventListener("keydown", e => {
  const sel = e.target;
  if (!sel.matches?.("select.pick")) return;
  if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey && e.key !== " ") { e.preventDefault(); openPicker(sel, e.key); }
  else if (["Enter", " ", "ArrowDown"].includes(e.key)) { e.preventDefault(); openPicker(sel); }
});
// Scrolling the page away closes it, on a laptop. (On a phone it sits at the top of the screen, and the
// keyboard coming up scrolls the page, so there it stays open.)
addEventListener("scroll", e => {
  if (picking && !e.target.closest?.("#picker") && document.documentElement.clientWidth >= 600
      && Date.now() - pickedAt > 500) closePicker();
}, true);

// The red ✕ in a search box: empty it, tell its listeners, and keep typing there.
document.addEventListener("click", e => {
  const b = e.target.closest(".clearable .clear");
  if (!b) return;
  const i = b.previousElementSibling;
  i.value = "";
  i.dispatchEvent(new Event("input", { bubbles: true }));
  i.focus();
});

// ---------- photos from Wikimedia Commons ----------

let commonsQuery = null;         // {q, quality, offset, where} of the last search, for "More"
let commonsWhere = "commons";     // where to search: commons | openverse

function drawCommonsTarget() {
  const sel = $("#cto"), keep = sel.value || "@inbox";
  sel.innerHTML = `<option value="@inbox">${tr("📥 To sort (name it later)")}</option>` +
    moveOptions("").replace(/<option value="">[^<]*<\/option>/, "");
  sel.value = [...sel.options].some(o => o.value === keep) ? keep : "@inbox";
}

const commonsName = title => title.replace(/^File:/, "").replace(/\.[a-z]+$/i, "").replace(/_/g, " ");

function commonsCard(r) {
  return `<div class="pic ${r.have ? "added" : ""}" data-title="${esc(r.title)}">
    <img loading="lazy" src="${esc(r.thumb)}" data-big="${esc(r.big)}" alt="" title="${tr("See it big")}" referrerpolicy="no-referrer">
    <div class="row ctitle" title="${esc(r.name || commonsName(r.title))}">${esc(r.name || commonsName(r.title))}</div>
    <div class="row cby" title="${esc(r.author)}, ${esc(r.license)}">${esc(r.author || "?")} · ${esc(r.license)}
      <a href="${esc(r.page)}" target="_blank" rel="noopener noreferrer" title="${tr("Its page: who took it, and its license")}">↗</a></div>
    <div class="row">${r.have ? `<span class="chip" title="${esc(r.have)}">${tr("✓ here: {where}", { where: esc(r.have.replace(/^\.inbox\//, tr("to sort") + "/")) })}</span>`
      : `<button class="btn small primary" data-cadd>${tr("+ Add")}</button>`}</div>
  </div>`;
}

async function commonsSearch(more) {
  const q = $("#cq").value.trim();
  if (!q) return $("#cq").focus();
  if (!more) commonsQuery = { q, quality: $("#cquality").checked, offset: 0, where: commonsWhere };
  $("#cnote").textContent = tr("Searching…");
  if (!more) $("#cgrid").innerHTML = "";
  $("#cmore").innerHTML = "";
  try {
    const c = commonsQuery;
    const r = await api(`/api/commons/search?q=${encodeURIComponent(c.q)}&quality=${c.quality ? 1 : 0}&offset=${c.offset}&where=${c.where}`);
    if (c !== commonsQuery) return;                     // another search started meanwhile
    c.quality = r.quality; c.offset = r.more;
    $("#cgrid").insertAdjacentHTML("beforeend", r.results.map(commonsCard).join(""));
    const n = $("#cgrid").children.length;
    $("#cnote").textContent = !n ? tr('Nothing found for "{q}". Try other words, or in English.', { q: c.q })
      : trn(n, '{n} photo for "{q}"', '{n} photos for "{q}"', { q: c.q }) +
        (c.where !== "commons" ? " " + tr("on Openverse") : r.quality ? " " + tr("(only the best photos: untick it for more)")
          : $("#cquality").checked ? " " + tr("(none among the best photos, so all of them)") : "");
    if (r.more != null) $("#cmore").innerHTML = `<button class="btn" id="cmorebtn">${tr("More")}</button>`;
  } catch (e) { $("#cnote").textContent = ""; fail(e); }
}

function findOnCommons(key) {
  const w = findWord(key);
  drawCommonsTarget();
  $("#cto").value = key;
  $("#cq").value = w.names.en || w.id.replace(/-/g, " ");
  showTab("commons");
  if (commonsWhere === "link") $("#cwhere [data-where=commons]").click();   // that searches by itself
  else commonsSearch();
}

$("#cgo").onclick = () => commonsWhere === "link" ? searchDuckDuckGo() : commonsSearch();
$("#cwhere").addEventListener("click", e => {
  const b = e.target.closest("[data-where]");
  if (!b || b.dataset.where === commonsWhere) return;
  commonsWhere = b.dataset.where;
  for (const x of document.querySelectorAll("#cwhere button")) x.classList.toggle("on", x === b);
  const link = commonsWhere === "link";
  $("#cq").placeholder = link ? tr("🔍 Words for DuckDuckGo images (optional)")
    : commonsWhere === "openverse" ? tr("🔍 Search Openverse (Flickr, museums…)") : tr("🔍 Search Wikimedia Commons");
  $("#cgo").textContent = link ? tr("🦆 Search DuckDuckGo ↗") : tr("Search");
  $("#cqualitybox").classList.toggle("hidden", commonsWhere !== "commons");
  $("#linkbox").classList.toggle("hidden", !link);
  for (const id of ["#cnote", "#cgrid", "#cmore"]) $(id).classList.toggle("hidden", link);
  if (link) $("#linkurl").focus();
  else if ($("#cq").value.trim()) commonsSearch();
});

// DuckDuckGo has no search for programs to use, so in "From a link" the search opens its image
// search in a new tab (SafeSearch strict); a picture found there comes back through the link box.
function searchDuckDuckGo() {
  const q = $("#cq").value.trim();
  window.open("https://duckduckgo.com/?ia=images&iax=images&kp=1" + (q ? "&q=" + encodeURIComponent(q) : ""),
    "_blank", "noopener");
}

// A picture from anywhere, by its address: kept private (never copied to GitHub). It is shown
// first (fetched by the laptop, small), and + Add only works once you've seen it.
let linkShown = "";               // the address the preview is of
function linkAddress() { return $("#linkurl").value.trim(); }
async function previewLink() {
  const url = linkAddress(), box = $("#linkprev");
  linkShown = ""; $("#linkgo").disabled = true;
  if (!url) { box.classList.add("hidden"); return; }
  box.classList.remove("hidden"); box.classList.add("busy");
  box.innerHTML = `<div class="lpinfo muted">${tr("Fetching the picture…")}</div>`;
  try {
    const r = await api("/api/link/preview", { url });
    if (url !== linkAddress()) return;                 // something else was pasted meanwhile
    box.innerHTML = `<img src="${r.image}" alt="" title="${tr("See it big")}">
      <div class="lpinfo"><b>${esc(r.title)}</b><br><span class="muted">${tr("from {where}", { where: esc(r.from) })} · ${r.width} × ${r.height}</span>
        ${r.have ? `<p><span class="chip">${tr("✓ here already: {where}", { where: esc(r.have) })}</span></p>` : ""}
        <p class="muted small">${tr("It will be kept private (never copied to GitHub).")}</p></div>`;
    linkShown = url; $("#linkgo").disabled = !!r.have;
  } catch (err) {
    if (url === linkAddress()) box.innerHTML = `<div class="lpinfo" style="color:var(--bad)">${esc(tmsg(err.message))}</div>`;
  }
  box.classList.remove("busy");
}
let linkTimer = null;
$("#linkurl").addEventListener("input", () => { clearTimeout(linkTimer); linkTimer = setTimeout(previewLink, 500); });
$("#linkprev").addEventListener("click", e => { if (e.target.tagName === "IMG") showBig([e.target.src]); });

async function addLink() {
  const url = linkAddress();
  if (!url) return $("#linkurl").focus();
  if (url !== linkShown) return previewLink();          // look first
  const to = $("#cto").value, word = to === "@inbox" ? "" : to;
  $("#linkgo").disabled = true; $("#linkgo").textContent = tr("Adding…");
  try {
    const r = await api("/api/link/add", { url, word });
    $("#linkurl").value = ""; linkShown = "";
    $("#linkprev").classList.add("hidden");
    if (word) openNodes.add(word);
    toast(word ? tr("Added (private): {where}", { where: r.path }) : tr("Added to To sort, on Pictures (private)"));
    load();
  } catch (err) { fail(err); $("#linkgo").disabled = false; }
  $("#linkgo").textContent = tr("+ Add");
}
$("#linkgo").onclick = addLink;

$("#linkurl").addEventListener("keydown", e => { if (e.key === "Enter") { clearTimeout(linkTimer); addLink(); } });
$("#cq").addEventListener("keydown", e => { if (e.key === "Enter") $("#cgo").click(); });
$("#cquality").onchange = () => { if ($("#cq").value.trim()) commonsSearch(); };
$("#cmore").addEventListener("click", e => { if (e.target.id === "cmorebtn") commonsSearch(true); });
$("#cgrid").addEventListener("click", async e => {
  const t = e.target, card = t.closest("[data-title]");
  if (!card) return;
  if (t.tagName === "IMG") {
    const cards = [...document.querySelectorAll("#cgrid [data-title]")];
    return showBig(cards.map(c => $("img", c).dataset.big), cards.indexOf(card), i => commonsBar(cards[i]));
  }
  if ("cadd" in t.dataset) addCommons(card);
});

// Under the big picture: its name, credit, and the same + Add (or ✓) as on its card.
function commonsBar(card) {
  const row = $("[data-cadd]", card) ? `<button class="btn primary" data-cbigadd>${tr("+ Add to {where}", { where: esc(commonsTo().label) })}</button>`
    : $(".chip", card).outerHTML;
  return `<div class="ctitle">${$(".ctitle", card).innerHTML}</div><div class="cby">${$(".cby", card).innerHTML}</div><div>${row}</div>`;
}
const commonsTo = () => {
  const o = $("#cto").selectedOptions[0];
  return { word: o.value === "@inbox" ? "" : o.value, label: o.value === "@inbox" ? tr("To sort") : o.textContent.trim() };
};
$("#big").addEventListener("click", e => {
  if (!e.target.closest("[data-cbigadd]")) return;
  const card = [...document.querySelectorAll("#cgrid [data-title]")][bigAt];
  if (card) addCommons(card, true);
});

async function addCommons(card, fromBig = false) {
  const t = $("[data-cadd]", card);
  if (!t) return;
  const word = commonsTo().word;
  t.disabled = true; t.textContent = tr("Adding…");
  if (fromBig) { const b = $("[data-cbigadd]"); if (b) { b.disabled = true; b.textContent = tr("Adding…"); } }
  try {
    const r = await api("/api/commons/add", { title: card.dataset.title, word });
    card.classList.add("added");
    t.outerHTML = `<span class="chip">✓ ${word ? tr("added to {word}", { word: esc(word.split("/")[1]) }) : tr("in To sort")}</span>`;
    if (word) openNodes.add(word);
    toast(word ? tr("Added: {where}", { where: r.path }) : tr("Added to To sort, on Pictures"));
    load();
  } catch (err) { t.disabled = false; t.textContent = tr("+ Add"); fail(err); }
  if (bigOpen() && bigBar) drawBig();
}
