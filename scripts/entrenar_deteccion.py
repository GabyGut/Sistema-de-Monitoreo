
from pathlib import Path
import argparse
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATA_YAML = ROOT / "dataset" / "deteccion" / "data.yaml"
MODELOS = ROOT / "modelos"

MODELO_BASE = "yolo26n.pt"

EPOCHS = 100
IMG_SIZE = 640
BATCH = 4


# ==========================================
# ENTRENAMIENTO
# ==========================================

def entrenar():

    print("\nSISTEMA DE MONITOREO")
    print("ENTRENAMIENTO YOLO - DETECCIÓN")

    if not DATA_YAML.exists():
        print("[ERROR] No existe data.yaml.")
        return

    for division in ["train", "val"]:
        imagenes = (
            ROOT / "dataset" / "deteccion"
            / "images" / division
        )

        etiquetas = (
            ROOT / "dataset" / "deteccion"
            / "labels" / division
        )

        if not imagenes.exists() or not etiquetas.exists():
            print(f"[ERROR] Faltan carpetas de {division}.")
            return

        if not any(imagenes.iterdir()):
            print(f"[ERROR] No hay imágenes en {division}.")
            return

    modelo = YOLO(MODELO_BASE)

    modelo.train(
        data=str(DATA_YAML),
        epochs=EPOCHS,
        imgsz=IMG_SIZE,
        batch=BATCH,
        project=str(MODELOS),
        name="deteccion",
        device="cpu"
    )

    print("\nEntrenamiento finalizado.")


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--entrenar",
        action="store_true",
        help="Autoriza iniciar el entrenamiento"
    )

    args = parser.parse_args()

    if args.entrenar:
        entrenar()
    else:
        print("Entrenamiento no iniciado.")
        print("Este programa está preparado.")
        print("Para entrenar posteriormente utiliza --entrenar.")
