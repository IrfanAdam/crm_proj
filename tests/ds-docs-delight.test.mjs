/* ADAM/TOOL — tests/ds-docs-delight.test.mjs · delight gate [plan:2026-09-29_143500-ds-docs-delight.md#task-6] */
// 0-100 self-rating: readability 30 · nav 30 · mobile 25 · hygiene 15 — fails <85 or hygiene <12; budget >100 lines hard-fails. Every detector prints its baseline.
import{readFileSync as rf,readdirSync}from'node:fs';import{join,dirname}from'node:path';import{fileURLToPath}from'node:url';import{execSync}from'node:child_process';
const root=join(dirname(fileURLToPath(import.meta.url)),'..'),me=rf(fileURLToPath(import.meta.url),'utf8');
const R=p=>{try{return rf(join(root,p),'utf8')}catch{return''}};
const gh=R('gallery.html'),lang=R('public/language-panel.html'),gcss=R('gallery.css'),gsub=R('gallery-subnav.css'),gchr=R('src/ds/gallery-chrome.css');
const css={'gallery.css':gcss,'gallery-subnav.css':gsub,'src/ds/gallery-chrome.css':gchr};
const jsFiles=readdirSync(join(root,'src/ds')).filter(f=>/^gallery-.*\.js$/.test(f)).sort(),js={};
for(const f of jsFiles)js[f]=R('src/ds/'+f);
const aJs=jsFiles.map(f=>'// '+f+'\n'+js[f]).join('\n'),aCss=Object.entries(css).map(([f,t])=>'/* '+f+' */\n'+t).join('\n');
const rules=t=>[...t.matchAll(/([^{}]+)\{([^{}]*)\}/g)];let F=[],rd=0,nv=0,mb=0,hg=0;
const fix=m=>{if(!F.includes(m))F.push(m)},P=(...a)=>console.log(' ·',...a);
// — readability 30 —
const frames=[];
for(const[t,src]of[[gh,'gallery.html'],[lang,'language-panel.html']])for(const b of t.split('<div class="frame"').slice(1)){const m=b.match(/data-panel="([^"]+)"/);if(m)frames.push({id:m[1],body:b,html:src==='gallery.html'})}
const one=frames.filter(f=>((f.body.match(/<h1[\s>]/g)||[]).length===1));
const r1=frames.length>=20?Math.floor(8*one.length/frames.length):0;rd+=r1;
P(`readability h1: frames=${frames.length} exactlyOne=${one.length}${one.length<frames.length?` missing=[${frames.filter(f=>!one.includes(f)).map(f=>f.id).join(',')}]`:''}`);
if(r1<8)fix(`readability: one <h1> per frame panel — ${one.length}/${frames.length} (missing: ${frames.filter(f=>!one.includes(f)).map(f=>f.id).join(',')})`);
let nch=0,capAny=false,capPad=false;
for(const[,sel,decl]of rules(aCss)){const m=decl.match(/max-width\s*:\s*([\d.]+)ch/);if(!m)continue;nch++;if(+m[1]<=72){capAny=true;if(/\.pad|\.spec-note/.test(sel))capPad=true}}
const r2=capPad?8:capAny?3:0;rd+=r2;
P(`readability prose: chRules=${nch} cap<=72ch=${capAny} onPadOrSpecNote=${capPad}`);
if(!capPad)fix('readability: max-width:68ch on .pad / .spec-note prose (72ch ceiling)');
const labFrames=[];
for(const f of frames){if(!f.html)continue;const d=[...f.body.matchAll(/data-doc="([^"]+)"/g)].map(m=>m[1]);if(!d.some(x=>/-lab\./.test(x)))continue;
const ordered=d.every((x,i)=>!/-lab\./.test(x)||(d.slice(0,i).some(y=>/intro/.test(y))&&d.slice(i+1).some(y=>!/intro|-lab\./.test(y))));
labFrames.push({id:f.id,ordered})}
const ord=labFrames.filter(l=>l.ordered).length,r3=labFrames.length?Math.round(7*ord/labFrames.length):0;rd+=r3;
P(`readability order: labFrames=${labFrames.length} intro<lab<spec=${ord}`);
if(r3<7)fix('readability: intro→lab→spec — '+(labFrames.filter(l=>!l.ordered).map(l=>l.id).join(',')||'no lab frames found'));
const attrHits=(aJs.match(/data-lang|dataset\.lang/g)||[]).length;let printRules=0;
for(const[,sel,decl]of rules(aCss))if(/::?before/.test(sel)&&/content\s*:\s*attr\(\s*data-lang/.test(decl))printRules++;
const r4=attrHits&&printRules?7:attrHits||printRules?3:0;rd+=r4;
P(`readability badge: data-lang refs=${attrHits} printRules=${printRules}`);
if(r4<7)fix('readability: data-lang on code + .tp-code[data-lang]::before{content:attr(data-lang)}');
// — nav 30 —
const tabs=[...gh.matchAll(/data-tab="([^"]+)"/g)].map(m=>m[1]),panels=new Set([...gh.matchAll(/data-panel="([^"]+)"/g)].map(m=>m[1]));
for(const m of lang.matchAll(/data-panel="([^"]+)"/g))panels.add(m[1]);
const hit=tabs.filter(t=>panels.has(t)).length,r5=tabs.length>=10?Math.floor(8*hit/tabs.length):0;nv+=r5;
P(`nav tabs: tabs=${tabs.length} panels=${panels.size} resolved=${hit}`);
if(r5<8)fix(`nav: every data-tab needs a [data-panel] — ${hit}/${tabs.length} resolve`);
const navHtml=(gh.match(/<nav[^>]*id="dnav"[^>]*>([\s\S]*?)<\/nav>/)||[])[1]||'';
const searchN=(navHtml.match(/<input[^>]*(?:type="search"|role="search"|placeholder="[^"]*search)/gi)||[]).length;
const r6=searchN?7:0;nv+=r6;P(`nav search: navBlocks=${navHtml?1:0} inputsInNav=${searchN}`);
if(!r6)fix('nav: keep <input type="search"> inside #dnav — it is the only section filter');
const wired=jsFiles.filter(f=>/ds-search|dheader-search/.test(js[f])&&/dnav__item/.test(js[f])&&/addEventListener\(\s*['"]input/.test(js[f]));
const r7=wired.length?5:0;nv+=r7;P(`nav filter: jsFiles=${jsFiles.length} wired=${wired.join(',')||'none'}`);
if(!r7)fix('nav: wire the search input to .dnav__item (input listener)');
const pv=/data-prev/.test(gh),nx=/data-next/.test(gh),res=/dsPager/.test(aJs)&&/data-(?:prev|next)/.test(aJs),r8=pv&&nx?5:0;nv+=r8;
P(`nav pager: data-prev=${pv} data-next=${nx} resolver=${res}`);
if(!r8)fix('nav: add a prev/next pager (data-prev + data-next) under the stage');
const hh=/location\.hash/.test(aJs),dt=/dsTab\(/.test(aJs),dp=/data-panel/.test(aJs),r9=hh&&dt&&dp?5:0;nv+=r9;
P(`nav hash: location.hash=${hh} dsTab=${dt} panelLookup=${dp}`);
if(!r9)fix('nav: hash→dsTab deep link (#section survives reload)');
// — mobile 25 —
const aria=/aria-expanded/.test(gh+aJs),scrim=/scrim/i.test(gh+aCss+aJs),esc=/Escape/.test(aJs)&&/keydown/.test(aJs);
const m1=(aria?3:0)+(scrim?3:0)+(esc?4:0);mb+=m1;P(`mobile drawer: aria-expanded=${aria} scrim=${scrim} escape=${esc}`);
if(m1<10)fix('mobile: drawer needs '+[!aria&&'aria-expanded',!scrim&&'scrim',!esc&&'Escape handler'].filter(Boolean).join(' + '));
const mcount=Object.values(css).filter(t=>/@media[^{]*max-width\s*:\s*700px/.test(t)).length,m2=mcount?5:0;mb+=m2;
P(`mobile media: cssFiles=${Object.keys(css).length} with700px=${mcount}`);
if(!m2)fix('mobile: add @media (max-width:700px) block');
let mw=0,bad=[];for(const[n,t]of Object.entries(css))for(const m of t.matchAll(/min-width\s*:\s*([\d.]+)(px)?/g)){mw++;if(m[2]&&+m[1]>=100)bad.push(n+' '+m[1]+'px')}
const nonEmpty=Object.values(css).filter(Boolean).length,m3=nonEmpty===3&&!bad.length?5:0;mb+=m3;
P(`mobile min-width: cssFiles=${nonEmpty} declarations=${mw} >=100px=${bad.length}`);
if(!m3)fix(`mobile: remove min-width ≥100px (${bad.slice(0,2).join(', ')||'css files missing'})`);
const mob=t=>{const o=[];for(const m of t.matchAll(/@media[^{]*max-width\s*:\s*700px[^{]*\{/g)){let i=m.index+m[0].length,d=1,s=i;while(i<t.length&&d){if(t[i]==='{')d++;else if(t[i]==='}')d--;i++}o.push(t.slice(s,i-1))}return o};
const mBlocks=Object.values(css).flatMap(mob),tap=sel=>{let h=null;for(const b of mBlocks)for(const[,s0,decl]of rules(b))if(s0.includes(sel)){const m=decl.match(/min-height\s*:\s*([\d.]+)px/);if(m)h=Math.max(h||0,+m[1])}return h};
const row=tap('.dnav__item'),chip=tap('.dnav__subitem'),m4=row>=44&&chip>=44?5:0;mb+=m4;
P(`mobile tap: mobileBlocks=${mBlocks.length} navRow=${row??'none'}px chip=${chip??'none'}px need>=44`);
if(!m4)fix(`mobile: 44px min-height for .dnav__item (now ${row??'none'}) and .dnav__subitem (now ${chip??'none'}) inside the 700px block`);
// — hygiene 15 —
let out='',okLint=true;try{out=execSync('node scripts/lint-tokens.mjs',{encoding:'utf8',stdio:['ignore','pipe','pipe']})}catch(e){okLint=false;out=String(e.stdout||e.message)}
const scanned=Number((out.match(/(\d+) files scanned/)||[])[1]||0),h1=okLint&&scanned>0?6:0;hg+=h1;
P(`hygiene lint: exit=${okLint?0:1} filesScanned=${scanned}`);
if(!h1)fix('hygiene: node scripts/lint-tokens.mjs must exit 0 (0 leaks, ≤100 lines)');
const budget=['gallery.html','gallery.css','gallery-subnav.css','src/ds/gallery-chrome.css',...jsFiles.map(f=>'src/ds/'+f),'tests/ds-docs-delight.test.mjs'];
const sizes=budget.map(f=>({f,n:(f.startsWith('tests/')?me:R(f)).split('\n').length})),over=sizes.filter(s=>s.n>100||s.n<2);
const h2=sizes.length>=10&&!over.length?3:0;hg+=h2;
P(`hygiene budget: files=${sizes.length} over100=${over.length} max=${Math.max(...sizes.map(s=>s.n))} (this gate=${me.split('\n').length})`);
if(over.length){console.error(`✗ budget: ${over.map(s=>s.f+' '+s.n).join(', ')} — hard cap 100 lines`);process.exit(1)}
if(!h2)fix(`hygiene: split to ≤100 lines — ${over.map(s=>s.f+' '+s.n).slice(0,2).join(', ')||'budget file list incomplete'}`);
const hexFiles=[['gallery.html',gh],['gallery.css',gcss],['gallery-subnav.css',gsub],['src/ds/gallery-chrome.css',gchr],...jsFiles.map(f=>['src/ds/'+f,js[f]]),['tests/ds-docs-delight.test.mjs',me]],hexRe=/#[0-9a-fA-F]{3,8}\b/;
let leaks=[];for(const[n,t]of hexFiles)for(const[i,l]of t.split('\n').entries()){if(/^\s*--/.test(l))continue;const m=l.match(hexRe);if(m)leaks.push(n+':'+(i+1)+' '+m[0])}
const h3=hexFiles.length>=10&&!leaks.length?3:0;hg+=h3;
P(`hygiene hex: files=${hexFiles.length} outsideTokens=${leaks.length}`);
if(!h3)fix(`hygiene: raw hex → var(--token) — ${leaks.slice(0,2).join(', ')||'file list incomplete'}`);
const dh=(gh.match(/<header[^>]*class="dheader"[^>]*>([\s\S]*?)<\/header>/)||[])[1]||'',nvB=(gh.match(/<nav[^>]*id="dnav"[^>]*>([\s\S]*?)<\/nav>/)||[])[1]||'';
const bRe=/alphas?\s+ds/gi,bC=s=>(s.match(bRe)||[]).length,bh=bC(dh),bn=bC(nvB),h4=bh&&!bn?3:0;hg+=h4;
P(`hygiene brand: dheader=${bh} dnav=${bn}`);
if(!h4)fix('hygiene: '+(!bh?'.dheader must carry the brand mark':`duplicate brand in #dnav (${bn})`)+` — dheader=${bh} dnav=${bn}`);
const tot=rd+nv+mb+hg,ok=tot>=85&&hg>=12;
console.log(`docs-delight ${tot}/100 — readability ${rd}/30 · navigation ${nv}/30 · mobile ${mb}/25 · hygiene ${hg}/15`);
if(F.length)console.log('fixes:\n'+F.slice(0,3).map(f=>'  - '+f).join('\n'));
if(ok){console.log(`✓ docs-delight ${tot}/100 ≥85 · hygiene ${hg}/15 ≥12`);process.exit(0)}
console.error(`✗ docs-delight ${tot}/100 <85 or hygiene ${hg}/15 <12`);process.exit(1);
