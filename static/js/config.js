
/* Configuración general del sistema YOLO */

const CONFIG = {
    API_URL: "/api/estadisticas",
    POLL_MS: 1000
};

const $ = id => document.getElementById(id);

const nombres = {
    buenas: "Botella en buen estado",
    deformada: "Botella deformada",
    etiqueta_mala: "Etiqueta defectuosa",
    nivel_alto: "Nivel de llenado alto",
    nivel_bajo: "Nivel de llenado bajo",
    tapa_faltante: "Tapa faltante",
    tapa_mal_colocada: "Tapa mal colocada"
};

const detalles = {
    ...nombres
};

let S = {
    total: 0,
    buenas: 0,
    danadas: 0,
    revision: 0,
    rate: 0,

    defectos: {
        deformada: 0,
        etiqueta_mala: 0,
        nivel_alto: 0,
        nivel_bajo: 0,
        tapa_faltante: 0,
        tapa_mal_colocada: 0
    },

    porHora: Array.from(
        { length: 24 },
        () => ({ b: 0, d: 0, r: 0 })
    ),

    eventos: [],
    sistema: {},
    ultimoResultado: null
};

const t0 = Date.now();

const pad = n => String(n).padStart(2, "0");

const fmt = n => Number(n || 0).toLocaleString("es-MX");

const horaTxt = d =>
    `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

function escaparHTML(valor) {
    return String(valor ?? "").replace(
        /[&<>"']/g,
        caracter => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[caracter]
    );
}
