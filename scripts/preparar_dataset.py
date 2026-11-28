
from pathlib import Path
import shutil
import random

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

ORIGINALES = ROOT / "dataset" / "originales"
DESTINO = ROOT / "dataset" / "clasificacion"

CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "rechazadas"
]

EXTENSIONES = {
    ".jpg", ".jpeg", ".png",
    ".bmp", ".webp"
}

PORCENTAJES = {
    "train": 0.70,
    "val": 0.20,
    "test": 0.10
}

SEMILLA = 42


# ==========================================
# DISTRIBUIR IMÁGENES
# ==========================================

def distribuir_imagenes(imagenes):

    total = len(imagenes)

    cantidades = {
        nombre: int(total * porcentaje)
        for nombre, porcentaje in PORCENTAJES.items()
    }

    # Distribuir los elementos restantes
    restantes = total - sum(cantidades.values())

    orden = sorted(
        PORCENTAJES,
        key=lambda nombre: (
            total * PORCENTAJES[nombre]
            - cantidades[nombre]
        ),
        reverse=True
    )

    for nombre in orden[:restantes]:
        cantidades[nombre] += 1

    return cantidades


# ==========================================
# PREPARAR DATASET
# ==========================================

def preparar_dataset():

    print("\nSISTEMA DE MONITOREO")
    print("PREPARACIÓN DEL DATASET YOLO")

    # Verificar carpeta original
    if not ORIGINALES.exists():
        print("\n[ERROR] No existe la carpeta originales.")
        return

    # Evitar sobrescribir resultados anteriores
    for division in PORCENTAJES:

        carpeta = DESTINO / division

        if carpeta.exists():

            archivos = list(carpeta.rglob("*"))

            if any(archivo.is_file() for archivo in archivos):
                print(
                    "\n[ERROR] El destino ya contiene archivos."
                )
                print("No se modificó ningún archivo.")
                print("Revisa o limpia el dataset antes de continuar.")
                return

    random.seed(SEMILLA)

    total_general = 0

    # Procesar cada categoría
    for categoria in CATEGORIAS:

        print(f"\nCategoría: {categoria}")

        origen = ORIGINALES / categoria

        if not origen.exists():
            print("[AVISO] No existe esta carpeta.")
            continue

        imagenes = [
            archivo for archivo in origen.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in EXTENSIONES
        ]

        if not imagenes:
            print("[AVISO] No hay imágenes disponibles.")
            continue

        # Mezclar imágenes aleatoriamente
        random.shuffle(imagenes)

        # Calcular cantidades
        cantidades = distribuir_imagenes(imagenes)

        inicio = 0

        # Copiar imágenes a cada conjunto
        for division, cantidad in cantidades.items():

            seleccion = imagenes[
                inicio:inicio + cantidad
            ]

            inicio += cantidad

            destino = DESTINO / division / categoria

            destino.mkdir(
                parents=True,
                exist_ok=True
            )

            for imagen in seleccion:

                shutil.copy2(
                    imagen,
                    destino / imagen.name
                )

            print(
                f"  {division}: {len(seleccion)} imágenes"
            )

        total_general += len(imagenes)

    print("\n" + "=" * 45)
    print("RESUMEN DE PREPARACIÓN")
    print("=" * 45)

    print(f"Total de imágenes: {total_general}")

    for division in PORCENTAJES:

        cantidad = sum(
            len([
                archivo for archivo in (
                    DESTINO / division / categoria
                ).glob("*")
                if archivo.is_file()
                and archivo.suffix.lower() in EXTENSIONES
            ])
            for categoria in CATEGORIAS
            if (DESTINO / division / categoria).exists()
        )

        print(f"{division}: {cantidad} imágenes")

    print("\nPreparación finalizada.")
    print("Las imágenes originales permanecen intactas.")


# ==========================================
# EJECUCIÓN
# ==========================================

if __name__ == "__main__":
    preparar_dataset()
