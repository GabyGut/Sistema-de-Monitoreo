
from pathlib import Path
import yaml
import math

# ==========================================
# CONFIGURACIÓN DEL PROYECTO
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATASET = ROOT / "dataset"

ORIGINALES = DATASET / "originales"
CLASIFICACION = DATASET / "clasificacion"
DETECCION = DATASET / "deteccion"

EXTENSIONES = {
    ".jpg", ".jpeg", ".png",
    ".bmp", ".webp"
}

# Siete categorías para clasificación
CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]

# Seis clases para detección
CLASES_DETECCION = [
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]

DIVISIONES = ["train", "val", "test"]


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def mostrar(titulo):
    print("\n" + "=" * 50)
    print(titulo)
    print("=" * 50)


def obtener_imagenes(carpeta):
    if not carpeta.exists():
        return []

    return [
        archivo for archivo in carpeta.rglob("*")
        if archivo.is_file()
        and archivo.suffix.lower() in EXTENSIONES
    ]


# ==========================================
# INSPECCIONAR FOTOGRAFÍAS ORIGINALES
# ==========================================

def inspeccionar_originales():

    mostrar("INSPECCIÓN DE FOTOGRAFÍAS ORIGINALES")

    total = 0
    errores = 0

    for categoria in CATEGORIAS:

        carpeta = ORIGINALES / categoria

        if not carpeta.exists():
            print(f"[ERROR] No existe la carpeta: {categoria}")
            errores += 1
            continue

        imagenes = obtener_imagenes(carpeta)
        cantidad = len(imagenes)

        total += cantidad

        print(f"[OK] {categoria}: {cantidad} fotografías")

        if cantidad == 0:
            print("     [AVISO] No hay fotografías en esta categoría")

    print(f"\nTotal de fotografías originales: {total}")

    return errores


# ==========================================
# INSPECCIONAR CLASIFICACIÓN
# ==========================================

def inspeccionar_clasificacion():

    mostrar("INSPECCIÓN DE CLASIFICACIÓN")

    errores = 0

    for division in DIVISIONES:

        print(f"\nConjunto: {division}")

        for categoria in CATEGORIAS:

            carpeta = CLASIFICACION / division / categoria

            if not carpeta.exists():
                print(
                    f"[AVISO] Todavía no existe la carpeta: "
                    f"{division}/{categoria}"
                )
                continue

            imagenes = obtener_imagenes(carpeta)

            print(f"[OK] {categoria}: {len(imagenes)} imágenes")

            if len(imagenes) == 0:
                print("     [AVISO] Carpeta vacía")

    return errores


# ==========================================
# INSPECCIONAR DETECCIÓN
# ==========================================

def inspeccionar_deteccion():

    mostrar("INSPECCIÓN DE DETECCIÓN")

    errores = 0

    for division in DIVISIONES:

        carpeta_imagenes = (
            DETECCION / "images" / division
        )

        carpeta_etiquetas = (
            DETECCION / "labels" / division
        )

        print(f"\nConjunto: {division}")

        if not carpeta_imagenes.exists():
            print(f"[AVISO] Falta: {carpeta_imagenes}")
            continue

        if not carpeta_etiquetas.exists():
            print(f"[AVISO] Falta: {carpeta_etiquetas}")
            continue

        imagenes = obtener_imagenes(carpeta_imagenes)

        etiquetas = list(carpeta_etiquetas.glob("*.txt"))

        nombres_imagenes = {
            imagen.stem for imagen in imagenes
        }

        nombres_etiquetas = {
            etiqueta.stem for etiqueta in etiquetas
        }

        print(f"Imágenes: {len(imagenes)}")
        print(f"Etiquetas: {len(etiquetas)}")

        # Buscar imágenes sin archivo de etiqueta

        faltantes = nombres_imagenes - nombres_etiquetas

        for nombre in sorted(faltantes):
            print(f"[ERROR] Imagen sin etiqueta: {nombre}")
            errores += 1

        # Buscar etiquetas sin imagen

        sobrantes = nombres_etiquetas - nombres_imagenes

        for nombre in sorted(sobrantes):
            print(f"[ERROR] Etiqueta sin imagen: {nombre}")
            errores += 1

    return errores


