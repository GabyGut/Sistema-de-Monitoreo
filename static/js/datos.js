/* datos.js - Pide las estadísticas al backend (o simula datos) y calcula el estado del sistema */
/* ---------- Datos: API real o demostración ---------- */
async function actualizar(){
  try{
    const r = await fetch(CONFIG.API_URL,{cache:"no-store"});
    if(r.status===401){ location.href = "/login"; return; }   // sesión vencida
    const j = await r.json();
    S = { total:j.total, buenas:j.buenas, danadas:j.danadas, rate:j.botellas_por_min||0,
          defectos:j.defectos, porHora:j.por_hora, eventos:(j.eventos||[]).slice().reverse() };
    S.sistema = j.sistema || {}; setStatus(true); render(); pintarSistema();
  }catch(e){ setStatus(false); }
}
function setStatus(on){
  const s = S.sistema || {};
  let t = "EN OPERACIÓN", ok = on;
  if(!on) t = "SIN CONEXIÓN";
  else if(!s.camara_ok){ t = "SIN CÁMARA"; ok = false; }
  else if(!s.fondo){ t = "FALTA CALIBRAR FONDO"; ok = false; }
  else if(!s.modelo){ t = "FALTA ENTRENAR"; ok = false; }
  else if(!s.conteo_activo){ t = "CONTEO PAUSADO"; ok = false; }
  $("status").classList.toggle("off",!ok); $("statusTxt").textContent = t;
}

function demoInicial(){
  const h = new Date().getHours();
  for(let i=0;i<=h;i++){
    const tot = i===h ? 20 : 1500+Math.floor(Math.random()*300);
    const d = Math.round(tot*(0.02+Math.random()*0.03));
    S.porHora[i] = {b:tot-d, d};
    S.total += tot; S.danadas += d; S.buenas += tot-d;
    const k = Object.keys(nombres);
    for(let j=0;j<d;j++) S.defectos[k[Math.floor(Math.random()*3)]]++;
  }
}
function demoTick(){
  const d = new Date(), malo = Math.random() < 0.05, h = d.getHours();
  S.total++; S.rate = 40 + Math.floor(Math.random()*6);
  let detalle = "Botella aprobada";
  if(malo){
    const k = Object.keys(nombres)[Math.floor(Math.random()*3)];
    S.danadas++; S.defectos[k]++; S.porHora[h].d++; detalle = detalles[k];
  } else { S.buenas++; S.porHora[h].b++; }
  S.eventos.unshift({hora:horaTxt(d), ok:!malo, detalle});
  S.eventos.length = Math.min(S.eventos.length, 30);
  render();
}

if(CONFIG.API_URL){ actualizar(); setInterval(actualizar, CONFIG.POLL_MS); }
else {
  demoInicial(); render(); setInterval(demoTick, 1400);
  $("foot").innerHTML = '<span class="demo">MODO DEMOSTRACIÓN</span> · los datos son simulados hasta conectar el sistema de visión';
}
