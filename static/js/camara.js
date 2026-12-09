
/* Cámara y herramientas de inspección YOLO */

const video = $("video");
const camMsg = $("camMsg");

const VACIO =
    "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";


$("camBtn").addEventListener("click", () => {

    const abrir =
        !$("camwrap").classList.contains("open");

    $("camwrap").classList.toggle(
        "open",
        abrir
    );

    $("camBtn").textContent = abrir
        ? "Ocultar cámara"
        : "Mostrar cámara";

    $("camBtn").classList.toggle(
        "sec",
        abrir
    );

    if (abrir) {

        camMsg.hidden = false;

        camMsg.textContent =
            "Conectando con la cámara…";

        video.src =
            "/video_feed?" + Date.now();

        pintarSistema();

    } else {

        video.src = VACIO;

        $("live").hidden = true;

        camMsg.hidden = true;

    }
});


async function api(url, body) {

    const respuesta = await fetch(url, {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify(body || {})

    });

    if (respuesta.status === 401) {

        location.href = "/login";

        throw new Error("Sesión vencida");

    }

    const datos = await respuesta.json();

    if (!respuesta.ok) {

        throw new Error(
            datos.mensaje || "Error del servidor"
        );

    }

    return datos;
}


const nota = texto => {

    $("tnota").textContent = texto;

};


// =====================================
// CAPTURAR FOTOGRAFÍA
// =====================================

$("tCap").onclick = async () => {

    $("tCap").disabled = true;

    try {

        const resultado = await api(
            "/api/capturar",
            {
                categoria: $("tCat").value
            }
        );

        nota(resultado.mensaje);

        actualizar();

    } catch (error) {

        nota(error.message);

    } finally {

        $("tCap").disabled = false;

    }
};


// =====================================
// VERIFICAR MODELOS YOLO
// =====================================

$("tEnt").onclick = async () => {

    $("tEnt").disabled = true;

    nota("Verificando modelos YOLO…");

    try {

        const resultado = await api(
            "/api/entrenar"
        );

        nota(resultado.mensaje);

        actualizar();

    } catch (error) {

        nota(error.message);

    } finally {

        $("tEnt").disabled = false;

    }
};


// =====================================
// MODOS DE INSPECCIÓN AUTOMÁTICA Y MANUAL
// =====================================

async function cambiarModoInspeccion(modo, botonId) {
    const boton = $(botonId);
    boton.disabled = true;

    try {
        const resultado = await api("/api/inspeccion", { modo });
        nota(resultado.mensaje);
        await actualizar();
    } catch (error) {
        nota(error.message);
    } finally {
        boton.disabled = false;
    }
}

$("tAutomatica").onclick = () =>
    cambiarModoInspeccion("automatica", "tAutomatica");

$("tManualIniciar").onclick = () =>
    cambiarModoInspeccion("manual", "tManualIniciar");

$("tManualDetener").onclick = () =>
    cambiarModoInspeccion("detenida", "tManualDetener");


// =====================================
// PAUSAR O REANUDAR CONTEO
// =====================================

$("tPausa").onclick = async () => {

    $("tPausa").disabled = true;

    try {

        await api(
            "/api/conteo",
            {
                activo: !S.sistema.conteo_activo
            }
        );

        actualizar();

    } catch (error) {

        nota(error.message);

    } finally {

        $("tPausa").disabled = false;

    }
};


// =====================================
// ESTADO DEL SISTEMA
// =====================================

function pintarSistema() {

    const s = S.sistema || {};

    $("tPausa").textContent = s.conteo_activo
        ? "Pausar conteo"
        : "Reanudar conteo";

    const modo = s.modo_inspeccion || "detenida";
    $("tAutomatica").classList.toggle("stop", modo === "automatica");
    $("tAutomatica").textContent = modo === "automatica"
        ? "Revisión automática activa"
        : "Revisión automática";

    $("tManualIniciar").disabled = modo === "manual";
    $("tManualDetener").disabled = modo !== "manual";
    $("tManualIniciar").classList.toggle("sec", modo === "manual");

    const fotos = Object.entries(
        s.fotos || {}
    )
        .map(([categoria, cantidad]) =>
            `${categoria}: ${cantidad}`
        )
        .join(" · ");

    $("tFotos").textContent =
        "Fotos: " + fotos;

    if ($("camwrap").classList.contains("open")) {

        $("live").hidden = !s.camara_ok;

        camMsg.hidden = Boolean(s.camara_ok);

        if (!s.camara_ok) {

            camMsg.textContent =
                "Esperando conexión con la cámara…";

        }

    }

    if (s.error) {

        nota(
            "Error de inspección: " + s.error
        );

    }
}
