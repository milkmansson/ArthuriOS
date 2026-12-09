// The grown-ups' page in other languages. The page is written in English; lang/<code>.json maps
// each English text to its translation (a missing one stays English). Kept per browser, so each
// grown-up can have their own; the first time, the browser's own language is used if there is one.
// tools/page_strings.py lists the texts and what each language still lacks.
"use strict";

const PAGE_LANGS = { en: "English", sv: "Svenska", fi: "Suomi", de: "Deutsch", es: "Español" };
const PAGE_LANG_KEY = "arthurios-page-lang";

function pickPageLang() {
  const asked = new URLSearchParams(location.search).get("pl");       // handed to the recording page
  if (asked in PAGE_LANGS) { localStorage.setItem(PAGE_LANG_KEY, asked); return asked; }
  const kept = localStorage.getItem(PAGE_LANG_KEY);
  if (kept in PAGE_LANGS) return kept;
  for (const l of navigator.languages || [navigator.language || ""]) {
    const code = (l || "").slice(0, 2).toLowerCase();
    if (code in PAGE_LANGS) return code;
  }
  return "en";
}
const PAGE_LANG = pickPageLang();
document.documentElement.lang = PAGE_LANG;

let T = {};                       // English -> this language
let T_PATTERNS = [];              // the ones with {…} in them, for messages from the laptop

// tr("Saved: {name}", { name }) -> the text in the page's language, with the values put in.
function tr(s, vars) {
  let r = T[s] || s;
  if (vars) r = r.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  return r;
}
// trn(n, "{n} picture", "{n} pictures"): one or many (enough for these four languages).
const trn = (n, one, many, vars) => tr(n === 1 ? one : many, { n, ...vars });

// A message from the laptop (an error), which may have a name or a number in it.
function tmsg(s) {
  s = String(s ?? "");
  if (T[s]) return T[s];
  for (const p of T_PATTERNS) {
    const m = s.match(p.re);
    if (m) return p.names.reduce((out, name, i) => out.split(name).join(m[i + 1]), p.to);
  }
  return s;
}

// The page's fixed text: elements with data-t="id" get their translation as HTML; other text,
// and title / placeholder / aria-label, when the dictionary has it.
function translateStatic(root = document.body) {
  if (translateStatic.title === undefined) translateStatic.title = document.title;
  document.title = T[translateStatic.title] || translateStatic.title;
  for (const el of root.querySelectorAll("[data-t]")) {
    if (!el.dataset.tEn) el.dataset.tEn = el.innerHTML;
    el.innerHTML = T["#" + el.dataset.t] || el.dataset.tEn;
  }
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: n => n.parentElement.closest("[data-t], script, style, svg")
      ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  for (let n; (n = walk.nextNode());) {
    if (n.tEn === undefined) n.tEn = n.nodeValue;
    const key = n.tEn.replace(/\s+/g, " ").trim();
    if (!key) continue;
    const lead = n.tEn.match(/^\s*/)[0] ? " " : "", tail = n.tEn.match(/\s*$/)[0] ? " " : "";
    n.nodeValue = T[key] ? lead + T[key] + tail : n.tEn;
  }
  for (const attr of ["title", "placeholder", "aria-label"])
    for (const el of root.querySelectorAll(`[${attr}]`)) {
      const k = "tEn" + attr.replace("-", "");
      if (el.dataset[k] === undefined) el.dataset[k] = el.getAttribute(attr);
      el.setAttribute(attr, T[el.dataset[k]] || el.dataset[k]);
    }
}

const pageLangReady = (PAGE_LANG === "en" ? Promise.resolve({}) :
  fetch(`/lang/${PAGE_LANG}.json`).then(r => (r.ok ? r.json() : {})).catch(() => ({})))
  .then(d => {
    T = {};
    for (const [k, v] of Object.entries(d)) if (v && !k.startsWith("_")) T[k] = v;
    T_PATTERNS = Object.keys(T).filter(k => /\{[^}]+\}/.test(k) && !k.startsWith("#")).map(k => {
      const names = k.match(/\{[^}]+\}/g);
      const re = new RegExp("^" + k.split(/\{[^}]+\}/).map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("(.+?)") + "$");
      return { re, names, to: T[k] };
    });
    translateStatic();
  });

function setPageLang(code) {
  localStorage.setItem(PAGE_LANG_KEY, code);
  const url = new URL(location.href);
  url.searchParams.delete("pl");             // the choice wins over a language handed over in the address
  location.replace(url);
}
