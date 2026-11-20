/* telemetria.js - Telemetría del equipo, salud y alertas */
/* ---------- Telemetría y alertas ----------
   Ruta esperada: GET /api/telemetria -> {"vibracion":0.42,"temperatura":38.5,"corriente":1.8}
   Si no responde, se simula y la tarjeta lo indica. Ajusta umbrales (w = advertencia, c = crítico) aquí. */
const TEL_URL = "/api/telemetria";
const LIM = {
  vibracion:{n:"Vibración del motor",u:"g",w:.6,c:1,d:2,b:.35},
  temperatura:{n:"Temperatura del motor",u:"°C",w:55,c:70,d:1,b:40},
  corriente:{n:"Corriente de la banda",u:"A",w:2.5,c:3.5,d:2,b:1.8}};
const HT = {vibracion:[],temperatura:[],corriente:[]};
let T = {}, telSim = false;
const nv = (k,v) => v>=LIM[k].c ? 2 : v>=LIM[k].w ? 1 : 0;
async function telemetria(){
  try{ const r = await fetch(TEL_URL,{cache:"no-store"}); if(!r.ok) throw 0; T = await r.json(); telSim = false; }
  catch(e){ telSim = true; T = {};
    for(const k in LIM){ const p = HT[k].slice(-1)[0] ?? LIM[k].b;
      T[k] = Math.max(0, p+(LIM[k].b-p)*.05+(Math.random()-.5)*LIM[k].b*.12); } }
  for(const k in LIM){ HT[k].push(+T[k]||0); if(HT[k].length>40) HT[k].shift(); }
  pintarTel();
}
function alertasAct(){
  const a = [], s = S.sistema || {};
  if(s.camara_ok === false) a.push([2,"Sin imagen de la cámara","Revisa la conexión de la cámara."]);
  if(S.total>=10 && S.danadas/S.total>.1) a.push([1,"Rechazo alto: "+(S.danadas/S.total*100).toFixed(1)+" %","Revisa el defecto más frecuente."]);
  for(const k in LIM){ const n = nv(k,+T[k]||0);
    if(n) a.push([n, LIM[k].n+(n==2?" crítica":" elevada")+": "+(+T[k]).toFixed(LIM[k].d)+" "+LIM[k].u, "Normal hasta "+LIM[k].w+" "+LIM[k].u+"."]); }
  return a;
}
function pintarTel(){
  $("tel").innerHTML = Object.keys(LIM).map(k=>{
    const L = LIM[k], v = +T[k]||0, n = nv(k,v), h = HT[k], mx = Math.max(L.c*1.1,...h);
    const pts = h.map((y,i)=>(i/39*100).toFixed(1)+","+(30-y/mx*28).toFixed(1)).join(" ");
    return `<div class="card kpi ${["ok","warn","bad"][n]}" style="padding:14px"><div class="lbl">${L.n}</div>
      <div class="val" style="font-size:30px">${v.toFixed(L.d)} <small style="font-size:14px;color:var(--mut)">${L.u}</small></div>
      <div class="sub">${["Normal","Elevada","Crítica"][n]}</div>
      <svg viewBox="0 0 100 30" preserveAspectRatio="none" style="width:100%;height:36px;margin-top:6px"><polyline points="${pts}" fill="none" stroke="var(--acc)" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg></div>`;
  }).join("");
  let p = 0; for(const k in LIM){ const n = nv(k,+T[k]||0); p += n==2 ? 35 : n==1 ? 12 : 0; }
  const sc = Math.max(0,100-p);
  $("salTxt").textContent = sc+" %"; $("salBar").style.width = sc+"%";
  $("salBar").style.background = sc>80 ? "var(--ok)" : sc>50 ? "var(--warn)" : "var(--bad)";
  $("telSim").innerHTML = telSim ? '<span class="demo">simulado</span>' : "en vivo";
  const a = alertasAct();
  $("nAle").textContent = a.length+(a.length==1?" activa":" activas");
  $("alertas").innerHTML = a.map(x=>`<li title="${x[2]}"><span class="tag ${x[0]==2?"bad":"warn"}">${x[0]==2?"CRÍTICA":"AVISO"}</span><span>${x[1]}</span></li>`).join("")
    || '<li style="color:var(--mut)">Sin alertas. La línea opera con normalidad.</li>';
}
telemetria(); setInterval(telemetria, CONFIG.POLL_MS);
