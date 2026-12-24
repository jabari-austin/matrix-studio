"use strict";
const $ = id => document.getElementById(id);
const on = (id, action) => $(id).onclick = action;
const main = document.querySelector("main");
let key = location.hash.slice(1) || localStorage.getItem("matrixKey");
if(location.hash) history.replaceState(null,"","/");
let draft, saved, statusData, selected, editRow, changed=false, busy=false;
let previewAt=0, toastTimer, dragID, calibrationA;
const custom = ["card","ticker","countdown","art"];
const icons = {clock:"12",weather:"°F",forecast:"3D",month:"31",week:"7D",day_of_year:"365",sunlight:"☀",analog:"◷",health:"°C",moon:"◐",binary:"01",rain:"%",card:"Aa",countdown:"T−",ticker:"→",art:"▦"};
const palette=["#a3f3cb","#81ccff","#c0abff","#ffbd79","#ef9cb3"];
const angleNames={right:"Right",left:"Left",up:"Up",down:"Down"};
const clone = obj => JSON.parse(JSON.stringify(obj));

function toast(message){
  $("toast").textContent=message; $("toast").hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").hidden=true,4000);
}
async function api(path, body={}){
  const res=await fetch("/"+path,{method:"POST",headers:{Authorization:"Bearer "+key,
    "Content-Type":"application/json"},body:JSON.stringify(body),signal:AbortSignal.timeout(15000)});
  const data=await res.json();
  if(!res.ok) throw Error(data.error || "Request failed");
  return data;
}
async function connect(){
  try{
    saved=await api("state");draft=clone(saved);
    localStorage.setItem("matrixKey",key);$("auth").close();main.hidden=false;
    build();poll();
  }catch(e){$("authError").textContent=e.message;if(!$("auth").open)$("auth").showModal();}
}
$("auth").oncancel=e=>e.preventDefault();
$("login").onsubmit=e=>{e.preventDefault();key=$("secret").value.trim();connect()};
on("logout",()=>{localStorage.removeItem("matrixKey");location.reload()});

function paint(frame){
  const c=$("panel"), w=frame.width, h=2048/w, ctx=c.getContext("2d");
  c.className=w===32?"tall":"wide";
  c.width=w*8;c.height=h*8;ctx.fillStyle="#050608";ctx.fillRect(0,0,c.width,c.height);
  const raw=atob(frame.pixels);
  for(let i=0;i<2048;i++){
    const j=3*i;
    ctx.fillStyle="rgb("+[0,1,2].map(n=>Math.max(19,raw.charCodeAt(j+n))).join(",")+")";
    ctx.beginPath();ctx.arc(i%w*8+4,Math.floor(i/w)*8+4,3.25,0,Math.PI*2);ctx.fill();
  }
  $("size").textContent=w+" × "+h;
}
function showLive(){
  const live=statusData?.live;
  $("source").textContent=live?"Live output":"Panel stopped";
  $("follow").disabled=true;
  $("now").textContent=saved.blank?"Blanked":saved.rows.find(r=>r.id===live?.id)?.name || "No active screen";
  if(live) paint(live);else paint({width:32,pixels:btoa("\0".repeat(6144))});
  $("notice").textContent=live?.error || (live?"":"Use Preview while the display service is stopped.");
}
async function preview(){
  const id=selected;if(!id)return;
  const row=draft.rows.find(r=>r.id===id);if(!row)return;
  try{
    const frame=await api("preview",{program:draft,id,elapsed:(performance.now()-previewAt)/1000});
    if(selected!==id)return;
    paint(frame);$("source").textContent="Draft preview";$("now").textContent=row.name;
    $("follow").disabled=false;
    $("notice").textContent="Preview only · "+angleNames[draft.angle]+" mount";
  }catch(e){$("notice").textContent=e.message;}
}
function select(id){
  selected=id;previewAt=performance.now();
  document.querySelectorAll(".row").forEach(el=>el.classList.toggle("preview",el.dataset.id===id));
  id?preview():showLive();
}
on("follow",()=>select(null));
async function poll(){
  try{
    statusData=await api("status");
    const s=statusData, live=s.live;
    $("connection").textContent=live?"Online":"Standby";
    $("metrics").textContent=(s.temperature??"–")+" °C   ·   "+Math.floor(s.uptime/3600)+"h "+Math.floor(s.uptime%3600/60)+"m up   ·   "+(live?live.level+"% LED":"Stopped");
    $("weather").textContent=s.weather?("Baltimore · "+(s.stale?"Stale ":"Updated ")+s.weather.slice(11,16)):"Weather offline";
    $("sensor").textContent=s.pose?"Stable axis "+s.pose:"No stable reading. Manual orientation remains available.";
    if(!changed && live && live.revision>saved.revision && !$("editor").open){
      saved=await api("state");draft=clone(saved);build();
    }
    if(!selected)showLive();else if(!document.hidden)await preview();
  }catch(e){$("connection").textContent="Offline";$("notice").textContent=e.message;}
  setTimeout(poll,document.hidden?10000:1500);
}

