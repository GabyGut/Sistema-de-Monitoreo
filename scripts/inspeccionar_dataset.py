
from pathlib import Path
import yaml

# ==========================================
# CONFIGURACIÓN DEL PROYECTO
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATASET = ROOT / "dataset"

CLASIFICACION = DATASET / "clasificacion"
DETECCION = DATASET / "deteccion"

EXTENSIONES = {
    ".jpg", ".jpeg", ".png",
    ".bmp", ".webp"
}

CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "rechazadas"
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
        archivo for archivo in carpeta.iterdir()
        if archivo.is_file()
        and archivo.suffix.lower() in EXTENSIONES
    ]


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
                print(f"[ERROR] No existe: {carpeta}")
                errores += 1
                continue

            imagenes = obtener_imagenes(carpeta)

            print(
                f"[OK] {categoria}: "
                f"{len(imagenes)} imágenes"
            )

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

        if not carpeta_imagenes.exists():
            print(f"[ERROR] Falta: {carpeta_imagenes}")
            errores += 1
            continue

        if not carpeta_etiquetas.exists():
            print(f"[ERROR] Falta: {carpeta_etiquetas}")
            errores += 1
            continue

        imagenes = obtener_imagenes(carpeta_imagenes)

        etiquetas = list(carpeta_etiquetas.glob("*.txt"))

        nombres_imagenes = {
            imagen.stem for imagen in imagenes
        }

        nombres_etiquetas = {
            etiqueta.stem for etiqueta in etiquetas
        }

        print(f"\nConjunto: {division}")
        print(f"Imágenes: {len(imagenes)}")
        print(f"Etiquetas: {len(etiquetas)}")

        # Buscar imágenes sin etiqueta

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
        print("[ERROR] No existe data.yaml")
        return 1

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
            clases = list(nombres.values())
        else:
            clases = nombres

        print("[OK] Archivo YAML leído")
        print(f"Clases detectables: {clases}")

        if not isinstance(clases, list) or not clases:
            print("[ERROR] Las clases no tienen un formato válido")
            return 1

        # Revisar rutas de imágenes

        for division in DIVISIONES:

            ruta = DETECCION / "images" / division

            if not ruta.exists():
                print(f"[ERROR] No existe la ruta: {ruta}")
                return 1

        # Revisar las etiquetas

        errores = 0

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

                        except ValueError as error:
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
