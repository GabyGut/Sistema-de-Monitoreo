
from pathlib import Path
import shutil

# Rutas principales
ROOT = Path(__file__).resolve().parent.parent

ORIGINALES = ROOT / "dataset" / "originales"
DESTINO = ROOT / "dataset" / "cvat" / "imagenes"

# Categorías originales
CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada",
]

EXTENSIONES = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".webp"
}

TOTAL_ESPERADO = 189


def preparar_imagenes():
    print("=" * 55)
    print("PREPARACIÓN DE IMÁGENES PARA CVAT")
    print("=" * 55)

    # Comprobar carpeta de originales
    if not ORIGINALES.exists():
        print(f"[ERROR] No existe: {ORIGINALES}")
        return

    # Comprobar que existan todas las categorías
    for categoria in CATEGORIAS:
        carpeta = ORIGINALES / categoria

        if not carpeta.exists():
            print(f"[ERROR] Falta la carpeta: {categoria}")
            return

    # Crear lista de fotografías
    fotografias = {}

    for categoria in CATEGORIAS:
        carpeta = ORIGINALES / categoria

        archivos = sorted(
            archivo for archivo in carpeta.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in EXTENSIONES
        )

        fotografias[categoria] = archivos

    # Mostrar cantidades
    total = 0

    for categoria, archivos in fotografias.items():
        cantidad = len(archivos)
        total += cantidad

        print(f"[OK] {categoria}: {cantidad} imágenes")

    print("-" * 55)
    print(f"Total encontrado: {total}")

    # Validar cantidad esperada
    if total != TOTAL_ESPERADO:
        print(
            f"[ERROR] Se esperaban {TOTAL_ESPERADO} imágenes, "
            f"pero se encontraron {total}."
        )
        print("No se copiará ningún archivo.")
        return

    # Evitar sobrescribir fotografías anteriores
    if DESTINO.exists() and any(DESTINO.iterdir()):
        print("\n[AVISO] La carpeta de destino ya contiene archivos.")
        print("No se sobrescribirá ni duplicará ningún archivo.")
        print(f"Revisa la carpeta: {DESTINO}")
        return

    DESTINO.mkdir(parents=True, exist_ok=True)

    # Copiar imágenes con nombres únicos
    copiados = 0

    for categoria, archivos in fotografias.items():
        for numero, archivo in enumerate(archivos, start=1):

            nuevo_nombre = (
                f"{categoria}_{numero:03d}{archivo.suffix.lower()}"
            )

            ruta_destino = DESTINO / nuevo_nombre

            shutil.copy2(archivo, ruta_destino)
            copiados += 1

    print("\n" + "=" * 55)
    print("RESULTADO")
    print("=" * 55)
    print(f"[OK] Fotografías copiadas: {copiados}")
    print(f"[OK] Carpeta de destino: {DESTINO}")
    print("[OK] Las fotografías originales permanecen intactas.")


if __name__ == "__main__":
    preparar_imagenes()