function mark(){
  changed=JSON.stringify(draft)!==JSON.stringify(saved);
  $("dirty").textContent=changed?"Unsaved":"Saved";
  $("dirty").style.color=changed?"#ffc26a":"";
  $("apply").disabled=$("undo").disabled=!changed || busy;
  const enabled=draft.rows.filter(r=>r.enabled);
  $("total").textContent=enabled.length+" active · "+enabled.reduce((s,r)=>s+Number(r.seconds),0)+" sec per cycle";
  for(const id of ["next","back","blank","hold"])$(id).disabled=changed||busy;
  $("blank").textContent=saved.blank?"Show":"Blank";
  $("hold").textContent=saved.hold?"Resume":"Pin screen";
}
async function save(program){
  if(busy)return;
  busy=true;mark();
  try{
    saved=await api("save",{program});draft=clone(saved);
    selected=null;build();showLive();toast("Saved on the Pi");
  }catch(e){toast(e.message);}
  finally{busy=false;mark();}
}
on("apply",()=>save(draft));
on("undo",()=>{draft=clone(saved);select(null);build()});
function transport(step){
  const p=clone(saved),ids=p.rows.filter(r=>r.enabled).map(r=>r.id);
  const current=selected || p.hold || statusData?.live?.id;
  if(step===0 && p.hold)p.hold="";
  else{
    if(selected && !ids.includes(selected))return toast("Enable this screen first");
    p.hold=ids[(Math.max(0,ids.indexOf(current))+step+ids.length)%ids.length];
  }
  p.blank=false;save(p);
}
on("next",()=>transport(1));on("back",()=>transport(-1));on("hold",()=>transport(0));
on("blank",()=>save({...saved,blank:!saved.blank}));

function move(id,to){
  const list=draft.rows, from=list.findIndex(r=>r.id===id);
  if(from<0 || to<0 || to>=list.length)return;
  list.splice(to,0,list.splice(from,1)[0]);rows();mark();
}
function rows(){
  $("rows").replaceChildren();
  draft.rows.forEach((r,i)=>{
    const el=document.createElement("div");el.className="row";
    el.dataset.id=r.id;el.classList.toggle("preview",selected===r.id);
    el.classList.toggle("off",!r.enabled);
    el.innerHTML='<span class="grip" draggable="true">⠿</span><button class="screen"><i class="icon"></i><span></span></button><span class="time"><input type="number" min="1" max="3600">s</span><div class="shift"><button>↑</button><button>↓</button></div><input type="checkbox">';
    const icon=el.querySelector("i"),color=palette[i%palette.length];
    icon.textContent=icons[r.kind];icon.style.color=color;icon.style.background=color+"17";
    el.querySelector(".screen span").textContent=(draft.hold===r.id?"◆ ":"")+r.name;
    el.querySelector(".screen").onclick=()=>select(r.id);
    const [secs,toggle]=el.querySelectorAll("input");
    secs.value=r.seconds;secs.ariaLabel=r.name+" seconds";
    secs.oninput=()=>{r.seconds=Number(secs.value);mark()};
    toggle.checked=r.enabled;toggle.ariaLabel="Enable "+r.name;
    toggle.onchange=()=>{r.enabled=toggle.checked;if(!r.enabled && draft.hold===r.id)draft.hold="";rows();mark()};
    const [up,down]=el.querySelectorAll(".shift button");
    up.disabled=!i;down.disabled=i===draft.rows.length-1;
    up.ariaLabel="Move "+r.name+" up";down.ariaLabel="Move "+r.name+" down";
    up.onclick=()=>move(r.id,i-1);down.onclick=()=>move(r.id,i+1);
    el.querySelector(".grip").ondragstart=e=>{dragID=r.id;e.dataTransfer.setData("text/plain",r.id)};
    el.ondragover=e=>{e.preventDefault();el.classList.add("over")};
    el.ondragleave=()=>el.classList.remove("over");
    el.ondrop=e=>{e.preventDefault();move(dragID,i);dragID=null};
    if(custom.includes(r.kind)){
      const b=document.createElement("button");b.textContent="Edit";b.className="edit";
      b.onclick=()=>edit(r);el.insertBefore(b,toggle);
    }
    $("rows").append(el);
  });
}
function settings(){
  $("levels").replaceChildren();
  for(const [k,text] of Object.entries({day_percent:"Day",night_percent:"Night",dim_at:"Dim at",brighten_at:"Brighten at"})){
    const label=document.createElement("label"), control=document.createElement("input"), val=document.createElement("b");
    const range=k.endsWith("percent");control.type=range?"range":"time";
    if(range){control.min=1;control.max=100}
    control.value=draft.panel[k];control.ariaLabel=text;label.textContent=text;
    val.textContent=range?control.value+"%":"";
    control.oninput=()=>{draft.panel[k]=range?Number(control.value):control.value;if(range)val.textContent=control.value+"%";mark()};
    label.append(control);if(range)label.append(val);$("levels").append(label);
  }
  $("angles").replaceChildren();
  for(const [a,name] of Object.entries(angleNames)){
    const b=document.createElement("button");b.textContent=name;
    b.classList.toggle("selected",draft.angle===a);
    b.onclick=()=>{draft.angle=a;draft.auto=false;settings();mark();select(selected||statusData?.live?.id||draft.rows[0].id)};
    $("angles").append(b);
  }
  $("orientation").textContent=(["right","left"].includes(draft.angle)?"Portrait · 32 × 64":"Landscape · 64 × 32")+(draft.auto?" · Auto enabled":"");
  $("auto").checked=draft.auto;$("auto").disabled=!draft.calibration;
  $("auto").onchange=()=>{draft.auto=$("auto").checked;settings();mark()};
}
function build(){rows();settings();mark()}
on("calA",()=>{calibrationA=statusData?.pose;toast(calibrationA?"First pose captured":"No stable reading")});
on("calB",()=>{
  const b=statusData?.pose;
  if(!b||!calibrationA||Math.abs(b)===Math.abs(calibrationA))return toast("Capture two perpendicular poses");
  draft.calibration=[calibrationA,b];draft.auto=true;settings();mark();toast("Calibrated · Apply to save");
});
document.querySelectorAll("nav button").forEach(btn=>btn.onclick=()=>{
  document.querySelectorAll("nav button").forEach(b=>{b.classList.toggle("selected",btn===b);$(b.dataset.tab).hidden=b!==btn});
});

