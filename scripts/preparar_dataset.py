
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
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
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

TOTAL_ESPERADO = 189


# ==========================================
# DISTRIBUIR IMÁGENES
# ==========================================

def distribuir_imagenes(imagenes):

    total = len(imagenes)

    cantidades = {
        nombre: int(total * porcentaje)
        for nombre, porcentaje in PORCENTAJES.items()
    }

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
    print("PREPARACIÓN DEL DATASET DE CLASIFICACIÓN")

    # --------------------------------------
    # Verificar carpeta original
    # --------------------------------------

    if not ORIGINALES.exists():
        print("\n[ERROR] No existe la carpeta originales.")
        return

    # --------------------------------------
    # Verificar categorías y fotografías
    # --------------------------------------

    imagenes_por_categoria = {}
    total_originales = 0

    print("\nINSPECCIÓN PREVIA")

    for categoria in CATEGORIAS:

        origen = ORIGINALES / categoria

        if not origen.exists():
            print(f"[ERROR] No existe la categoría: {categoria}")
            return

        imagenes = [
            archivo for archivo in origen.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in EXTENSIONES
        ]

        if not imagenes:
            print(f"[ERROR] La categoría {categoria} está vacía.")
            return

        imagenes_por_categoria[categoria] = imagenes
        total_originales += len(imagenes)

        print(f"[OK] {categoria}: {len(imagenes)} imágenes")

    print(f"\nTotal encontrado: {total_originales}")

    if total_originales != TOTAL_ESPERADO:
        print(
            f"[ERROR] Se esperaban {TOTAL_ESPERADO} fotografías."
        )
        print("No se realizó ninguna copia.")
        return

    # --------------------------------------
    # Evitar sobrescribir archivos
    # --------------------------------------

    for division in PORCENTAJES:

        carpeta = DESTINO / division

        if carpeta.exists():

            archivos = [
                archivo for archivo in carpeta.rglob("*")
                if archivo.is_file()
            ]

            if archivos:
                print("\n[ERROR] El destino ya contiene archivos.")
                print("No se modificó ningún archivo.")
                print("Revisa el contenido de:")
                print(DESTINO)
                return

    # --------------------------------------
    # Distribuir y copiar imágenes
    # --------------------------------------

    generador = random.Random(SEMILLA)

    total_general = 0

    print("\n" + "=" * 45)
    print("DISTRIBUCIÓN DE FOTOGRAFÍAS")
    print("=" * 45)

    for categoria in CATEGORIAS:

        print(f"\nCategoría: {categoria}")

        imagenes = imagenes_por_categoria[categoria].copy()

        generador.shuffle(imagenes)

        cantidades = distribuir_imagenes(imagenes)

        inicio = 0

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

            print(f"  {division}: {len(seleccion)} imágenes")

        total_general += len(imagenes)

    # --------------------------------------
    # RESUMEN FINAL
    # --------------------------------------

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

    print("\n[OK] Preparación finalizada.")
    print("[OK] Las imágenes originales permanecen intactas.")
    print("[OK] No se entrenó ningún modelo.")


# ==========================================
# EJECUCIÓN
# ==========================================

if __name__ == "__main__":
    preparar_dataset()
