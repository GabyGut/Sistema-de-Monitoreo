
from pathlib import Path
import argparse
import math
import yaml
import torch

from ultralytics import YOLO


# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATASET = ROOT / "dataset" / "deteccion"
DATA_YAML = DATASET / "data.yaml"
DATA_YAML_ENTRENAMIENTO = DATASET / "data_entrenamiento.yaml"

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

DIVISIONES = ["train", "val", "test"]

# Configuración para laptop CPU
EPOCHS = 50
IMG_SIZE = 512
BATCH = 1
PATIENCE = 15
WORKERS = 0
DISPOSITIVO = "cpu"


# ==========================================
# VERIFICAR HARDWARE
# ==========================================

def verificar_hardware():

    print("\nVERIFICACIÓN DEL HARDWARE")

    print(f"Procesador: {__import__('platform').processor()}")
    print(f"PyTorch: {torch.__version__}")
    print(f"CUDA disponible: {torch.cuda.is_available()}")

    print(f"Dispositivo seleccionado: {DISPOSITIVO}")

    print(f"Procesadores lógicos: {torch.get_num_threads()}")

    print("[OK] Entrenamiento configurado para CPU.")


# ==========================================
# VERIFICAR ANOTACIONES YOLO
# ==========================================

def verificar_anotacion(archivo, conteo_clases):

    errores = 0
    lineas_validas = 0

    try:

        with open(archivo, "r", encoding="utf-8") as f:

            for numero, linea in enumerate(f, start=1):

                if not linea.strip():
                    continue

                try:

                    valores = linea.split()

                    if len(valores) != 5:
                        raise ValueError(
                            "La anotación debe contener 5 valores."
                        )

                    clase = int(valores[0])

                    coordenadas = [
                        float(valor)
                        for valor in valores[1:]
                    ]

                    if clase < 0 or clase >= len(CLASES):
                        raise ValueError(
                            "Identificador de clase inválido."
                        )

                    if not all(
                        math.isfinite(valor)
                        for valor in coordenadas
                    ):
                        raise ValueError(
                            "Coordenadas no finitas."
                        )

                    x, y, ancho, alto = coordenadas

                    if not all(
                        0 <= valor <= 1
                        for valor in coordenadas
                    ):
                        raise ValueError(
                            "Coordenadas fuera del rango 0-1."
                        )

                    if ancho <= 0 or alto <= 0:
                        raise ValueError(
                            "Ancho o alto inválido."
                        )

                    if (
                        x - ancho / 2 < 0
                        or x + ancho / 2 > 1
                        or y - alto / 2 < 0
                        or y + alto / 2 > 1
                    ):
                        raise ValueError(
                            "La caja sale de los límites de la imagen."
                        )

                    conteo_clases[clase] += 1
                    lineas_validas += 1

                except (ValueError, TypeError) as error:

                    print(
                        f"[ERROR] {archivo.name}, "
                        f"línea {numero}: {error}"
                    )

                    errores += 1

    except OSError as error:

        print(f"[ERROR] No se pudo leer {archivo.name}: {error}")
        errores += 1

    return errores, lineas_validas


# ==========================================
# VERIFICAR DATASET
# ==========================================

