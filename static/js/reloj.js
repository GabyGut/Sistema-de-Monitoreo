/* reloj.js - Reloj, fecha y tiempo desde que se abrió la página */
/* ---------- Reloj y tiempo activo ---------- */
$("axis").innerHTML = Array.from({length:24},(_,i)=>`<span>${i%3===0?pad(i):""}</span>`).join("");
setInterval(()=>{
  const d = new Date();
  $("hora").textContent = horaTxt(d);
  $("fecha").textContent = d.toLocaleDateString("es-MX",{weekday:"long",day:"numeric",month:"long",year:"numeric"});
  const s = Math.floor((Date.now()-t0)/1000);
  $("uptime").textContent = `${pad(Math.floor(s/3600))}:${pad(Math.floor(s%3600/60))}:${pad(s%60)}`;
},1000);
