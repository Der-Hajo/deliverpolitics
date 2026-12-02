// DeliverPolitics – Browserprüfung der erzeugten Website: node tools/qa_dyn.js <site-ordner>  (braucht Node.js und Playwright)
// Prüft: seitliches Scrollen bei 375 px, Konsolenfehler, Farbkontrast (WCAG AA), Tastaturfokus.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const OUT = process.argv[2];
const pages = [];
(function walk(d){ for (const f of fs.readdirSync(d)) { const p = path.join(d,f); if (fs.statSync(p).isDirectory()) walk(p); else if (f.endsWith('.html') && !fs.readFileSync(p, 'utf8').includes('http-equiv="refresh"')) pages.push(p); } })(OUT);
const contrastJS = () => {
  const lum = c => { const [r,g,b] = c.map(v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4); }); return 0.2126*r+0.7152*g+0.0722*b; };
  const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map(x=>parseFloat(x)); return {c:p.slice(0,3), a: p.length>3? p[3]:1}; };
  const bgOf = el => { while (el) { const b = parse(getComputedStyle(el).backgroundColor); if (b && b.a > 0.5) return b.c; el = el.parentElement; } return [255,255,255]; };
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode; if (!t.textContent.trim()) continue;
    const el = t.parentElement; if (seen.has(el)) continue; seen.add(el);
    const cs = getComputedStyle(el); if (cs.visibility==='hidden' || cs.display==='none' || el.closest('svg')) continue;
    const r = el.getBoundingClientRect(); if (!r.width) continue;
    const fg = parse(cs.color); if (!fg) continue; const bg = bgOf(el);
    const L1 = lum(fg.c), L2 = lum(bg); const ratio = (Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05);
    const size = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight) >= 700;
    const need = (size >= 24 || (size >= 18.66 && bold)) ? 3 : 4.5;
    if (ratio < need) out.push(`${ratio.toFixed(2)} < ${need}: "${t.textContent.trim().slice(0,40)}" (${cs.color} auf rgb(${bg}))`);
  }
  return out;
};
(async () => {
  const b = await chromium.launch();
  const desk = await b.newPage({ viewport: { width: 1280, height: 900 } });
  const mob = await b.newPage({ viewport: { width: 375, height: 800 } });
  const errs = []; desk.on('console', m => { if (m.type()==='error') errs.push(m.text()); }); desk.on('pageerror', e => errs.push(String(e)));
  const overflow = [], contrast = {};
  for (const p of pages) {
    const url = 'file://' + p, rel = path.relative(OUT, p);
    await desk.goto(url);
    for (const c of await desk.evaluate(contrastJS)) (contrast[c] = contrast[c] || []).push(rel);
    await mob.goto(url);
    const w = await mob.evaluate(() => document.documentElement.scrollWidth);
    if (w > 376) overflow.push(`${rel}: ${w}px`);
  }
  await desk.goto('file://' + path.join(OUT, 'index.html'));
  const foc = [];
  for (let i = 0; i < 6; i++) { await desk.keyboard.press('Tab'); foc.push(await desk.evaluate(() => { const a = document.activeElement, cs = getComputedStyle(a); return `${a.tagName} outline=${cs.outlineStyle}/${cs.outlineWidth}`; })); }
  console.log('Seiten geprüft:', pages.length);
  console.log('Überlauf mobil:', overflow.length ? overflow : 'keiner');
  console.log('Konsolenfehler:', errs.length ? [...new Set(errs)].slice(0,10) : 'keine');
  const ck = Object.keys(contrast); console.log('Kontrastprobleme:', ck.length ? '' : 'keine');
  for (const k of ck) console.log('  ', k, '→', contrast[k].length, 'Seiten, z. B.', contrast[k][0]);
  console.log('Fokusfolge (Tab):'); foc.forEach(f => console.log('  ', f));
  await b.close();
})();
