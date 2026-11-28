
from pathlib import Path
import argparse
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATASET = ROOT / "dataset" / "clasificacion"
MODELOS = ROOT / "modelos"

MODELO_BASE = "yolo26n-cls.pt"

EPOCHS = 100
IMG_SIZE = 224
BATCH = 8


# ==========================================
# ENTRENAMIENTO
# ==========================================

def entrenar():

    print("\nSISTEMA DE MONITOREO")
    print("ENTRENAMIENTO YOLO - CLASIFICACIÓN")

    if not DATASET.exists():
        print("[ERROR] No existe el dataset.")
        return

    for division in ["train", "val", "test"]:
        if not (DATASET / division).exists():
            print(f"[ERROR] Falta el conjunto {division}.")
            return

    for categoria in [
        "buenas", "deformada",
        "etiqueta_mala", "rechazadas"
    ]:
        if not any(
            (DATASET / "train" / categoria).glob("*")
        ):
            print(f"[ERROR] No hay imágenes en {categoria}.")
            return

    modelo = YOLO(MODELO_BASE)

    modelo.train(
        data=str(DATASET),
        epochs=EPOCHS,
        imgsz=IMG_SIZE,
        batch=BATCH,
        project=str(MODELOS),
        name="clasificacion",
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
