
from pathlib import Path
import argparse
from ultralytics import YOLO

# Rutas principales
ROOT = Path(__file__).resolve().parent.parent
MODELO = ROOT / "modelos" / "clasificacion" / "weights" / "best.pt"


def probar_clasificacion(ruta_imagen):
    print("\nSISTEMA DE MONITOREO")
    print("PRUEBA YOLO - CLASIFICACIÓN")
    print("=" * 40)

    imagen = Path(ruta_imagen)

    # Comprobar que exista la imagen
    if not imagen.exists() or not imagen.is_file():
        print("[ERROR] No se encontró la imagen.")
        return

    # Comprobar que exista el modelo entrenado
    if not MODELO.exists():
        print("[ERROR] No se encontró el modelo entrenado.")
        print(f"Ruta esperada: {MODELO}")
        print("Primero será necesario entrenar el modelo.")
        return

    try:
        print("[INFO] Cargando modelo...")
        modelo = YOLO(str(MODELO))

        print("[INFO] Analizando imagen...")
        resultados = modelo.predict(
            source=str(imagen),
            imgsz=224,
            verbose=False
        )

        resultado = resultados[0]

        if resultado.probs is None:
            print("[ERROR] No se obtuvo una clasificación.")
            return

        # Obtener la clase con mayor probabilidad
        indice = resultado.probs.top1
        confianza = resultado.probs.top1conf.item()
        nombre = modelo.names[indice]

        print("\nRESULTADO DEL ANÁLISIS")
        print("-" * 40)
        print(f"Imagen: {imagen.name}")
        print(f"Clasificación: {nombre}")
        print(f"Confianza: {confianza * 100:.2f}%")
        print("-" * 40)

    except Exception as error:
        print(f"[ERROR] No se pudo analizar la imagen: {error}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Prueba el modelo YOLO de clasificación."
    )

    parser.add_argument(
        "--imagen",
        required=True,
        help="Ruta de la imagen que se desea analizar."
    )

    args = parser.parse_args()
    probar_clasificacion(args.imagen)
