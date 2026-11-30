
from pathlib import Path
import argparse
import torch
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATASET = ROOT / "dataset" / "clasificacion"
MODELOS = ROOT / "modelos"

CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]

MODELO_BASE = "yolo26n-cls.pt"

EPOCHS = 100
IMG_SIZE = 224
BATCH = 8
PATIENCE = 20


# ==========================================
# VERIFICAR DATASET
# ==========================================

def verificar_dataset():

    print("\nVERIFICACIÓN DEL DATASET")

    if not DATASET.exists():
        print("[ERROR] No existe el dataset.")
        return False

    for division in ["train", "val", "test"]:

        carpeta = DATASET / division

        if not carpeta.exists():
            print(f"[ERROR] Falta el conjunto {division}.")
            return False

        for categoria in CATEGORIAS:

            directorio = carpeta / categoria

            if not directorio.exists():
                print(
                    f"[ERROR] Falta {division}/{categoria}."
                )
                return False

            imagenes = [
                archivo for archivo in directorio.iterdir()
                if archivo.is_file()
                and archivo.suffix.lower() in {
                    ".jpg", ".jpeg", ".png",
                    ".bmp", ".webp"
                }
            ]

            if not imagenes:
                print(
                    f"[ERROR] No hay imágenes en "
                    f"{division}/{categoria}."
                )
                return False

            print(
                f"[OK] {division}/{categoria}: "
                f"{len(imagenes)} imágenes"
            )

    return True


# ==========================================
# ENTRENAMIENTO
# ==========================================

def entrenar():

    print("\nSISTEMA DE MONITOREO")
    print("ENTRENAMIENTO YOLO - CLASIFICACIÓN")

    if not verificar_dataset():
        print("\n[ERROR] Dataset no válido.")
        return

    # Detectar GPU disponible
    if torch.cuda.is_available():

        dispositivo = 0

        print("\n[OK] GPU NVIDIA detectada:")
        print(torch.cuda.get_device_name(0))

    else:

        dispositivo = "cpu"

        print("\n[AVISO] No se detectó CUDA.")
        print("El entrenamiento utilizará el procesador.")

    print("\nConfiguración:")
    print(f"Modelo: {MODELO_BASE}")
    print(f"Épocas máximas: {EPOCHS}")
    print(f"Tamaño de imagen: {IMG_SIZE}")
    print(f"Batch: {BATCH}")
    print(f"Dispositivo: {dispositivo}")

    modelo = YOLO(MODELO_BASE)

    modelo.train(
        data=str(DATASET),
        epochs=EPOCHS,
        imgsz=IMG_SIZE,
        batch=BATCH,
        patience=PATIENCE,
        project=str(MODELOS),
        name="clasificacion",
        device=dispositivo
    )

    print("\nEntrenamiento finalizado.")
    print(
        "Modelo esperado: "
        "modelos/clasificacion/weights/best.pt"
    )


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
        print("\nEntrenamiento no iniciado.")
        print("El programa está preparado.")
        print(
            "Para entrenar posteriormente utiliza "
            "--entrenar."
        )
