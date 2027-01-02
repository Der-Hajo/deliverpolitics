// DeliverPolitics: Kästchen, Detailfenster, Filter, Verlauf, Schätzspiel, Einführung und Teilen-Karten.
// Jede Seite enthält ihre Inhalte auch ohne dieses Skript. Es lädt nur Dateien dieser Website und speichert nichts.
(() => {
"use strict";
const ROOT = new URL("../", document.currentScript.src).href;
const ST = { e: "erfüllt", b: "beschlossen", g: "gebrochen oder Frist verfehlt", o: "offen", n: "nicht erfüllbar" };
const SURL = { e: "erfuellt", b: "beschlossen", g: "gebrochen", o: "offen", n: "nicht-erfuellbar" };
const ORD = "ebgon", MONL = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(" ");
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const mon = m => `${MONL[+m.slice(5) - 1]} ${m.slice(0, 4)}`;
const pz = (k, n) => n ? Math.round(100 * k / n) : 0;
const zus = n => `${n} Zusage${n === 1 ? "" : "n"}`;
const gross = s => s[0].toUpperCase() + s.slice(1);
const main = $("#inhalt");

// ---------- Daten: je Parlament eine Datei, erst geladen, wenn sie gebraucht wird
const DATEN = {};
function lade(par) {
  return DATEN[par] ??= fetch(`${ROOT}${par}/zusagen.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(d => {
    d.par = par; d.z.forEach(o => { o.D = d; o.pn = d.parteien[o.p][0]; o.kap = d.kapitel[o.c]; o.th = d.themen[o.t] || ""; o.url = `${ROOT}${par}/${o.u}`; });
    return d;
  }).catch(e => { delete DATEN[par]; throw e; });
}
const sortiert = z => [...z].sort((a, b) => ORD.indexOf(a.s) - ORD.indexOf(b.s));
const zaehltext = z => [...ORD].map(c => [c, z.filter(o => o.s === c).length]).filter(x => x[1]).map(([c, n]) => `${n} ${ST[c]}`).join(", ");

// ---------- Kästchenfeld: Die Attribute sagen, welche Zusagen gezeigt sind, in derselben Reihenfolge wie im HTML
const FELD = new WeakMap();
async function eintrag(f) {
  if (!FELD.has(f)) {
    const d = f.dataset, D = await lade(d.par);
    FELD.set(f, sortiert(D.z.filter(o => (d.p === undefined || o.p === +d.p) && (d.t === undefined || o.t === +d.t) && (d.c === undefined || o.c === d.c) && (d.k === undefined || o.k))));
  }
  return FELD.get(f);
}
const tip = document.createElement("div"); tip.id = "tip"; tip.hidden = true; tip.setAttribute("role", "status");
const dlg = document.createElement("dialog"); dlg.id = "dlg"; dlg.setAttribute("aria-labelledby", "dlg-t");
document.body.append(tip, dlg);
$$(".f").forEach(f => {
  f.tabIndex = 0; f.setAttribute("role", "group");
  f.setAttribute("aria-label", f.getAttribute("aria-label") + ". Mit den Pfeiltasten durch die Zusagen, Eingabe öffnet eine Zusage.");
});
function zeigeTip(o, box) {
  tip.innerHTML = `<b>${esc(o.x)}</b><span>${esc(o.pn)}, ${esc(o.l)}</span>`; tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(innerWidth - r.width - 8, box.left + box.width / 2 - r.width / 2)) + "px";
  tip.style.top = (box.top - r.height - 8 > 0 ? box.top - r.height - 8 : box.bottom + 8) + "px";
}
function cursor(f, k) { $$(".f i.cur").forEach(x => x.classList.remove("cur")); tip.hidden = true; if (f && f.children[k]) f.children[k].classList.add("cur"); }
// nächstes Kästchen zu einem Punkt, damit auch ein ungenauer Fingertipp trifft
function naechstes(f, x, y) {
  let best = -1, bd = 1e9;
  [...f.children].forEach((c, k) => { const r = c.getBoundingClientRect(), d = (r.left + r.width / 2 - x) ** 2 + (r.top + r.height / 2 - y) ** 2; if (d < bd) { bd = d; best = k; } });
  return best;
}
const ohneNetz = () => {};   // ohne Daten bleiben die Seiten lesbar, die Links führen weiter
let ziel = null;
main.addEventListener("pointermove", async ev => {
  if (ev.pointerType !== "mouse") return;
  const i = ev.target.closest(".f i");
  if (i === ziel) return; ziel = i;
  if (!i) return cursor();
  const f = i.parentNode, k = [...f.children].indexOf(i), z = await eintrag(f).catch(ohneNetz);
  if (!z || ziel !== i || !z[k]) return;
  cursor(f, k); zeigeTip(z[k], i.getBoundingClientRect());
});
main.addEventListener("pointerleave", () => { ziel = null; cursor(); });
addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });
main.addEventListener("click", async ev => {
  const f = ev.target.closest(".f");
  if (f && f.children.length) {
    const k = naechstes(f, ev.clientX, ev.clientY), z = await eintrag(f).catch(ohneNetz);
    if (z) { f.dataset.pos = k; oeffne(z, k, f); } return;
  }
  // Listenzeile: Der Link führt auf die Seite der Zusage, ein einfacher Klick öffnet das Fenster
  const a = ev.target.closest("a[data-z]"); if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
  ev.preventDefault();
  const par = a.href.slice(ROOT.length).split("/")[0], l = a.closest("ul"), nachb = l ? $$("a[data-z]", l).filter(x => x.offsetParent) : [a];
  try {
    const pars = [...new Set(nachb.map(x => x.href.slice(ROOT.length).split("/")[0]))], M = new Map();
    for (const D of await Promise.all(pars.map(lade))) D.z.forEach(o => M.set(o.url, o));
    const z = nachb.map(x => M.get(x.href)); if (!M.get(a.href)) throw 0;
    oeffne(z, nachb.indexOf(a));
  } catch { location.href = a.href; }
});
main.addEventListener("keydown", async ev => {
  const f = ev.target; if (!f.classList?.contains("f")) return;
  const n = f.children.length, b = f.children[0]?.getBoundingClientRect().top;
  const pro = [...f.children].filter(c => c.getBoundingClientRect().top === b).length || 1;
  const s = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: pro, ArrowUp: -pro }[ev.key]; let k = +(f.dataset.pos ?? -1);
  if (s) { ev.preventDefault(); k = k < 0 ? 0 : Math.max(0, Math.min(n - 1, k + s)); f.dataset.pos = k; const z = await eintrag(f).catch(ohneNetz); cursor(f, k); if (z?.[k]) zeigeTip(z[k], f.children[k].getBoundingClientRect()); }
  else if (ev.key === "Enter" && k >= 0) { ev.preventDefault(); const z = await eintrag(f).catch(ohneNetz); if (z) oeffne(z, k, f); }
});
main.addEventListener("focusout", ev => { if (ev.target.classList?.contains("f")) cursor(); });

// ---------- Fenster mit Prüfmaßstab und Beleg
function oeffne(z, k, f) {
  const o = z[k]; if (!o) return; tip.hidden = true; if (f) cursor(f, k);
  let beleg = esc(o.a);   // amtliche Quelle: im Belegtext verlinken, wenn die Fundstelle dort steht, sonst darunter
  if (o.q && /^https?:/.test(o.q[0])) { const t = esc(o.q[1]), a = `<a href="${esc(o.q[0])}" rel="noopener">${t}</a>`, i = beleg.indexOf(t); beleg = i >= 0 && !/\w/.test(beleg[i + t.length] || "") ? beleg.slice(0, i) + a + beleg.slice(i + t.length) : `${beleg}<br>${a}`; }
  dlg.innerHTML = `<div class="dl"><div class="dh"><i class="${o.s}"></i><span>${esc(gross(o.l))}</span><button type="button" data-zu>Schließen</button></div>
  <h2 id="dlg-t">${esc(o.x)}</h2><p class="small">${esc(o.pn)}, ${esc(o.D.name)}. Kapitel „${esc(o.kap)}“${o.k ? ". Kernversprechen" : ""}</p>
  <dl><dt>Wann gilt sie als erfüllt?</dt><dd>${esc(o.m)}</dd><dt>Beleg</dt><dd>${beleg}</dd></dl>${o.b && o.s === "e" ? `<p class="small anm">Bestand heißt: Die Partei hat zugesagt, etwas beizubehalten. Das zählt als erfüllt, bis es gebrochen wird.</p>` : ""}${o.s === "n" ? `<p class="small anm">Darüber entscheidet allein eine andere Ebene. Die Zusage zählt trotzdem mit, bei den offenen.</p>` : ""}
  <div class="df"><a href="${esc(o.url)}">Seite der Zusage öffnen</a>${z.length > 1 ? `<span class="nav"><button type="button" data-s="-1">Vorige</button><button type="button" data-s="1">Nächste</button></span>` : ""}</div></div>`;
  $("[data-zu]", dlg).onclick = () => dlg.close();
  $$("[data-s]", dlg).forEach(b => b.onclick = () => { const s = b.dataset.s; oeffne(z, (k + +s + z.length) % z.length, f); $(`[data-s="${s}"]`, dlg).focus(); });
  dlg.scrollTop = 0; if (!dlg.open) dlg.showModal();
}
dlg.addEventListener("click", ev => { if (ev.target === dlg || ev.target.closest("a")?.pathname === location.pathname) dlg.close(); });
dlg.addEventListener("close", () => cursor());

// ---------- Liste mit Suche und Filtern (Alle Zusagen, Suche). Filter stehen in der Adresse und lassen sich verlinken
const listeEl = $("#liste");
if (listeEl) Promise.all(listeEl.dataset.par.split(" ").map(lade)).then(Ds => liste(listeEl, Ds)).catch(() => listeEl.classList.add("fehler"));
function liste(el, Ds) {
  const ueberall = Ds.length > 1, D = Ds[0], z = ueberall ? Ds.flatMap(d => d.z) : [...D.z].sort((a, b) => a.p - b.p), P = new URLSearchParams(location.search);
  const parteien = [...new Map(Ds.flatMap(d => d.parteien.map(p => [p[1], p[0]])))];   // [Kürzel in der Adresse, Name]
  const pkey = o => o.D.parteien[o.p][1], skey = Object.entries(SURL).find(x => x[1] === P.get("stand"));
  const leer = { q: "", partei: "", s: "", thema: "", kapitel: "", kern: false, parlament: "" };
  let F = { ...leer, q: P.get("q") || "", partei: P.get("partei") || "", s: skey ? skey[0] : "", thema: P.get("thema") || "", kapitel: P.get("kapitel") || "", kern: P.get("kern") === "1", parlament: P.get("parlament") || "" }, n = 50;
  if (!parteien.some(p => p[0] === F.partei)) F.partei = ""; if (!ueberall && !D.kapitel[F.kapitel]) F.kapitel = ""; if (!ueberall && !D.themen[F.thema]) F.thema = "";
  const opt = (v, t, a) => `<option value="${esc(v)}"${String(v) === a ? " selected" : ""}>${esc(t)}</option>`;
  const themen = ueberall ? [] : Object.entries(D.themen).sort((a, b) => a[1].localeCompare(b[1], "de"));
  const baue = () => {
    el.innerHTML = `<div class="find"><input type="search" aria-label="Zusagen durchsuchen" placeholder="Zum Beispiel Rente, Bahn, Schule" value="${esc(F.q)}">
    ${ueberall ? `<select data-f="parlament" aria-label="Parlament">${opt("", "Bund und Länder", "")}${Ds.map(d => opt(d.par, d.name, F.parlament)).join("")}</select>` : ""}
    ${themen.length ? `<select data-f="thema" aria-label="Thema">${opt("", "Alle Themen", "")}${themen.map(([t, x]) => opt(t, x, F.thema)).join("")}</select>` : ""}
    ${ueberall ? "" : `<select data-f="kapitel" aria-label="Kapitel">${opt("", "Alle Kapitel", "")}${D.parteien.map((p, i) => `<optgroup label="${esc(p[0])}">${[...new Set(z.filter(o => o.p === i).map(o => o.c))].map(c => opt(c, D.kapitel[c], F.kapitel)).join("")}</optgroup>`).join("")}</select>`}</div>
    <div class="fil" role="group" aria-label="Filter"></div><p class="hits" role="status"></p><div data-l></div>`;
    $("input", el).oninput = ev => { F.q = ev.target.value.trim(); n = 50; zeig(); };
    $$("select", el).forEach(s => s.onchange = () => { F[s.dataset.f] = s.value; n = 50; zeig(); });
    $(".fil", el).onclick = ev => { const b = ev.target.closest("[data-c]"); if (!b) return; const [a, v] = b.dataset.c.split(":"); if (a === "kern") F.kern = !F.kern; else F[a] = v; n = 50; zeig(); };
    zeig();
  };
  const passt = (o, ohne) => (!F.q || F.q.toLowerCase().split(/\s+/).every(w => `${o.x} ${o.kap} ${o.th} ${o.m} ${o.c} ${o.u.split("#")[1]}`.toLowerCase().includes(w))) && (!F.partei || pkey(o) === F.partei) && (ohne || !F.s || o.s === F.s)
    && (!F.thema || o.t === +F.thema) && (!F.kapitel || o.c === F.kapitel) && (!F.kern || o.k) && (!F.parlament || o.D.par === F.parlament);
  function zeig() {
    const chips = $(".fil", el), r = z.filter(o => passt(o)), os = z.filter(o => passt(o, true)), akt = chips.contains(document.activeElement) && document.activeElement.dataset.c;
    const c = (a, t, an, i = "") => `<button type="button" class="chip" data-c="${esc(a)}" aria-pressed="${an}">${i}${esc(t)}</button>`;
    chips.innerHTML = (parteien.length > 1 ? c("partei:", "Alle Parteien", !F.partei) + parteien.map(([k, t]) => c("partei:" + k, t, F.partei === k)).join("") + `<span class="br"></span>` : "")
      + c("s:", `Alle ${os.length}`, !F.s) + [...ORD].map(s => [s, os.filter(o => o.s === s).length]).filter(x => x[1] || F.s === x[0]).map(([s, k]) => c("s:" + s, `${ST[s]} ${k}`, F.s === s, `<i class="${s}"></i>`)).join("")
      + (z.some(o => o.k) ? c("kern:", "Nur Kernversprechen", F.kern) : "");
    if (akt) $$("button", chips).find(x => x.dataset.c === akt)?.focus();
    $(".hits", el).textContent = r.length === z.length ? `Alle ${z.length} Zusagen` : zus(r.length);
    const L = $("[data-l]", el);
    L.innerHTML = r.length ? `<ul class="list">${r.slice(0, n).map(o => `<li><a class="li" data-z href="${esc(o.url)}"><i class="${o.s}"></i><span><b>${esc(o.x)}</b><span class="wo">${esc(o.pn)}${ueberall ? ", " + esc(o.D.name) : ""}, ${esc(o.kap)}${o.k ? ", Kernversprechen" : ""}</span></span><span class="st">${esc(o.l)}</span></a></li>`).join("")}</ul>${r.length > n ? `<button type="button" class="btn" data-m>Weitere ${Math.min(50, r.length - n)} zeigen</button>` : ""}`
      : `<p class="empty">Keine Zusage passt zu dieser Auswahl. <button type="button" data-x>Filter zurücksetzen</button></p>`;
    $("[data-m]", L)?.addEventListener("click", () => { const a = n; n += 50; zeig(); $$(".li", L)[a]?.focus({ preventScroll: true }); });
    $("[data-x]", L)?.addEventListener("click", () => { F = { ...leer }; n = 50; baue(); $("input", el).focus(); });
    const u = new URLSearchParams(); for (const k of ["parlament", "partei", "thema", "kapitel", "q"]) if (F[k]) u.set(k, F[k]); if (F.s) u.set("stand", SURL[F.s]); if (F.kern) u.set("kern", "1");
    try { history.replaceState(null, "", location.pathname + (u.size ? "?" + u : "") + location.hash); } catch { }
  }
  baue(); if (ueberall && matchMedia("(pointer:fine)").matches) $("input", el).focus({ preventScroll: true });
}

// ---------- Überblick: nach Thema oder Kapitel ordnen, nur Kernversprechen zeigen
const tafel = $("#tafel");
if (tafel) {
  const nach = $$(".nach", tafel), hatK = "kern" in tafel.dataset; let o = location.hash === "#kapitel" || nach.length < 2 ? nach.at(-1).dataset.o : "thema", kern = false;
  const fil = document.createElement("div"); fil.className = "fil"; fil.setAttribute("role", "group"); fil.setAttribute("aria-label", "Ordnen und filtern");
  const chip = (a, t) => `<button type="button" class="chip" data-o="${a}">${t}</button>`;
  fil.innerHTML = (nach.length > 1 ? `<span class="lab">Ordnen nach</span>${chip("thema", "Thema")}${chip("kapitel", "Kapitel im Programm")}` : "") + (hatK ? chip("kern", "Nur Kernversprechen") : "");
  const zeig = () => {
    nach.forEach(s => { s.hidden = s.dataset.o !== o; if (!s.hidden) $("h2", s).after(fil); });
    $$("button", fil).forEach(b => b.setAttribute("aria-pressed", b.dataset.o === "kern" ? kern : b.dataset.o === o));
  };
  async function setzeKern() {
    const D = await lade(tafel.dataset.par);
    $$(".tr:not(.hd)", tafel).forEach(t => {
      let da = 0;
      $$(".cell", t).forEach(c => {
        const f = $(".f", c); if (!f) return; if (kern) f.dataset.k = 1; else delete f.dataset.k;
        const d = f.dataset, z = sortiert(D.z.filter(x => x.p === +d.p && (d.t === undefined || x.t === +d.t) && (d.c === undefined || x.c === d.c) && (!kern || x.k)));
        FELD.set(f, z); delete d.pos; da += z.length; f.innerHTML = z.map(x => `<i class="${x.s}"></i>`).join(""); f.hidden = !z.length;
        f.setAttribute("aria-label", f.getAttribute("aria-label").replace(/^(.*?): .*?\. /, (_, a) => `${a}: ${zaehltext(z)}. `));
        $(".small", c).textContent = z.length ? `${z.filter(x => x.s === "e").length} von ${z.length}` : "keine";
      });
      t.hidden = !da; const a = $(".tn", t), u = new URL(a.href); if (u.pathname.endsWith("zusagen.html")) { kern ? u.searchParams.set("kern", "1") : u.searchParams.delete("kern"); a.href = u; }
    });
  }
  fil.onclick = ev => { const b = ev.target.closest("[data-o]"); if (!b) return; if (b.dataset.o === "kern") { kern = !kern; setzeKern().catch(ohneNetz); } else o = b.dataset.o; zeig(); b.focus(); };
  if (fil.innerHTML) zeig();
}

// ---------- Verlauf: Monat wählen oder abspielen
const vl = $("#verlauf");
if (vl) lade(vl.dataset.par).then(D => {
  const N = D.monate.length, R = $("input", vl), O = $("output", vl), B = $(".btn", vl), S = $$(".two section", vl); let alt = N - 1, timer = null;
  // Was heute erfüllt ist, steht vorn, in der Folge des Inkrafttretens
  const ab = o => { const k = o.h.indexOf("e"); return k < 0 ? 999 : k; };
  const je = S.map(s => { const f = $(".f", s), z = D.z.filter(o => o.p === +f.dataset.p).sort((a, b) => ORD.indexOf(a.s) - ORD.indexOf(b.s) || ab(a) - ab(b)); FELD.set(f, z); return z; });
  const setz = k => {
    O.textContent = mon(D.monate[k]); R.setAttribute("aria-valuetext", mon(D.monate[k]));
    S.forEach((s, i) => {
      let e = 0; const c = $(".f", s).children;
      je[i].forEach((o, j) => { const st = k === N - 1 || o.s === "n" ? o.s : o.h[k]; if (o.h[k] === "e") e++; const cl = st + (k > alt && st === "e" && o.h[alt] !== "e" ? " neu" : ""); if (c[j].className !== cl) c[j].className = cl; });
      $(".num", s).textContent = pz(e, je[i].length) + " %"; $(".n2 .small", s).textContent = `${e} von ${je[i].length} Zusagen erfüllt`;
    });
    alt = k; $$(".chart", vl).forEach(c => { const x = N > 1 ? +c.dataset.l + k * (c.dataset.r - c.dataset.l) / (N - 1) : c.dataset.l, L = $(".cur", c); L.setAttribute("x1", x); L.setAttribute("x2", x); });
  };
  const halt = () => { clearInterval(timer); timer = null; B.textContent = "Abspielen"; };
  B.onclick = () => { if (timer) return halt(); if (+R.value === N - 1) { R.value = 0; setz(0); } B.textContent = "Anhalten"; timer = setInterval(() => { R.value = +R.value + 1; setz(+R.value); if (+R.value >= N - 1) halt(); }, 420); };
  R.oninput = () => { halt(); setz(+R.value); };
  $(".time", vl).hidden = N < 2; R.value = N - 1; setz(N - 1);
}).catch(ohneNetz);

// ---------- Neu: nach Parlament filtern, frühere Monate nachladen
const neu = $("#neu");
if (neu) {
  const M = $$(".monat", neu), fil = $(".fil", neu), mehr = $(".frueher", neu); let par = new URLSearchParams(location.search).get("parlament") || "", n = 4;
  if (!$$("button", fil).some(b => b.dataset.par === par)) par = "";
  const zeig = () => {
    let k = 0; const ziel = location.hash.slice(1);
    const mit = M.map(s => { let c = 0; $$("li", s).forEach(li => { li.hidden = !!par && !$("a", li).href.startsWith(`${ROOT}${par}/`); if (!li.hidden) c++; }); $(".sec .small", s).textContent = zus(c); return [s, c]; });
    const an = mit.filter(x => x[1]), zi = an.findIndex(x => x[0].id === ziel); if (zi >= n) n = zi + 1;
    mit.forEach(([s, c]) => { s.hidden = !c || k >= n; if (c) k++; }); mehr.hidden = an.length <= n; $("[data-leer]", neu).hidden = an.length > 0;
    $$("button", fil).forEach(b => b.setAttribute("aria-pressed", b.dataset.par === par));
  };
  fil.hidden = false; zeig(); if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  fil.onclick = ev => { const b = ev.target.closest("button"); if (!b) return; par = b.dataset.par; n = 4; try { history.replaceState(null, "", location.pathname + (par ? "?parlament=" + par : "")); } catch { } zeig(); };
  mehr.onclick = () => { const v = M.filter(s => !s.hidden).length; n += 4; zeig(); const s = M.filter(s => !s.hidden)[v]; $("a", s)?.focus({ preventScroll: true }); };
}

// ---------- Schätz mal
const box = $("#spiel");
if (box) { box.hidden = false; const io = new IntersectionObserver(e => { if (!e.some(x => x.isIntersecting)) return; io.disconnect(); lade(box.dataset.par).then(D => spiel(D.z)).catch(() => { box.hidden = true; }); }, { rootMargin: "800px" }); io.observe(box); }
function spiel(z) {
  // Bestandszusagen, Kurztitel und schon Beschlossenes eignen sich nicht als Frage; erfüllte und nicht erfüllte kommen gleich oft
  const q = z.filter(o => !o.b && o.s !== "n" && o.s !== "b" && o.x.split(" ").length >= 5), ja = q.filter(o => o.s === "e"), nein = q.filter(o => o.s !== "e"), punkte = [];
  const zug = a => a[Math.floor(Math.random() * a.length)];
  const kopf = () => `<div class="ph"><h2>Schätz mal</h2>${punkte.length ? `<span class="score">${punkte.slice(-10).map(p => `<i class="${p ? "e" : "x"}"></i>`).join("")}<span>${punkte.filter(Boolean).length} von ${punkte.length} richtig</span></span>` : ""}</div>`;
  const frage = fokus => {
    const o = zug(Math.random() < .5 && ja.length ? ja : nein);
    box.innerHTML = `${kopf()}<p class="pv">Die ${esc(o.pn)} hat im Wahlprogramm zugesagt:</p><p class="pq">${esc(o.x)}</p><div class="bt"><button class="btn" data-a="1" type="button">Schon erfüllt</button><button class="btn" data-a="0" type="button">Noch nicht erfüllt</button></div>`;
    $$("[data-a]", box).forEach(b => b.onclick = () => {
      const r = (b.dataset.a === "1") === (o.s === "e"); punkte.push(r);
      box.innerHTML = `${kopf()}<p class="pq">${esc(o.x)}</p><div class="ans"><i class="${o.s}"></i><b>${r ? "Richtig" : "Falsch geschätzt"}: ${esc(o.l)}</b><p>${esc(o.a)}</p></div><div class="bt"><button class="btn" type="button" data-w>Nächste Zusage</button><button class="btn" type="button" data-d>Prüfmaßstab ansehen</button></div>`;
      $("[data-w]", box).onclick = () => frage(true); $("[data-d]", box).onclick = () => oeffne([o], 0);
      $("[data-w]", box).focus({ preventScroll: true });
    });
    if (fokus) $("[data-a]", box).focus({ preventScroll: true });
  };
  frage();
}

// ---------- Einführung in fünf Schritten
const tour = $("#tour");
if (tour) {
  const S = $$(":scope > section", tour), nav = $(".schritt", tour), [zur, wei] = $$("button", nav), A = JSON.parse(tour.dataset.z), o = A[Math.floor(Math.random() * A.length)]; let k = 0;
  if (o) $$("[data-f]", tour).forEach(el => { const f = el.dataset.f; el.textContent = f === "l" ? gross(o.l) : o[f]; });
  const zeig = fokus => { S.forEach((s, i) => s.hidden = i !== k); $("span", nav).textContent = `Schritt ${k + 1} von ${S.length}`; zur.style.visibility = k ? "" : "hidden"; wei.style.visibility = k < S.length - 1 ? "" : "hidden"; if (fokus) { $("h2", S[k]).focus({ preventScroll: true }); tour.scrollIntoView(); } };
  nav.hidden = false; nav.onclick = ev => { const b = ev.target.closest("button"); if (b) { k = Math.max(0, Math.min(S.length - 1, k + +b.dataset.s)); zeig(true); } };
  const ra = $("[data-raten]", tour); if (o) { ra.hidden = false; ra.onclick = ev => { const b = ev.target.closest("button"); if (b) { $(".antwort", tour).innerHTML = `<b>${(b.dataset.a === "1") === (o.s === "e") ? "Richtig" : "Falsch geschätzt"}.</b> Stand: ${esc(o.l)}. Im nächsten Schritt siehst du, woran wir das festmachen.`; } }; }
  zeig();
}

// ---------- Zahlen zum Teilen: Text kopieren, Bild speichern
async function kopiere(text, feldEl) {
  try { await navigator.clipboard.writeText(text); return true; } catch { const t = feldEl || Object.assign(document.createElement("textarea"), { value: text }); if (!feldEl) document.body.append(t); t.select(); let ok = false; try { ok = document.execCommand("copy"); } catch { } if (!feldEl) t.remove(); return ok; }
}
$$(".teil").forEach(t => {
  const f = $("textarea", t), b = document.createElement("button"); b.type = "button"; b.className = "btn kl"; b.textContent = "Text kopieren"; f.after(b);
  b.onclick = async () => { b.textContent = await kopiere(f.value, f) ? "Kopiert" : "Bitte selbst markieren und kopieren"; setTimeout(() => { b.textContent = "Text kopieren"; }, 2500); };
});
const C = { ink: "#14171A", mut: "#57616A", line: "#DDE1E4", e: "#17795A", b: "#D9961A", b2: "#F4E0B8", g: "#C5392B", o: "#D9DEE1", n: "#7B858C" };
function kasten(x, l, t, g, s) {
  x.fillStyle = s === "b" ? C.b2 : s === "n" ? "#fff" : C[s]; x.fillRect(l, t, g, g);
  if (s === "b") { x.fillStyle = C.b; x.beginPath(); x.moveTo(l, t); x.lineTo(l + g, t); x.lineTo(l, t + g); x.fill(); }
  if (s === "g") { x.save(); x.beginPath(); x.rect(l, t, g, g); x.clip(); x.strokeStyle = "#fff"; x.lineWidth = g * .18; x.beginPath(); x.moveTo(l, t + g); x.lineTo(l + g, t); x.stroke(); x.restore(); }
  if (s === "n") { x.strokeStyle = C.n; x.lineWidth = Math.max(1, g / 9); x.strokeRect(l + .5, t + .5, g - 1, g - 1); }
}
function schrift(x, gr, gew, weite) { x.font = `${gew} ${gr}px Archivo, Arial, sans-serif`; if ("fontStretch" in x) x.fontStretch = weite || "normal"; }
function bild(d, w) {
  const c = document.createElement("canvas"), x = c.getContext("2d"), zwei = w.p.length > 1, B = 1080, H = 1080, R = 72; c.width = B; c.height = H;
  x.fillStyle = "#fff"; x.fillRect(0, 0, B, H); x.textBaseline = "alphabetic";
  [..."eeeo"].forEach((s, i) => kasten(x, R + i % 2 * 20, 64 + (i >> 1) * 20, 16, s)); x.fillStyle = C.ink; schrift(x, 36, 800, "expanded"); x.fillText("DeliverPolitics", R + 52, 95);
  x.fillStyle = C.mut; schrift(x, 28, 400); x.fillText(d.kopf, R, 158);
  const hoehe = (H - 200 - 150) / w.p.length; let y = 200;
  for (const i of w.p) {
    const p = d.p[i]; x.fillStyle = C.ink; x.fillRect(R, y, B - 2 * R, 3);
    schrift(x, zwei ? 40 : 52, 700); x.fillText(p.n, R, y + (zwei ? 56 : 74)); schrift(x, zwei ? 120 : 190, 800, "extra-condensed"); const t = `${p.r} %`; x.fillText(t, R - 4, y + (zwei ? 166 : 250)); const tw = x.measureText(t).width;
    x.fillStyle = C.mut; schrift(x, zwei ? 30 : 36, 400); x.fillText(`${p.k} von ${p.g} Zusagen erfüllt`, R + tw + 24, y + (zwei ? 162 : 245));
    const fy = y + (zwei ? 196 : 300), fh = hoehe - (zwei ? 196 : 300) - 30, fb = B - 2 * R; let g = 40; while (g > 5 && Math.ceil(p.g / Math.floor((fb + g * .2) / (g * 1.2))) * g * 1.2 > fh) g -= .5;
    const pro = Math.floor((fb + g * .2) / (g * 1.2)); [...p.s].forEach((s, k) => kasten(x, R + k % pro * g * 1.2, fy + Math.floor(k / pro) * g * 1.2, g, s)); y += hoehe;
  }
  x.fillStyle = C.line; x.fillRect(R, H - 138, B - 2 * R, 2); x.fillStyle = C.mut; schrift(x, 24, 400); x.fillText("Ein Kästchen ist eine Zusage. Erfüllt ist, was nach geltendem Recht gilt.", R, H - 96);
  x.fillStyle = C.ink; schrift(x, 26, 700); x.fillText(d.url, R, H - 56); return c;
}
$$(".karte").forEach(k => {
  const d = JSON.parse(k.dataset.d), fil = $(".fil", k), T = $(".ztext", k), m = $("[role=status]", k); let w = d.wahl[0];
  const zeig = () => { fil.innerHTML = d.wahl.map((x, i) => `<button type="button" class="chip" data-i="${i}" aria-pressed="${x === w}">${esc(x.n)}</button>`).join(""); T.textContent = w.t; $$(".row", k).forEach((r, i) => { r.hidden = !w.p.includes(i); }); };
  fil.hidden = d.wahl.length < 2; $(".bt", k).hidden = false; zeig();
  fil.onclick = ev => { const b = ev.target.closest("button"); if (b) { w = d.wahl[+b.dataset.i]; zeig(); $(`[data-i="${b.dataset.i}"]`, fil).focus(); } };
  $("[data-text]", k).onclick = async () => { m.textContent = await kopiere(w.t) ? "Text kopiert." : "Kopieren nicht möglich. Bitte den Text markieren und selbst kopieren."; };
  $("[data-bild]", k).onclick = async () => {
    try { await Promise.all([400, 700, 800].map(g => document.fonts.load(`${g} 40px Archivo`))); } catch { }
    bild(d, w).toBlob(b => { if (!b) { m.textContent = "Das Bild konnte nicht erzeugt werden."; return; } const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = w.f; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); m.textContent = "Bild gespeichert."; }, "image/png");
  };
});

// Regelwerk: Ein Link auf E5 klappt die Entscheidung auf
const klapp = () => { const d = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)))?.closest("details"); if (d) { d.open = true; d.scrollIntoView(); } };
addEventListener("hashchange", klapp); klapp();
})();
