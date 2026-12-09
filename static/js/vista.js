
/* Visualización de estadísticas YOLO */

function render() {

    $("total").textContent = fmt(S.total);

    $("buenas").textContent = fmt(S.buenas);

    $("danadas").textContent = fmt(S.danadas);

    $("revision").textContent = fmt(S.revision);

    $("rate").textContent =
        `${S.rate} botellas/min`;


    // =====================================
    // PORCENTAJES
    // =====================================

    const porcentaje = cantidad =>
        S.total
            ? cantidad / S.total * 100
            : 0;

    $("pctBuenas").textContent =
        `${porcentaje(S.buenas).toFixed(1)} % del total`;

    $("pctDanadas").textContent =
        `${porcentaje(S.danadas).toFixed(1)} % de rechazo`;

    $("pctRevision").textContent =
        `${porcentaje(S.revision).toFixed(1)} % del total`;


    // =====================================
    // PRODUCCIÓN POR HORA
    // =====================================

    const max = Math.max(
        1,
        ...S.porHora.map(
            h => h.b + h.d + h.r
        )
    );

    const horaActual = new Date().getHours();

    $("chart").innerHTML = S.porHora.map(
        (h, i) => {

            const total = h.b + h.d + h.r;

            const tooltip =
                `${pad(i)}:00 · ${total} botellas | ` +
                `${h.b} aprobadas | ` +
                `${h.d} rechazadas | ` +
                `${h.r} en revisión`;

            return `
                <div
                    class="bar ${i === horaActual ? "now" : ""}"
                    data-tip="${tooltip}">

                    <i
                        class="b"
                        style="height:${h.d / max * 100}%">
                    </i>

                    <i
                        class="b"
                        style="
                            height:${h.r / max * 100}%;
                            background:#EAB54F
                        ">
                    </i>

                    <i
                        class="g"
                        style="height:${h.b / max * 100}%">
                    </i>

                </div>
            `;
        }
    ).join("");


    // =====================================
    // TIPOS DE DEFECTOS
    // =====================================

    const totalDefectos = S.buenas + Object.keys(nombres)
        .filter(clave => clave !== "buenas")
        .reduce(
            (total, clave) => total + (S.defectos[clave] || 0),
            0
        );

    $("defTotal").textContent =
        `${totalDefectos} en total`;

    $("defs").innerHTML = Object.keys(nombres)
        .map(clave => {

            const cantidad = clave === "buenas"
                ? S.buenas
                : (S.defectos[clave] || 0);

            const porcentaje = totalDefectos
                ? cantidad / totalDefectos * 100
                : 0;

            return `
                <div class="def">

                    <div class="row">

                        <span>
                            ${nombres[clave]}
                        </span>

                        <span>
                            ${cantidad} · ${porcentaje.toFixed(0)} %
                        </span>

                    </div>

                    <div class="track">

                        <div
                            class="fill"
                            style="width:${porcentaje}%">
                        </div>

                    </div>

                </div>
            `;
        })
        .join("");


    // =====================================
    // ÚLTIMOS EVENTOS
    // =====================================

    $("log").innerHTML = S.eventos
        .slice(0, 8)
        .map(evento => {

            const estado = evento.estado ||
                (evento.ok ? "aceptada" : "rechazada");

            let clase = "ok";
            let etiqueta = "OK";
            let estilo = "";

            if (estado === "rechazada") {

                clase = "bad";
                etiqueta = "DEFECTO";

            } else if (estado === "revision") {

                clase = "";
                etiqueta = "REVISIÓN";

                estilo = `
                    color:#EAB54F;
                    background:rgba(234,181,79,.15)
                `;

            }

            return `
                <li>

                    <span
                        class="tag ${clase}"
                        style="${estilo}">
                        ${etiqueta}
                    </span>

                    <span>
                        ${escaparHTML(evento.detalle)}
                    </span>

                    <time>
                        ${escaparHTML(evento.hora)}
                    </time>

                </li>
            `;
        })
        .join("") ||

        `<li style="color:var(--mut)">
            Esperando botellas…
        </li>`;
}
