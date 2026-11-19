"""
captura.py - Captura de fotos para el dataset de inspección de botellas.

Uso:
    python captura.py              -> usa la cámara configurada abajo
    python captura.py --camara 1   -> usa el índice 1
    python captura.py --listar     -> muestra qué índices de cámara funcionan

Teclas:
    1-4  elegir categoría
    S    guardar foto (sin la guía dibujada)
    G    mostrar / ocultar guía
    Q    salir
"""

import argparse
import os
import time

import cv2

# ----------------------------- CONFIGURACIÓN -----------------------------
CAMARA_INDEX = 0             # Prueba 0, 1, 2... hasta dar con DroidCam
ANCHO, ALTO = 1280, 720     # 720p es suficiente
CARPETA_BASE = "dataset"

CATEGORIAS = {
    "1": "buenas",
    "2": "tapa_faltante",
    "3": "etiqueta_mala",
    "4": "deformada",
}

# Guía de posición de la botella (en proporción del cuadro, 0.0 a 1.0)
GUIA_X1, GUIA_X2 = 0.35, 0.65
GUIA_Y1, GUIA_Y2 = 0.05, 0.95
# -------------------------------------------------------------------------


def abrir_camara(indice):
    """Abre la cámara. En Windows prueba primero DirectShow y luego el default."""
    for backend in (cv2.CAP_DSHOW, cv2.CAP_ANY):
        cap = cv2.VideoCapture(indice, backend)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, ANCHO)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTO)
            return cap
        cap.release()
    return None


def listar_camaras(maximo=6):
    print("Probando índices de cámara...")
    for i in range(maximo):
        cap = abrir_camara(i)
        if cap is None:
            print(f"  {i}: no disponible")
            continue
        ok, frame = cap.read()
        if ok:
            h, w = frame.shape[:2]
            print(f"  {i}: OK ({w}x{h})")
        else:
            print(f"  {i}: abre pero no entrega imagen")
        cap.release()


def preparar_carpetas():
    for nombre in CATEGORIAS.values():
        os.makedirs(os.path.join(CARPETA_BASE, nombre), exist_ok=True)


def contar_fotos(categoria):
    ruta = os.path.join(CARPETA_BASE, categoria)
    return len([f for f in os.listdir(ruta) if f.lower().endswith(".jpg")])


def siguiente_nombre(categoria):
    """Devuelve la ruta del siguiente archivo numerado, sin pisar los existentes."""
    ruta = os.path.join(CARPETA_BASE, categoria)
    n = contar_fotos(categoria) + 1
    while True:
        archivo = os.path.join(ruta, f"{categoria}_{n:04d}.jpg")
        if not os.path.exists(archivo):
            return archivo
        n += 1


def dibujar_guia(frame):
    """Dibuja rectángulo y línea central para colocar la botella."""
    h, w = frame.shape[:2]
    x1, x2 = int(w * GUIA_X1), int(w * GUIA_X2)
    y1, y2 = int(h * GUIA_Y1), int(h * GUIA_Y2)
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
    cv2.line(frame, (w // 2, 0), (w // 2, h), (0, 255, 255), 1)


def dibujar_panel(frame, categoria_actual, mensaje):
    """Panel de información: categoría activa, contadores, teclas y mensajes."""
    h, w = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 110), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    cv2.putText(frame, f"Categoria: {categoria_actual}", (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

    x = 15
    for tecla, nombre in CATEGORIAS.items():
        texto = f"[{tecla}] {nombre}: {contar_fotos(nombre)}"
        color = (0, 255, 0) if nombre == categoria_actual else (200, 200, 200)
        cv2.putText(frame, texto, (x, 62),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1)
        x += 250

    cv2.putText(frame, "S: guardar | G: guia | Q: salir", (15, 95),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

    if mensaje:
        cv2.putText(frame, mensaje, (15, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camara", type=int, default=CAMARA_INDEX)
    parser.add_argument("--listar", action="store_true")
    args = parser.parse_args()

    if args.listar:
        listar_camaras()
        return

    preparar_carpetas()

    cap = abrir_camara(args.camara)
    if cap is None:
        print(f"No se pudo abrir la cámara {args.camara}.")
        print("Verifica que DroidCam esté en Start y que ninguna otra app la use.")
        print("Prueba: python captura.py --listar")
        return

    categoria_actual = CATEGORIAS["1"]
    mostrar_guia = True
    mensaje, mensaje_hasta = "", 0

    print("Cámara lista. Teclas: 1-4 categoría, S guardar, G guía, Q salir.")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("No se recibió imagen de la cámara.")
            break

        # Copia limpia: es la que se guarda (sin guía ni texto)
        frame_limpio = frame.copy()

        if mostrar_guia:
            dibujar_guia(frame)

        if time.time() > mensaje_hasta:
            mensaje = ""
        dibujar_panel(frame, categoria_actual, mensaje)

        cv2.imshow("Captura de dataset", frame)
        tecla = cv2.waitKey(1) & 0xFF

        if tecla == ord("q"):
            break
        elif tecla == ord("g"):
            mostrar_guia = not mostrar_guia
        elif chr(tecla) in CATEGORIAS:
            categoria_actual = CATEGORIAS[chr(tecla)]
            mensaje, mensaje_hasta = f"Categoria: {categoria_actual}", time.time() + 1.2
        elif tecla == ord("s"):
            archivo = siguiente_nombre(categoria_actual)
            cv2.imwrite(archivo, frame_limpio)
            mensaje, mensaje_hasta = f"Guardada: {os.path.basename(archivo)}", time.time() + 1.5
            print(f"Guardada: {archivo}")

    cap.release()
    cv2.destroyAllWindows()

    print("\nResumen del dataset:")
    for nombre in CATEGORIAS.values():
        print(f"  {nombre}: {contar_fotos(nombre)} fotos")


if __name__ == "__main__":
    main()
