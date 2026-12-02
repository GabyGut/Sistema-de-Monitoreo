
/* Exportación de estadísticas YOLO a CSV */

function campoCSV(valor) {

    let texto = String(valor ?? "");

    if (/^[=+\-@\t\r]/.test(texto)) {
        texto = "'" + texto;
    }

    return '"' +
        texto.replace(/"/g, '""') +
        '"';
}


$("csv").onclick = () => {

    const filas = [

        [
            "hora",
            "aprobadas",
            "rechazadas",
            "revision",
            "total"
        ],

        ...S.porHora.map((hora, i) => [

            pad(i) + ":00",

            hora.b,

            hora.d,

            hora.r,

            hora.b + hora.d + hora.r

        ]),

        [],

        ["RESUMEN GENERAL"],

        ["Total inspeccionadas", S.total],

        ["Aprobadas", S.buenas],

        ["Rechazadas", S.danadas],

        ["En revisión", S.revision],

        [],

        ["TIPOS DE DEFECTOS"],

        ["Defecto", "Cantidad"],

        ...Object.keys(nombres).map(clave => [

            nombres[clave],

            S.defectos[clave] || 0

        ]),

        [],

        ["ÚLTIMOS EVENTOS"],

        [
            "hora",
            "resultado",
            "categoria",
            "confianza",
            "defectos",
            "detalle"
        ],

        ...S.eventos.map(evento => [

            evento.hora,

            evento.estado ||
                (evento.ok ? "aceptada" : "rechazada"),

            evento.categoria || "",

            typeof evento.confianza === "number"
                ? (evento.confianza * 100).toFixed(2) + "%"
                : "",

            (evento.defectos || []).join("; "),

            evento.detalle

        ])

    ];

    const contenido = filas
        .map(fila =>
            fila.map(campoCSV).join(",")
        )
        .join("\r\n");

    const archivo = new Blob(

        ["\ufeff" + contenido],

        {
            type: "text/csv;charset=utf-8;"
        }

    );

    const enlace = document.createElement("a");

    const url = URL.createObjectURL(archivo);

    const fecha = new Date();

    const fechaLocal =
        fecha.getFullYear() + "-" +
        pad(fecha.getMonth() + 1) + "-" +
        pad(fecha.getDate());

    enlace.href = url;

    enlace.download =
        "historial_YOLO_" + fechaLocal + ".csv";

    document.body.appendChild(enlace);

    enlace.click();

    enlace.remove();

    setTimeout(
        () => URL.revokeObjectURL(url),
        1000
    );
};
