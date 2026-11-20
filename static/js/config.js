/* config.js - Configuración, variables compartidas y funciones de ayuda */

/* ============ CONFIGURACIÓN ============
   API_URL: cuando tengas tu backend (Flask), pon aquí la dirección, por ejemplo
   "http://localhost:5000/api/estadisticas". Si es null, la página corre en MODO DEMOSTRACIÓN.
   El JSON esperado:
   { "total":120, "buenas":115, "danadas":5, "botellas_por_min":42,
     "defectos":{"tapa":2,"etiqueta":2,"deformada":1},
     "por_hora":[{"b":50,"d":2}, ... 24 elementos, índice = hora del día],
     "eventos":[{"hora":"14:32:10","ok":false,"detalle":"Tapa faltante"}] }
*/
const CONFIG = { API_URL: "/api/estadisticas", POLL_MS: 1000 };

const $ = id => document.getElementById(id);
const nombres = { tapa:"Tapa", etiqueta:"Etiqueta", deformada:"Botella deformada" };
const detalles = { tapa:"Tapa faltante o floja", etiqueta:"Etiqueta defectuosa", deformada:"Botella deformada" };

let S = { total:0, buenas:0, danadas:0, rate:0, defectos:{tapa:0,etiqueta:0,deformada:0},
          porHora:Array.from({length:24},()=>({b:0,d:0})), eventos:[] };
const t0 = Date.now();
const pad = n => String(n).padStart(2,"0");
const fmt = n => n.toLocaleString("es-MX");
const horaTxt = d => `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
