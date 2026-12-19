// SPDX-License-Identifier: MPL-2.0

'use strict';
const bridgeWarning='簡化梁／索模型，非實橋驗算';
const $=id=>document.getElementById(id), c=$('cv'),ctx=c.getContext('2d'), num=(v,d=2)=>Number(v).toFixed(d), clone=structuredClone;
const types={steel:'通用梁',deck:'主梁',rib:'橫梁',tower:'塔柱',stay:'受拉索',truss:'拉壓軸桿'}, fields=['w','h','a','q','e'], defaults=[36,160,0.055,40,0], colors={steel:'#216781',deck:'#16445d',tower:'#48657b',rib:'#628f9c',stay:'#008b85',truss:'#176d8a'};
let connect=false,firstNode=null,model,baseSec,manual=false,output=null,sel=null,undo=[],busy=false,epoch=0,dirty=false,az=-.35,el=.26,zoom=1,pan=[0,0],hits=[],dots=[],drag=null;
const tell=(msg,bad=false)=>{$('status').textContent=msg;$('status').className=bad==='pending'?'pending':bad?'error':''};
function val(id){let a=$(id);if(!a.value.trim()||!a.checkValidity()||!Number.isFinite(+a.value)){a.reportValidity();a.focus();throw Error('請檢查欄位數值與範圍。')}return +a.value}
function click(id,fn){$(id).onclick=async()=>{try{await fn()}catch(e){tell(e.message,true)}}}
// A sample switch includes both the file read and the server's model check.
// Keep edits and competing requests out until the whole transition finishes.
function lockRequests(){
 if(busy)throw Error('請等目前的操作完成。');
 const buttons=['run','build','reset','ai','man','sendManual','example','load','cant','pickA','pickB','compare','start']
   .map($).filter(el=>!el.disabled);
 // The probe and edit controls can change availability when the new model loads.
 // Keep their own disabled state, including edit locks, independent of this lock.
 const panels=[$('auto'),$('manual'),$('probe')];
 busy=true;
 for(const el of buttons)el.disabled=true;
 for(const el of panels)el.inert=true;
 return ()=>{
  for(const el of panels)el.inert=false;
  for(const el of buttons)if(!el.hasAttribute('data-edit-lock'))el.disabled=false;
  busy=false;
 };
}
function params(){return Object.fromEntries(fields.map(k=>[k,val(k)]))}
function split(){if(['q','e'].some(k=>!$(k).checkValidity())){$('split').textContent='請確認總線載與偏載率，再檢查兩側分配。';return}const q=+$('q').value,e=+$('e').value/100;$('split').textContent='−Y 側 '+num(q*(1-e)/2,1)+'　/　+Y 側 '+num(q*(1+e)/2,1)+' kN/m'}
function stat(label,num,unit){return '<div><small>'+label+'</small><strong>'+num+' <small>'+unit+'</small></strong></div>'}