# ==========================================
# REVISAR ARCHIVO DATA.YAML
# ==========================================

def inspeccionar_yaml():

    mostrar("INSPECCIÓN DE DATA.YAML")

    archivo_yaml = DETECCION / "data.yaml"

    if not archivo_yaml.exists():
        print("[AVISO] Todavía no existe data.yaml")
        return 0

    try:
        with open(archivo_yaml, "r", encoding="utf-8") as archivo:
            configuracion = yaml.safe_load(archivo)

        if not isinstance(configuracion, dict):
            raise ValueError("Configuración YAML inválida")

        if "names" not in configuracion:
            print("[ERROR] No están definidas las clases")
            return 1

        nombres = configuracion["names"]

        if isinstance(nombres, dict):
            claves = sorted(nombres.keys(), key=lambda x: int(x))
            clases = [nombres[clave] for clave in claves]
        else:
            clases = nombres

        if not isinstance(clases, list) or not clases:
            print("[ERROR] Las clases no tienen un formato válido")
            return 1

        print("[OK] Archivo YAML leído")
        print(f"Clases detectables: {clases}")

        errores = 0

        if clases != CLASES_DETECCION:
            print("[AVISO] Las clases del YAML no coinciden con las")
            print("        seis clases de detección definidas para el proyecto.")
            print(f"        Clases esperadas: {CLASES_DETECCION}")

        # Revisar las etiquetas existentes

        for division in DIVISIONES:

            carpeta = DETECCION / "labels" / division

            if not carpeta.exists():
                continue

            for archivo in carpeta.glob("*.txt"):

                with open(archivo, "r", encoding="utf-8") as f:

                    for numero, linea in enumerate(f, start=1):

                        if not linea.strip():
                            continue

                        try:
                            valores = linea.split()

                            if len(valores) != 5:
                                raise ValueError(
                                    "Se necesitan 5 valores"
                                )

                            clase = int(valores[0])

                            coordenadas = [
                                float(valor)
                                for valor in valores[1:]
                            ]

                            if clase < 0 or clase >= len(clases):
                                raise ValueError(
                                    "Identificador de clase inválido"
                                )

                            if not all(
                                math.isfinite(valor)
                                for valor in coordenadas
                            ):
                                raise ValueError(
                                    "Hay valores no numéricos válidos"
                                )

                            x, y, ancho, alto = coordenadas

                            if not all(
                                0 <= valor <= 1
                                for valor in coordenadas
                            ):
                                raise ValueError(
                                    "Coordenadas fuera del rango 0-1"
                                )

                            if ancho <= 0 or alto <= 0:
                                raise ValueError(
                                    "Ancho o alto inválido"
                                )

                            if (
                                x - ancho / 2 < 0
                                or x + ancho / 2 > 1
                                or y - alto / 2 < 0
                                or y + alto / 2 > 1
                            ):
                                raise ValueError(
                                    "La caja sale de los límites de la imagen"
                                )

                        except (ValueError, TypeError) as error:
                            print(
                                f"[ERROR] {archivo.name}, "
                                f"línea {numero}: {error}"
                            )
                            errores += 1

        if errores == 0:
            print("[OK] No se encontraron errores en las etiquetas")

        return errores

    except Exception as error:
        print(f"[ERROR] No se pudo leer data.yaml: {error}")
        return 1


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def main():

    print("\n SISTEMA DE MONITOREO")
    print(" INSPECCIÓN DEL DATASET YOLO")

    errores = 0

    errores += inspeccionar_originales()
    errores += inspeccionar_clasificacion()
    errores += inspeccionar_deteccion()
    errores += inspeccionar_yaml()

    mostrar("RESUMEN FINAL")

    if errores == 0:
        print("[OK] No se encontraron errores estructurales.")
    else:
        print(f"[AVISO] Se encontraron {errores} errores.")

    print("\nInspección finalizada.")
    print("No se modificaron archivos ni imágenes.")


if __name__ == "__main__":
    main()
