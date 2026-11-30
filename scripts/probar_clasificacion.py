
from pathlib import Path
import argparse
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

MODELO = (
    ROOT / "modelos" / "clasificacion"
    / "weights" / "best.pt"
)

IMG_SIZE = 224

CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]


# ==========================================
# PROBAR CLASIFICACIÓN
# ==========================================

def probar_clasificacion(ruta_imagen):

    print("\nSISTEMA DE MONITOREO")
    print("PRUEBA YOLO - CLASIFICACIÓN")
    print("=" * 45)

    imagen = Path(ruta_imagen)

    # Comprobar imagen
    if not imagen.exists() or not imagen.is_file():
        print("[ERROR] No se encontró la imagen.")
        return

    if imagen.suffix.lower() not in {
        ".jpg", ".jpeg", ".png",
        ".bmp", ".webp"
    }:
        print("[ERROR] Formato de imagen no compatible.")
        return

    # Comprobar modelo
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
            imgsz=IMG_SIZE,
            verbose=False
        )

        resultado = resultados[0]

        if resultado.probs is None:
            print("[ERROR] No se obtuvo una clasificación.")
            return

        # Obtener predicción principal
        indice = resultado.probs.top1
        confianza = resultado.probs.top1conf.item()
        nombre = modelo.names[indice]

        # Comprobar categorías esperadas
        categorias_modelo = list(modelo.names.values())

        print("\nRESULTADO DEL ANÁLISIS")
        print("-" * 45)

        print(f"Imagen: {imagen.name}")
        print(f"Clasificación: {nombre}")
        print(f"Confianza: {confianza * 100:.2f}%")

        print("\nPROBABILIDADES POR CATEGORÍA")
        print("-" * 45)

        probabilidades = resultado.probs.data.tolist()

        for indice, probabilidad in enumerate(probabilidades):

            categoria = modelo.names[indice]

            print(
                f"{categoria:<22} "
                f"{probabilidad * 100:>7.2f}%"
            )

        print("-" * 45)

        if categorias_modelo != CATEGORIAS:
            print(
                "[AVISO] Las categorías del modelo "
                "no coinciden con las esperadas."
            )

        print("\n[OK] Análisis finalizado.")

    except Exception as error:

        print(
            f"\n[ERROR] No se pudo analizar la imagen: {error}"
        )


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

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
