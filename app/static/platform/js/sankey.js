// Small Sankey layout in plain JavaScript (no library). Columns come from the longest path from a source;
// back-edges (cycles) are ignored for layering only. Node height is proportional to max(inflow, outflow).
export function layoutSankey(nodes, links, { width, height, nodeWidth = 14, pad = 14, extraCol = false }) {
  const N = nodes.map((n, i) => ({ ...n, index: i, in: [], out: [], depth: 0 }));
  const L = links.map((l, i) => ({ ...l, index: i, s: N[l.source], t: N[l.target] }));
  L.forEach(l => { l.s.out.push(l); l.t.in.push(l); });
  // longest-path depth with a DFS that skips back-edges
  const state = new Array(N.length).fill(0), back = new Set();
  const order = [];
  function dfs(n) {
    state[n.index] = 1;
    for (const l of n.out) {
      if (state[l.t.index] === 1) { back.add(l.index); continue; }
      if (state[l.t.index] === 0) dfs(l.t);
    }
    state[n.index] = 2; order.push(n);
  }
  N.filter(n => !n.in.length).forEach(n => { if (!state[n.index]) dfs(n); });
  N.forEach(n => { if (!state[n.index]) dfs(n); });
  order.reverse().forEach(n => n.out.forEach(l => { if (!back.has(l.index)) l.t.depth = Math.max(l.t.depth, n.depth + 1); }));
  const cols = Math.max(0, ...N.map(n => n.depth)) + 1 + (extraCol ? 1 : 0);
  N.forEach(n => {
    const vin = n.in.reduce((a, l) => a + l.value, 0), vout = n.out.reduce((a, l) => a + l.value, 0);
    n.value = Math.max(vin, vout);
  });
  const byCol = Array.from({ length: cols }, () => []);
  N.forEach(n => byCol[n.depth].push(n));
  const ky = Math.min(...byCol.filter(c => c.length).map(c => (height - pad * (c.length - 1)) / (c.reduce((a, n) => a + n.value, 0) || 1)));
  const dx = cols > 1 ? (width - nodeWidth) / (cols - 1) : 0;
  byCol.forEach(c => {
    c.sort((a, b) => b.value - a.value);
    let y = 0;
    c.forEach(n => { n.x0 = n.depth * dx; n.x1 = n.x0 + nodeWidth; n.y0 = y; n.h = Math.max(2, n.value * ky); n.y1 = y + n.h; y = n.y1 + pad; });
  });
  N.forEach(n => {
    let so = 0, ti = 0;
    n.out.sort((a, b) => a.t.y0 - b.t.y0).forEach(l => { l.w = Math.max(1, l.value * ky); l.sy = n.y0 + so + l.w / 2; so += l.w; });
    n.in.sort((a, b) => a.s.y0 - b.s.y0).forEach(l => { l.ty = n.y0 + ti + (l.w || Math.max(1, l.value * ky)) / 2; ti += l.w || 0; });
  });
  L.forEach(l => {
    const x0 = l.s.x1, x1 = l.t.x0;
    if (x1 > x0) { const xm = (x0 + x1) / 2; l.d = `M${x0},${l.sy}C${xm},${l.sy} ${xm},${l.ty} ${x1},${l.ty}`; }
    else {   // back-edge or same column: loop below
      const yb = Math.max(l.s.y1, l.t.y1) + 30;
      l.d = `M${x0},${l.sy}C${x0 + 60},${l.sy} ${x0 + 60},${yb} ${(x0 + x1) / 2},${yb}S${x1 - 60},${l.ty} ${x1},${l.ty}`;
    }
  });
  return { nodes: N, links: L, cols, dx, height: Math.max(height, ...N.map(n => n.y1 + 40)) };
}
