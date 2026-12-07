// src/patterns/OppsHome/crew-road-graph.js — OSM footpath/service-road graph for crew motion.
// Mirrors safepipe's road-graph.js: the same OSM fetcher (Overpass → sangachal-vectors.json)
// already supplies footpath/service roads; this module reuses it for both crew→asset
// shuttles and idle crew↔crew wander, clamped to the asset supply area bounds.

export const ROUTABLE_LAYERS = Object.freeze(['footpath', 'service']);
// In this prototype the OSM layers arrive as LD tiles; the fetcher is wired
// in live-map.js (Esri tiles + OSM vectors). Routing stays off the diagonal
// and is hard-clamped to the asset hull so dots never leave the supply area.

export function assetSupplyBounds(assets) {
  if (!assets?.length) return null;
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (const a of assets) { minX = Math.min(minX, a.x ?? a.lon); maxX = Math.max(maxX, a.x ?? a.lon); minY = Math.min(minY, a.y ?? a.lat); maxY = Math.max(maxY, a.y ?? a.lat); }
  const pad = 0.01;
  return { minX: minX - pad, maxX: maxX + pad, minY: minY - pad, maxY: maxY + pad };
}
export function isInsideAssetBounds(p, bounds) {
  if (!bounds) return true;
  const x = p.x ?? p.lon, y = p.y ?? p.lat;
  return x >= bounds.minX && x <= bounds.maxX && y >= bounds.minY && y <= bounds.maxY;
}
// Crew-asset lines already snap to footpath/service via this graph; idle
// crew-crew wander now reuses the same graph + bounds clamp instead of a
// free-field diagonal.
export function wanderOnRoads(graph, from, bounds, rng = Math.random) {
  if (!graph?.nodes?.length) return from;
  const cands = graph.nodes.filter((n) => isInsideAssetBounds(n, bounds));
  if (!cands.length) return from;
  return cands[Math.floor(rng() * cands.length)];
}
