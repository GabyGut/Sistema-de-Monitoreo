
from pathlib import Path
import argparse
import time
import cv2
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

MODELO_CLASIFICACION = (
    ROOT / "modelos" / "clasificacion"
    / "weights" / "best.pt"
)

MODELO_DETECCION = (
    ROOT / "modelos" / "deteccion"
    / "weights" / "best.pt"
)

RESULTADOS = ROOT / "resultados" / "pruebas_roi"

CONFIANZA = 0.25
DEVICE = "cpu"


# ==========================================
# SELECCIONAR REGIÓN DE INTERÉS
# ==========================================

def seleccionar_roi(imagen):

    alto, ancho = imagen.shape[:2]

    escala = min(1000 / ancho, 700 / alto, 1.0)

    vista = cv2.resize(
        imagen,
        (int(ancho * escala), int(alto * escala))
    )

    print("\n[INFO] Selecciona toda la botella.")
    print("[INFO] Presiona ENTER para confirmar.")
    print("[INFO] Presiona C para cancelar.")

    x, y, w, h = cv2.selectROI(
        "Seleccionar botella",
        vista,
        showCrosshair=True,
        fromCenter=False
    )

    cv2.destroyAllWindows()

    if w == 0 or h == 0:
        raise ValueError("No se seleccionó una región válida.")

    x1 = max(0, int(x / escala))
    y1 = max(0, int(y / escala))

    x2 = min(ancho, int((x + w) / escala))
    y2 = min(alto, int((y + h) / escala))

    recorte = imagen[y1:y2, x1:x2].copy()

    print(f"[OK] ROI seleccionada: {x1}, {y1}, {x2}, {y2}")

    return recorte


# ==========================================
# CLASIFICACIÓN
# ==========================================

def clasificar(modelo, imagen):

    inicio = time.perf_counter()

    resultado = modelo.predict(
        source=imagen,
        imgsz=224,
        device=DEVICE,
        verbose=False
    )[0]

    tiempo = (time.perf_counter() - inicio) * 1000

    categoria = modelo.names[resultado.probs.top1]
    confianza = resultado.probs.top1conf.item()

    return categoria, confianza, tiempo


# ==========================================
# DETECCIÓN
# ==========================================

def detectar(modelo, imagen, resolucion):

    inicio = time.perf_counter()

    resultado = modelo.predict(
        source=imagen,
        imgsz=resolucion,
        conf=CONFIANZA,
        device=DEVICE,
        verbose=False
    )[0]

    tiempo = (time.perf_counter() - inicio) * 1000

    return resultado, tiempo


# ==========================================
# EJECUTAR PRUEBA
# ==========================================

def ejecutar_prueba(
    nombre,
    imagen,
    modelo_clasificacion,
    modelo_deteccion,
    resolucion,
    carpeta
):

    print("\n" + "=" * 60)
    print(f"PRUEBA: {nombre}")
    print("=" * 60)

    categoria, confianza, tiempo_cls = clasificar(
        modelo_clasificacion,
        imagen
    )

    resultado, tiempo_det = detectar(
        modelo_deteccion,
        imagen,
        resolucion
    )

    print(f"Resolución detección: {resolucion}")
    print(f"Clasificación: {categoria}")
    print(f"Confianza clasificación: {confianza * 100:.2f}%")

    cantidad = len(resultado.boxes)

    print(f"\nDefectos detectados: {cantidad}")

    if cantidad == 0:
        print("  No se detectaron defectos.")

    else:

        for caja in resultado.boxes:

            clase = int(caja.cls[0])
            confianza_caja = float(caja.conf[0])

            defecto = modelo_deteccion.names[clase]

            print(
                f"  - {defecto}: "
                f"{confianza_caja * 100:.2f}%"
            )

    print(f"\nTiempo clasificación: {tiempo_cls:.2f} ms")
    print(f"Tiempo detección: {tiempo_det:.2f} ms")
    print(f"Tiempo total: {tiempo_cls + tiempo_det:.2f} ms")

    ruta_salida = carpeta / f"{nombre}.jpg"

    resultado.save(filename=str(ruta_salida))

    print(f"[OK] Resultado guardado: {ruta_salida}")

    return {
        "prueba": nombre,
        "categoria": categoria,
        "confianza": confianza,
        "defectos": cantidad,
        "tiempo": tiempo_cls + tiempo_det
    }


# ==========================================
# ANÁLISIS COMPARATIVO
# ==========================================

def probar_roi(ruta_imagen):

    ruta = Path(ruta_imagen)

    if not ruta.is_absolute():
        ruta = ROOT / ruta

    if not ruta.is_file():
        raise FileNotFoundError(
            f"No se encontró la imagen: {ruta}"
        )

    imagen = cv2.imread(str(ruta))

    if imagen is None:
        raise RuntimeError("No se pudo abrir la imagen.")

    carpeta = RESULTADOS / ruta.stem
    carpeta.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 60)
    print("SISTEMA DE MONITOREO")
    print("PRUEBA COMPARATIVA DE ROI")
    print("=" * 60)

    recorte = seleccionar_roi(imagen)

    cv2.imwrite(
        str(carpeta / "roi_original.jpg"),
        recorte
    )

    print("\n[INFO] Cargando modelos YOLO...")

    modelo_cls = YOLO(str(MODELO_CLASIFICACION))
    modelo_det = YOLO(str(MODELO_DETECCION))

    pruebas = [
        ("original_512", imagen, 512),
        ("roi_512", recorte, 512),
        ("original_640", imagen, 640),
        ("roi_640", recorte, 640)
    ]

    resultados = []

    for nombre, entrada, resolucion in pruebas:

        resultado = ejecutar_prueba(
            nombre,
            entrada,
            modelo_cls,
            modelo_det,
            resolucion,
            carpeta
        )

        resultados.append(resultado)

    print("\n" + "=" * 75)
    print("RESUMEN COMPARATIVO")
    print("=" * 75)

    print(
        f"{'Prueba':<16}"
        f"{'Categoría':<23}"
        f"{'Confianza':>12}"
        f"{'Defectos':>10}"
        f"{'Tiempo ms':>14}"
    )

    print("-" * 75)

    for r in resultados:

        print(
            f"{r['prueba']:<16}"
            f"{r['categoria']:<23}"
            f"{r['confianza'] * 100:>11.2f}%"
            f"{r['defectos']:>10}"
            f"{r['tiempo']:>14.2f}"
        )

    print("=" * 75)
    print(f"\n[OK] Resultados guardados en:\n{carpeta}")


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Prueba comparativa de ROI con YOLO."
    )

    parser.add_argument(
        "--imagen",
        required=True,
        type=str
    )

    args = parser.parse_args()

    try:
        probar_roi(args.imagen)

    except Exception as error:
        print(f"\n[ERROR] {error}")

    finally:
        cv2.destroyAllWindows()
