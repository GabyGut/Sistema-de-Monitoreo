
"""
captura.py - Captura de fotografías para el sistema
de inspección de botellas mediante YOLO.

Compatible con Windows y Raspberry Pi.

Windows:
    DroidCam mediante Media Foundation.

Linux / Raspberry Pi:
    Cámara mediante Video4Linux2.

Uso:
    python captura.py
    python captura.py --camara 1
    python captura.py --listar

Teclas:
    1-7  Elegir categoría
    S    Guardar fotografía
    G    Mostrar / ocultar guía
    Q    Salir
"""

import argparse
import os
import platform
import time

import cv2


# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

ROOT = os.path.dirname(os.path.abspath(__file__))

SISTEMA = platform.system()

# Windows: DroidCam
# Raspberry Pi: cámara predeterminada
CAMARA_INDEX = 1 if SISTEMA == "Windows" else 0

ANCHO = 640
ALTO = 480

TIEMPO_ESTABILIZACION = 3.0

CARPETA_BASE = os.path.join(ROOT, "dataset")

CATEGORIAS = {
    "1": "buenas",
    "2": "tapa_faltante",
    "3": "etiqueta_mala",
    "4": "deformada",
    "5": "nivel_alto",
    "6": "nivel_bajo",
    "7": "tapa_mal_colocada"
}

FORMATOS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".webp"
}

# Zona de inspección
GUIA_X1, GUIA_X2 = 0.35, 0.65
GUIA_Y1, GUIA_Y2 = 0.05, 0.95


# ==========================================
# ABRIR CÁMARA
# ==========================================

def abrir_camara(indice):

    sistema = platform.system()

    if sistema == "Windows":

        backends = [
            ("Media Foundation", cv2.CAP_MSMF),
            ("DirectShow", cv2.CAP_DSHOW),
            ("Automatico", cv2.CAP_ANY)
        ]

    elif sistema == "Linux":

        backends = [
            ("Video4Linux2", cv2.CAP_V4L2),
            ("Automatico", cv2.CAP_ANY)
        ]

    else:

        backends = [
            ("Automatico", cv2.CAP_ANY)
        ]

    print(f"\n[CAMARA] Sistema: {sistema}")
    print(f"[CAMARA] Indice solicitado: {indice}")

    for nombre, backend in backends:

        print(f"[CAMARA] Probando {nombre}...")

        cap = cv2.VideoCapture(
            indice,
            backend
        )

        if not cap.isOpened():

            print("[AVISO] No se pudo abrir.")

            cap.release()

            continue

        cap.set(
            cv2.CAP_PROP_FRAME_WIDTH,
            ANCHO
        )

        cap.set(
            cv2.CAP_PROP_FRAME_HEIGHT,
            ALTO
        )

        # Configuración de búfer para Linux.
        # Media Foundation no siempre admite esta propiedad.

        if sistema == "Linux":

            cap.set(
                cv2.CAP_PROP_BUFFERSIZE,
                1
            )

        # Permitir que la cámara virtual se estabilice.

        inicio = time.monotonic()

        frame_valido = None

        print("[CAMARA] Estabilizando transmision...")

        while (
            time.monotonic() - inicio
            < TIEMPO_ESTABILIZACION
        ):

            ok, frame = cap.read()

            if (
                ok
                and frame is not None
                and frame.size > 0
            ):

                frame_valido = frame

            else:

                time.sleep(0.05)

        if frame_valido is None:

            print(
                "[AVISO] La camara abre, "
                "pero no entrega imagenes."
            )

            cap.release()

            continue

        h, w = frame_valido.shape[:2]

        print("[OK] Camara conectada.")
        print(f"[OK] Metodo: {nombre}")
        print(f"[OK] Resolucion: {w} x {h}")

        return cap

    print("[ERROR] No se pudo conectar la camara.")

    return None


# ==========================================
# LISTAR CÁMARAS
# ==========================================

def listar_camaras(maximo=6):

    print("\nProbando indices de camara...")
    print(f"Sistema operativo: {platform.system()}")

    for i in range(maximo):

        cap = abrir_camara(i)

        if cap is None:

            print(f"  {i}: no disponible")

            continue

        ok, frame = cap.read()

        if ok and frame is not None:

            h, w = frame.shape[:2]

            print(f"  {i}: OK ({w}x{h})")

        else:

            print(
                f"  {i}: abre pero no entrega imagen"
            )

        cap.release()


# ==========================================
# PREPARAR CARPETAS
# ==========================================

def preparar_carpetas():

    for nombre in CATEGORIAS.values():

        os.makedirs(
            os.path.join(CARPETA_BASE, nombre),
            exist_ok=True
        )

    os.makedirs(
        os.path.join(CARPETA_BASE, "rechazadas"),
        exist_ok=True
    )

    os.makedirs(
        os.path.join(CARPETA_BASE, "revision"),
        exist_ok=True
    )


# ==========================================
# CONTAR FOTOGRAFÍAS
# ==========================================

def contar_fotos(categoria):

    ruta = os.path.join(
        CARPETA_BASE,
        categoria
    )

    if not os.path.isdir(ruta):

        return 0

    return len([
        archivo
        for archivo in os.listdir(ruta)
        if os.path.isfile(
            os.path.join(ruta, archivo)
        )
        and os.path.splitext(
            archivo
        )[1].lower() in FORMATOS
    ])


# ==========================================
# GENERAR NOMBRE DE ARCHIVO
# ==========================================

