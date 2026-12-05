// Gera /mapa/index.html (mapa visual do código) a partir do índice do CodeGraph.
// Página única, sem internet: a biblioteca vis-network vai embutida. Só nomes, tipos, linhas e assinaturas;
// nenhum código-fonte nem docstring entra no HTML.
const { DatabaseSync } = require('node:sqlite');
const fs = require('fs');

const DB = process.env.CODEGRAPH_DB || '/work/.codegraph/codegraph.db';
const SAIDA = process.env.MAPA_SAIDA || '/mapa/index.html';
const VIS = '/opt/mapa/node_modules/vis-network/standalone/umd/vis-network.min.js';

const db = new DatabaseSync(DB, { readOnly: true });

function area(p) {
  const parts = p.split('/');
  if (parts[0] === (process.env.CODEGRAPH_PASTA_SALAS || 'escritorio')) return 'Escritório · ' + (parts[1] || '');
  if (parts.length === 1) return 'Scripts da raiz';
  return parts[0];
}

const files = db.prepare("select path, language, node_count from files order by path").all();
const simbolos = db.prepare(
  "select id, kind, name, file_path, start_line, signature from nodes where kind not in ('file','import') order by file_path, start_line"
).all();
const ligacoesArquivo = db.prepare(`
  select a.file_path s, b.file_path t, e.kind k, count(*) n
  from edges e join nodes a on a.id = e.source join nodes b on b.id = e.target
  where a.file_path <> b.file_path and e.kind <> 'contains'
  group by 1, 2, 3`).all();
const ligacoesSimbolo = db.prepare(`
  select e.source s, e.target t, e.kind k
  from edges e join nodes a on a.id = e.source join nodes b on b.id = e.target
  where e.kind in ('calls','instantiates','extends') and a.kind <> 'file' and b.kind <> 'file'`).all();

// compacta: índice numérico por símbolo
const idx = new Map();
const S = simbolos.map((n, i) => { idx.set(n.id, i); return [n.kind, n.name, n.file_path, n.start_line, (n.signature || '').slice(0, 160)]; });
const L = [];
for (const e of ligacoesSimbolo) { const a = idx.get(e.s), b = idx.get(e.t); if (a !== undefined && b !== undefined && a !== b) L.push([a, b, e.k]); }

const pares = new Map();
for (const e of ligacoesArquivo) {
  const k = e.s + '\u0000' + e.t;
  const v = pares.get(k) || { s: e.s, t: e.t, n: 0, tipos: {} };
  v.n += e.n; v.tipos[e.k] = (v.tipos[e.k] || 0) + e.n; pares.set(k, v);
}

const dados = {
  gerado: new Date().toISOString(),
  arquivos: files.map(f => ({ p: f.path, l: f.language, n: f.node_count, a: area(f.path) })),
  ligacoes: [...pares.values()],
  S, L,
};

