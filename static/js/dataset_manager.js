(() => {
const $ = id => document.getElementById(id);
const split = $("split"), gallery = $("gallery"), canvas = $("canvas"), ctx = canvas.getContext("2d");
const status = $("status"), title = $("imageTitle");
let images = [], current = null, boxes = [], photo = new Image(), drawing = false, start = null, draft = null;
const classNames = ["botella", "tapa_faltante", "etiqueta_mala", "deformada"];
const colors = ["#46d9a0", "#ffbd4a", "#ff6b6b", "#65a8ff"];
function say(message, error=false){status.textContent=message;status.style.color=error?"#ff8585":"var(--ok)"}
function point(e){const r=canvas.getBoundingClientRect();return {x:(e.clientX-r.left)*canvas.width/r.width,y:(e.clientY-r.top)*canvas.height/r.height}}
function paint(){
 if(!photo.complete||!photo.naturalWidth)return;
 ctx.clearRect(0,0,canvas.width,canvas.height);ctx.drawImage(photo,0,0);
 boxes.forEach((b,i)=>{const x=(b.x-b.w/2)*canvas.width,y=(b.y-b.h/2)*canvas.height,w=b.w*canvas.width,h=b.h*canvas.height,c=colors[b.class_id];ctx.strokeStyle=c;ctx.lineWidth=Math.max(2,canvas.width/500);ctx.strokeRect(x,y,w,h);ctx.fillStyle=c;ctx.font="bold 15px system-ui";ctx.fillText(classNames[b.class_id],x+3,Math.max(16,y-5));});
 if(draft){ctx.strokeStyle=colors[Number($("classId").value)];ctx.lineWidth=2;ctx.setLineDash([6,4]);ctx.strokeRect(draft.x,draft.y,draft.w,draft.h);ctx.setLineDash([])}
 $("undo").disabled=!boxes.length;$("clear").disabled=!boxes.length;$("save").disabled=!current;
}
function selectImage(item){
 current=item;boxes=item.boxes.map(b=>({...b}));photo=new Image();photo.onload=()=>{canvas.width=photo.naturalWidth;canvas.height=photo.naturalHeight;paint()};
 photo.src=item.url;title.textContent=item.name;say(item.annotated?"Anotaciones cargadas.":"Imagen sin anotaciones.");
 [...gallery.children].forEach(el=>el.classList.toggle("active",el.dataset.name===item.name));
}
async function load(){
 say("Cargando imágenes…");const r=await fetch("/api/dataset/images?split="+encodeURIComponent(split.value));const data=await r.json();
 if(!r.ok){say(data.error||"No se pudo cargar.",true);return}
 images=data.images;gallery.innerHTML="";$("count").textContent=images.length+" fotografías";
 images.forEach(item=>{const b=document.createElement("button");b.className="thumb";b.dataset.name=item.name;b.innerHTML='<img alt=""><span></span>';b.querySelector("img").src=item.url;b.querySelector("span").innerHTML="<strong></strong><small></small>";b.querySelector("strong").textContent=item.name;b.querySelector("small").textContent=item.annotated?item.boxes.length+" cajas guardadas":"Sin etiquetar";b.onclick=()=>selectImage(item);gallery.appendChild(b)});
 if(current){const found=images.find(i=>i.name===current.name);if(found){selectImage(found);return}}
 if(images.length)selectImage(images[0]);else{current=null;boxes=[];ctx.clearRect(0,0,canvas.width,canvas.height);title.textContent="No hay fotografías en este conjunto";say("Sube fotografías para comenzar.");paint()}
}
canvas.addEventListener("pointerdown",e=>{if(!current)return;drawing=true;start=point(e);draft={x:start.x,y:start.y,w:0,h:0};canvas.setPointerCapture(e.pointerId);paint()});
canvas.addEventListener("pointermove",e=>{if(!drawing)return;const p=point(e);draft={x:Math.min(start.x,p.x),y:Math.min(start.y,p.y),w:Math.abs(p.x-start.x),h:Math.abs(p.y-start.y)};paint()});
canvas.addEventListener("pointerup",()=>{if(!drawing)return;drawing=false;if(draft&&draft.w>5&&draft.h>5){boxes.push({class_id:Number($("classId").value),x:(draft.x+draft.w/2)/canvas.width,y:(draft.y+draft.h/2)/canvas.height,w:draft.w/canvas.width,h:draft.h/canvas.height})}draft=null;paint()});
$("undo").onclick=()=>{boxes.pop();paint()};$("clear").onclick=()=>{boxes=[];paint()};
$("save").onclick=async()=>{if(!current)return;say("Guardando…");const r=await fetch("/api/dataset/annotations",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({split:split.value,name:current.name,boxes})});const data=await r.json();if(!r.ok){say(data.error||"No se pudo guardar.",true);return}say("Guardado: "+data.file+" · "+data.count+" cajas");await load()};
$("refresh").onclick=load;split.onchange=()=>{current=null;load()};
$("upload").onclick=async()=>{const files=$("files").files;if(!files.length){say("Selecciona fotografías primero.",true);return}const form=new FormData();form.append("split",split.value);[...files].forEach(f=>form.append("images",f));say("Subiendo fotografías…");const r=await fetch("/api/dataset/upload",{method:"POST",body:form});const data=await r.json();if(!r.ok){say(data.error||"Error al subir.",true);return}$("files").value="";say("Subidas: "+data.saved.length);current=null;await load()};
load();
})();