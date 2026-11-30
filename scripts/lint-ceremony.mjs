import fs from 'fs'; import path from 'path';
/* lint:ceremony — the quarantine gate. Ceremony (orbs, iridescence, Spline, gem hues, reward copy)
   belongs on ceremony surfaces only; if it appears in the feed it is a leak, not a style choice.
   Allowlist below is the full set of surfaces that own ceremony. Bare `gem` is an affordance name
   (peak-bar glyph, gem FAB, goal-bar variant), so only gem *ceremony* tokens are matched. */
const ROOTS=['src'], EXT=/\.(css|js|mjs|html)$/, SKIP=new Set(['node_modules','dist','build','coverage','__pycache__']);
const ALLOW=[
 ['src/components/GemReward/','gem renderer — cut, facet, optics, gem3d'],
 ['src/components/IllusionCube/','Spline-ported illusion cube — spline/prism/facet vocabulary'],
 ['src/components/IntelCube/','iridescent intel cube — iridescence material + gem contact pool'],
 ['src/components/GlassDeck/','glass-deck visualization — shares the gem studio, may grow ceremony'],
 ['src/ds/','DS gallery — the Gems panel and gem labs are specimen surfaces'],
 ['src/pitch/','pitch hero — the unboxed gem is that page\'s one sanctioned ceremony'],
 ['src/glass/slices-spec.js','glass slice material — hue-rotate is lens tint, not a gem hue'],
 ['src/patterns/OppsHome/reward-sheet.js','the reward sheet — sanctioned ceremony inside the feed'],
 ['src/patterns/OppsHome/reward-sheet.css','the reward sheet\'s ceremony classes and timing'],
];
const RULES=[
 ['gem-surface',/\bgem-(?:reward|stage|panel|screen|cut|tint|rig|scene|shader|sprite|caustic|bloom|env|facets|bare|drag|occlusion|optics|fallback|resize|textures|mesh|appearance|grip|perf)\b|\bdata-gem\b|GEM3D|\bis-gem-in\b/],
 ['gem-hue',/gem-reward--(?:sapphire|emerald|ruby|amethyst|topaz)|\bdata-gem="(?:sapphire|emerald|ruby|amethyst|topaz)"/],
 ['spline',/\bsplines?\b/],['iridescent',/iridescen/],['prism',/\bprism/],['facet',/\bfacets?\b/],
 ['sparkle',/\bsparkles?\b/],['hue-rotate',/hue-rotate/],['orb',/\borbs?\b/],
 ['ceremony copy',/Rock Solid|data in here don'?t lie/],
];
function walk(d,out){for(const e of fs.readdirSync(d,{withFileTypes:true})){const p=path.join(d,e.name);if(e.isDirectory()){if(!SKIP.has(e.name)&&!e.name.startsWith('.'))walk(p,out)}else if(!e.name.startsWith('.'))out.push(p)}return out}
let files=[]; for(const r of ROOTS){ try{ files=files.concat(walk(path.resolve(r),[])) }catch{} }
files=files.map(p=>path.relative(process.cwd(),p)).filter(f=>EXT.test(f)).sort();
if(!files.length){ console.error(`✗ lint:ceremony — 0 files enumerated in ${process.cwd()} — a lint that scans nothing is not a pass`); process.exit(2); }
let viol=[], byFile=new Map(), scanned=0, absorbed=0, absorbedFiles=0;
for(const f of files){
  let txt=''; try{txt=fs.readFileSync(f,'utf8')}catch{continue}
  const found=[];
  txt.split('\n').forEach((ln,i)=>{ for(const [term,rx] of RULES){ const m=ln.match(rx); if(m) found.push(`${i+1} [${term}] "${m[0]}"`) } });
  const owner=ALLOW.find(([p])=>f===p||f.startsWith(p));
  if(owner){ if(found.length){ absorbed+=found.length; absorbedFiles++ } continue }
  scanned++;
  if(found.length) byFile.set(f,found);
}
for(const [f,found] of byFile) viol.push(`${f}  ${found.join(' · ')}`);
const allowLine=()=>{ console.log(` allowlist (${ALLOW.length} entries · ${absorbed} hits in ${absorbedFiles} files absorbed):`); ALLOW.forEach(([p,why])=>console.log(`  · ${p} — ${why}`)) };
if(viol.length){ console.error(`✗ lint:ceremony — ${viol.length} file(s) carry ceremony vocabulary outside the allowlist`); viol.forEach(v=>console.error(' '+v)); allowLine(); process.exit(1); }
console.log(`✓ lint:ceremony — 0 ceremony leaks (${scanned} files scanned · ${absorbed} hits absorbed by ${ALLOW.length} allowlist entries)`);
allowLine();
