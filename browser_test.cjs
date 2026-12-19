// SPDX-License-Identifier: MPL-2.0
// Development test. Run with a fresh local /frame URL and an empty output directory.
const {chromium}=require('playwright');
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const [url,dir]=process.argv.slice(2);
A.match(url||'',/^http:\/\/127\.0\.0\.1:\d+\/frame$/);
fs.mkdirSync(dir,{recursive:true});
A.equal(fs.readdirSync(dir).length,0,'Choose an empty directory for the test outputs.');
const within=(a,b,tol=1e-6)=>A.ok(Math.abs(a-b)<=tol,a+' != '+b);

(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-gpu','--disable-background-networking']});
 const p=await b.newPage({viewport:{width:1440,height:928},acceptDownloads:true});
 const errors=[],checks=[],downloads=[];
 const click=id=>p.click('#'+id), fill=(id,v)=>p.fill('#'+id,String(v)),select=(id,val)=>p.selectOption('#'+id,val);
 const shot=name=>p.screenshot({path:path.join(dir,name+'.png'),fullPage:true});
 p.setDefaultTimeout(8000);
 p.on('pageerror',e=>errors.push(String(e)));
 p.on('console',m=>{if(m.type()==='error'&&!/400 \(Bad Request\)/.test(m.text()))errors.push(m.text())});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==new URL(url).origin)errors.push('Unexpected remote request')});
 async function save(id,name){
   const [d]=await Promise.all([p.waitForEvent('download'),click(id)]);
   const file=path.join(dir,name);
   await d.saveAs(file);
   A.ok(fs.statSync(file).size>32);
   downloads.push(name);
   return fs.readFileSync(file,'utf8');
 }
 async function solve(name){
   await click('run');
   await p.waitForSelector('#json');
   await p.waitForFunction(()=>!document.getElementById('run').disabled);
   const o=JSON.parse(await save('json',name+'.json'));
   A.equal(o.design_capacity_checked,false);
   A.ok(o.result.residual<=1e-6);
   A.equal(o.request_sha256.length,64);
   const verdict=await p.innerText('#verdict');
   checks.push({name,verdict,maxMPa:o.result.peakMPa,maxMM:o.result.peakMM,residual:o.result.residual});
   console.log('SOLVED',name,verdict,o.result.peakMPa,o.result.peakMM);
   return o
 }
 async function choice(name){
   await select('example',name);
   await p.waitForFunction(n=>document.getElementById('example').value===n&&document.getElementById('status').textContent.includes('已載入'),name);
   A.equal(await p.isVisible('#json'),false);
 }
 async function csv(id,name,rows){
   const lines=(await save(id,name+'.csv')).trim().split(/\r?\n/);
   const h=lines[0].split(',');
   A.equal(lines.length,rows+1);
   for(const s of lines.slice(1))A.equal(s.split(',').length,h.length);
   return Object.fromEntries(h.map((k,i)=>[k,lines.at(-1).split(',')[i]]))
 }
 try{
   await p.goto(url);
   await p.waitForFunction(()=>document.getElementById('count').textContent.includes('70'));
   A.match(await p.innerText('#notice'),/簡化梁／索模型，非實橋驗算/);
   await shot('start');
   const o=await solve('bridge');
   A.equal(o.numerical_checks_passed,true);
   A.equal(o.result.nodeCount,190);within(o.result.peakMM,376.22247448);
   within(o.result.my_kNm,58020.3143,1e-3);within(o.result.reaction_kN[2],25000,1e-4);
   await shot('default');
   await csv('csv','members',o.result.elementCount);
   await csv('rx','reactions',70);
   const row=await csv('hist','refinement',3);
   A.equal(row.scope,'簡化梁／索模型，非實橋驗算');
   A.equal(row.numerical_checks_passed_final,'true');
   within(+row.My_i_local_kNm,o.result.my_kNm);
   await save('dxf','bridge.dxf');await save('save','model.json');await save('png','view.png');
   await click('expand');
   A.equal(await p.isVisible('#png'),false);A.equal(await p.isVisible('#view'),false);
   await click('expand');await select('view','disp');await fill('factor',80);
   await save('png','after_change.png');
   A.equal(await p.isVisible('#cv'),true);
   A.match(await p.innerText('#legend'),/mm/);
   A.notDeepEqual(fs.readFileSync(path.join(dir,'after_change.png')),fs.readFileSync(path.join(dir,'view.png')));
   await click('mesh');await click('front');
   await shot('displacement');await select('view','cable');await click('iso');await click('mesh');
   for(const width of [1366,1280,1024,820,768,390,320]){
     await p.setViewportSize({width,height:width===1280?720:850});
     await p.waitForTimeout(100);
     const size=await p.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.clientWidth]);
     console.log('WIDTH',width,size);A.ok(size[0]<=size[1]);
     if([1280,390].includes(width))await shot('layout'+width);
   }
   await p.setViewportSize({width:1366,height:920});
   await select('probe','12');A.equal(await p.isVisible('#json'),false);
   const local=await solve('M13');
   A.ok(local.passed&&!local.probePassed&&!local.numerical_checks_passed);
   A.ok(local.history.at(-1).myChangePct>10);
   A.match(await p.innerText('#verdict'),/未過/);
   A.equal((await csv('hist','M13_history',3)).numerical_checks_passed_final,'false');
   await fill('q','');await click('run');A.equal(await p.isVisible('#json'),false);
   await fill('q','80');within((await solve('double')).result.peakMM,752.444949,1e-4);
   await click('man');await click('portal');await click('loads');await solve('portal');
   await select('probe','2');
   await select('member','0');await click('remove');
   A.equal(await p.inputValue('#probe'),'1');
   await select('member','1');await click('remove');
   A.equal(await p.inputValue('#probe'),'pick');
   await click('run');A.match(await p.innerText('#status'),/重選/);
   await click('undo');await click('undo');A.equal(await p.inputValue('#probe'),'2');
   await click('blank');await click('origin');await select('fix','base');await click('newNode');
   await fill('x',4);await select('fix','free');await fill('fz',-10);await click('newNode');
   await click('linkMode');
   const coords=await p.evaluate(()=>dots.map(([point])=>({x:point[0],y:point[1]})));
   A.equal(coords.length,2);
   for(const position of coords)await p.locator('#cv').click({position});
   await fill('udl',0);await click('newBar');
   const beam=await solve('manual');
   within(beam.result.peakMM,8/9);within(beam.result.peakMPa,8);within(beam.result.my_kNm,-40);
   await csv('csv','manual_members',beam.result.elementCount);
   await csv('rx','manual_reactions',2);
   await shot('manual');
   await p.setInputFiles('#file',path.join(dir,'model.json'));
   await p.waitForFunction(()=>document.getElementById('status').textContent.includes('已載入'));
   within((await solve('reopen')).result.peakMM,o.result.peakMM);
   for(const [name,sig] of Object.entries({cantilever:8,axial:.25,simply_supported:4,space_truss:2.5})){
     await choice(name);
     const ex=await solve(name);
     within(ex.result.peakMPa,sig,1e-5);
     A.match(await p.innerText('#result'),/原題對照/);
     if(name==='space_truss'){
       within(ex.result.displ[3][2],-.078125);
       const a=await csv('csv','truss',3);within(+a.axialStress_MPa,-2.5);
       A.equal(a.My_i_local_kNm,'');A.equal(ex.numerical_checks_passed,false);
       await shot('truss');
     }
     if(name==='simply_supported'){
       await click('expand');await shot('expanded');await click('expand');
     }
   }
   await choice('cantilever');await select('node','0');await select('fix','free');await click('run');
   A.match(await p.innerText('#status'),/未套用/);await click('editNode');await click('run');
   await p.waitForFunction(()=>document.getElementById('status').textContent.includes('支承'));
   A.equal(await p.isVisible('#json'),false);await click('undo');await solve('restored');
   await p.locator('#prop summary').click();await fill('s0',100);
   A.equal(await p.isVisible('#json'),false);await click('apply');
   const edited=await solve('editE');within(edited.result.peakMM,16/9);
   A.doesNotMatch(await p.innerText('#result'),/原題對照/);
   await p.setInputFiles('#file',{name:'wrong_units.json',mimeType:'application/json',
       buffer:Buffer.from(JSON.stringify({model:edited.model,units:'mm'}))});
   await p.waitForFunction(()=>document.getElementById('status').textContent.includes('單位'));
   await p.setInputFiles('#file',path.join(dir,'M13.json'));
   await p.waitForFunction(()=>document.getElementById('status').textContent.includes('已載入'));
   A.equal(await p.isVisible('#json'),false);A.equal(await p.inputValue('#probe'),'12');
   const replay=await solve('M13_reopened');
   A.equal(replay.numerical_checks_passed,false);
   within(replay.result.my_kNm,local.result.my_kNm);
   for(const [key,va,vb] of [['wing',-4.750634,4.563834],['offshore',30.044595,72.324341],
                            ['stadium',-43.403339,69.749655],['rack',.165944,.123851]]){
     await choice(key);
     A.doesNotMatch(await p.innerText('#notice'),/淡江大橋/);
     if(key==='wing'){
       let release;
       const delay=new Promise(resolve=>{release=resolve});
       await p.route('**/compare',async route=>{await delay;await route.continue()},{times:1});
       await click('compare');
       try{
         for(const control of ['example','pickB','run'])A.ok(await p.isDisabled('#'+control),control);
       }finally{release()}
     }else await click('compare');
     await p.waitForSelector('#pairDownload');
     const pair=JSON.parse(await save('pairDownload',key+'_comparison.json'));
     A.equal(pair.case,key);A.equal(pair.design_capacity_checked,false);
     within(pair.rows[0].value,va,2e-6);within(pair.rows[1].value,vb,2e-6);
     if(key==='rack'){
       within(pair.rows[1].rear_Uy_mm,.019848,2e-6);
       A.match(await p.innerText('#pairedResults'),/N53/);
     }
     if(key==='stadium'){
       await p.setViewportSize({width:390,height:844});
       A.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
       await p.setViewportSize({width:1440,height:928});
     }
     await shot(key+'_pair');
     for(const i of [0,1]){
       if(i){
         await click('pickB');
         await p.waitForFunction(n=>document.getElementById('example').value===n&&document.getElementById('status').textContent.includes('已載入'),key+'_b');
         A.equal(await p.isVisible('#json'),false);
       }
       const name=key+'_'+(i?'B':'A');
       const o=await solve(name);
       within(o.result.peakMPa,pair.rows[i].peak_abs_MPa);
       within(o.result.peakMM,pair.rows[i].peak_mm);
       A.equal(o.numerical_checks_passed,key!=='offshore');
       if(key==='stadium')A.equal(o.result.slack.length,i?11:0);
       await csv('csv',name+'_members',o.result.elementCount);
       await csv('rx',name+'_reactions',o.model.nodes.length);
       await csv('hist',name+'_history',o.history.length);
       if(i)await shot(name);
     }
   }
   await select('example','bridge');
   await p.waitForFunction(()=>document.getElementById('count').textContent.includes('70')&&!document.getElementById('run').disabled);
   A.equal(await p.isVisible('#fieldStudy'),false);
   A.match(await p.innerText('#notice'),/簡化梁／索模型，非實橋驗算/);
   A.deepEqual(errors,[]);
   const report={chrome:b.version(),playwright:require('playwright/package.json').version,checks,downloads,errors};
   fs.writeFileSync(path.join(dir,'summary.json'),JSON.stringify(report,null,2));
   console.log('PASS',b.version(),checks.length,'solves',downloads.length,'downloads');
 }catch(e){
    await shot('failure');console.error(await p.innerText('#status'),errors);throw e
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
