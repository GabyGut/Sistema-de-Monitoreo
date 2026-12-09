
/* Comunicación con el servidor Flask */

let consultando = false;

async function actualizar() {

    if (consultando) return;

    consultando = true;

    try {

        const respuesta = await fetch(
            CONFIG.API_URL,
            { cache: "no-store" }
        );

        if (respuesta.status === 401) {
            location.href = "/login";
            return;
        }

        if (!respuesta.ok) {
            throw new Error("Error de conexión");
        }

        const j = await respuesta.json();

        S = {
            total: j.total || 0,
            buenas: j.buenas || 0,
            danadas: j.danadas || 0,
            revision: j.revision || 0,

            rate: j.botellas_por_min || 0,

            defectos: j.defectos || {},

            porHora: Array.from(
                { length: 24 },
                (_, i) => ({
                    b: j.por_hora?.[i]?.b || 0,
                    d: j.por_hora?.[i]?.d || 0,
                    r: j.por_hora?.[i]?.r || 0
                })
            ),

            eventos: (j.eventos || [])
                .slice()
                .reverse(),

            sistema: j.sistema || {},

            ultimoResultado: j.ultimo_resultado || null
        };

        setStatus(true);

        render();

        if (typeof pintarSistema === "function") {
            pintarSistema();
        }

    } catch (error) {

        console.error(error);

        setStatus(false);

    } finally {

        consultando = false;

    }
}


function setStatus(conectado) {

    const s = S.sistema || {};

    let texto = "EN OPERACIÓN";
    let correcto = conectado;

    if (!conectado) {

        texto = "SIN CONEXIÓN";

    } else if (s.error) {

        texto = "ERROR DE INSPECCIÓN";
        correcto = false;

    } else if (!s.camara_ok) {

        texto = "SIN CÁMARA";
        correcto = false;

    } else if (!s.modelo) {

        texto = "MODELOS NO DISPONIBLES";
        correcto = false;

    } else if (!s.fondo) {

        texto = "FALTA CALIBRAR FONDO";
        correcto = false;

    } else if (!s.inspeccion_activa) {

        texto = "INSPECCIÓN DETENIDA";
        correcto = false;

    } else if (!s.conteo_activo) {

        texto = "CONTEO PAUSADO";
        correcto = false;

    }

    $("status").classList.toggle(
        "off",
        !correcto
    );

    $("statusTxt").textContent = texto;
}


document.addEventListener("DOMContentLoaded", () => {

    actualizar();

    setInterval(
        actualizar,
        CONFIG.POLL_MS
    );

});
