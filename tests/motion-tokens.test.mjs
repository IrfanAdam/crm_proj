/* ADAM/TOOL — tests/motion-tokens.test.mjs · motion gate [plan:2026-09-23_002500-design-system-consolidation.md#phase-5] */
// Baseline 2026-11-30: motion was UNGATED — 0 asserts on durations, 0 on prefers-reduced-motion,
// 0 on motion-token definitions. Measured at write time: 140 src sheets · 53 declare motion ·
// 45 raw time literals (12 in components/patterns, 33 in lab/spec) · 36/53 carry a reduced-motion
// guard (6 components/patterns do not) · 12 distinct --motion-*/--transition-* tokens referenced,
// 12/12 defined. Detectors: durations · guard · tokens. EXEMPT = non-component/pattern sheets
// (ds/pitch/glass/motion/workspace labs), printed with a file count, never a pass-hiding allowlist.
import{readFileSync as rf,readdirSync as rl}from'node:fs';
import{join,dirname}from'node:path';import{fileURLToPath}from'node:url';
const root=join(dirname(fileURLToPath(import.meta.url)),'..');
const R=p=>{try{return rf(join(root,p),'utf8')}catch{return''}};
const T=R('design-system/tokens.css');
const walk=(d,out=[])=>{for(const e of rl(join(root,d),{withFileTypes:true})){if(e.name==='node_modules'||e.name==='dist')continue;const p=d+'/'+e.name;e.isDirectory()?walk(p,out):out.push(p);}return out;};
const CSS=walk('src').filter(f=>f.endsWith('.css')).sort();
let F=[],pass=0,total=0;
const det=(n,ok,base,msg)=>{total++;ok?pass++:F.push(`${n}: ${msg}`);console.log(`${ok?'✓':'✗'} ${n} — ${base}`);};
const CORE=/^src\/(?:components|patterns)\//;          // fails here; everything else is lab/spec
const ALLOW=[];                                        // explicit guard allowlist — empty by policy
const DECL=/(?:^|[;{}])\s*(transition(?:-duration|-delay)?|animation(?:-duration|-delay)?)\s*:\s*([^;{}]*)/g;
const TIME=/(?<![\w-])(\d*\.?\d+)(ms|s)\b/g;
const strip=v=>v.replace(/var\(--[a-z0-9-]+(?:,[^()]*)?\)/g,'');

// — durations: every time literal is a token, or zero (declarations found mid-line too) —
const raw=[],declFiles=[];
for(const f of CSS){
  const txt=R(f);let m,cur=0,line=1;
  DECL.lastIndex=0;
  while((m=DECL.exec(txt))){
    const at=m.index+m[0].indexOf(m[1]);
    for(let i=cur;i<at;i++)if(txt[i]==='\n')line++;
    cur=at;
    if(!declFiles.includes(f))declFiles.push(f);
    for(const t of strip(m[2]).matchAll(TIME)){
      const [,n,u]=t;if(Number(n)===0)continue;
      raw.push(`${f}:${line} ${n}${u} — ${`${m[1]}:${m[2]}`.replace(/\s+/g,' ').slice(0,60)}`);
    }
  }
}
const coreRaw=raw.filter(r=>CORE.test(r)),exRaw=raw.filter(r=>!CORE.test(r));
det('durations',!coreRaw.length,`${CSS.length} sheets · ${declFiles.length} declare motion · ${raw.length} raw ${raw.length?`(core ${coreRaw.length} · EXEMPT ${new Set(exRaw.map(r=>r.split(':')[0])).size} files)`:'· none'}`,`raw duration — ${coreRaw.slice(0,6).join(' | ')}`);

// — guard: every sheet that animates honours prefers-reduced-motion —
const unguarded=declFiles.filter(f=>!R(f).includes('prefers-reduced-motion')&&!ALLOW.includes(f));
const coreUng=unguarded.filter(f=>CORE.test(f)),exUng=unguarded.filter(f=>!CORE.test(f));
det('guard',!coreUng.length,`${declFiles.length-unguarded.length}/${declFiles.length} guarded · EXEMPT ${exUng.length} · allow ${ALLOW.length}`,`no @media (prefers-reduced-motion) — ${coreUng.join(', ')}`);

// — tokens: every motion var() resolves in tokens.css —
const refs=new Set();
for(const f of [...CSS,...walk('design-system').filter(f=>f.endsWith('.css')&&f!=='design-system/tokens.css'),...walk('src').filter(f=>/\.(?:js|mjs|html)$/.test(f))])
  for(const m of R(f).matchAll(/var\(--((?:motion|transition)-[a-z0-9-]+)/g))refs.add(m[1]);
const gone=[...refs].filter(t=>!new RegExp(`--${t}\\s*:`).test(T));
det('tokens',refs.size>0&&!gone.length,`${refs.size-gone.length}/${refs.size} distinct motion tokens defined in tokens.css`,`undefined — ${gone.join(', ')}`);

if(raw.length)console.log(`· EXEMPT raw durations (${exRaw.length} occurrences in ${new Set(exRaw.map(r=>r.split(':')[0])).size} lab/spec sheets): ${[...new Set(exRaw.map(r=>r.split(' ')[0]))].join(', ')}`);
if(exUng.length)console.log(`· EXEMPT unguarded sheets (${exUng.length}): ${exUng.join(', ')}`);

// — verdict —
const sum=`motion-tokens ${pass}/${total} detectors — sheets=${CSS.length} motion=${declFiles.length} raw=${raw.length} guarded=${declFiles.length-unguarded.length}/${declFiles.length} tokens=${refs.size-gone.length}/${refs.size}`;
if(pass===total){console.log(`✓ ${sum}`);process.exit(0);}
console.error(`✗ ${sum}`);F.forEach(f=>console.error(`   - ${f}`));process.exit(1);
