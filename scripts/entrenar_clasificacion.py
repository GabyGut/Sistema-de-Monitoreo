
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
BATCH = 4
PATIENCE = 20
WORKERS = 0
DISPOSITIVO = "cpu"


# ==========================================
# VERIFICAR HARDWARE
# ==========================================

def verificar_hardware():

    print("\nVERIFICACIÓN DEL HARDWARE")
    print("-" * 45)

    print(f"PyTorch: {torch.__version__}")
    print(f"CUDA disponible: {torch.cuda.is_available()}")

    if torch.cuda.is_available():
        print("[ERROR] Este script está configurado para CPU.")
        return False

    torch.set_num_threads(4)

    print(f"Hilos de CPU configurados: {torch.get_num_threads()}")
    print("[OK] Entrenamiento configurado para CPU.")

    return True


# ==========================================
# VERIFICAR DATASET
# ==========================================

def verificar_dataset():

    print("\n" + "=" * 50)
    print("VERIFICACIÓN DEL DATASET DE CLASIFICACIÓN")
    print("=" * 50)

    if not DATASET.exists():
        print("[ERROR] No existe el dataset.")
        return False

    extensiones = {
        ".jpg", ".jpeg", ".png",
        ".bmp", ".webp"
    }

    for division in ["train", "val", "test"]:

        carpeta = DATASET / division

        if not carpeta.exists():
            print(f"[ERROR] Falta el conjunto {division}.")
            return False

        total = 0

        print(f"\n--- CONJUNTO: {division.upper()} ---")

        for categoria in CATEGORIAS:

            directorio = carpeta / categoria

            if not directorio.exists():
                print(f"[ERROR] Falta {division}/{categoria}.")
                return False

            imagenes = [
                archivo for archivo in directorio.iterdir()
                if archivo.is_file()
                and archivo.suffix.lower() in extensiones
            ]

            if not imagenes:
                print(f"[ERROR] No hay imágenes en {division}/{categoria}.")
                return False

            cantidad = len(imagenes)
            total += cantidad

            print(f"[OK] {categoria}: {cantidad} imágenes")

        print(f"Total de imágenes: {total}")

    print("\n[OK] Dataset validado correctamente.")

    return True


# ==========================================
# ENTRENAMIENTO
# ==========================================

def entrenar(epocas, nombre):

    print("\n" + "=" * 50)
    print("CONFIGURACIÓN DEL ENTRENAMIENTO")
    print("=" * 50)

    if not verificar_hardware():
        return

    if not verificar_dataset():
        print("[ERROR] Dataset no válido.")
        return

    print(f"\nModelo: {MODELO_BASE}")
    print(f"Épocas: {epocas}")
    print(f"Imagen: {IMG_SIZE}")
    print(f"Batch: {BATCH}")
    print(f"Paciencia: {PATIENCE}")
    print(f"Workers: {WORKERS}")
    print(f"Dispositivo: {DISPOSITIVO}")

    print("\nCargando modelo base...")

    modelo = YOLO(MODELO_BASE)

    print("\nIniciando entrenamiento...")

    modelo.train(
        data=str(DATASET),
        epochs=epocas,
        imgsz=IMG_SIZE,
        batch=BATCH,
        patience=PATIENCE,
        workers=WORKERS,
        device=DISPOSITIVO,
        project=str(MODELOS),
        name=nombre,
        exist_ok=False,
        cache=False,
        amp=False,
        plots=False,
        save=True,
        verbose=True
    )

    print("\nEntrenamiento finalizado.")
    print(f"Resultados: modelos/{nombre}/")
    print(f"Mejores pesos: modelos/{nombre}/weights/best.pt")


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Entrenamiento YOLO de clasificación"
    )

    grupo = parser.add_mutually_exclusive_group(required=True)

    grupo.add_argument(
        "--prueba",
        action="store_true",
        help="Ejecutar una época de prueba"
    )

    grupo.add_argument(
        "--entrenar",
        action="store_true",
        help="Ejecutar el entrenamiento completo"
    )

    args = parser.parse_args()

    if args.prueba:

        entrenar(
            epocas=1,
            nombre="clasificacion_prueba"
        )

    elif args.entrenar:

        entrenar(
            epocas=EPOCHS,
            nombre="clasificacion"
        )
