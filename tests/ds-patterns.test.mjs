/* ADAM/TOOL — tests/ds-patterns.test.mjs · gate [plan:2026-09-23_002500-design-system-consolidation.md#phase-5] */
// Baseline 2026-11-30: patterns.md was 12 lines of prose — 0/6 dirs in a table, 0/6 with
// when-vs-else, 0 compositions, no intake line; OppsHome had no README at all.
// Detectors: coverage · citations · fields · composition · intake · recipe · tokens · budget.
import{readFileSync as rf,existsSync as ex,readdirSync as rl,statSync as st}from'node:fs';
import{join,dirname,basename}from'node:path';import{fileURLToPath}from'node:url';
const root=join(dirname(fileURLToPath(import.meta.url)),'..');
const R=p=>{try{return rf(join(root,p),'utf8')}catch{return''}};
const LIB='prototype/gallery/patterns.md',RD='src/patterns/OppsHome/README.md',TOK='design-system/tokens.css';
const P=R(LIB),H=R(RD),T=R(TOK);
const INTAKE='"here\'s a rough X sample, add it to the system" → Intake (layer ID) → reverse-engineer tokens → §3 spec → flag deviations.';
let F=[],pass=0,total=0;
const det=(n,ok,base,msg)=>{total++;ok?pass++:F.push(`${n}: ${msg}`);console.log(`${ok?'✓':'✗'} ${n} — ${base}`);};
const dirs=rl(join(root,'src/patterns')).filter(d=>st(join(root,'src/patterns',d)).isDirectory()).sort();

// — coverage: every pattern directory has a table row —
const rows=dirs.filter(d=>P.includes('`src/patterns/'+d+'/`'));
det('coverage',rows.length===dirs.length,`${rows.length}/${dirs.length} dirs in the table`,`${dirs.filter(d=>!rows.includes(d)).join(', ')} has no directory row`);

// — citations: every path named in either doc resolves on disk —
const idx=new Map();const walk=d=>{for(const e of rl(join(root,d),{withFileTypes:true})){if(e.name==='node_modules'||e.name==='dist')continue;const p=d+'/'+e.name;e.isDirectory()?walk(p):(idx.has(e.name)||idx.set(e.name,p));}};
['src','tests','design-system','prototype'].forEach(walk);
const CITE=/^(?:src|design-system|prototype|tests|docs)\//;
const cand=doc=>[...new Set([...doc.matchAll(/`([^`\n]+)`/g)].map(m=>m[1].replace(/:\d+(?:-\d+)?$/,''))
  .filter(t=>!/[<*]/.test(t)&&!t.startsWith('.')&&(CITE.test(t)||/^[\w.-]+\.(?:js|css|html|mjs|md)$/.test(t))))];
const res=t=>[t,`src/${t}`,`src/patterns/OppsHome/${t}`,`src/patterns/${t}`,`src/components/${t}`].find(p=>ex(join(root,p)))||(idx.has(basename(t))?idx.get(basename(t)):null);
const cl=[...cand(P),...cand(H)],bad=cl.filter(t=>!res(t));
det('citations',!bad.length,`${cl.length-bad.length}/${cl.length} named paths exist`,`no such file — ${bad.slice(0,4).join(', ')}`);

// — fields: each pattern states combines + layout + when/else —
const sec=n=>{const s=P.split(new RegExp('^## '+n+'\\s*$','m'))[1];return s?s.split(/^## /m)[0].split(/^## /m)[0]:''};
const miss=dirs.filter(d=>{const s=P.split(/^## /m).find(b=>b.startsWith(d+'\n'));return !s||!['**Combines:**','**Layout:**','**When:**','**Else:**'].every(k=>s.includes(k));});
det('fields',!miss.length,`${dirs.length-miss.length}/${dirs.length} patterns state combines/layout/when/else`,`missing field — ${miss.join(', ')}`);

// — composition: the ordered ActivityStrip + EmptyState recipe —
const comp=(P.split(/^## /m).find(b=>b.startsWith('Composition'))||'');
const steps=(comp.match(/^\d+\. /gm)||[]).length,hits=['activityStripHTML','emptyStateHTML','role="img"'].filter(k=>comp.includes(k));
det('composition',steps>=6&&hits.length===3,`${steps} ordered steps · ${hits.length}/3 anchors`,`need ≥6 numbered steps naming both HTML builders + the img role`);

// — intake: the verbatim line —
det('intake',P.includes(INTAKE),P.includes(INTAKE)?'verbatim line present':'line absent','intake line missing or reworded');

// — recipe: header citation + 7 steps, each naming a file —
const hdr=/Recipe:\s*Operate/.test(H),seven=/7 steps/.test(H),plan=/\[plan:2026-09-23_002500-design-system-consolidation\.md#phase-5\]/.test(H);
const st7=[...H.matchAll(/^### (\d) — /gm)].map(m=>Number(m[1]));
const stepFiles=st7.every((_,i)=>{const body=H.split(/^### \d+ — /m)[i+1]||'';return /\.(?:js|css)\b/.test(body.split(/^### /m)[0]);});
det('recipe',hdr&&seven&&plan&&st7.length===7&&stepFiles,`header ${hdr?'ok':'missing'} · ${st7.length}/7 steps · files ${stepFiles?'named':'missing'}`,`README needs the Operate recipe header, 7 steps, one file each`);

// — tokens: every token in the map is real —
const map=(H.split('## Token map')[1]||'').split(/\n(?=## )/)[0];
const listed=[...new Set([...map.matchAll(/^\|\s*(?:[^|]+\|)\s*(.+?)\s*\|$/gm)].flatMap(m=>[...m[1].matchAll(/`([a-z][a-z0-9-]*)`/g)].map(x=>x[1])))];
const gone=listed.filter(t=>!T.includes('--'+t+':'));
const claim=(H.match(/(\d+) tokens\./)||[])[1];
det('tokens',listed.length>=40&&!gone.length&&(!claim||Number(claim)===listed.length),`${listed.length-gone.length}/${listed.length} tokens defined in tokens.css${claim?` · claim ${claim}`:''}`,`undefined — ${gone.slice(0,4).join(', ')}`);

// — budget: both docs ≤100 lines —
const nl=d=>d.replace(/\n$/,'').split('\n').length;
const lines={[LIB]:nl(P),[RD]:nl(H)};
const over=Object.entries(lines).filter(([,n])=>n>100);
det('budget',!over.length,Object.entries(lines).map(([f,n])=>`${basename(f)} ${n}`).join(' · '),`over 100 lines — ${over.map(([f,n])=>`${f} ${n}`).join(', ')}`);

// — verdict —
const sum=`ds-patterns ${pass}/${total} detectors (${dirs.length} patterns)`;
if(pass===total){console.log(`✓ ${sum}`);process.exit(0);}
console.error(`✗ ${sum}`);F.forEach(f=>console.error(`   - ${f}`));process.exit(1);