function fields(){
  const k=$("kind").value;
  $("artFields").hidden=k!=="art";$("colors").hidden=k==="art";
  $("lineLabel").hidden=k==="art";$("captionLabel").hidden=k!=="card";
  $("dateLabel").hidden=k!=="countdown";$("date").required=k==="countdown";
  $("line").maxLength=k==="ticker"?90:8;$("line").required=k!=="art";

  $("editorNote").textContent=k==="ticker"?"Up to 90 characters. Allow about one second per two letters.":k==="art"?"Images are scaled in your browser.":"Up to eight letters or digits per line. Text scales to fit.";
}
function edit(r=null){
  editRow=r;$("form").reset();$("editTitle").textContent=r?"Edit screen":"New screen";
  $("kind").value=r?.kind||"card";$("kind").disabled=!!r;
  $("name").value=r?.name||"";$("duration").value=r?.seconds||6;
  $("line").value=r?.text||"";$("caption").value=r?.caption||"";
  $("date").value=r?.date||"";$("ink").value=r?.color||"#a3f3cb";$("bg").value=r?.bg||"#000000";
  $("assets").textContent=r?.images?"Saved versions: "+Object.keys(r.images).join(", "):"";
  $("remove").hidden=!r;fields();$("editor").showModal();
}
on("add",()=>edit());on("cancel",()=>$("editor").close());$("kind").onchange=fields;
on("remove",()=>{
  if(!confirm("Remove this screen from the draft?"))return;
  draft.rows=draft.rows.filter(r=>r.id!==editRow.id);
  if(draft.hold===editRow.id)draft.hold="";
  $("editor").close();select(null);build();
});
async function upload(file,width){
  if(file.size>5*1024*1024 || !["image/png","image/jpeg","image/webp"].includes(file.type))throw Error("Choose PNG, JPEG or WebP under 5 MB");
  const img=await createImageBitmap(file), c=document.createElement("canvas");
  c.width=width;c.height=2048/width;
  const ctx=c.getContext("2d"), scale=Math.min(c.width/img.width,c.height/img.height);
  const w=Math.max(1,Math.round(img.width*scale)),h=Math.max(1,Math.round(img.height*scale));
  ctx.fillStyle="black";ctx.fillRect(0,0,c.width,c.height);ctx.imageSmoothingEnabled=false;
  ctx.drawImage(img,Math.floor((c.width-w)/2),Math.floor((c.height-h)/2),w,h);img.close();
  const bytes=ctx.getImageData(0,0,c.width,c.height).data;
  let raw="";for(let i=0;i<bytes.length;i+=4)raw+=String.fromCharCode(bytes[i],bytes[i+1],bytes[i+2]);
  return (await api("image",{width,pixels:btoa(raw)})).asset;
}
$("form").onsubmit=async e=>{
  e.preventDefault();$("commit").disabled=true;
  try{
    const r={id:editRow?.id||"user_"+Date.now(),name:$("name").value.trim(),kind:$("kind").value,
      enabled:true,seconds:Number($("duration").value),color:$("ink").value,bg:$("bg").value,
      text:$("line").value.toUpperCase(),caption:$("caption").value.toUpperCase(),date:$("date").value};
    if(!r.name || (r.kind!=="ticker" && r.text.length>8))throw Error("Check the name and line lengths");
    if(r.kind==="art"){
      r.images={...editRow?.images};
      for(const [id,w] of [["tall",32],["wide",64]]){
        if($(id).files[0])r.images[id]=await upload($(id).files[0],w);
      }
      if(!Object.keys(r.images).length)throw Error("Select an image first");
    }
    if(editRow)Object.assign(editRow,r);else draft.rows.push(r);
    $("editor").close();build();select(r.id);
    if(innerWidth<850)window.scrollTo({top:0,behavior:"smooth"});
  }catch(e){$("editorNote").textContent=e.message;}
  finally{$("commit").disabled=false;}
};
if(key)connect();else $("auth").showModal();
