
"""
app.py - Sistema de monitoreo de línea de embotellado.

Motor de inspección:
    YOLO clasificación + YOLO detección.

Uso:
    python app.py
    python app.py --camara 1
    python app.py --puerto 5000

Interfaz:
    http://localhost:5000
"""

import argparse
import json
import os
import threading
import time

from collections import deque
from datetime import datetime

import cv2
import numpy as np

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for
)

from inspeccion_yolo import inspector


# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

AQUI = os.path.dirname(os.path.abspath(__file__))

os.chdir(AQUI)

import captura as cm

BASE = cm.CARPETA_BASE

FONDO_PATH = os.path.join(BASE, "fondo.jpg")

STATS_PATH = os.path.join(
    AQUI,
    "estadisticas.json"
)

UMBRAL_DIF = 30
AREA_MIN = 0.06

FRAMES_ESTABLE = 6
FRAMES_AUSENTE = 8

TIEMPO_RESULTADO = 2.0

DEFECTOS_YOLO = (
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
)

COLORES_ESTADO = {
    "aceptada": (0, 200, 0),
    "rechazada": (0, 0, 255),
    "revision": (0, 200, 255)
}

USUARIO = "admin"
CLAVE = "admin"


# ==========================================
# ESTADO GLOBAL
# ==========================================

lock = threading.RLock()

E = {
    "ultimo": None,
    "anotado": None,
    "camara_ok": False,
    "conteo_activo": True,
    "inspeccion_activa": False,
    "modo_inspeccion": "detenida",
    "fondo": None,
    "resultado": None,
    "error": None
}

marcas = deque(maxlen=500)


# ==========================================
# RECORTAR ZONA DE INSPECCIÓN
# ==========================================

def recortar(img):

    h, w = img.shape[:2]

    return img[
        int(h * cm.GUIA_Y1):int(h * cm.GUIA_Y2),
        int(w * cm.GUIA_X1):int(w * cm.GUIA_X2)
    ]


# ==========================================
# SEGMENTACIÓN DE BOTELLA
# ==========================================

def segmentar(frame, fondo):

    a = cv2.GaussianBlur(
        recortar(frame),
        (7, 7),
        0
    )

    b = cv2.GaussianBlur(
        recortar(fondo),
        (7, 7),
        0
    )

    diferencia = cv2.cvtColor(
        cv2.absdiff(a, b),
        cv2.COLOR_BGR2GRAY
    )

    mascara = (
        diferencia > UMBRAL_DIF
    ).astype(np.uint8) * 255

    kernel = np.ones(
        (9, 9),
        np.uint8
    )

    mascara = cv2.morphologyEx(
        mascara,
        cv2.MORPH_CLOSE,
        kernel
    )

    mascara = cv2.morphologyEx(
        mascara,
        cv2.MORPH_OPEN,
        kernel
    )

    return mascara


# ==========================================
# DETECTAR PRESENCIA DE BOTELLA
# ==========================================

def botella(mask):

    contornos, _ = cv2.findContours(
        mask,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    if not contornos:
        return None

    contorno = max(
        contornos,
        key=cv2.contourArea
    )

    if cv2.contourArea(contorno) < AREA_MIN * mask.size:
        return None

    lleno = np.zeros_like(mask)

    cv2.drawContours(
        lleno,
        [contorno],
        -1,
        255,
        -1
    )

    return (
        *cv2.boundingRect(contorno),
        lleno
    )


# ==========================================
# ESTADÍSTICAS
# ==========================================

def _horas():

    return [
        {
            "b": 0,
            "d": 0,
            "r": 0
        }
        for _ in range(24)
    ]


def estadisticas_iniciales():

    return {
        "fecha": datetime.now().strftime("%Y-%m-%d"),
        "total": 0,
        "buenas": 0,
        "danadas": 0,
        "revision": 0,
        "defectos": {
            nombre: 0
            for nombre in DEFECTOS_YOLO
        },
        "por_hora": _horas(),
        "eventos": []
    }


def guardar_stats(datos):

    temporal = STATS_PATH + ".tmp"

    with open(
        temporal,
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            datos,
            archivo,
            ensure_ascii=False,
            indent=4
        )

    os.replace(
        temporal,
        STATS_PATH
    )


def respaldar_stats(datos):

    nombre = (
        "estadisticas_anterior_"
        + datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )
        + ".json"
    )

    ruta = os.path.join(
        AQUI,
        nombre
    )

    with open(
        ruta,
        "w",
        encoding="utf-8"
    ) as archivo:

        json.dump(
            datos,
            archivo,
            ensure_ascii=False,
            indent=4
        )

    print(
        f"[INFO] Estadísticas anteriores respaldadas: {nombre}"
    )


