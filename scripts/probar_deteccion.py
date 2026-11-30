
from pathlib import Path
import argparse
from ultralytics import YOLO

# Rutas principales
ROOT = Path(__file__).resolve().parent.parent

MODELO = ROOT / "modelos" / "deteccion" / "weights" / "best.pt"
DATASET_TEST = ROOT / "dataset" / "deteccion" / "images" / "test"
RESULTADOS = ROOT / "resultados" / "deteccion"


def probar_deteccion(ruta_imagen=None, confianza=0.25):

    print("=" * 55)
    print("SISTEMA DE MONITOREO")
    print("PRUEBA VISUAL DEL MODELO YOLO - DETECCIÓN")
    print("=" * 55)

    # Verificar modelo
    if not MODELO.exists():
        print("[ERROR] No se encontró el modelo:")
        print(MODELO)
        return

    # Cargar modelo
    print("\nCargando modelo...")
    modelo = YOLO(str(MODELO))

    # Seleccionar imágenes
    if ruta_imagen:
        imagen = Path(ruta_imagen)

        if not imagen.is_absolute():
            imagen = ROOT / imagen

        if not imagen.exists():
            print(f"[ERROR] No se encontró la imagen: {imagen}")
            return

        origen = str(imagen)

    else:
        if not DATASET_TEST.exists():
            print("[ERROR] No existe la carpeta TEST.")
            return

        origen = str(DATASET_TEST)

    # Ejecutar detección
    print("\nEjecutando detección...")
    resultados = modelo.predict(
        source=origen,
        conf=confianza,
        imgsz=512,
        device="cpu",
        save=True,
        project=str(RESULTADOS),
        name="prueba_visual",
        exist_ok=True,
        verbose=True
    )

    # Mostrar resumen
    print("\n" + "=" * 55)
    print("RESUMEN DE DETECCIONES")
    print("=" * 55)

    for resultado in resultados:

        nombre = Path(resultado.path).name
        cantidad = len(resultado.boxes)

        print(f"\nImagen: {nombre}")
        print(f"Defectos detectados: {cantidad}")

        for caja in resultado.boxes:

            clase_id = int(caja.cls[0])
            confianza_caja = float(caja.conf[0])

            nombre_clase = modelo.names[clase_id]

            print(
                f"  - {nombre_clase}: "
                f"{confianza_caja * 100:.2f}%"
            )

    print("\n[OK] Prueba visual finalizada.")
    print(f"Resultados guardados en: {RESULTADOS / 'prueba_visual'}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--imagen",
        type=str,
        default=None,
        help="Ruta de una imagen específica para probar."
    )

    parser.add_argument(
        "--confianza",
        type=float,
        default=0.25,
        help="Umbral de confianza entre 0 y 1."
    )

    args = parser.parse_args()

    if not 0 < args.confianza < 1:
        parser.error("La confianza debe estar entre 0 y 1.")

    probar_deteccion(
        ruta_imagen=args.imagen,
        confianza=args.confianza
    )
