// Comprueba el motor de index.html con los resultados de los apuntes del tema 4.  Uso: node pruebas.js
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const a = html.indexOf('/* ===== MOTOR'), b = html.indexOf('/* ===== FIN DEL MOTOR');
const { simular, porDefecto, EJEMPLOS } = new Function(html.slice(a, b) + ';return { simular, porDefecto, EJEMPLOS }')();
const procs = id => EJEMPLOS.find(e => e.id === id).p.map(([nom, lle, raf, prio, cola]) => ({ nom, lle, raf, prio, cola }));
const casos = [
  ['convoy', 'fcfs', 17, [0, 24, 27]],
  ['clase', 'sjf', 4, [0, 6, 3, 7]],
  ['clase', 'srtf', 3, [9, 1, 0, 2]],
  ['prio', 'prio', 8.2, [6, 0, 16, 18, 1]],
  ['rr', 'rr', 11, [14, 4, 15]],
];
let mal = 0;
for (const [ej, alg, media, esperas] of casos) {
  const r = simular(procs(ej), alg, porDefecto());
  const ok = Math.abs(r.esp - media) < 1e-9 && r.res.every((x, i) => x.esp === esperas[i]);
  console.log(ok ? 'bien' : 'MAL ', alg, ej, 'espera media', r.esp); if (!ok) mal++;
}
process.exit(mal ? 1 : 0);
