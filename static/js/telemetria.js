/* Telemetría SIMEL: solo datos entregados por el hardware real. */
const TEL_URL="/api/telemetria";
let T={};
const esc=v=>String(v??"—").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
async function telemetria(){
 try{
  const r=await fetch(TEL_URL,{cache:"no-store"});
  if(r.status===401){location.href="/login";return;}
  const d=await r.json();
  if(!r.ok||!d.ok)throw new Error(d.error||"Telemetría no disponible");
  T=d;
  pintarTel();
 }catch(e){
  T={error:e.message};
  pintarTel();
 }
}
function pintarTel(){
 const root=$("tel"),items=[];
 const temp=T.temperatura||{};
 items.push({name:"Temperatura DS18B20",value:temp.ok&&Number.isFinite(Number(temp.valor))?Number(temp.valor).toFixed(2)+" °C":"Sin conexión",detail:temp.ok?"Lectura real del sensor":"No hay lectura válida",ok:!!temp.ok});
 const vib=T.vibracion||{};
 if(vib.ok){
  const s=vib.sensores||{};
  for(const [key,label] of [["sensor_1","Vibración · sensor 1"],["sensor_2","Vibración · sensor 2"]]){
   const x=s[key]||{};
   items.push({name:label,value:Number(x.eventos_10s??0)+" eventos / 10 s",detail:x.vibracion_detectada?"Vibración detectada": "Sin pulsos recientes",ok:true,alert:!!x.excesiva});
  }
 }else items.push({name:"Sensores SW-420",value:"Sin conexión",detail:vib.error||"No hay lectura de los sensores",ok:false});
 const pump=T.bomba||{};
 items.push({name:"Bomba peristáltica",value:pump.ok?(pump.encendida?"Encendida":"Apagada"):"Sin conexión",detail:pump.ok?("Orden GPIO22 · modo: "+(pump.modo||"—")):(pump.error||"Estado no disponible"),ok:!!pump.ok,alert:!!pump.error});
 const serv=T.servos||{};
 items.push({name:"Servomotores MG995",value:serv.ok?(serv.running?"En movimiento":"Detenidos"):"Sin conexión",detail:serv.ok?("Orden de movimiento · velocidad: "+(serv.speed??"—")+"/10"):(serv.error||"Estado no disponible"),ok:!!serv.ok});
 root.innerHTML=items.map(x=>'<article class="card kpi '+(x.alert?"bad":x.ok?"ok":"warn")+'" style="padding:14px;min-width:0"><div class="lbl">'+esc(x.name)+'</div><div class="val" style="font-size:clamp(19px,2vw,27px);overflow-wrap:anywhere">'+esc(x.value)+'</div><div class="sub">'+esc(x.detail)+'</div><span class="tag '+(x.alert?"bad":x.ok?"ok":"warn")+'">'+(x.alert?"Alerta":x.ok?"Disponible":"Sin datos")+'</span></article>').join("");
 const healthy=items.filter(x=>x.ok).length;
 const score=Math.round(healthy/items.length*100);
 $("salTxt").textContent=score+" %";
 $("salBar").style.width=score+"%";
 $("salBar").style.background=score>=80?"var(--ok)":score>=50?"var(--warn)":"var(--bad)";
 $("telSim").textContent=T.actualizado?"Lecturas reales · "+new Date(T.actualizado).toLocaleTimeString("es-MX"):"Esperando hardware";
 const alerts=items.filter(x=>!x.ok||x.alert);
 $("nAle").textContent=alerts.length+(alerts.length===1?" activa":" activas");
 $("alertas").innerHTML=alerts.map(x=>'<li><span class="tag '+(x.alert?"bad":"warn")+'">'+(x.alert?"ALERTA":"SIN DATOS")+'</span><span>'+esc(x.name)+": "+esc(x.detail)+'</span></li>').join("")||'<li style="color:var(--mut)">Sin alertas de hardware.</li>';
}
telemetria();
setInterval(telemetria,2000);