def cargar_stats():

    inicial = estadisticas_iniciales()

    if not os.path.isfile(STATS_PATH):

        return inicial

    try:

        with open(
            STATS_PATH,
            encoding="utf-8"
        ) as archivo:

            datos = json.load(archivo)

    except (OSError, json.JSONDecodeError) as error:

        print(
            f"[ERROR] No se pudieron leer las estadísticas: {error}"
        )

        raise

    # Separar estadísticas del modelo anterior.
    if "revision" not in datos:

        respaldar_stats(datos)

        guardar_stats(inicial)

        return inicial

    # Comenzar un registro nuevo cada día.
    if datos.get("fecha") != inicial["fecha"]:

        respaldar_stats(datos)

        guardar_stats(inicial)

        return inicial

    for defecto in DEFECTOS_YOLO:

        datos["defectos"].setdefault(
            defecto,
            0
        )

    for hora in datos["por_hora"]:

        hora.setdefault(
            "r",
            0
        )

    return datos


S = cargar_stats()


def verificar_fecha():

    hoy = datetime.now().strftime("%Y-%m-%d")

    if S["fecha"] != hoy:

        respaldar_stats(S)

        S.clear()

        S.update(
            estadisticas_iniciales()
        )

        marcas.clear()

        guardar_stats(S)


# ==========================================
# REGISTRAR RESULTADO DE INSPECCIÓN
# ==========================================

def registrar(resultado, frame):

    ahora = datetime.now()

    estado = resultado["estado"]

    categoria = resultado["categoria"]

    confianza = resultado["confianza"]

    defectos = resultado["defectos"]

    campos = {
        "aceptada": ("buenas", "b"),
        "rechazada": ("danadas", "d")
    }

    campo, campo_hora = campos[estado]

    if estado == "aceptada":

        detalle = (
            "Botella aprobada "
            f"({confianza * 100:.1f} %)"
        )

    elif estado == "rechazada":

        detalle = (
            "Defectuosa: "
            + categoria.replace("_", " ")
            + f" ({confianza * 100:.1f} %)"
        )

    with lock:

        verificar_fecha()

        S["total"] += 1

        S[campo] += 1

        S["por_hora"][ahora.hour][campo_hora] += 1

        if estado == "rechazada":

            for defecto in defectos:

                if defecto in S["defectos"]:

                    S["defectos"][defecto] += 1

        S["eventos"].append({
            "hora": ahora.strftime("%H:%M:%S"),
            "ok": estado == "aceptada",
            "estado": estado,
            "categoria": categoria,
            "confianza": confianza,
            "defectos": defectos,
            "detalle": detalle
        })

        del S["eventos"][:-30]

        marcas.append(
            time.time()
        )

        guardar_stats(S)

    # Guardar evidencia de botellas rechazadas
    # o pendientes de revisión.
    if estado != "aceptada":

        carpeta = (
            "rechazadas"
            if estado == "rechazada"
            else "revision"
        )

        destino = os.path.join(
            BASE,
            carpeta
        )

        os.makedirs(
            destino,
            exist_ok=True
        )

        nombre = ahora.strftime(
            "%Y%m%d_%H%M%S_%f"
        ) + ".jpg"

        ruta = os.path.join(
            destino,
            nombre
        )

        if not cv2.imwrite(ruta, frame):

            print(
                f"[AVISO] No se pudo guardar: {ruta}"
            )