const isAxial=k=>k==='stay'||k==='truss';
const samples={
 cantilever:{title:'懸臂梁',stress:8,disp:8/9,hint:'固定端 Rz +10 kN，My −40 kN·m。'},
 axial:{title:'斜向受力桿',stress:0.25,disp:0.00625,hint:'支承反力 (−6, −8, 0) kN。純軸力下彎矩為零。'},
 simply_supported:{title:'均布載重簡支梁',stress:4,disp:5/36,hint:'每個支承 Rz +20 kN。支承彎矩為零，跨中彎矩最大。'},
 space_truss:{title:'空間桁架',stress:2.5,disp:0.078125,hint:'各桿軸力 −10 kN，各支點 Rz +8 kN。軸桿無彎矩，不做梁網格檢查。'}
};
const groups={
 wing:['雙梁翼盒','前梁 75%','前梁 25%','升力不變，翼尖後梁與前梁上緣的垂直位移差會反向嗎？','觀察後梁 N66 的 Uz 減去前梁 N65 的 Uz。',-.24,.60],
 offshore:['海上導管架','完整斜撐','移除一支','整體峰值變化不大，局部軸力也會如此嗎？','核對 N1–N6 拉力。純桁架沒有梁網格檢查。',-.44,.20],
 stadium:['看台索撐頂棚','全棚下壓','中央上掀','總力還向下，中央簷口會上移嗎？','核對 N7 的 Uz 與索力圖中的鬆弛虛線。',.81,.32],
 rack:['雙聯機架','無背撐','背面交叉撐','背面加撐，前後排的側移會減少一樣多嗎？','比較前排 N50 與後排 N53 的 Uy。',1.15,.26]
};
for(const [key,[title,a,b]] of Object.entries(groups)){
 $('fieldCases').append(new Option(title+' A · '+a,key),new Option(title+' B · '+b,key+'_b'));
}
const keyOf=n=>n.replace(/_b$/,'');
const pairName=n=>groups[keyOf(n)]?.[0]+' '+(n.endsWith('_b')?'B':'A');
let exchange={};
let sample='bridge',isBridge=true,sourceName='',referenceModel=null;
const warningText=()=>isBridge?bridgeWarning:'合成或自訂模型，未檢核承載能力';
const headerName=()=>groups[keyOf(sample)]?pairName(sample):samples[sample]?.title||sourceName||'手動模型';
function refreshStudy(){
 const key=keyOf(sample),info=groups[key];
 $('fieldStudy').hidden=!info;
 $('pairedResults').hidden=true;
 if(!info)return;
 $('focusQuestion').textContent=info[3];
 $('studyHint').textContent=info[4]+' 比較採原始模型及預設網格。';
 ['A','B'].forEach((id,i)=>{
  const b=$('pick'+id);b.textContent=id+' '+info[i+1];
  b.classList.toggle('on',sample===key+(i?'_b':''));
  b.onclick=()=>loadSample(key+(i?'_b':'')).catch(e=>tell(e.message,true));
 });
}
click('compare',async()=>{
 requireApplied();
 const key=keyOf(sample),stamp=epoch;
 if(!groups[key]||busy)return;
 const box=$('pairedResults');box.hidden=false;box.textContent='依序重算 A、B…';
 const unlock=lockRequests();
 try{
  const response=await fetch('/compare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({case:key})});
  const p=await response.json();
  if(epoch!==stamp){box.hidden=true;return}
  if(!response.ok)throw Error(p.error);
  const [a,b]=p.rows;
  const fmt=v=>(v>0?'+':'')+v.toFixed(4);
  const metric=key==='rack'?'前排 N50 Uy':p.metric;
  const lines=[[metric+' ('+p.unit+')',fmt(a.value),fmt(b.value)]];
  if(key==='rack')lines.push(['後排 N53 Uy (mm)',fmt(a.rear_Uy_mm),fmt(b.rear_Uy_mm)]);
  lines.push(['峰值 |σ| (MPa)',a.peak_abs_MPa.toFixed(3),b.peak_abs_MPa.toFixed(3)]);
  if(key==='stadium')lines.push(['鬆弛索數',a.slack_members.length,b.slack_members.length]);
  const table=document.createElement('table');
  for(const row of [['原題對照','A','B'],...lines]){
    const tr=table.insertRow();
    for(const cell of row)tr.insertCell().textContent=cell;
  }
  const button=document.createElement('button');button.id='pairDownload';button.textContent='下載 A／B 對照 JSON';button.className='full';
  button.onclick=()=>save(key+'_comparison.json',JSON.stringify(p,null,2));
  box.replaceChildren(table,button);
 }catch(e){box.hidden=true;throw e}
 finally{unlock()}
});
function refreshHeader(){
 refreshStudy();
 $('example').value=sample;
 $('notice').textContent=warningText();
 $('notice').classList.toggle('neutral',!isBridge);
 $('modelTitle').textContent=headerName();
 const v=samples[sample];
 $('reference').hidden=!v;
 if(v)$('reference').innerHTML='<b>原題解析解　·　'+v.stress+' MPa</b>最大位移 '+num(v.disp,6)+' mm。'+v.hint;
}
function collapse(){document.querySelector('article').classList.remove('expanded')}
function magnify(){
 const box=document.querySelector('article');
 box.classList.toggle('expanded');
 $('expand').textContent=box.classList.contains('expanded')?'返回視圖':'展開結果';
 $('result').scrollTop=0;box.scrollTop=0;
}
function significant(v,d=3){
 if(v===0)return '0';
 if(Math.abs(v)<.01||Math.abs(v)>=1e6)return Number(v.toPrecision(5)).toString();
 return num(v,d)
}
function groupValues(item){
 return item.map(x=>Math.abs(x)<1e-9?'0':(x>0?'+':'')+significant(x)).join('，')
}
function probeStatus(o){
 if(!o.probe)return '無梁，不適用彎矩';
 if(o.history.length<2)return '僅一級，無法判定彎矩變化';
 if(o.probePassed==null)return 'My 接近零，無法計算百分比';
 return o.probePassed?'同點 My 差異 ≤ 0.5%':'同點 My 差異未過';
}
function meshColor(o){
 if(!o.history.some(h=>h.refined))return 'pending';
 if(!o.passed||o.probePassed===false)return 'bad';
 return o.numerical_checks_passed===true?'good':'pending'
}
function captionFor(o){
 if(!o.probe&&!o.history.some(h=>h.refined))return '純軸力模型，梁網格檢查不適用';
 if(!o.history.some(h=>h.refined))return '網格未加密，無法判定';
 if(!o.passed)return '峰值網格檢查未過';
 if(o.numerical_checks_passed===true)return '峰值與同點 My 檢查通過';
 return o.probePassed===false?'峰值通過，同點 My 未過':'峰值通過，My 未判定';
}
function report(){
 collapse();$('result').scrollTop=0;
 if(!output){
  const intro=manual?
   '<div class="empty"><b>手動建模　·　幾何單位 m，力 kN，應力 MPa</b><p class="hint">點選節點確認座標、支承與荷載。以共用節點連接構件，線段交叉不會自動傳力。確認斷面與網格後按分析。</p></div>':
   '<div class="guide"><div><b><span>01</span>建立模型</b><p>核對跨度、材料斷面與載重，或從上方載入算例。</p></div><div><b><span>02</span>分段求解</b><p>梁逐級加密，對照全域峰值與指定梁端的有號彎矩。</p></div><div><b><span>03</span>檢視結果</b><p>查看正應力、位移和反力，下載 CSV 或完整 JSON。</p></div></div>';
  $('result').innerHTML=intro;
  return;
 }
 const o=output,r=o.result,ok=o.passed,probe=o.probe,pass=o.numerical_checks_passed===true;
 const signed=(v,d=3)=>v==null?'—':Math.abs(v)<1e-9?'0':(v>0?'+':'')+significant(v,d);
 const change=v=>v==null?'—':num(v,3)+'%';
 const recommendation=o.plan;
 const why=recommendation.neighbors.length?'依間距、塔高、索面積與偏載率取最近 5 例，其中 '+recommendation.neighbors.filter(row=>row.at(-1)===2).length+' 例建議 2 段。多數決建議從 '+recommendation.start+' 段起算。':'';
 const desc=probe?'M'+(probe.parent+1)+' 起點 N'+(probe.node+1)+'　('+probe.xyz_m.map(v=>significant(v,2)).join(', ')+') m':'全為軸桿或受拉索，無彎矩';
 const hasTruss=model.bars.some(b=>b[2]==='truss');
 const hasStay=model.bars.some(b=>b[2]==='stay');
 const hasBeam=model.bars.some(b=>!isAxial(b[2]));
 const trussStress=r.elements.map((e,i)=>e[2]==='truss'?r.axialStress_MPa[i]:0).reduce((a,b)=>Math.abs(b)>Math.abs(a)?b:a,0);
 const card3=hasStay?stat('最大索拉力',significant(r.linkMax,2),'kN'):hasTruss?stat('軸桿峰值 σ（拉為正）',signed(trussStress),'MPa'):stat('支承合力 Rz',signed(r.reaction_kN[2]),'kN');
 const mesh=o.history.map(h=>'<tr><td>× '+h.n+'</td><td>'+h.nodeCount+' / '+h.elementCount+'</td><td>'+significant(h.peakMM,5)+'</td><td>'+significant(h.peakMPa)+'</td><td>'+(h.diff==null?'基準':!h.refined?'—':change(h.diff))+'</td><td>'+signed(h.my_kNm)+'</td><td>'+change(h.myChangePct)+'</td></tr>').join('');
 const example=samples[sample];
 const comparison=example&&referenceModel===JSON.stringify(model)?
  '<div class="check"><b>原題對照</b>　|σ| 解析值 '+example.stress+' MPa，差 '+change(100*Math.abs(r.peakMPa-example.stress)/example.stress)+'。位移解析值 '+num(example.disp,6)+' mm，差 '+change(100*Math.abs(r.peakMM-example.disp)/example.disp)+'。'+example.hint+'</div>':'';
 $('result').innerHTML=
 '<div class="head"><b id="verdict" class="'+meshColor(o)+'">'+captionFor(o)+'</b><small>限值 0.5% · 數值檢查</small><div class="sp"></div><button id="csv">構件 CSV</button><button id="rx">反力 CSV</button><button id="hist">網格 CSV</button><button id="json">完整 JSON</button><button id="expand">展開結果</button></div>'+
 '<div class="stats">'+stat('最大總位移',significant(r.peakMM,r.peakMM>=10?3:5),'mm')+stat('全構件最大 |σ|',significant(r.peakMPa),'MPa')+card3+stat('平衡殘差',r.residual.toExponential(1),'')+'</div>'+
 '<div class="audit-line"><span>力平衡 (外力 + 反力)　'+r.imbalance_kN.map(v=>v.toExponential(1)).join('，')+' kN</span><strong class="'+(o.probePassed==null?'mut':o.probePassed?'good':'bad')+'">'+probeStatus(o)+'</strong></div>'+comparison+
 '<div class="scroll"><table class="mesh-table"><thead><tr><th>分段</th><th>節點 / 元素</th><th>位移 mm</th><th>最大 |σ| MPa</th><th>峰值最大差異</th><th>起點 My (kN·m)</th><th>My 差異</th></tr></thead><tbody>'+mesh+'</tbody></table></div>'+
 '<div class="calc"><div class="measure">'+desc+(probe?'　My '+signed(r.my_kNm)+' kN·m':'')+'</div>'+
 (probe?'節點對梁起端的彎矩，沿局部 +y 依右手定則為正。局部 y = ('+groupValues(probe.localY)+')。<br>':'')+
 '總外力 (X, Y, Z)　'+groupValues(r.load_kN)+' kN<br>'+
 '總反力 (X, Y, Z)　'+groupValues(r.reaction_kN)+' kN<br>'+
 '對 N1 合矩　'+r.imbalance_kNm.map(v=>v.toExponential(2)).join('，')+' kN·m</div>'+
 '<div id="info">'+o.plan.method+'。'+why+'實際從 '+o.history[0].n+' 段起算。'+(hasStay?'鬆弛 '+r.slack.length+' 組'+(r.slack.length?' ('+r.slack.map(i=>'M'+(i+1)).join('、')+')':'')+'。':'')+(hasBeam?'梁端最大 |σ| 為 '+significant(r.beamMPa)+' MPa，僅計軸向與雙軸彎曲。':'')+(o.probe?o.limit||'':'軸桿或受拉索無彎矩，應另與解析解及平衡值核對。')+'數值檢查不代表設計安全。</div>';
 click('expand',magnify);
 const supportRows=model.nodes.map((node,i)=>node[3]==='free'?'':'<tr><td>N'+(i+1)+' · '+node[3]+'</td>'+r.reactions[i].map(value=>'<td>'+signed(value)+'</td>').join('')+'</tr>').join('');
 const supportTable=document.createElement('details');
 supportTable.innerHTML='<summary>逐點反力與支承力矩</summary><div class="scroll"><table><thead><tr><th>節點與約束</th><th>Rx kN</th><th>Ry kN</th><th>Rz kN</th><th>Mx kN·m</th><th>My kN·m</th><th>Mz kN·m</th></tr></thead><tbody>'+supportRows+'</tbody></table></div>';
 $('info').before(supportTable);
 const down=r.reactions.map((v,i)=>[i,v[2]]).filter(([i,z])=>model.nodes[i][3]=='z'&&z<-.001);
 if(down.length){let warn=document.createElement('div');warn.className='bad tiny';warn.textContent='向下反力 · '+down.slice(0,4).map(([i,z])=>(!manual&&[20,55].includes(i)?'P140 ':'')+'N'+(i+1)+' '+num(z,1)+' kN').join('、')+'。Z 約束可雙向傳力，請另核對抗拔條件。';$('info').before(warn)}
 click('json',()=>save('frame_result.json',JSON.stringify({...output,warning:warningText(),design_capacity_checked:false},null,2)));
 click('csv',()=>csv('elements',['element,member,i,j,type,N_kN,absSigma_MPa,My_i_local_kNm,My_j_local_kNm,axialStress_MPa',...r.elements.map(([i,j,t,l,f,s,end],k)=>[k+1,l+1,i+1,j+1,t,f,s,isAxial(t)?null:end[4],isAxial(t)?null:end[10],r.axialStress_MPa?.[k]].join(','))]));
 click('rx',()=>csv('reactions',['node,X_m,Y_m,Z_m,support,Rx_kN,Ry_kN,Rz_kN,Mx_kNm,My_kNm,Mz_kNm,Ux_mm,Uy_mm,Uz_mm',...r.reactions.map((f,i)=>[i+1,...model.nodes[i].slice(0,4),...f,...r.displ[i]].join(','))]));
 click('hist',()=>csv('refinement',[
  'subdivisions,nodes,elements,refined,peak_mm,peak_beam_MPa,peak_cable_kN,peak_change_pct,member,node,X_m,Y_m,Z_m,My_i_local_kNm,My_change_pct,Fx_kN,Fy_kN,Fz_kN,Rx_kN,Ry_kN,Rz_kN,net_Fx_kN,net_Fy_kN,net_Fz_kN,net_Mx_kNm,net_My_kNm,net_Mz_kNm,residual,peak_pass_final,probe_pass_final,peak_all_MPa,numerical_checks_passed_final,design_capacity_checked',
  ...output.history.map((h,i)=>[h.n,h.nodeCount,h.elementCount,h.refined,h.peakMM,h.beamMPa,h.linkMax,h.diff,...(probe?[probe.parent+1,probe.node+1,...probe.xyz_m]:Array(5).fill(null)),h.my_kNm,h.myChangePct,...h.load_kN,...h.reaction_kN,...h.imbalance_kN,...h.imbalance_kNm,h.residual,...(i===output.history.length-1?[ok,output.probePassed]:[null,null]),h.peakMPa,i===output.history.length-1?pass:null,false].join(','))]));
}
function invalidate(){epoch++;output=null;$('view').value='model';$('deform').hidden=true;$('factor').value=0;for(let i=1;i<4;i++)$('view').options[i].disabled=true;report();updateSel();draw()}
async function post(payload){
 const resp=await fetch('/frame',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 const o=await resp.json();
 if(!resp.ok)throw Error(o.error||'服務無法處理此模型。');
 return o
}
async function request(action){
 if(busy)return;
 requireApplied();
 if(action==='run'&&$('probe').value==='pick')throw Error('原彎矩測點已刪除或變更，請先重選梁端。');
 if(!manual&&action==='build'&&dirty)sel=null;
 if(action==='run'&&output)invalidate();
 const payload=manual?{action,model}:{action,bridge:params()}, stamp=++epoch;
 if(action==='run'){
   payload.start=$('start').value==='auto'?'auto':val('start');
   if($('probe').value!=='')payload.probe=val('probe');
 }
 const unlock=lockRequests();
 try{
 tell(action=='run'?'組裝剛度矩陣並覆核網格…':'正在建立模型…');
 let o=await post(payload);
 if(stamp!==epoch)return;

 exchange={schema:o.schema,units:o.units,version:o.version};
 model=o.model;baseSec??=clone(model.sections);dirty=false;sel=null;
 if(!manual){sample='bridge';isBridge=true}
 refreshHeader();
 if(action=='run'){
 output=o;for(let i=1;i<4;i++)$('view').options[i].disabled=false;
 $('view').options[3].disabled=!model.bars.some(b=>b[2]==='stay');$('view').value='stress';$('deform').hidden=false;
 tell(captionFor(o)+'。'+(o.probePassed==null?probeStatus(o)+'。':'')+'平衡殘差 '+o.result.residual.toExponential(2)+'。',meshColor(o)==='pending'?'pending':meshColor(o)==='bad')
 }else{output=null;probeMenu();tell(o.plan.method+'，建議從 '+o.plan.start+' 段起算。')}
 if(!manual)fit();report();updateSel();draw();if(innerWidth<=790&&action=='run')$('cv').scrollIntoView({block:'start'});
 }catch(err){if(stamp===epoch)throw err}finally{unlock()}
}
function clear(){sel=null;dirty=true;invalidate();split();tell('參數已變更，請重建或直接分析。');draw()}
fields.forEach(k=>$(k).oninput=clear);
click('run',()=>request('run'));click('build',()=>{invalidate();return request('build')});click('reset',()=>{$('start').value='auto';fields.forEach((k,i)=>$(k).value=defaults[i]);clear();return request('build')});
const xyz=['x','y','z'], forces=['fx','fy','fz'];
for(let [id,fields] of [['coords',xyz],['forces',forces]])$(id).innerHTML=fields.map(k=>'<label>'+k.toUpperCase()+(id=='forces'?' kN':' m')+'<input required type="number" step="any" id="'+k+'" min="'+(id==='forces'?-1e6:-5000)+'" max="'+(id==='forces'?1e6:5000)+'" value="0"></label>').join('');
$('type').innerHTML=Object.keys(types).map(k=>'<option value="'+k+'">'+types[k]+'</option>').join('');
$('secType').innerHTML=$('type').innerHTML;
function section(k=$('type').value){
 $('secType').value=k;
 let s=model.sections[k]||baseSec[k];
 const caption=model.sections[$('type').value];
 $('sectionHint').textContent=caption?'E = '+caption[0]+' GPa　·　A = '+caption[1]+' m²'+(isAxial($('type').value)?'　·　須填 0 線載':''):'此斷面未定義。請先在下方核對並套用。';
 $('sec').innerHTML=['E · GPa','A · m²','Iy · m⁴','Iz · m⁴','J · m⁴','cᵧ · m','cᶻ · m'].slice(0,isAxial(k)?2:7).map((name,i)=>'<label class="field">'+name+'<input required type="number" min="'+[.01,1e-6,1e-10,1e-10,1e-10,1e-10,1e-10][i]+'" max="'+[500,1e4,1e7,1e7,1e7,1e7,1e7][i]+'" step="any" id="s'+i+'" value="'+(model.sections[k]?s[i]:'')+'"></label>').join('')
}
$('type').onchange=()=>section();
$('secType').onchange=()=>section($('secType').value);
function endEdit(){
 pending=false;
 for(const item of document.querySelectorAll('[data-edit-lock]')){item.disabled=false;delete item.dataset.editLock}
}
const editGroups={node:['origin','x','y','z','fx','fy','fz','fix','newNode','editNode'],bar:['from','to','type','udl','newBar','editBar','linkMode'],section:['s0','s1','s2','s3','s4','s5','s6','apply']};
function beginEdit(key){
 epoch++;
 if(!pending){
   $('pairedResults').hidden=true;
   pending=key;
   for(const el of document.querySelectorAll('#manual :is(input,select,button),#ai,#load,#example')){
     if(el.id!=='discard'&&!editGroups[key].includes(el.id)&&!el.disabled){el.dataset.editLock=1;el.disabled=true}
   }
 }
 $('remove').disabled=true;if(output||busy)invalidate();
 $('reference').hidden=true;
 tell('編輯中，請先新增、更新、套用或取消編輯。')
}
function probeMenu(desired){
 $('probe').replaceChildren();
 for(let [id,[i,j,t]] of model.bars.entries()){
   if(isAxial(t))continue;
   $('probe').add(new Option('M'+(id+1)+' · N'+(i+1),String(id)));
 }
 if(!manual)$('probe').value='2';
 else if(desired==='pick'&&$('probe').length){
   $('probe').add(new Option('請重選梁端','pick'),0);
   $('probe').value='pick';
 }
 else if(desired!=null&&Array.from($('probe').options).some(op=>op.value===String(desired)))$('probe').value=String(desired);
 if(!$('probe').length)$('probe').add(new Option('無梁',''));
 $('probe').disabled=!$('probe').value;
}
for(const id of ['start','probe'])$(id).onchange=()=>{invalidate();tell('起始分段或測點已變更，請重新分析。')};
function endLink(){connect=false;firstNode=null;$('linkMode').classList.remove('on');$('linkMode').textContent='在圖上依序選兩個節點'}
click('linkMode',()=>{if(connect){endLink();return}connect=true;firstNode=null;$('linkMode').classList.add('on');$('linkMode').textContent='請選起點 · 再按取消';$('mesh').checked=true;draw()});
function fill(){endEdit();endLink();
 let opts=model.nodes.map((n,i)=>'<option value="'+i+'">N'+(i+1)+'</option>').join('');
 for(let k of ['node','from','to'])$(k).innerHTML=opts;
 $('member').innerHTML=model.bars.map(([a,b,t],i)=>'<option value="'+i+'">M'+(i+1)+' · '+types[t]+'　N'+(a+1)+' → N'+(b+1)+'</option>').join('');
 $('from').value=Math.max(model.nodes.length-2,0);$('to').value=model.nodes.length-1;
 if(!model.nodes.length){for(let id of [...xyz,...forces])$(id).value='';$('fix').value='free'}
 if(!model.bars.length){$('udl').value='';$('type').value='steel'}
 if(model.nodes.length){let n=model.nodes[0];xyz.forEach((a,j)=>$(a).value=n[j]);forces.forEach((a,j)=>$(a).value=n[j+4]);$('fix').value=n[3]}
 if(model.bars.length){let [a,b,t,q]=model.bars[0];$('from').value=a;$('to').value=b;$('type').value=t;$('udl').value=q}
 $('editNode').disabled=!opts;$('editBar').disabled=!model.bars.length;$('undo').disabled=!undo.length;
 section();updateSel()
}
function getInfo(k,i){
 if(!model)return '';
 let r=output?.result;
 if(k=='n'){
 let n=model.nodes[i]||r?.points[i];if(!n)return '';
 let res='N'+(i+1)+'　('+n.slice(0,3).map(x=>num(x,2)).join(', ')+') m';
 if(r){res+='\n位移 '+r.displ[i].map(x=>significant(x,4)).join(', ')+' mm';
 if(r.reactions[i]&&n[3]!='free')res+='\n反力 '+r.reactions[i].slice(0,3).map(x=>num(x,2)).join(', ')+' kN'}
 return res
 }
 let b=model.bars[i];if(!b)return '';
 let line='M'+(i+1)+' · '+types[b[2]]+'　N'+(b[0]+1)+' → N'+(b[1]+1);
 line+='\n長 '+num(Math.hypot(...xyz.map((_,j)=>model.nodes[b[1]][j]-model.nodes[b[0]][j])),2)+' m　線載 '+num(b[3],2)+' kN/m';
 if(r){let es=r.elements.filter(e=>e[3]==i);if(isAxial(b[2]))line+='\n有號軸應力 '+significant(r.axialStress_MPa[r.elements.indexOf(es[0])])+' MPa（拉為正）';else line+='\n起點局部 My '+num(es[0][6][4],3)+' kN·m';line+='\n最大 |σ| '+significant(Math.max(...es.map(e=>e[5])),3)+' MPa　'+(r.slack.includes(i)?'鬆弛':'首段 N '+num(es[0][4])+' kN')}
 return line
}
function updateSel(){
 $('locate').disabled=!sel;$('remove').disabled=!!pending||!sel;$('inspect').hidden=!sel;
 let line=sel?getInfo(...sel):'';$('inspect').textContent=line;$('pick').textContent=line?line.replaceAll('\n','　'):'點選節點或構件查看數值';
}
function choose(k,i){
 sel=[k,+i];updateSel();
 if(manual){
 if(k=='n'&&model.nodes[i]){
 let n=model.nodes[i];$('node').value=i;xyz.forEach((a,j)=>$(a).value=n[j]);forces.forEach((a,j)=>$(a).value=n[j+4]);$('fix').value=n[3]
 }else if(k=='b'){
 let [a,b,t,q]=model.bars[i];$('member').value=i;$('from').value=a;$('to').value=b;$('type').value=t;$('udl').value=q;section()
 }}
 draw()
}
$('node').onchange=()=>choose('n',+$('node').value);$('member').onchange=()=>choose('b',+$('member').value);
function snapshot(){
 return clone({model,sample,isBridge,sourceName,referenceModel,probe:$('probe').value,start:$('start').value});
}
function remember(){
 const previous=manual?snapshot():savedManual;
 if(previous)undo.push(previous);
 if(undo.length>25)undo.shift()
}
function commit(fitView=false,desired=$('probe').value){
 sel=null;dirty=false;invalidate();fill();probeMenu(desired);refreshHeader();if(fitView)fit();draw();tell('模型已更新。請重新分析。')
}
function restore(snap){
 ({model,sample,isBridge,sourceName,referenceModel}=clone(snap));
 $('start').value=snap.start;commit(true,snap.probe)
}
function markCustom(){
 if(sample!=='custom'){sourceName=headerName()+' · 已修改';sample='custom'}
 referenceModel=null;
}
function edit(fitView=false,desired=$('probe').value){
 markCustom();commit(fitView,desired);
 if($('probe').value==='pick')tell('原彎矩測點已刪除或變更，請先重選梁端。',true);
}
function switchMode(isManual){
 endLink();manual=isManual;$('auto').hidden=manual;$('manual').hidden=!manual;$('ai').classList.toggle('on',!manual);$('man').classList.toggle('on',manual);
 $('run').textContent=manual?'加密網格與分析　→':'自動建模與分析　→';document.querySelector('.body').scrollTop=0
}
let savedManual=null,pending=false;
function requireApplied(){if(manual&&(pending||connect))throw Error('資料尚未套用。請先新增、更新、套用斷面或取消編輯。')}
click('discard',()=>{let prev=sel;fill();refreshHeader();if(prev)choose(...prev);else{updateSel();draw()}tell('已取消未套用的編輯。')});
$('manual').addEventListener('input',ev=>{
 const id=ev.target.id,key=Object.keys(editGroups).find(k=>editGroups[k].includes(id));
 if(!key)return;
 if(key!=='bar')endLink();
 beginEdit(key)
});

click('origin',()=>{
 beginEdit('node');
 for(const id of [...xyz,...forces])$(id).value=0;
 tell('座標與節點力已設為 0。請核對支承並新增或更新。')
});
click('man',()=>{
 if(manual||!model)return;
 if(dirty&&!savedManual)throw Error('請先重建橋梁模型再轉入手動編輯。');
 switchMode(true);
 if(savedManual)restore(savedManual);
 else{sample='custom';sourceName='淡江大橋 · 手動編輯';isBridge=true;referenceModel=null;commit(true)}
 tell('可編輯目前模型，或從上方載入合成算例。')
});
click('sendManual',()=>{
 if(dirty||busy||!model)throw Error('請先完成橋梁重建。');
 remember();switchMode(true);sample='custom';sourceName='淡江大橋 · 手動編輯';isBridge=true;referenceModel=null;
 commit(true);tell('已複製目前橋梁。可逐項修改節點、支承、載重和斷面。')
});
async function bridgeMode(){
 if(busy||!manual)return;
 requireApplied();savedManual=snapshot();switchMode(false);sample='bridge';isBridge=true;az=-.35;el=.26;refreshHeader();$('start').value='auto';clear();await request('build')
}
click('ai',bridgeMode);
function replaceModel(nodes,bars,name='手動模型'){
 remember();switchMode(true);
 sample='custom';sourceName=name;isBridge=false;referenceModel=null;
 model={nodes,bars,sections:clone(baseSec)};
 $('start').value='auto';$('fix').value='free';$('type').value='steel';
 commit(true,null);if(nodes.length)choose('n',nodes.length-1)
}
click('blank',()=>replaceModel([],[]));
click('portal',()=>{
 let n=[],b=[];for(let z of [0,4])for(let [x,y] of [[0,0],[8,0],[8,5],[0,5]])n.push([x,y,z,z?'free':'base',z?5:0,0,0]);
 for(let i=0;i<4;i++){b.push([i,i+4,'steel',0],[i+4,4+(i+1)%4,'steel',8])}
 replaceModel(n,b,'空間剛架')
});
click('undo',()=>{if(undo.length){restore(undo.pop());tell('已復原上一步。請重新分析。')}});
click('remove',()=>{
 requireApplied();if(!sel)return;let [k,i]=sel;
 if(k=='n'&&model.bars.some(b=>b[0]==i||b[1]==i))throw Error('請先刪除相連的構件。');
 const previous=model.bars[Number($('probe').value)];
 remember();
 if(k==='b')model.bars.splice(i,1);
 else{model.nodes.splice(i,1);for(let b of model.bars)for(let j=0;j<2;j++)if(b[j]>i)b[j]--}
 const next=model.bars.indexOf(previous);
 edit(true,next<0?'pick':next)
});
for(let fresh of [true,false]){
 click(fresh?'newNode':'editNode',()=>{
 let i=fresh?model.nodes.length:val('node'),n=[...xyz.map(val),$('fix').value,...forces.map(val)];
 if(i>=150||model.nodes.some((v,k)=>k!=i&&xyz.every((_,j)=>n[j]==v[j])))throw Error('座標重複或超過 150 個節點。');
 remember();model.nodes[i]=n;edit(true);choose('n',i);if(fresh){$('from').value=Math.max(0,i-1);$('to').value=i}
 });
 click(fresh?'newBar':'editBar',()=>{
 let i=fresh?model.bars.length:val('member'),a=val('from'),b=val('to'),t=$('type').value,q=val('udl');
 if(i>=260||a==b||model.bars.some(([x,y],k)=>k!=i&&((x==a&&y==b)||(x==b&&y==a))))throw Error('起終點重複或構件已存在。');
 if(!model.sections[t])throw Error('尚未定義此斷面。請先取消編輯並套用斷面。');
 if(isAxial(t)&&q)throw Error('軸桿與受拉索的線載須為 0。');
 const old=model.bars[i];
 const moved=old&&$('probe').value===String(i)&&(old[0]!==a||old[1]!==b||isAxial(t));
 remember();model.bars[i]=[a,b,t,q];edit(false,moved?'pick':$('probe').value);choose('b',i)
 })
}

click('apply',()=>{
 let k=$('secType').value;
 let s=(model.sections[k]||baseSec[k]).map((v,i)=>$('s'+i)?val('s'+i):v);
 remember();model.sections[k]=s;edit();section(k)
});
function save(name,body){let a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(body instanceof Blob?body:new Blob([body]));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2500)}
function csv(name,rows){save(name+'.csv','\ufeff'+rows.map((s,i)=>s+','+(i?warningText():'scope')).join('\r\n'))}

click('save',()=>{
 requireApplied();
 if(dirty||!model)throw Error('請先重建模型。');
 if($('probe').value==='pick')throw Error('請先重選彎矩測點。');
 save('structure.json',JSON.stringify({
  ...exchange,model,bridge:manual?null:params(),warning:warningText(),
  start:$('start').value==='auto'?'auto':val('start'),
  probe:$('probe').value!==''?{parent:val('probe')}:null
 },null,2))
});
async function acceptModel(p,stamp,name='custom'){
 if(stamp!==epoch)return;
 const o=await post({action:'check',model:p?.model??p});
 if(stamp!==epoch)return;
 requireApplied();remember();switchMode(true);
 sample=name;model=o.model;referenceModel=samples[name]?JSON.stringify(model):null;
 isBridge=!!p.bridge||p.warning===bridgeWarning||
  (!groups[keyOf(name)]&&model.bars.some(b=>b[2]==='deck')&&model.bars.some(b=>b[2]==='stay'));
 sourceName=isBridge?'淡江大橋 · 匯入模型':'匯入模型';
 $('start').value=[1,2,4,8,16,32,64].includes(p.start)?String(p.start):'auto';
 const desired=Number.isInteger(p.probe?.parent)?p.probe.parent:null;
 commit(true,desired);
 if(groups[keyOf(name)]){
  const group=groups[keyOf(name)];
  $('loads').checked=false;$('mesh').checked=false;az=group[5];el=group[6];fit();
 }else if(samples[name]){
  $('loads').checked=true;az=name==='space_truss'?-.48:-.24;el=name==='space_truss'?.36:.22;
  if(model.nodes.length)choose('n',model.nodes.length-1);
 }
 tell('已載入'+headerName()+'，請核對條件再分析。'+(undo.length?'可用復原返回前一模型。':''))
}
async function loadSample(name){
 if(busy)return;
 requireApplied();
 if(name==='bridge')return bridgeMode();
 if(!Object.hasOwn(samples,name)&&!Object.hasOwn(groups,keyOf(name)))throw Error('請選擇合成算例。');
 const unlock=lockRequests(),stamp=++epoch;
 try{
  $('example').value=sample;
  tell('正在載入並核對算例…');
  const resp=await fetch('/examples/'+name+'.json');
  if(!resp.ok)throw Error('找不到算例檔案。');
  await acceptModel(await resp.json(),stamp,name);
 }catch(err){if(stamp===epoch)throw err}finally{unlock()}
}
$('example').onchange=async()=>{
 const value=$('example').value;
 try{await loadSample(value)}catch(err){tell(err.message,true)}
 finally{$('example').value=sample}
};
click('cant',()=>loadSample('cantilever'));
click('load',()=>{requireApplied();$('file').click()});
$('file').onchange=async()=>{
 if(busy){$('file').value='';return}
 const unlock=lockRequests(),stamp=++epoch;
 try{
  requireApplied();
  const f=$('file').files[0];if(!f)return;
  if(f.size>2100000)throw Error('檔案超過 2.1 MB。');
  const res=await fetch('/import',{method:'POST',headers:{'Content-Type':'application/json'},body:f});
  const imported=await res.json();
  if(!res.ok)throw Error(imported.error||'無法核對匯入的檔案。');
  await acceptModel(imported,stamp);
 }catch(e){if(stamp===epoch)tell(e.message,true)}finally{$('file').value='';unlock()}
};
click('dxf',()=>{requireApplied();
 if(dirty||!model.bars.length)throw Error('請先建立有效構件。');
 let s=[0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,6,0,'ENDSEC',0,'SECTION',2,'ENTITIES',999,[...warningText()].map(ch=>'\\U+'+ch.charCodeAt(0).toString(16).toUpperCase().padStart(4,'0')).join('')];
 model.bars.forEach(([i,j,t],k)=>{s.push(0,'LINE',5,(256+k).toString(16),100,'AcDbEntity',8,t.toUpperCase(),100,'AcDbLine');for(let [l,n] of [i,j].entries())for(let a=0;a<3;a++)s.push(10*(a+1)+l,model.nodes[n][a])});
 save('frame_m.dxf',[...s,0,'ENDSEC',0,'EOF',''].join('\r\n'))
});
const sub=(a,b)=>a.map((v,i)=>v-b[i]),add=(a,b)=>a.map((v,i)=>v+b[i]),mul=(a,k)=>a.map(v=>v*k),dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>mul(a,1/(Math.hypot(...a)||1));
function line(a,b,col,w=1,dash=[]){ctx.beginPath();ctx.setLineDash(dash);ctx.moveTo(...a.slice(0,2));ctx.lineTo(...b.slice(0,2));ctx.strokeStyle=col;ctx.lineWidth=w;ctx.stroke();ctx.setLineDash([])}
function poly(v,col,edge){ctx.beginPath();v.forEach(p=>ctx.lineTo(p[0],p[1]));ctx.closePath();ctx.fillStyle=col;ctx.fill();if(edge){ctx.strokeStyle=edge;ctx.lineWidth=.6;ctx.stroke()}}
function circ(p,r,col){ctx.fillStyle=col;ctx.beginPath();ctx.arc(p[0],p[1],r,0,Math.PI*2);ctx.fill()}
function label(a,t,col='#294b5e',size=12){ctx.fillStyle=col;ctx.font='600 '+size+'px Segoe UI,Microsoft JhengHei,sans-serif';ctx.fillText(t,a[0],a[1])}
const palette=['#244697','#0088c8','#06ad90','#f5ce54','#e96731','#9c164a'];
function tint(col,f){return '#'+col.slice(1).match(/../g).map(c=>Math.min(255,Math.round(parseInt(c,16)*f)).toString(16).padStart(2,'0')).join('')}
function ramp(f){let v=Math.min(.999999,Math.max(0,f))*5,i=Math.floor(v);return '#'+[1,3,5].map(j=>Math.round((1-v+i)*parseInt(palette[i].slice(j,j+2),16)+(v-i)*parseInt(palette[i+1].slice(j,j+2),16)).toString(16).padStart(2,'0')).join('')}
function fit(){zoom=1;pan=[0,0];draw()}
let shownFactor=0;
function draw(){
 if(!model)return;let W=c.clientWidth,H=c.clientHeight,pr=Math.min(2,devicePixelRatio);
 if(W<90||H<180)return;c.width=W*pr;c.height=H*pr;ctx.setTransform(pr,0,0,pr,0,0);ctx.lineCap='round';ctx.lineJoin='round';
 let r=output?.result,view=$('view').value,P=r?.points||model.nodes.map(n=>n.slice(0,3)),v=shownFactor;
 if($('factor').checkValidity()){shownFactor=v=$('factor').valueAsNumber;$('factorHint').textContent=''}
 else $('factorHint').textContent='需 0–5000，保留前值';
 v=Math.max(0,Math.min(v,5000));let deformed=P.map((p,i)=>r?add(p,mul(r.displ[i],v/1000)):p);
 let ex=[Math.cos(az),Math.sin(az),0],ey=[Math.sin(az)*Math.sin(el),-Math.cos(az)*Math.sin(el),-Math.cos(el)],ez=cross(ey,ex);
 let proj=p=>[dot(p,ex),dot(p,ey),dot(p,ez)],bounds=(ps,j)=>[Math.min(...ps.map(p=>p[j])),Math.max(...ps.map(p=>p[j]))];
 let ref=P.length?P:[[0,0,0],[8,6,4]],raw=ref.map(proj),[x0,x1]=bounds(raw,0),[y0,y1]=bounds(raw,1);
 let length=Math.max(.001,...[0,1,2].map(j=>{let [a,b]=bounds(ref,j);return b-a})),sc=zoom*Math.min((W-76)/Math.max(x1-x0,length*.1),(H-(W<580?186:Math.min(160,H*.49)))/Math.max(y1-y0,length*.13));
 let to=p=>{let [x,y,d]=proj(p);return [(x-(x0+x1)/2)*sc+W/2+pan[0],(y-(y0+y1)/2)*sc+H*(W<=580?.5:.47)+pan[1],d]};
 let grid=10**Math.floor(Math.log10(length/4));while(grid*sc<24)grid*=2;while(grid*sc>120)grid/=2;
 let z=bounds(ref,2)[0],xc=grid*Math.round((bounds(ref,0)[0]+bounds(ref,0)[1])/2/grid);
 const yc=grid*Math.round((bounds(ref,1)[0]+bounds(ref,1)[1])/2/grid);
 for(let i=-32;i<=32;i++){let g=i*grid,h=grid*32;line(to([xc+g,yc-h,z]),to([xc+g,yc+h,z]),'#9cb4c32b',.7);line(to([xc-h,yc+g,z]),to([xc+h,yc+g,z]),'#9cb4c32b',.7)}
 $('caption').textContent=manual?headerName():dirty?'參數已變更 · 預覽尚未更新':'淡江大橋 · 主跨與背跨';
 $('count').textContent=P.length+' 節點　'+(r?.elementCount||model.bars.length)+' 元素　/　'+(v?'變形 × '+v:'原始幾何');
 hits=[];dots=[];let points=deformed.map(to), list=r?r.elements:model.bars.map(([i,j,t],k)=>[i,j,t,k,0,0]),faces=[];
 let mx=r?({stress:r.peakMPa,disp:r.peakMM,cable:r.linkMax})[view]:0;
 const grad=x=>ramp(x/(mx||1));
 if(v)model.bars.forEach(([i,j])=>line(to(P[i]),to(P[j]),'#98a8b7',1,[3,4]));
 for(let [i,j,t,k,n,s] of list){
 let A=points[i],B=points[j],u=deformed[i],b=deformed[j],active=sel&&sel[0]=='b'&&sel[1]===k;
 let col=active?'#c32982':view=='stress'?grad(s):view=='cable'?(t=='stay'?grad(n):'#b0c1cb'):view=='disp'?grad(Math.max(Math.hypot(...r.displ[i]),Math.hypot(...r.displ[j]))):colors[t];
 hits.push([A,B,k]);let d=(A[2]+B[2])/2;
 if(isAxial(t)){faces.push([d,()=>line(A,B,col,t==='truss'?6:active?3.7:view=='model'?1.55:2.15,r?.slack.includes(k)?[4,4]:[])]);continue}
 let x=unit(sub(b,u)),y=unit(cross(Math.abs(x[2])<.9999?[0,0,1]:[0,1,0],x)),zz=cross(x,y);
 let sec=model.sections[t],sy=Math.max(1.6/sc,Math.min(sec[5],length*.035)),sz=Math.max(1.6/sc,Math.min(sec[6],length*.035));
 let ring=p=>[[1,1],[-1,1],[-1,-1],[1,-1]].map(([m,n])=>to(add(p,add(mul(y,sy*m),mul(zz,sz*n)))));
 let verts=ring(u).concat(ring(b));
 for(let [f,ids] of [[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]].entries()){
 let a=ids.map(l=>verts[l]),depth=a.reduce((v,p)=>v+p[2]/4,0);
 faces.push([depth,()=>poly(a,view=='model'?tint(col,[.84,.84,1.32,.89,.72,1][f]):col,view=='model'?'#14394c50':null)])
 }}
 faces.sort((a,b)=>a[0]-b[0]).forEach(f=>f[1]());
 if($('mesh').checked)points.forEach(p=>{circ(p,2.7,'#fff');circ(p,1.8,'#0e4558')});
 function arrow(p,d){let a=unit(d),start=sub(p,mul(a,26)),other=[-a[1],a[0]];line(start,p,'#c76022',1.6);poly([p,add(sub(p,mul(a,7)),mul(other,3)),sub(sub(p,mul(a,7)),mul(other,3))],'#c76022')}
 model.nodes.forEach((n,i)=>{
 let p=points[i];dots.push([p,i]);
 if(n[3]!='free'&&$('supports').checked){
 let [x,y]=p;
 if(n[3]==='base'){line([x-6,y-12],[x-6,y+12],'#ac5609',3);for(let j=-11;j<=11;j+=5)line([x-6,y+j],[x-12,y+j+4],'#ac5609',1.5)}
 else if(n[3]=='xy'){line([x-7,y],[x+7,y],'#b7600a',3);line([x-7,y-4],[x-7,y+4],'#b7600a',2);line([x+7,y-4],[x+7,y+4],'#b7600a',2)}
 else{poly([[x,y],[x-6,y+10],[x+6,y+10]],'#f4ab57','#88450e');line([x-8,y+12],[x+8,y+12],'#894b20',1.5)}
 }
 if($('loads').checked&&n.slice(4).some(Boolean))arrow(p,proj(n.slice(4)).slice(0,2));
 if(manual&&model.nodes.length<30){circ(p,4,'white');circ(p,3,'#0c6670');const pos=[p[0]+6,p[1]-7];ctx.font='600 12px Segoe UI';ctx.strokeStyle='#ffffffed';ctx.lineWidth=3;ctx.strokeText('N'+(i+1),...pos);label(pos,'N'+(i+1))}
 if(sel&&sel[0]=='n'&&sel[1]==i){circ(p,6,'#c32982');circ(p,3,'white')}
 });
 if($('loads').checked)model.bars.forEach(([i,j,t,q])=>{if(q)arrow(mul(add(points[i],points[j]),.5),[0,Math.sign(q)])});
 if(H>344&&!manual&&Math.abs(ex[0])>.58&&P.length>=70&&el<1.2){
 for(let [i,l] of [[0,'P120'],[12,'P130'],[20,'P140']]){let [x,y]=points[i==12?21:i];if(i==12)y=Math.max(y,points[56][1]);if(y+44>H-78&&x<240){label([x-34,y-38],l,'#3e6173',11);continue;}line([x,y+15],[x,y+29],'#6a8190');label([x-14,y+44],l,'#3e6173',11)}
 }
 let origin=[W-58,H-49];
 for(let [p,col,name] of [[[1,0,0],'#b04d36','X'],[[0,1,0],'#087c65','Y'],[[0,0,1],'#235caa','Z']]){
 let vec=proj(p).slice(0,2);if(Math.hypot(...vec)<.12)continue;
 line(origin,add(origin,mul(vec,28)),col,2);label(add(add(origin,mul(vec,37)),[-4,4]),name,col)
 }
 $('legend').innerHTML=view=='model'?(manual?'模型單位 m　·　格距 '+grid+' m':'<b style="color:#16445d">━ 主梁</b>　<b style="color:#00837e">━ 等效索</b>　<b style="color:#48657b">━ 塔柱</b>'):'<b>'+({stress:'元素最大正應力絕對值 · MPa',disp:'元素兩端最大總位移 · mm',cable:'索拉力 · kN'})[view]+'</b><div class="scale"></div><div class="trow"><span>0</span><span>'+significant(mx/2)+'</span><span>'+significant(mx)+'</span></div>';
}
function hit(x,y){
 let best=8,found=null;
 for(let [p,i] of dots){let d=Math.hypot(p[0]-x,p[1]-y);if(d<best){best=d;found=['n',i]}}
 if(found)return found;
 for(let [p,q,k] of hits){let a=p.slice(0,2),b=q.slice(0,2),v=sub(b,a),u=sub([x,y],a),t=Math.max(0,Math.min(1,dot(u,v)/(dot(v,v)||1))),d=Math.hypot(...sub(u,mul(v,t)));if(d<best){best=d;found=['b',k]}}
 return found
}
c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,az,el,...pan,e.shiftKey||e.button===2];$('tip').hidden=true};
c.oncontextmenu=e=>e.preventDefault();
c.onpointermove=e=>{
 if(drag){let [x,y,a,l,x0,y0,m]=drag,dx=e.clientX-x,dy=e.clientY-y;
 if(m)pan=[x0+dx,y0+dy];else{az=a+dx*.006;el=Math.min(Math.PI/2,Math.max(-1.52,l+dy*.006))}draw();return}
 let x=e.offsetX,y=e.offsetY,h=hit(x,y),t=$('tip');t.hidden=!h;if(!h)return;t.textContent=getInfo(...h);t.style.left=Math.max(2,Math.min(x+12,c.clientWidth-t.offsetWidth-4))+'px';t.style.top=Math.max(0,Math.min(y+14,c.clientHeight-t.offsetHeight-6))+'px'
};
c.onpointerup=e=>{if(drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<4){let h=hit(e.offsetX,e.offsetY);if(connect&&manual){
 if(h?.[0]=='n'){
 beginEdit('bar');if(firstNode==null){firstNode=h[1];$('from').value=firstNode;$('linkMode').textContent='請選終點 · 再按取消';choose(...h)}
 else{$('to').value=h[1];endLink();tell('端點已選，檢查斷面與線載後按新增構件。');choose(...h)}
 }else tell('請選擇原模型節點。',true)
 }else if(pending){tell('資料尚未套用，請先更新或取消編輯。',true)}else if(h)choose(...h);else{sel=null;updateSel();draw()}}drag=null};
