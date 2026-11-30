
from pathlib import Path
import argparse
import yaml
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATASET = ROOT / "dataset" / "deteccion"
DATA_YAML = DATASET / "data.yaml"

MODELOS = ROOT / "modelos"

MODELO_BASE = "yolo26n.pt"

CLASES = [
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]

EXTENSIONES = {
    ".jpg", ".jpeg", ".png",
    ".bmp", ".webp"
}

EPOCHS = 100
IMG_SIZE = 640
BATCH = 4
PATIENCE = 20

# Se puede cambiar a "cpu", 0 o "auto"
DISPOSITIVO = "auto"


# ==========================================
# VERIFICAR DATASET
# ==========================================

def verificar_dataset():

    print("\nVERIFICACIÓN DEL DATASET DE DETECCIÓN")

    if not DATA_YAML.exists():
        print("[ERROR] No existe data.yaml.")
        return False

    try:

        with open(DATA_YAML, "r", encoding="utf-8") as archivo:
            configuracion = yaml.safe_load(archivo)

    except Exception as error:

        print(f"[ERROR] No se pudo leer data.yaml: {error}")
        return False

    if not isinstance(configuracion, dict):
        print("[ERROR] Configuración YAML inválida.")
        return False

    if configuracion.get("nc") != len(CLASES):
        print("[ERROR] La cantidad de clases no coincide.")
        return False

    if configuracion.get("names") != CLASES:
        print("[ERROR] Los nombres de las clases no coinciden.")
        print("Clases esperadas:", CLASES)
        return False

    print("[OK] Configuración YAML correcta.")

    for division in ["train", "val"]:

        imagenes = DATASET / "images" / division
        etiquetas = DATASET / "labels" / division

        if not imagenes.exists() or not etiquetas.exists():
            print(f"[ERROR] Faltan carpetas de {division}.")
            return False

        archivos_imagen = [
            archivo for archivo in imagenes.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in EXTENSIONES
        ]

        if not archivos_imagen:
            print(f"[ERROR] No hay imágenes en {division}.")
            return False

        nombres_imagen = {
            archivo.stem for archivo in archivos_imagen
        }

        nombres_etiqueta = {
            archivo.stem
            for archivo in etiquetas.glob("*.txt")
        }

        faltantes = nombres_imagen - nombres_etiqueta
        sobrantes = nombres_etiqueta - nombres_imagen

        if faltantes:
            print(
                f"[ERROR] Hay {len(faltantes)} imágenes "
                f"sin archivo de etiqueta en {division}."
            )
            return False

        if sobrantes:
            print(
                f"[ERROR] Hay {len(sobrantes)} etiquetas "
                f"sin imagen correspondiente en {division}."
            )
            return False

        print(
            f"[OK] {division}: "
            f"{len(archivos_imagen)} imágenes y "
            f"{len(nombres_etiqueta)} etiquetas."
        )

    return True


# ==========================================
# ENTRENAMIENTO
# ==========================================

def entrenar():

    print("\nSISTEMA DE MONITOREO")
    print("ENTRENAMIENTO YOLO - DETECCIÓN")

    if not verificar_dataset():
        print("\n[ERROR] Dataset no válido.")
        return

    print("\nConfiguración:")
    print(f"Modelo: {MODELO_BASE}")
    print(f"Épocas máximas: {EPOCHS}")
    print(f"Tamaño de imagen: {IMG_SIZE}")
    print(f"Batch: {BATCH}")
    print(f"Dispositivo: {DISPOSITIVO}")

    modelo = YOLO(MODELO_BASE)

    modelo.train(
        data=str(DATA_YAML),
        epochs=EPOCHS,
        imgsz=IMG_SIZE,
        batch=BATCH,
        patience=PATIENCE,
        project=str(MODELOS),
        name="deteccion",
        device=DISPOSITIVO
    )

    print("\nEntrenamiento finalizado.")
    print(
        "Modelo esperado: "
        "modelos/deteccion/weights/best.pt"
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
