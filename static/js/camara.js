/* camara.js - Video en vivo y herramientas de entrenamiento */
/* ---------- Cámara en vivo y entrenamiento (solo bajo demanda) ---------- */
const video = $("video"), camMsg = $("camMsg");
const VACIO = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";
$("camBtn").addEventListener("click",()=>{
  const abrir = !$("camwrap").classList.contains("open");
  $("camwrap").classList.toggle("open",abrir);
  $("camBtn").textContent = abrir ? "Ocultar cámara" : "Mostrar cámara";
  $("camBtn").classList.toggle("sec",abrir);
  if(abrir){
    camMsg.hidden = false; camMsg.textContent = "Conectando con la cámara…";
    video.src = "/video_feed?" + Date.now();
    setTimeout(()=>{ camMsg.hidden = true; $("live").hidden = false; }, 900);
  } else {
    video.src = VACIO; $("live").hidden = true;   // corta la transmisión
  }
});
async function api(url, body){
  const r = await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body||{})});
  return r.json();
}
const nota = t => { $("tnota").textContent = t; };
$("tCap").onclick = async()=>{ nota((await api("/api/capturar",{categoria:$("tCat").value})).mensaje); actualizar(); };
$("tEnt").onclick = async()=>{
  $("tEnt").disabled = true; nota("Entrenando…");
  nota((await api("/api/entrenar")).mensaje); $("tEnt").disabled = false; actualizar();
};
$("tPausa").onclick = async()=>{ await api("/api/conteo",{activo: !(S.sistema||{}).conteo_activo}); actualizar(); };
function pintarSistema(){
  const s = S.sistema || {};
  $("tPausa").textContent = s.conteo_activo ? "Pausar conteo" : "Reanudar conteo";
  $("tFotos").textContent = "Fotos: " + Object.entries(s.fotos||{}).map(([k,v])=>`${k} ${v}`).join(" · ");
}
