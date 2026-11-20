/* exportar.js - Exportar el historial de hoy a CSV */
/* ---------- Exportar historial a CSV ---------- */
$("csv").onclick = ()=>{
  const l = ["hora,aprobadas,dañadas"].concat(S.porHora.map((x,i)=>pad(i)+":00,"+x.b+","+x.d),
    ["","hora,resultado,detalle"], S.eventos.map(x=>x.hora+","+(x.ok?"aprobada":"rechazada")+","+x.detalle));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff"+l.join("\n")],{type:"text/csv"}));
  a.download = "historial_"+new Date().toISOString().slice(0,10)+".csv"; a.click();
};