const vis = fs.readFileSync(VIS, 'utf8');
const html = `<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mapa do código · Jarvis Imobi</title>
<style>
  :root { --bg:#f7f6f2; --fg:#16150f; --mut:#6b6a63; --line:#dcdad2; --card:#fff; --acc:#1f5f8b; }
  * { box-sizing:border-box; }
  body { margin:0; font:14px/1.45 system-ui, "Segoe UI", sans-serif; background:var(--bg); color:var(--fg); display:grid; grid-template-columns: 1fr 380px; height:100vh; }
  header { grid-column:1 / -1; display:flex; gap:16px; align-items:center; padding:10px 16px; border-bottom:1px solid var(--line); background:var(--card); }
  header h1 { font-size:16px; margin:0; }
  header .mut { color:var(--mut); font-size:12px; }
  header input { margin-left:auto; width:320px; padding:7px 10px; border:1px solid var(--line); border-radius:6px; font:inherit; }
  #grafo { height: calc(100vh - 52px); }
  aside { height: calc(100vh - 52px); overflow:auto; border-left:1px solid var(--line); background:var(--card); padding:14px 16px; }
  aside h2 { font-size:15px; margin:4px 0 2px; word-break:break-all; }
  aside h3 { font-size:12px; text-transform:uppercase; letter-spacing:.04em; color:var(--mut); margin:16px 0 6px; }
  .tag { display:inline-block; font-size:11px; padding:1px 6px; border-radius:4px; background:#eceae3; color:#3b3a34; margin-right:4px; }
  ul { list-style:none; margin:0; padding:0; }
  li { padding:4px 0; border-bottom:1px solid #f0eee8; }
  li button { all:unset; cursor:pointer; color:var(--acc); }
  li button:hover { text-decoration:underline; }
  code { font:12px ui-monospace, Consolas, monospace; color:#3b3a34; word-break:break-all; }
  .legenda span { display:inline-flex; align-items:center; gap:4px; margin-right:10px; font-size:12px; }
  .legenda i { width:10px; height:10px; border-radius:50%; display:inline-block; }
  #resultados li { cursor:pointer; }
  code { white-space:pre-wrap; }
  @media (max-width: 820px) { body { grid-template-columns: 1fr; height:auto; } header { flex-wrap:wrap; } header input { width:100%; margin-left:0; } #grafo { height:60vh; } aside { height:auto; border-left:0; border-top:1px solid var(--line); } }
</style></head><body>
<header>
  <h1>Mapa do código</h1>
  <span class="mut" id="info"></span>
  <input id="busca" placeholder="Buscar função, classe ou arquivo…" autocomplete="off">
</header>
<div id="grafo"></div>
<aside id="painel"></aside>
<script>${vis}</script>
<script>
const D = ${JSON.stringify(dados).replace(/</g, String.fromCharCode(92) + 'u003c')};
const CORES = ['#1f5f8b','#c2410c','#15803d','#7c3aed','#db2777','#0e7490','#be123c','#4d7c0f','#6d28d9','#a16207','#0f766e','#9f1239'];
const areas = [...new Set(D.arquivos.map(f => f.a))];
const cor = a => CORES[areas.indexOf(a) % CORES.length];
const nome = p => p.split('/').pop();
const porArquivo = new Map();
D.S.forEach((s, i) => { (porArquivo.get(s[2]) || porArquivo.set(s[2], []).get(s[2])).push(i); });
const chama = new Map(), chamadoPor = new Map();
D.L.forEach(([a, b, k]) => { (chama.get(a) || chama.set(a, []).get(a)).push([b, k]); (chamadoPor.get(b) || chamadoPor.set(b, []).get(b)).push([a, k]); });

document.getElementById('info').textContent =
  D.arquivos.length + ' arquivos · ' + D.S.length + ' símbolos · ' + D.L.length + ' chamadas · atualizado ' +
  new Date(D.gerado).toLocaleString('pt-BR');

const nodes = new vis.DataSet(D.arquivos.map(f => ({
  id: f.p, label: nome(f.p), title: f.p + '\\n' + f.a + ' · ' + f.n + ' símbolos',
  value: Math.max(1, f.n), color: { background: cor(f.a), border: cor(f.a), highlight: { background: '#16150f', border: '#16150f' } },
  font: { color: '#16150f', size: 13 }, shape: 'dot', group: f.a,
})));
const edges = new vis.DataSet(D.ligacoes.map((e, i) => ({
  id: i, from: e.s, to: e.t, value: e.n, arrows: 'to',
  title: Object.entries(e.tipos).map(([k, n]) => n + ' ' + ({calls:'chamadas',imports:'imports',references:'referências',instantiates:'instâncias',extends:'herança'}[k] || k)).join(', '),
  color: { color: '#b9b6ab', highlight: '#16150f' },
})));
const rede = new vis.Network(document.getElementById('grafo'), { nodes, edges }, {
  nodes: { scaling: { min: 8, max: 34 } },
  edges: { scaling: { min: 1, max: 6 }, smooth: { type: 'continuous' } },
  physics: { solver: 'forceAtlas2Based', forceAtlas2Based: { gravitationalConstant: -60, springLength: 110 }, stabilization: { iterations: 300 } },
  interaction: { hover: true, tooltipDelay: 120 },
});
rede.once('stabilizationIterationsDone', () => rede.setOptions({ physics: false }));

const painel = document.getElementById('painel');
function esc(t) { return String(t).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function inicio() {
  painel.innerHTML = '<h2>Como usar</h2><p>Cada bolinha é um arquivo de código; o tamanho é a quantidade de funções e classes. ' +
    'As setas mostram quem chama ou importa quem. Clique num arquivo para ver o que tem dentro; clique numa função para ver quem ela chama e quem a chama.</p>' +
    '<h3>Áreas</h3><div class="legenda">' + areas.map(a => '<span><i style="background:' + cor(a) + '"></i>' + esc(a) + '</span>').join('') + '</div>' +
    '<h3>Arquivos com mais símbolos</h3><ul>' + [...D.arquivos].sort((a, b) => b.n - a.n).slice(0, 12)
      .map(f => '<li><button data-f="' + esc(f.p) + '">' + esc(nome(f.p)) + '</button> <span class="tag">' + f.n + '</span></li>').join('') + '</ul>';
}
function mostrarArquivo(p) {
  const f = D.arquivos.find(x => x.p === p); if (!f) return;
  rede.selectNodes([p]); rede.focus(p, { scale: 1.1, animation: true });
  const lig = D.ligacoes.filter(e => e.s === p || e.t === p);
  painel.innerHTML = '<span class="tag">' + esc(f.a) + '</span><span class="tag">' + esc(f.l) + '</span><h2>' + esc(nome(p)) + '</h2><code>' + esc(p) + '</code>' +
    '<h3>Funções e classes (' + (porArquivo.get(p) || []).length + ')</h3><ul>' + (porArquivo.get(p) || [])
      .map(i => '<li><span class="tag">' + esc(D.S[i][0]) + '</span><button data-s="' + i + '">' + esc(D.S[i][1]) + '</button> <span class="mut">linha ' + D.S[i][3] + '</span></li>').join('') + '</ul>' +
    '<h3>Ligações com outros arquivos</h3><ul>' + lig.map(e => {
      const outro = e.s === p ? e.t : e.s; return '<li>' + (e.s === p ? 'usa → ' : '← usado por ') + '<button data-f="' + esc(outro) + '">' + esc(nome(outro)) + '</button> <span class="tag">' + e.n + '</span></li>';
    }).join('') + '</ul>';
}
function mostrarSimbolo(i) {
  const s = D.S[i]; rede.selectNodes([s[2]]); rede.focus(s[2], { scale: 1.1, animation: true });
  const lista = arr => (arr || []).map(([j, k]) => '<li><span class="tag">' + esc(k === 'calls' ? 'chama' : k === 'instantiates' ? 'instancia' : 'herda') + '</span><button data-s="' + j + '">' + esc(D.S[j][1]) + '</button> <span class="mut">' + esc(nome(D.S[j][2])) + ':' + D.S[j][3] + '</span></li>').join('') || '<li class="mut">nenhuma</li>';
  painel.innerHTML = '<span class="tag">' + esc(s[0]) + '</span><h2>' + esc(s[1]) + '</h2><button data-f="' + esc(s[2]) + '" style="all:unset;cursor:pointer;color:var(--acc)">' + esc(s[2]) + '</button> <span class="mut">linha ' + s[3] + '</span>' +
    (s[4] ? '<h3>Assinatura</h3><code>' + esc(s[4]) + '</code>' : '') +
    '<h3>Chama</h3><ul>' + lista(chama.get(i)) + '</ul><h3>É chamado por</h3><ul>' + lista(chamadoPor.get(i)) + '</ul>';
}
painel.addEventListener('click', ev => { const b = ev.target.closest('button,li[data-s],li[data-f]'); if (!b) return;
  if (b.dataset.f) mostrarArquivo(b.dataset.f); else if (b.dataset.s) mostrarSimbolo(+b.dataset.s); });
rede.on('click', ev => { if (ev.nodes.length) mostrarArquivo(ev.nodes[0]); else inicio(); });
document.getElementById('busca').addEventListener('input', ev => {
  const q = ev.target.value.trim().toLowerCase(); if (q.length < 2) return inicio();
  const fs = D.arquivos.filter(f => f.p.toLowerCase().includes(q)).slice(0, 15);
  const ss = []; D.S.forEach((s, i) => { if (ss.length < 40 && s[1].toLowerCase().includes(q)) ss.push(i); });
  painel.innerHTML = '<h3>Arquivos</h3><ul id="resultados">' + (fs.map(f => '<li data-f="' + esc(f.p) + '"><button data-f="' + esc(f.p) + '">' + esc(nome(f.p)) + '</button> <span class="mut">' + esc(f.a) + '</span></li>').join('') || '<li class="mut">nenhum</li>') +
    '</ul><h3>Funções e classes</h3><ul>' + (ss.map(i => '<li><span class="tag">' + esc(D.S[i][0]) + '</span><button data-s="' + i + '">' + esc(D.S[i][1]) + '</button> <span class="mut">' + esc(nome(D.S[i][2])) + ':' + D.S[i][3] + '</span></li>').join('') || '<li class="mut">nenhuma</li>') + '</ul>';
});
inicio();
// Recarrega sozinho para mostrar a versão nova (índice e mapa são refeitos a cada 30 min).
// Confere a cada 5 min, mas só recarrega se a página estiver 2 min sem uso, para não atrapalhar quem está navegando.
let ultimoUso = Date.now();
['mousemove', 'keydown', 'wheel', 'click', 'touchstart'].forEach(e => addEventListener(e, () => { ultimoUso = Date.now(); }, { passive: true }));
setInterval(() => { if (Date.now() - ultimoUso > 120000) location.reload(); }, 300000);
</script></body></html>`;

fs.writeFileSync(SAIDA + '.tmp', html);
fs.renameSync(SAIDA + '.tmp', SAIDA);
console.log('[mapa] ' + SAIDA + ' · ' + files.length + ' arquivos, ' + S.length + ' símbolos, ' + L.length + ' chamadas');