# ==========================================
# DIBUJAR RESULTADOS YOLO
# ==========================================

def dibujar_resultado(frame, resultado):

    anotado = frame.copy()

    cm.dibujar_guia(anotado)

    estado = resultado["estado"]

    categoria = resultado["categoria"]

    confianza = resultado["confianza"]

    color = COLORES_ESTADO[estado]

    h, w = anotado.shape[:2]

    for deteccion in resultado["detecciones"]:

        x1, y1, x2, y2 = (
            deteccion["coordenadas"]
        )

        x1 = max(0, min(w - 1, x1))
        x2 = max(0, min(w - 1, x2))

        y1 = max(0, min(h - 1, y1))
        y2 = max(0, min(h - 1, y2))

        nombre = deteccion["categoria"]

        probabilidad = (
            deteccion["confianza"] * 100
        )

        texto = (
            f"{nombre} "
            f"{probabilidad:.1f}%"
        )

        cv2.rectangle(
            anotado,
            (x1, y1),
            (x2, y2),
            color,
            2
        )

        cv2.putText(
            anotado,
            texto,
            (x1, max(20, y1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1
        )

    cv2.rectangle(
        anotado,
        (0, 0),
        (w, 65),
        (20, 20, 20),
        -1
    )

    etiqueta_estado = "BUENA" if estado == "aceptada" else "DEFECTUOSA"

    cv2.putText(
        anotado,
        etiqueta_estado,
        (15, 27),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        color,
        2
    )

    cv2.putText(
        anotado,
        f"{categoria} {confianza * 100:.1f}%",
        (15, 52),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        color,
        1
    )

    return anotado


# ==========================================
# BUCLE DE CÁMARA
# ==========================================

def bucle(indice):

    cap = None

    presentes = 0
    ausentes = 0
    contada = False

    resultado_actual = None

    imagen_inspeccion = None

    mostrar_hasta = 0

    fondo_anterior = None
    reinicio_anterior = 0

    while True:

        # Rearmar la detección al cambiar el modo de inspección.
        reinicio_actual = E.get("reiniciar_inspeccion", 0)
        if reinicio_actual != reinicio_anterior:
            presentes = 0
            ausentes = 0
            contada = False
            resultado_actual = None
            imagen_inspeccion = None
            mostrar_hasta = 0
            reinicio_anterior = reinicio_actual

        if cap is None:

            cap = cm.abrir_camara(indice)

            if cap is None:

                E["camara_ok"] = False

                time.sleep(2)

                continue

        ok, frame = cap.read()

        if not ok:

            E["camara_ok"] = False

            E["ultimo"] = None

            E["anotado"] = None

            cap.release()

            cap = None

            presentes = 0
            ausentes = 0
            contada = False

            resultado_actual = None

            imagen_inspeccion = None

            mostrar_hasta = 0

            time.sleep(1)

            continue

        E["camara_ok"] = True

        E["ultimo"] = frame.copy()

        H, W = frame.shape[:2]

        x0 = int(W * cm.GUIA_X1)

        y0 = int(H * cm.GUIA_Y1)

        anotado = frame.copy()

        cm.dibujar_guia(anotado)

        fondo = E["fondo"]

        # Reiniciar la inspección si se calibra
        # nuevamente el fondo.
        if fondo is not fondo_anterior:

            presentes = 0
            ausentes = 0
            contada = False

            resultado_actual = None

            imagen_inspeccion = None

            mostrar_hasta = 0

            fondo_anterior = fondo

        if fondo is not None:

            if fondo.shape != frame.shape:

                fondo = cv2.resize(
                    fondo,
                    (W, H)
                )

            b = botella(
                segmentar(frame, fondo)
            )

            if b:

                presentes += 1

                ausentes = 0

                if (
                    presentes >= FRAMES_ESTABLE
                    and not contada
                    and inspector.disponible()
                    and E["conteo_activo"]
                    and E["inspeccion_activa"]
                ):

                    try:

                        inicio = time.perf_counter()

                        # Recortar la botella detectada dentro de la guía.
                        bx, by, bw, bh = b[:4]
                        margen_x = max(8, int(bw * 0.08))
                        margen_y = max(8, int(bh * 0.05))
                        rx1 = max(0, x0 + bx - margen_x)
                        ry1 = max(0, y0 + by - margen_y)
                        rx2 = min(W, x0 + bx + bw + margen_x)
                        ry2 = min(H, y0 + by + bh + margen_y)
                        recorte_botella = frame[ry1:ry2, rx1:rx2]

                        # Clasificar el recorte para reducir la influencia del fondo.
                        resultado_actual = inspector.analizar(
                            frame,
                            recorte=recorte_botella
                        )

                        imagen_inspeccion = dibujar_resultado(
                            frame,
                            resultado_actual
                        )

                        registrar(
                            resultado_actual,
                            frame
                        )

                        contada = True

                        E["resultado"] = resultado_actual

                        E["error"] = None

                        mostrar_hasta = (
                            time.monotonic()
                            + TIEMPO_RESULTADO
                        )

                        tiempo = (
                            time.perf_counter() - inicio
                        ) * 1000

                        estado = resultado_actual["estado"]

                        categoria = resultado_actual["categoria"]

                        confianza = resultado_actual["confianza"]

                        print(
                            f"[YOLO] {estado.upper()} | "
                            f"{categoria} | "
                            f"{confianza * 100:.1f}% | "
                            f"{tiempo:.1f} ms"
                        )

                    except Exception as error:

                        print(
                            f"[ERROR YOLO] {error}"
                        )

                        E["error"] = str(error)

                        E["conteo_activo"] = False
                        E["inspeccion_activa"] = False

                        contada = True

                        resultado_actual = None

                        imagen_inspeccion = None

                        mostrar_hasta = 0

                color = (0, 255, 255)

                if contada and resultado_actual:

                    color = COLORES_ESTADO[
                        resultado_actual["estado"]
                    ]

                cv2.rectangle(
                    anotado,
                    (
                        x0 + b[0],
                        y0 + b[1]
                    ),
                    (
                        x0 + b[0] + b[2],
                        y0 + b[1] + b[3]
                    ),
                    color,
                    2
                )

                if contada and resultado_actual:

                    etiqueta_estado = (
                        "BUENA"
                        if resultado_actual["estado"] == "aceptada"
                        else "DEFECTUOSA"
                    )

                    cv2.putText(
                        anotado,
                        etiqueta_estado,
                        (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        color,
                        2
                    )

            else:

                presentes = 0

                ausentes += 1

                if ausentes >= FRAMES_AUSENTE:

                    contada = False

                    resultado_actual = None

        else:

            cv2.putText(
                anotado,
                "FALTA CALIBRAR FONDO",
                (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (0, 200, 255),
                2
            )

        # Mostrar durante dos segundos la imagen
        # exacta que fue inspeccionada.
        # La captura continúa funcionando.
        if (
            imagen_inspeccion is not None
            and time.monotonic() < mostrar_hasta
        ):

            anotado = imagen_inspeccion.copy()

            cv2.putText(
                anotado,
                "ULTIMA INSPECCION",
                (15, H - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )

        else:

            imagen_inspeccion = None

        correcto, jpg = cv2.imencode(
            ".jpg",
            anotado,
            [
                cv2.IMWRITE_JPEG_QUALITY,
                75
            ]
        )

        if correcto:

            E["anotado"] = jpg.tobytes()


# ==========================================
# SERVIDOR FLASK
# ==========================================

app = Flask(__name__)

app.secret_key = "monitor-linea-clave-secreta"


# ==========================================
# GESTOR DE DATASET
# ==========================================

from dataset_manager import bp_dataset

app.register_blueprint(bp_dataset)


# ==========================================
# MÓDULOS DE HARDWARE
# ==========================================

from modulos_hardware import registrar_rutas

registrar_rutas(app)


# ==========================================
# INTERFAZ DE INICIO DE SESIÓN
# ==========================================

LOGIN_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Iniciar sesión - Monitor de línea</title>

<style>
:root{
    --bg:#0C1B1C;
    --panel:#132627;
    --panel2:#1B3335;
    --line:#2A4547;
    --txt:#E6F2EF;
    --mut:#8FADA7;
    --bad:#F0605A;
    --acc:#4FC3CF
}

*{
    box-sizing:border-box;
    margin:0;
    padding:0
}

body{
    min-height:100vh;
    display:grid;
    place-items:center;
    padding:20px;
    background:var(--bg);
    color:var(--txt);
    font:15px/1.45 "Segoe UI",system-ui,sans-serif
}

form{
    width:100%;
    max-width:380px;
    background:var(--panel);
    border:1px solid var(--line);
    border-radius:14px;
    padding:32px 30px
}

.marca{
    width:46px;
    height:46px;
    border-radius:50%;
    margin:0 auto 18px;
    position:relative;
    background:repeating-conic-gradient(
        #F0605A 0 9deg,
        #B22A23 9deg 18deg
    )
}

.marca::after{
    content:"";
    position:absolute;
    inset:9px;
    border-radius:50%;
    background:var(--panel);
    box-shadow:inset 0 0 0 3px #F0605A
}

h1{
    font:600 22px/1.2 Bahnschrift,
        "Segoe UI Semibold",system-ui,sans-serif;
    text-align:center
}

p{
    color:var(--mut);
    text-align:center;
    font-size:14px;
    margin:6px 0 24px
}

label{
    display:block;
    font-size:13px;
    color:var(--mut);
    margin-bottom:6px
}

input{
    width:100%;
    padding:11px 12px;
    margin-bottom:16px;
    border-radius:8px;
    border:1px solid var(--line);
    background:var(--panel2);
    color:var(--txt);
    font-size:15px
}

input:focus{
    outline:2px solid var(--acc);
    outline-offset:1px;
    border-color:transparent
}

button{
    width:100%;
    padding:12px;
    border:0;
    border-radius:8px;
    background:var(--acc);
    color:#062123;
    font:600 15px "Segoe UI",system-ui,sans-serif;
    cursor:pointer
}

button:hover{
    filter:brightness(1.1)
}

button:focus-visible{
    outline:3px solid var(--txt);
    outline-offset:2px
}

.err{
    background:rgba(240,96,90,.14);
    color:var(--bad);
    font-size:14px;
    text-align:center;
    padding:9px 12px;
    border-radius:8px;
    margin-bottom:16px
}
</style>

</head>

<body>

<form method="post">

    <div class="marca" aria-hidden="true"></div>

    <h1>Monitor de línea de embotellado</h1>

    <p>Inicia sesión para continuar</p>

    {ERROR}

    <label for="usuario">Usuario</label>

    <input
        id="usuario"
        name="usuario"
        autocomplete="username"
        autofocus
        required
    >

    <label for="clave">Contraseña</label>

    <input
        id="clave"
        name="clave"
        type="password"
        autocomplete="current-password"
        required
    >

    <button type="submit">Entrar</button>

</form>

</body>
</html>"""


# ==========================================
# AUTENTICACIÓN
# ==========================================

@app.before_request
def exigir_login():

    if (
        request.endpoint in ("login", "static")
        or session.get("auth")
    ):

        return None

    if request.path.startswith("/api/"):

        return jsonify(
            mensaje="No autorizado. Inicia sesión."
        ), 401

    return redirect(
        url_for("login")
    )


@app.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    error = ""

    if request.method == "POST":

        usuario = request.form.get("usuario")

        clave = request.form.get("clave")

        if (
            usuario == USUARIO
            and clave == CLAVE
        ):

            session["auth"] = True

            return redirect(
                url_for("inicio")
            )

        error = "Usuario o contraseña incorrectos"

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("login")
    )


# ==========================================
# PÁGINA PRINCIPAL
# ==========================================

@app.route("/")
def inicio():

    return send_from_directory(
        AQUI,
        "monitor_linea.html"
    )


# ==========================================
# TRANSMISIÓN DE VIDEO
# ==========================================

@app.route("/video_feed")
def video_feed():

    def generar():

        while True:

            jpg = E["anotado"]

            if jpg:

                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + jpg
                    + b"\r\n"
                )

            time.sleep(0.07)

    return Response(
        generar(),
        mimetype=(
            "multipart/x-mixed-replace;"
            " boundary=frame"
        )
    )


# ==========================================
# API DE ESTADÍSTICAS
# ==========================================

@app.route("/api/telemetria")
def api_telemetria():
    from modulos_hardware import obtener_telemetria
    return jsonify(ok=True, **obtener_telemetria())


@app.route("/api/estadisticas")
def api_estadisticas():

    with lock:

        verificar_fecha()

        por_min = sum(
            1
            for t in marcas
            if time.time() - t < 60
        )

        return jsonify({
            **S,

            "botellas_por_min": por_min,

            "ultimo_resultado": E["resultado"],

            "sistema": {

                "camara_ok": E["camara_ok"],

                "fondo": E["fondo"] is not None,

                "modelo": inspector.disponible(),

                "motor": "YOLO",

                "conteo_activo": E["conteo_activo"],

                "inspeccion_activa": E["inspeccion_activa"],

                "modo_inspeccion": E["modo_inspeccion"],

                "error": E["error"],

                "fotos": {
                    categoria: cm.contar_fotos(categoria)
                    for categoria in cm.CATEGORIAS.values()
                }
            }
        })


# ==========================================
# API DE CAPTURA
# ==========================================

@app.post("/api/capturar")
def api_capturar():

    datos = (
        request.get_json(silent=True)
        or {}
    )

    categoria = datos.get(
        "categoria",
        ""
    )

    frame = E["ultimo"]

    if frame is None or not E["camara_ok"]:

        return jsonify(
            mensaje="No hay imagen de la cámara."
        ), 400

    frame = frame.copy()

    # Calibrar fondo sin botella.
    if categoria == "fondo":

        os.makedirs(
            BASE,
            exist_ok=True
        )

        if not cv2.imwrite(
            FONDO_PATH,
            frame
        ):

            return jsonify(
                mensaje="No se pudo guardar el fondo."
            ), 500

        E["fondo"] = frame.copy()

        return jsonify(
            mensaje=(
                "Fondo calibrado correctamente. "
                "Sistema YOLO preparado."
            )
        )

    if categoria not in cm.CATEGORIAS.values():

        return jsonify(
            mensaje="Categoría no válida."
        ), 400

    archivo = cm.siguiente_nombre(
        categoria
    )

    if not cv2.imwrite(
        archivo,
        frame
    ):

        return jsonify(
            mensaje="No se pudo guardar la fotografía."
        ), 500

    return jsonify(
        mensaje=(
            "Guardada: "
            + os.path.basename(archivo)
        )
    )


# ==========================================
# API DE MODELOS YOLO
# ==========================================

@app.post("/api/entrenar")
def api_entrenar():

    # Se conserva esta ruta para mantener
    # compatibilidad con la interfaz anterior.
    # No realiza un nuevo entrenamiento.

    try:

        inspector.cargar()

        return jsonify(
            mensaje=(
                "Modelos YOLO disponibles. "
                "No es necesario reentrenar."
            )
        )

    except Exception as error:

        return jsonify(
            mensaje=(
                f"Error al cargar YOLO: {error}"
            )
        ), 500


# ==========================================
# API DE CONTROL DE CONTEO
# ==========================================

@app.post("/api/conteo")
def api_conteo():

    datos = (
        request.get_json(silent=True)
        or {}
    )

    activo = bool(
        datos.get("activo", True)
    )

    E["conteo_activo"] = activo

    if activo:

        E["error"] = None

    return jsonify(
        ok=True,
        activo=activo
    )


# ==========================================
# API DE CONTROL DE INSPECCIÓN YOLO
# ==========================================

@app.post("/api/inspeccion")
def api_inspeccion():

    datos = request.get_json(silent=True) or {}
    modo = datos.get("modo", "detenida")

    if modo not in ("automatica", "manual", "detenida"):
        return jsonify(mensaje="Modo de inspección no válido."), 400

    activo = modo != "detenida"

    if activo:
        if not E["camara_ok"] or E["ultimo"] is None:
            return jsonify(mensaje="La cámara todavía no está disponible."), 400

        if E["fondo"] is None:
            return jsonify(mensaje="Primero calibra el fondo sin botella."), 400

        if not inspector.disponible():
            return jsonify(mensaje="Los modelos YOLO no están disponibles."), 503

        E["error"] = None

    # Cada cambio de modo rearma el detector de presencia.
    # Evita que contada=True bloquee las siguientes botellas.
    if E.get("modo_inspeccion") != modo:
        E["reiniciar_inspeccion"] = E.get("reiniciar_inspeccion", 0) + 1

    E["modo_inspeccion"] = modo
    E["inspeccion_activa"] = activo

    mensajes = {
        "automatica": "Revisión automática activada: YOLO inspeccionará cada botella detectada.",
        "manual": "Inspección manual iniciada. Pulsa Detener inspección manual para finalizar.",
        "detenida": "Inspección detenida."
    }

    return jsonify(ok=True, activo=activo, modo=modo, mensaje=mensajes[modo])


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "Sistema de monitoreo de botellas "
            "mediante YOLO."
        )
    )

    parser.add_argument(
        "--camara",
        type=int,
        default=cm.CAMARA_INDEX
    )

    parser.add_argument(
        "--puerto",
        type=int,
        default=5000
    )

    args = parser.parse_args()

    print("\n" + "=" * 60)

    print("SISTEMA DE MONITOREO")

    print("INSPECCIÓN DE BOTELLAS MEDIANTE YOLO")

    print("=" * 60)

    # Preparar carpetas.
    cm.preparar_carpetas()

    # Cargar fondo de referencia.
    if os.path.isfile(FONDO_PATH):

        E["fondo"] = cv2.imread(
            FONDO_PATH
        )

    if E["fondo"] is None:

        print(
            "[AVISO] Falta calibrar el fondo."
        )

    else:

        print(
            "[OK] Fondo de referencia cargado."
        )

    # Cargar ambos modelos una sola vez.
    try:

        inspector.cargar()

    except Exception as error:

        print(
            f"[ERROR] No se pudo iniciar YOLO: {error}"
        )

        raise SystemExit(1)

    # Iniciar procesamiento de cámara.
    hilo_camara = threading.Thread(
        target=bucle,
        args=(args.camara,),
        daemon=True
    )

    hilo_camara.start()

    print("\n" + "=" * 60)

    print("SERVIDOR PREPARADO")

    print("Motor de inspección: YOLO")

    print("Clasificación: DISPONIBLE")

    print("Detección: DISPONIBLE")

    print(f"Índice de cámara: {args.camara}")

    print(f"Dirección: http://localhost:{args.puerto}")

    print("=" * 60 + "\n")

    app.run(
        host="0.0.0.0",
        port=args.puerto,
        threaded=True,
        use_reloader=False
    )
