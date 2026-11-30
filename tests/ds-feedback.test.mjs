/* ADAM/TOOL — tests/ds-feedback.test.mjs · feedback law gate [plan:2026-09-23_002500-design-system-consolidation.md#task-13] */
// One doc, seven states, six fields each (trigger · copy · visual · timing · a11y · owner), every cited path on disk. Each state proves existence and content separately; prints a baseline per detector; exits 1 on any break.
import{readFileSync as rf,existsSync}from'node:fs';import{join,dirname}from'node:path';import{fileURLToPath}from'node:url';
const root=join(dirname(fileURLToPath(import.meta.url)),'..'),DOC='design-system/docs/feedback.md';
const R=p=>{try{return rf(join(root,p),'utf8')}catch{return''}};
const STATES=['Empty','Loading','Disabled','Error','Success','Toast','Partial'],CAP=100,PAT=/(?:src|public|tests|design-system|tokens)\/[\w./-]+\.(?:js|css|mjs|html|md)(?![a-z0-9])/g;
const F=[],D=[],P=(...a)=>console.log(' ·',...a),fix=m=>{if(!F.includes(m))F.push(m)},det=(n,ok,why)=>{D.push({n,ok});if(!ok&&why)fix(why)};
const doc=R(DOC),L=doc.replace(/\n$/,'').split('\n').length;
P(`doc: ${DOC} exists=${!!doc} lines=${L}`);
det('doc',!!doc&&L>2,`${DOC} is missing or empty`);
// — one heading per state: existence, alone —
const at={};for(const m of doc.matchAll(/^##\s+([A-Za-z]+)\b[^\n]*$/gm))at[m[1]]=m.index;
for(const s of STATES)det(`${s.toLowerCase()}:exists`,at[s]!==undefined,`heading "## ${s}" is missing`);
const secs=STATES.filter(s=>at[s]!==undefined),gone=STATES.filter(s=>at[s]===undefined);
P(`states: ${secs.length}/7 [${secs.join(', ')||'none'}]${gone.length?` missing=[${gone.join(', ')}]`:''}`);
const rowsOf=s=>{const i=at[s];if(i===undefined)return[];
const n=Math.min(...Object.values(at).filter(x=>x>i),doc.length);
return [...doc.slice(i,n).matchAll(/^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$/gm)].map(m=>({k:m[1].toLowerCase(),v:m[2]}))};
// — six fields per state: content, judged per state —
let cited=[],fieldBad=0;
for(const s of secs){
  const rows=rowsOf(s),g=k=>(rows.find(r=>r.k===k)||{}).v||''
  ,t=g('trigger'),c=g('copy'),v=g('visual'),d=g('timing'),a=g('a11y'),o=g('owner')
  ,ex=(c.match(/`([^`]{3,})`/)||[])[1]||''
  ,a11y=/aria-|role=|role\b|live region|focus|reduced motion/i.test(a)&&a.length>=20
  ,own=[...o.matchAll(PAT)].map(m=>m[0]),miss=own.filter(p=>!existsSync(join(root,p)))
  ,need=[['trigger',t],['copy',ex],['visual',v],['timing',d],['a11y',a11y],['owner',own.length]];
  const lost=need.filter(([,ok])=>!ok).map(([k])=>k);
  P(`${s.toLowerCase()}: trigger=${t?'yes':'no'} copy=${ex?`\`${ex}\``:'none'} visual=${v?'yes':'no'} timing=${d?'yes':'no'} a11y=${a11y?'yes':'no'} owners=${own.length}${miss.length?` missing=[${miss.join(',')}]`:''}`);
  det(`${s.toLowerCase()}:fields`,lost.length===0,`${s}: field(s) empty or invalid — ${lost.join(', ')||'none'}`);
  det(`${s.toLowerCase()}:owners`,own.length>0&&miss.length===0,`${s}: owner missing or not on disk — ${miss.join(', ')||'no owner row'}`);
  if(lost.length||miss.length)fieldBad++;
  cited.push(...own);
}
P(`fields: ${secs.length}/7 states complete · ${fieldBad} broken`);
// — every path the doc cites exists —
const all=[...new Set([...doc.matchAll(PAT)].map(m=>m[0]))],dead=all.filter(p=>!existsSync(join(root,p)));
P(`citations: ${all.length} paths cited (${new Set(cited).size} in owner rows) · missing=${dead.length}${dead.length?` [${dead.join(', ')}]`:''}`);
det('citations',dead.length===0,`cited paths not on disk — ${dead.join(', ')}`);
// — budget —
P(`budget: ${L}/${CAP} lines`);
det('budget',L<=CAP,`${DOC} is ${L} lines, cap ${CAP}`);
const pass=D.filter(x=>x.ok).length;
console.log(`feedback ${pass}/${D.length} detectors — states=${secs.length}/7 fields=${fieldBad?'broken':'6×7'} citations=${all.length}/${dead.length}dead budget=${L}/${CAP}`);
if(!F.length){console.log(`✓ feedback law holds — 7 states, ${all.length} cited paths exist`);process.exit(0)}
console.error('✗ feedback law broken:\n'+F.map(f=>'  - '+f).join('\n'));process.exit(1);
