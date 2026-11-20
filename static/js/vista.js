/* vista.js - Dibuja los indicadores, la gráfica por hora, los defectos y los eventos */
/* ---------- Render ---------- */
function render(){
  $("total").textContent = fmt(S.total);
  $("buenas").textContent = fmt(S.buenas);
  $("danadas").textContent = fmt(S.danadas);
  $("rate").textContent = `${S.rate} botellas/min`;
  const pb = S.total ? (S.buenas/S.total*100) : 0;
  $("pctBuenas").textContent = `${pb.toFixed(1)} % del total`;
  $("pctDanadas").textContent = `${(S.total?100-pb:0).toFixed(1)} % de rechazo`;

  const max = Math.max(1, ...S.porHora.map(h=>h.b+h.d));
  const hNow = new Date().getHours();
  $("chart").innerHTML = S.porHora.map((h,i)=>{
    const tot = h.b+h.d;
    return `<div class="bar ${i===hNow?"now":""}" data-tip="${pad(i)}:00 · ${tot} (${h.d} dañadas)">
      <i class="b" style="height:${h.d/max*100}%"></i><i class="g" style="height:${h.b/max*100}%"></i></div>`;
  }).join("");

  const dt = Object.values(S.defectos).reduce((a,b)=>a+b,0);
  $("defTotal").textContent = `${dt} en total`;
  $("defs").innerHTML = Object.keys(nombres).map(k=>{
    const v = S.defectos[k]||0, p = dt? v/dt*100 : 0;
    return `<div class="def"><div class="row"><span>${nombres[k]}</span><span>${v} · ${p.toFixed(0)} %</span></div>
      <div class="track"><div class="fill" style="width:${p}%"></div></div></div>`;
  }).join("");

  $("log").innerHTML = S.eventos.slice(0,8).map(e=>
    `<li><span class="tag ${e.ok?"ok":"bad"}">${e.ok?"OK":"DEFECTO"}</span><span>${e.detalle}</span><time>${e.hora}</time></li>`
  ).join("") || `<li style="color:var(--mut)">Esperando botellas…</li>`;
}
