/* ADAM/TOOL — tests/visual-language.test.mjs · visual-language gate [plan:2026-09-23_002500-design-system-consolidation.md#task-18] */
// Five source asserts, no browser: aria-disabled in the eight input sheets (Task 10) · a `| Property | Token |` header in form.md + choice.md · every src/components dir has a component-docs article · every var() named in patterns.md is defined in tokens.css · no raw hex in the input sheets or choice.md. Each detector prints its measured count; exits 1 on any miss.
import{readFileSync as rf,readdirSync as rl,statSync as st}from'node:fs';
import{join,dirname,basename}from'node:path';import{fileURLToPath}from'node:url';
const root=join(dirname(fileURLToPath(import.meta.url)),'..'),DOC='public/component-docs/';
const R=p=>{try{return rf(join(root,p),'utf8')}catch{return''}};
const TOC=R('design-system/tokens.css'),PAT=R('prototype/gallery/patterns.md');
let F=[],pass=0,total=0;
const det=(n,ok,base,msg)=>{total++;ok?pass++:F.push(`${n}: ${msg}`);console.log(`${ok?'✓':'✗'} ${n} — ${base}`);};

// — aria-disabled: all eight input control sheets carry the state (Task 10) —
const SHEETS=['TextInput/text-input.css','Select/select.css','Search/search.css','Textarea/textarea.css','Checkbox/checkbox.css','Radio/radio.css','Switch/switch.css','Slider/slider.css'].map(f=>'src/components/'+f);
const withAD=SHEETS.filter(f=>/aria-disabled/.test(R(f))),noAD=SHEETS.filter(f=>!withAD.includes(f));
det('aria-disabled',!noAD.length,`${withAD.length}/${SHEETS.length} input sheets${noAD.length?` · missing=[${noAD.join(', ')}]`:''}`,`no aria-disabled selector — ${noAD.join(', ')}`);

// — property-header: both form specs declare the token table —
const HDR=/^\|\s*Property\s*\|\s*Token\s*\|/m,SPECS=['prototype/gallery/form.md','prototype/gallery/choice.md'];
const noHdr=SPECS.filter(f=>!HDR.test(R(f)));
det('property-header',!noHdr.length,`${SPECS.length-noHdr.length}/${SPECS.length} specs carry \`| Property | Token |\``,`no property/token header — ${noHdr.join(', ')}`);

// — articles: every component dir is documented (visualisation rigs excluded by the plan) —
const EXCL=['GlassDeck','IllusionCube','IntelCube'],DOCS=rl(join(root,DOC)).filter(f=>f.endsWith('.html'));
const slugs=new Set(DOCS.map(f=>basename(f,'.html')));
const kicks=new Set(DOCS.flatMap(f=>{const m=R(DOC+f).match(/ch-kicker">[^<]*?·\s*(?:\d+\s+)?([A-Za-z]+)</);return m?[m[1].toLowerCase()]:[]}));
const comps=rl(join(root,'src/components')).filter(d=>st(join(root,'src/components',d)).isDirectory());
const cover=c=>{const s=c.toLowerCase();return slugs.has(s)||slugs.has(s+'s')||kicks.has(s)};
const live=comps.filter(c=>!EXCL.includes(c)),off=live.filter(c=>!cover(c));
det('articles',!off.length,`${live.length-off.length}/${live.length} components documented · EXCLUDED ${EXCL.join(', ')}`,`no ${DOC}*.html article — ${off.join(', ')}`);

// — tokens: every var() the patterns doc names is real, same check as ds-patterns —
const vars=[...new Set([...PAT.matchAll(/var\(--([a-z0-9-]+)/g)].map(m=>m[1]))],gone=vars.filter(t=>!TOC.includes('--'+t+':'));
det('tokens',!gone.length,`${vars.length-gone.length}/${vars.length} patterns.md vars defined in tokens.css`,`undefined in tokens.css — ${gone.join(', ')}`);

// — raw-hex: nothing paints itself outside the token file —
const hsl=[...SHEETS,'prototype/gallery/choice.md'],hex=hsl.flatMap(f=>[...R(f).matchAll(/#[0-9a-fA-F]{3,8}\b/g)].map(m=>`${basename(f)}:${m[0]}`));
det('raw-hex',!hex.length,`${hsl.length} files scanned · ${hex.length} raw hex`,`raw hex outside tokens.css — ${[...new Set(hex)].slice(0,4).join(', ')}`);

// — verdict —
const sum=`visual-language ${pass}/${total} detectors — sheets=${withAD.length}/8 specs=${SPECS.length-noHdr.length}/2 articles=${live.length-off.length}/${live.length} tokens=${vars.length-gone.length}/${vars.length} hex=${hex.length}`;
if(pass===total){console.log(`✓ ${sum}`);process.exit(0);}
console.error(`✗ ${sum}`);F.forEach(f=>console.error(`   - ${f}`));process.exit(1);