c.onpointercancel=()=>drag=null;c.onpointerleave=()=>$('tip').hidden=true;
function scale(x,at=null){
 const old=zoom;zoom=Math.min(10000,Math.max(.08,zoom*x));
 const center=[c.clientWidth*.5,c.clientHeight*(c.clientWidth<=580?.5:.47)];
 const delta=sub(at||center,center);
 pan=add(delta,mul(sub(pan,delta),zoom/old));draw();
}
c.onwheel=e=>{e.preventDefault();scale(Math.exp(-.001*e.deltaY),[e.offsetX,e.offsetY])};
click('locate',()=>{
 if(!sel)return;
 const [k,i]=sel;
 const pts=k==='n'?[dots[i][0]]:hits.filter(v=>v[2]===i).flatMap(v=>v.slice(0,2));
 if(!pts.length)return;
 const a=pts[0],b=pts.at(-1);
 const center=[c.clientWidth*.5,c.clientHeight*.5];
 const point=mul(add(a.slice(0,2),b.slice(0,2)),.5);
 const factor=k==='n'?2.5:Math.min((c.clientWidth-94)/Math.max(3,Math.abs(a[0]-b[0])),(c.clientHeight-135)/Math.max(3,Math.abs(a[1]-b[1])),50);
 scale(factor,point);pan=add(pan,sub(center,point));draw()
});
click('minus',()=>scale(.8));click('plus',()=>scale(1.25));click('fit',fit);
for(let [k,a,l] of [['iso',-.35,.26],['front',0,0],['top',0,Math.PI/2]])click(k,()=>{az=a;el=l;fit()});
for(let k of ['view','mesh','loads','supports','factor'])$(k).oninput=draw;
click('png',()=>{requireApplied();if(dirty)throw Error('請先重建模型。');val('factor');
 collapse();if($('expand'))$('expand').textContent='展開結果';
 draw();if(!c.clientWidth||!c.clientHeight)throw Error('請先顯示模型視窗。');
 let t=document.createElement('canvas');t.width=c.width;t.height=c.height;let g=t.getContext('2d');g.fillStyle='#f3f7f8';g.fillRect(0,0,t.width,t.height);g.drawImage(c,0,0);g.scale(t.width/c.clientWidth,t.height/c.clientHeight);g.font='bold 14px Microsoft JhengHei';g.fillStyle='#102c3d';g.fillText($('caption').textContent+' / '+$('view').selectedOptions[0].text,14,24);g.font='12px Microsoft JhengHei';g.fillText($('count').textContent+' · 研究示範',14,43);g.fillText(warningText(),14,61);
 if($('view').value!='model'){let gr=g.createLinearGradient(14,0,194,0);palette.forEach((p,i)=>gr.addColorStop(i/5,p));g.fillStyle=gr;g.fillRect(14,c.clientHeight-31,180,8);g.fillStyle='#102c3d';g.fillText('0 — '+$('legend').lastChild.lastChild.textContent+'  '+$('legend').firstChild.textContent,14,c.clientHeight-7)}
 t.toBlob(b=>save('frame.png',b))});
new ResizeObserver(draw).observe(c);
split();report();
for(const id of ['example','man','load'])$(id).disabled=true;
request('build').catch(e=>tell(e.message,true)).finally(()=>{
 if(baseSec)for(const id of ['example','man','load'])$(id).disabled=false;
});