def verificar_dataset():

    print("\n" + "=" * 50)
    print("VERIFICACIÓN DEL DATASET DE DETECCIÓN")
    print("=" * 50)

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
        return False

    print("[OK] Configuración YAML correcta.")

    errores = 0
    resumen = {}

    for division in DIVISIONES:

        print(f"\n--- CONJUNTO: {division.upper()} ---")

        carpeta_imagenes = DATASET / "images" / division
        carpeta_etiquetas = DATASET / "labels" / division

        if not carpeta_imagenes.exists():
            print("[ERROR] No existe la carpeta de imágenes.")
            errores += 1
            continue

        if not carpeta_etiquetas.exists():
            print("[ERROR] No existe la carpeta de etiquetas.")
            errores += 1
            continue

        imagenes = [
            archivo
            for archivo in carpeta_imagenes.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in EXTENSIONES
        ]

        etiquetas = list(carpeta_etiquetas.glob("*.txt"))

        nombres_imagenes = {
            archivo.stem for archivo in imagenes
        }

        nombres_etiquetas = {
            archivo.stem for archivo in etiquetas
        }

        faltantes = nombres_imagenes - nombres_etiquetas
        sobrantes = nombres_etiquetas - nombres_imagenes

        for nombre in sorted(faltantes):
            print(f"[ERROR] Imagen sin etiqueta: {nombre}")
            errores += 1

        for nombre in sorted(sobrantes):
            print(f"[ERROR] Etiqueta sin imagen: {nombre}")
            errores += 1

        if not imagenes:
            print("[ERROR] No hay imágenes.")
            errores += 1
            continue

        conteo_clases = [0] * len(CLASES)

        etiquetas_vacias = 0
        etiquetas_anotadas = 0
        anotaciones_totales = 0

        for etiqueta in etiquetas:

            if etiqueta.stem not in nombres_imagenes:
                continue

            try:

                contenido = etiqueta.read_text(
                    encoding="utf-8"
                ).strip()

            except OSError as error:

                print(f"[ERROR] No se pudo leer {etiqueta.name}: {error}")
                errores += 1
                continue

            if not contenido:
                etiquetas_vacias += 1
                continue

            etiquetas_anotadas += 1

            cantidad_errores, cantidad_anotaciones = (
                verificar_anotacion(
                    etiqueta,
                    conteo_clases
                )
            )

            errores += cantidad_errores
            anotaciones_totales += cantidad_anotaciones

        print(f"Imágenes: {len(imagenes)}")
        print(f"Etiquetas: {len(etiquetas)}")
        print(f"Etiquetas vacías: {etiquetas_vacias}")
        print(f"Etiquetas con anotaciones: {etiquetas_anotadas}")
        print(f"Anotaciones válidas: {anotaciones_totales}")

        print("\nAnotaciones por clase:")

        for indice, nombre in enumerate(CLASES):

            print(f"  {nombre}: {conteo_clases[indice]}")

        resumen[division] = {
            "imagenes": len(imagenes),
            "vacias": etiquetas_vacias,
            "anotadas": etiquetas_anotadas,
            "anotaciones": anotaciones_totales
        }

    print("\n" + "=" * 50)
    print("RESUMEN DE VALIDACIÓN")
    print("=" * 50)

    for division, datos in resumen.items():

        print(f"\n{division.upper()}")
        print(f"Imágenes: {datos['imagenes']}")
        print(f"Negativas: {datos['vacias']}")
        print(f"Con defectos anotados: {datos['anotadas']}")
        print(f"Total de anotaciones: {datos['anotaciones']}")

    if "train" not in resumen or "val" not in resumen:
        errores += 1

    elif (
        resumen["train"]["anotaciones"] == 0
        or resumen["val"]["anotaciones"] == 0
    ):
        print("[ERROR] Train o val no contienen anotaciones.")
        errores += 1

    if errores > 0:

        print(f"\n[ERROR] Se encontraron {errores} problemas.")
        return False

    print("\n[OK] Dataset validado correctamente.")

    return True


# ==========================================
# GENERAR YAML PARA ULTRALYTICS
# ==========================================

def generar_yaml_entrenamiento():

    with open(DATA_YAML, "r", encoding="utf-8") as archivo:
        configuracion = yaml.safe_load(archivo)

    # Ruta absoluta del dataset
    configuracion["path"] = str(DATASET.resolve())

    with open(
        DATA_YAML_ENTRENAMIENTO,
        "w",
        encoding="utf-8"
    ) as archivo:

        yaml.safe_dump(
            configuracion,
            archivo,
            allow_unicode=True,
            sort_keys=False
        )

    print("[OK] Configuración de entrenamiento generada.")
    print(f"Ruta: {DATA_YAML_ENTRENAMIENTO}")

    return DATA_YAML_ENTRENAMIENTO

# ==========================================
# ENTRENAMIENTO
# ==========================================

def entrenar(epocas, nombre):

    print("\nSISTEMA DE MONITOREO")
    print("ENTRENAMIENTO YOLO - DETECCIÓN")

    verificar_hardware()

    if not verificar_dataset():

        print("\n[ERROR] Dataset no válido.")
        print("Entrenamiento cancelado.")
        return

    print("\nCONFIGURACIÓN DEL ENTRENAMIENTO")

    print(f"Modelo: {MODELO_BASE}")
    print(f"Épocas: {epocas}")
    print(f"Imagen: {IMG_SIZE}")
    print(f"Batch: {BATCH}")
    print(f"Paciencia: {PATIENCE}")
    print(f"Workers: {WORKERS}")
    print(f"Dispositivo: {DISPOSITIVO}")

    # Limitar hilos para evitar saturar la laptop
    torch.set_num_threads(4)

    print("\nCargando modelo base...")

    modelo = YOLO(MODELO_BASE)

    print("\nIniciando entrenamiento...")

    yaml_entrenamiento = generar_yaml_entrenamiento()

    modelo.train(
    data=str(yaml_entrenamiento),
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
        description="Entrenamiento YOLO de detección."
    )

    parser.add_argument(
        "--entrenar",
        action="store_true",
        help="Autoriza iniciar el entrenamiento."
    )

    parser.add_argument(
        "--prueba",
        action="store_true",
        help="Ejecuta una prueba de una época."
    )

    args = parser.parse_args()

    if args.prueba:

        entrenar(
            epocas=1,
            nombre="deteccion_prueba"
        )

    elif args.entrenar:

        entrenar(
            epocas=EPOCHS,
            nombre="deteccion"
        )

    else:

        print("\nEntrenamiento no iniciado.")
        print("Modo de verificación.")

        if verificar_dataset():
            print("\n[OK] Dataset preparado.")
            print("Prueba inicial: utiliza --prueba")
            print("Entrenamiento completo: utiliza --entrenar")
        else:
            print("\n[ERROR] El dataset necesita correcciones.")