def siguiente_nombre(categoria):

    ruta = os.path.join(
        CARPETA_BASE,
        categoria
    )

    os.makedirs(
        ruta,
        exist_ok=True
    )

    n = contar_fotos(categoria) + 1

    while True:

        archivo = os.path.join(
            ruta,
            f"{categoria}_{n:04d}.jpg"
        )

        if not os.path.exists(archivo):

            return archivo

        n += 1


# ==========================================
# DIBUJAR GUÍA
# ==========================================

def dibujar_guia(frame):

    h, w = frame.shape[:2]

    x1 = int(w * GUIA_X1)
    x2 = int(w * GUIA_X2)

    y1 = int(h * GUIA_Y1)
    y2 = int(h * GUIA_Y2)

    cv2.rectangle(
        frame,
        (x1, y1),
        (x2, y2),
        (0, 255, 255),
        2
    )

    cv2.line(
        frame,
        (w // 2, 0),
        (w // 2, h),
        (0, 255, 255),
        1
    )


# ==========================================
# PANEL DE INFORMACIÓN
# ==========================================

def dibujar_panel(
    frame,
    categoria_actual,
    mensaje
):

    h, w = frame.shape[:2]

    overlay = frame.copy()

    cv2.rectangle(
        overlay,
        (0, 0),
        (w, 145),
        (0, 0, 0),
        -1
    )

    cv2.addWeighted(
        overlay,
        0.55,
        frame,
        0.45,
        0,
        frame
    )

    cv2.putText(
        frame,
        f"Categoria: {categoria_actual}",
        (15, 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (0, 255, 0),
        2
    )

    for i, (tecla, nombre) in enumerate(
        CATEGORIAS.items()
    ):

        columna = i % 2
        fila = i // 2

        x = 15 + columna * (w // 2)
        y = 48 + fila * 22

        texto = (
            f"[{tecla}] {nombre}: "
            f"{contar_fotos(nombre)}"
        )

        color = (
            (0, 255, 0)
            if nombre == categoria_actual
            else (200, 200, 200)
        )

        cv2.putText(
            frame,
            texto,
            (x, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1
        )

    cv2.putText(
        frame,
        "S: guardar | G: guia | Q: salir",
        (15, 137),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (255, 255, 255),
        1
    )

    if mensaje:

        cv2.putText(
            frame,
            mensaje,
            (15, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 200, 255),
            2
        )


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--camara",
        type=int,
        default=CAMARA_INDEX
    )

    parser.add_argument(
        "--listar",
        action="store_true"
    )

    args = parser.parse_args()

    if args.listar:

        listar_camaras()

        return

    preparar_carpetas()

    cap = abrir_camara(args.camara)

    if cap is None:

        print(
            f"No se pudo abrir la camara "
            f"{args.camara}."
        )

        if SISTEMA == "Windows":

            print(
                "Verifica que DroidCam este conectado "
                "y transmitiendo video."
            )

        print(
            "Verifica que Flask no este utilizando "
            "la camara."
        )

        print(
            "Prueba: python captura.py --listar"
        )

        return

    categoria_actual = CATEGORIAS["1"]

    mostrar_guia = True

    mensaje = ""
    mensaje_hasta = 0

    errores_consecutivos = 0

    print("\nCamara lista.")
    print(f"Indice utilizado: {args.camara}")
    print("Teclas 1-7: seleccionar categoria.")
    print("S: guardar | G: guia | Q: salir.")

    try:

        while True:

            ok, frame = cap.read()

            if not ok or frame is None:

                errores_consecutivos += 1

                if errores_consecutivos >= 30:

                    print(
                        "[ERROR] Se perdio la "
                        "transmision de la camara."
                    )

                    break

                time.sleep(0.05)

                continue

            errores_consecutivos = 0

            frame_limpio = frame.copy()

            if mostrar_guia:

                dibujar_guia(frame)

            if time.time() > mensaje_hasta:

                mensaje = ""

            dibujar_panel(
                frame,
                categoria_actual,
                mensaje
            )

            cv2.imshow(
                "Captura de dataset",
                frame
            )

            tecla = cv2.waitKey(1) & 0xFF

            if tecla in (ord("q"), 27):

                break

            elif tecla == ord("g"):

                mostrar_guia = not mostrar_guia

            elif chr(tecla) in CATEGORIAS:

                categoria_actual = (
                    CATEGORIAS[chr(tecla)]
                )

                mensaje = (
                    f"Categoria: {categoria_actual}"
                )

                mensaje_hasta = time.time() + 1.2

            elif tecla == ord("s"):

                archivo = siguiente_nombre(
                    categoria_actual
                )

                guardado = cv2.imwrite(
                    archivo,
                    frame_limpio
                )

                if guardado:

                    mensaje = (
                        f"Guardada: "
                        f"{os.path.basename(archivo)}"
                    )

                    print(f"Guardada: {archivo}")

                else:

                    mensaje = "Error al guardar foto"

                    print(
                        f"[ERROR] No se pudo guardar: "
                        f"{archivo}"
                    )

                mensaje_hasta = time.time() + 1.5

    finally:

        cap.release()

        cv2.destroyAllWindows()

    print("\nResumen del dataset:")

    for nombre in CATEGORIAS.values():

        print(
            f"  {nombre}: "
            f"{contar_fotos(nombre)} fotos"
        )


if __name__ == "__main__":

    main()
