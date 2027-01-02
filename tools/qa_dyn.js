// DeliverPolitics – Browserprüfung der erzeugten Website: node tools/qa_dyn.js <site-ordner>  (braucht Node.js und Playwright)
// Öffnet jede Seite über einen lokalen Webserver (das Skript lädt Daten, das geht nicht über file://), vier Seiten gleichzeitig.
// Prüft: seitliches Scrollen bei 375 px, Konsolenfehler, Farbkontrast (WCAG AA), Tastaturfokus.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), http = require('http');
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
const TYP = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon' };
const server = http.createServer((q, r) => fs.readFile(path.join(OUT, decodeURIComponent(q.url.split('?')[0])), (e, d) => { r.writeHead(e ? 404 : 200, { 'content-type': TYP[path.extname(q.url.split('?')[0])] || 'application/octet-stream' }); r.end(e ? '' : d); }));
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const BASIS = `http://127.0.0.1:${server.address().port}/`, b = await chromium.launch();
  const errs = [], overflow = [], contrast = {}, fremd = new Set(), rest = [...pages];
  const neu = async (width, height) => { const p = await b.newPage({ viewport: { width, height } });
    p.on('console', m => { if (m.type() === 'error') errs.push(p.url().replace(BASIS, '') + ': ' + m.text()); }); p.on('pageerror', e => errs.push(p.url().replace(BASIS, '') + ': ' + e));
    p.on('request', q => { if (!q.url().startsWith(BASIS) && !q.url().startsWith('data:')) fremd.add(q.url()); }); return p; };
  await Promise.all([1, 2, 3, 4].map(async () => {
    const desk = await neu(1280, 900), mob = await neu(375, 800);
    for (let p; (p = rest.shift());) {
      const rel = path.relative(OUT, p).replace(/\\/g, '/'), url = BASIS + rel;
      await desk.goto(url); if (/(zusagen|suche)\.html$/.test(rel)) await desk.waitForSelector('#liste .hits');
      for (const c of await desk.evaluate(contrastJS)) (contrast[c] = contrast[c] || []).push(rel);
      await mob.goto(url); if (/(zusagen|suche)\.html$/.test(rel)) await mob.waitForSelector('#liste .hits');
      const w = await mob.evaluate(() => document.documentElement.scrollWidth);
      if (w > 376) overflow.push(`${rel}: ${w}px`);
    }
  }));
  const desk = await neu(1280, 900);
  await desk.goto(BASIS + 'index.html');
  const foc = [];
  for (let i = 0; i < 6; i++) { await desk.keyboard.press('Tab'); foc.push(await desk.evaluate(() => { const a = document.activeElement, cs = getComputedStyle(a); return `${a.tagName} outline=${cs.outlineStyle}/${cs.outlineWidth}`; })); }
  console.log('Seiten geprüft:', pages.length);
  console.log('Überlauf mobil:', overflow.length ? overflow : 'keiner');
  console.log('Konsolenfehler:', errs.length ? [...new Set(errs)].slice(0,10) : 'keine');
  const ck = Object.keys(contrast); console.log('Kontrastprobleme:', ck.length ? '' : 'keine');
  for (const k of ck) console.log('  ', k, '→', contrast[k].length, 'Seiten, z. B.', contrast[k][0]);
  console.log('Fokusfolge (Tab):'); foc.forEach(f => console.log('  ', f));
  console.log('Anfragen an fremde Server:', fremd.size ? [...fremd] : 'keine');
  await b.close(); server.close();
})();
