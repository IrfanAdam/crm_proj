import fs from 'fs'; import {execSync} from 'child_process'; import {fileURLToPath} from 'url'; import {dirname,join} from 'path';
import { chunks, split, hash } from '../src/pitch/changelog-parse.js';
const root=join(dirname(fileURLToPath(import.meta.url)),'..');
const DS=['DESIGN.md','design-system','tokens','src','prototype','preview.html','scripts','tests','gallery.css','public/foundations','public/language-panel.html','index.html','gallery.html','pitch.html','pitch-changelog.html','changelog.html','vite.config.js','public/pitch','public/pitch-v2'];
const TAG=/\[plan:([^\]#\s]+)(?:#([^\]]+))?\]/;
let log=''; try{log=execSync(`git log --format='%H%x1f%h%x1f%ad%x1f%B%x1e' --date=format:'%Y-%m-%d|%H:%M' -- ${DS.join(' ')}`,{encoding:'utf8'})}catch{log=''}
// Trailer = the subject tag when present, else the first body line that is nothing but a [plan:…] tag.
// Line-anchored on purpose: prose that merely mentions a trailer is not a trailer.
const trailerOf=(msg)=>{const [first,...rest]=msg.split('\n'); const s=first.trim().match(TAG); if(s) return s;
  for(const l of rest){const t=l.trim(); const m=/^\[plan:[^\]]+\]$/.test(t)? t.match(TAG):null; if(m) return m} return null};
const commitOf=(l)=>{const [full,sha,ds,msg='']=l.split('\x1f'); const [date,time]=(ds||'').split('|'); const subject=msg.split('\n')[0].trim(); const m=trailerOf(msg); return {full,sha,date,time:time||null,subject,m,plan:m?.[1]||null,anchor:m?.[2]?.replace(/^\{#|^#|\}$/g,'')||null}};
let commits=log.trim()? log.split('\x1e').map(s=>s.replace(/^\n/,'')).filter(s=>s.trim()).map(commitOf):[];
// Retention may only re-add a prior entry whose commit is still an ancestor of HEAD:
// rewritten (98c5df3) and amended-off (630cd36) history must not render as shipped work.
const reachable=(sha)=>{try{execSync(`git merge-base --is-ancestor ${sha} HEAD`,{cwd:root,stdio:'ignore'});return true}catch{return false}};
try{const prev=JSON.parse(fs.readFileSync(join(root,'design-system/changelog-manifest.json'),'utf8')); const seen=new Set(commits.map(c=>c.full)); for(const c of prev.commits||[]) if(c.full&&!seen.has(c.full)&&reachable(c.full)){seen.add(c.full); commits.push(c)}}catch{}
let plans=[]; try{plans=fs.readdirSync(join(root,'.hermes/plans')).filter(f=>f.endsWith('.md')).sort()}catch{}
let wip=[]; try{const s=execSync(`git status --short -- ${DS.join(' ')}`,{encoding:'utf8'}); wip=s.trim()? s.trim().split('\n').map(l=>l.trim()).filter(l=>!l.includes('changelog-manifest.json') && !l.includes('plan-history.json')):[]}catch{}
const GENERATED=new Set(['design-system/changelog-manifest.json','design-system/plan-history.json','src/arch/atlas.json','src/arch/arch-atlas.json','src/js/mechanics/graphData.js','src/js/mechanics/graphData.decisions.js','src/js/mechanics/graphData.logic.js','src/js/mechanics/graphData.schema.js']);
function isPlumbing(sha){ try{ const files=execSync(`git show --name-only --format="" ${sha}`,{encoding:'utf8'}).trim().split('\n').filter(Boolean); if(!files.length) return false; return files.every(f=>GENERATED.has(f)); }catch{ return false; } }
commits=commits.filter(c=>!isPlumbing(c.sha));
// One row per commit: the full sha is the identity, so a multi-phase `also` link can never clone a row.
const bySha=new Map(); for(const c of commits) if(c.full&&!bySha.has(c.full)) bySha.set(c.full,c); commits=[...bySha.values()];
commits.sort((a,b)=> b.date.localeCompare(a.date) || (b.time||'').localeCompare(a.time||'') || b.sha.localeCompare(a.sha));
let retro={}; try{retro=JSON.parse(fs.readFileSync(join(root,'.hermes/plan-links.json'),'utf8'))}catch{} for(const c of commits) if(retro[c.sha]){c.plan=retro[c.sha].plan; c.anchor=retro[c.sha].anchor;}
commits.forEach(c=>{ if(c.anchor) c.anchor=c.anchor.replace(/^\{\#|^\#|\}$/g,''); });
let cont='20260909_145218_9888b1'; try{cont=JSON.parse(fs.readFileSync(join(root,'.hermes/continuation.json'),'utf8')).continuation||cont}catch{}
let linked=commits.filter(c=>c.plan).length;
let tagged=0; for(const f of plans){ try{const t=fs.readFileSync(join(root,'.hermes/plans',f),'utf8'); if(/\*\*Tags:\*\*/.test(t)) tagged++; }catch{}}
const manifest={generated:new Date().toISOString(), continuation:cont, plans, commits:commits.map(c=>({sha:c.sha,full:c.full,date:c.date,time:c.time,subject:c.subject.replace(TAG,'').trim(),plan:c.plan,anchor:c.anchor})), wip};
let prevManifest=null; try{prevManifest=JSON.parse(fs.readFileSync(join(root,'design-system/changelog-manifest.json'),'utf8'))}catch{}
try{if(prevManifest&&JSON.stringify({plans:manifest.plans,commits:manifest.commits,wip:manifest.wip})===JSON.stringify({plans:prevManifest.plans,commits:prevManifest.commits,wip:prevManifest.wip})) manifest.generated=prevManifest.generated;}catch{}
// Fail-safe against shallow-clone data loss (e.g. Vercel): old SHAs fail
// `git merge-base --is-ancestor`, so retention re-add drops most history.
// Refuse to overwrite a fuller committed manifest with a smaller one.
let isShallow=false; try{isShallow=execSync('git rev-parse --is-shallow-repository',{encoding:'utf8',cwd:root}).trim()==='true'}catch{}
const prevCount=Array.isArray(prevManifest?.commits)?prevManifest.commits.length:0;
if(prevCount>0&&manifest.commits.length<prevCount){
  console.warn(`⚠ ds-track — refusing to overwrite changelog-manifest.json: new=${manifest.commits.length} < prev=${prevCount}${isShallow?' (shallow clone)':''}; keeping existing file.`);
}else{
  fs.mkdirSync(join(root,'design-system'),{recursive:true}); fs.writeFileSync(join(root,'design-system/changelog-manifest.json'),JSON.stringify(manifest,null,2));
}

// --- plan-history (iteration tracking) ---
const HIST_PATH=join(root,'design-system/plan-history.json');
let prevHist={}; try{prevHist=JSON.parse(fs.readFileSync(HIST_PATH,'utf8'))}catch{ prevHist={}; }
const hist={...prevHist};
let histChanged=false;
const today=new Date().toISOString().slice(0,10);
// A task is only a `### Task N` heading (N may carry a letter, e.g. 12A), title and ✓ optional.
// Other `###` subsections, `## Phase` heads, `####` headings and fenced lines never count.
const TASK_HEAD=/^###\s+Task\s+[0-9]+[A-Za-z]?(?=\s|:|$)/;
const taskState=(raw)=>{let fence=false,total=0,done=0,boxes=0,checked=0;
  for(const ln of raw.split('\n')){
    if(/^\s*```/.test(ln)){fence=!fence;continue} if(fence)continue;
    if(TASK_HEAD.test(ln)){total++;if(/✓/.test(ln)&&!/✗/.test(ln))done++;continue}
    const cb=ln.match(/^\s*- \[([ xX])\]/); if(cb){boxes++;if(cb[1]!==' ')checked++}
  }
  return total?`${done}/${total}`:(boxes?`${checked}/${boxes}`:'');
};
const sectionsOf=(md)=>{const states=new Map();
  for(const raw of chunks(md).slice(1)){const nl=raw.indexOf('\n'),head=raw.slice(0,nl).trim(); if(/^Phase \d/.test(head))states.set(head,taskState(raw))}
  return split(md).map(s=>({head:s.head,hash:hash(s.body),state:states.get(s.head)||''}));
};
// Clean at HEAD = tracked file byte-identical to HEAD (no staged or worktree diff).
const cleanAtHead=(rel)=>{try{execSync(`git ls-files --error-unmatch -- "${rel}"`,{cwd:root,stdio:'ignore'}); execSync(`git diff --quiet HEAD -- "${rel}"`,{cwd:root,stdio:'ignore'}); return true}catch{return false}};
for(const file of plans){
  const rel=`.hermes/plans/${file}`;
  let md=''; try{md=fs.readFileSync(join(root,rel),'utf8')}catch{continue}
  const curHash=hash(md), sections=sectionsOf(md);
  // Keep committed, unique-hash snapshots only — drops null-sha dirty-run rows and dupes, in order.
  const prev=hist[file]||[], seen=new Set(), arr=[];
  for(const e of prev){ if(e&&e.sha&&e.hash&&!seen.has(e.hash)){ seen.add(e.hash); arr.push(e) } }
  if(arr.length!==prev.length) histChanged=true;
  const idx=arr.findIndex(e=>e.hash===curHash);
  if(idx!==-1){ // same content = same revision: refresh states in place, never reorder or append
    if(JSON.stringify(arr[idx].sections)!==JSON.stringify(sections)){ arr[idx].sections=sections; histChanged=true; }
  } else if(cleanAtHead(rel)){
    let sha=null,date=today;
    try{ const [h,d]=execSync(`git log -1 --format='%H|%ad' --date=short -- "${rel}"`,{encoding:'utf8',cwd:root}).trim().split('|'); if(h){sha=h;date=d} }catch{}
    if(sha){ arr.push({sha,date,hash:curHash,sections}); histChanged=true; }
  }
  hist[file]=arr;
}
let prevHistStr=''; try{prevHistStr=JSON.stringify(prevHist)}catch{}
if(JSON.stringify(hist)!==prevHistStr) histChanged=true;
if(histChanged || !fs.existsSync(HIST_PATH)) fs.writeFileSync(HIST_PATH, JSON.stringify(hist,null,2));
const revs=Object.values(hist).reduce((a,v)=>a+v.length,0);
console.log(`✓ ds-track — ${plans.length} plans · ${commits.length} DS commits (${linked} linked) · ${wip.length} wip · ${revs} revs · cont ${cont} ${tagged}/${plans.length} tagged`);
