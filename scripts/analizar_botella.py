
from pathlib import Path
import argparse
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

MODELO_CLASIFICACION = (
    ROOT / "modelos" / "clasificacion"
    / "weights" / "best.pt"
)

MODELO_DETECCION = (
    ROOT / "modelos" / "deteccion"
    / "weights" / "best.pt"
)

RESULTADOS = ROOT / "resultados" / "integracion"

IMG_SIZE_CLASIFICACION = 224
IMG_SIZE_DETECCION = 512

CONFIANZA_DETECCION = 0.25

CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]


# ==========================================
# VALIDAR IMAGEN
# ==========================================

def validar_imagen(ruta_imagen):

    imagen = Path(ruta_imagen)

    if not imagen.is_absolute():
        imagen = ROOT / imagen

    if not imagen.exists() or not imagen.is_file():
        print("[ERROR] No se encontró la imagen:")
        print(imagen)
        return None

    formatos = {
        ".jpg", ".jpeg", ".png",
        ".bmp", ".webp"
    }

    if imagen.suffix.lower() not in formatos:
        print("[ERROR] Formato de imagen no compatible.")
        return None

    return imagen


# ==========================================
# CARGAR MODELOS
# ==========================================

def cargar_modelos():

    if not MODELO_CLASIFICACION.exists():
        raise FileNotFoundError(
            f"No se encontró el modelo de clasificación: "
            f"{MODELO_CLASIFICACION}"
        )

    if not MODELO_DETECCION.exists():
        raise FileNotFoundError(
            f"No se encontró el modelo de detección: "
            f"{MODELO_DETECCION}"
        )

    print("\n[INFO] Cargando modelo de clasificación...")
    modelo_clasificacion = YOLO(str(MODELO_CLASIFICACION))

    print("[INFO] Cargando modelo de detección...")
    modelo_deteccion = YOLO(str(MODELO_DETECCION))

    return modelo_clasificacion, modelo_deteccion


# ==========================================
# EJECUTAR CLASIFICACIÓN
# ==========================================

def ejecutar_clasificacion(modelo, imagen):

    resultados = modelo.predict(
        source=str(imagen),
        imgsz=IMG_SIZE_CLASIFICACION,
        device="cpu",
        verbose=False
    )

    resultado = resultados[0]

    if resultado.probs is None:
        raise RuntimeError(
            "El modelo no produjo una clasificación."
        )

    indice = resultado.probs.top1
    confianza = resultado.probs.top1conf.item()
    categoria = modelo.names[indice]

    probabilidades = resultado.probs.data.tolist()

    return categoria, confianza, probabilidades


# ==========================================
# EJECUTAR DETECCIÓN
# ==========================================

def ejecutar_deteccion(modelo, imagen):

    resultados = modelo.predict(
        source=str(imagen),
        conf=CONFIANZA_DETECCION,
        imgsz=IMG_SIZE_DETECCION,
        device="cpu",
        verbose=False
    )

    return resultados[0]


# ==========================================
# MOSTRAR RESULTADOS
# ==========================================

def mostrar_resultados(
    imagen,
    modelo_clasificacion,
    modelo_deteccion,
    resultado_clasificacion,
    resultado_deteccion
):

    categoria, confianza, probabilidades = (
        resultado_clasificacion
    )

    print("\n" + "=" * 60)
    print("SISTEMA DE MONITOREO")
    print("RESULTADO DEL ANÁLISIS INTEGRADO")
    print("=" * 60)

    print(f"\nImagen analizada: {imagen.name}")

    # Clasificación
    print("\n1. CLASIFICACIÓN GENERAL")
    print("-" * 60)

    print(f"Categoría: {categoria}")
    print(f"Confianza: {confianza * 100:.2f}%")

    print("\nProbabilidades por categoría:")

    for indice, probabilidad in enumerate(probabilidades):

        nombre = modelo_clasificacion.names[indice]

        print(
            f"  {nombre:<22} "
            f"{probabilidad * 100:>7.2f}%"
        )

    # Detección
    print("\n2. DETECCIÓN DE DEFECTOS")
    print("-" * 60)

    cantidad = len(resultado_deteccion.boxes)

    print(f"Defectos detectados: {cantidad}")

    if cantidad == 0:

        print("[INFO] No se detectaron defectos.")

    else:

        for caja in resultado_deteccion.boxes:

            clase_id = int(caja.cls[0])
            confianza_caja = float(caja.conf[0])

            nombre = modelo_deteccion.names[clase_id]

            print(
                f"  - {nombre}: "
                f"{confianza_caja * 100:.2f}%"
            )

    # Comparación
    print("\n3. COMPARACIÓN DE RESULTADOS")
    print("-" * 60)

    if categoria == "buenas" and cantidad == 0:

        print("[OK] Ambos modelos indican una botella sin defectos.")

    elif categoria == "buenas" and cantidad > 0:

        print(
            "[AVISO] Clasificación indica botella buena, "
            "pero detección encontró posibles defectos."
        )

    elif categoria != "buenas" and cantidad == 0:

        print(
            "[AVISO] Clasificación indica un defecto, "
            "pero detección no encontró recuadros."
        )

    else:

        print(
            "[INFO] Ambos modelos identificaron posibles defectos."
        )

    print("\n" + "=" * 60)


# ==========================================
# GUARDAR IMAGEN ANOTADA
# ==========================================

def guardar_resultado(resultado_deteccion, imagen):

    carpeta_resultados = RESULTADOS
    carpeta_resultados.mkdir(
        parents=True,
        exist_ok=True
    )

    ruta_salida = carpeta_resultados / (
        f"{imagen.stem}_analizada.jpg"
    )

    resultado_deteccion.save(
        filename=str(ruta_salida)
    )

    print("\n[OK] Imagen anotada guardada.")
    print(f"Ruta: {ruta_salida}")


# ==========================================
# ANÁLISIS INTEGRADO
# ==========================================

def analizar_botella(ruta_imagen):

    print("\n" + "=" * 60)
    print("SISTEMA DE MONITOREO")
    print("ANÁLISIS INTEGRADO DE BOTELLAS")
    print("=" * 60)

    imagen = validar_imagen(ruta_imagen)

    if imagen is None:
        return

    try:

        print("\n[INFO] Preparando análisis...")

        modelo_clasificacion, modelo_deteccion = (
            cargar_modelos()
        )

        print("\n[INFO] Ejecutando clasificación...")

        resultado_clasificacion = ejecutar_clasificacion(
            modelo_clasificacion,
            imagen
        )

        print("[INFO] Ejecutando detección...")

        resultado_deteccion = ejecutar_deteccion(
            modelo_deteccion,
            imagen
        )

        mostrar_resultados(
            imagen,
            modelo_clasificacion,
            modelo_deteccion,
            resultado_clasificacion,
            resultado_deteccion
        )

        guardar_resultado(
            resultado_deteccion,
            imagen
        )

        print("\n[OK] Análisis integrado finalizado.")

    except Exception as error:

        print(f"\n[ERROR] No se pudo analizar la botella: {error}")



# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Análisis integrado de clasificación y detección."
    )

    parser.add_argument(
        "--imagen",
        type=str,
        help="Ruta de una imagen individual."
    )

    parser.add_argument(
        "--carpeta",
        type=str,
        help="Ruta de una carpeta con imágenes."
    )

    args = parser.parse_args()

    if not args.imagen and not args.carpeta:
        parser.error("Debes indicar --imagen o --carpeta.")

    if args.imagen and args.carpeta:
        parser.error("Utiliza solamente --imagen o --carpeta.")

    if args.imagen:
        analizar_botella(args.imagen)

    elif args.carpeta:

        carpeta = Path(args.carpeta)

        if not carpeta.is_absolute():
            carpeta = ROOT / carpeta

        if not carpeta.exists() or not carpeta.is_dir():
            parser.error(f"No existe la carpeta: {carpeta}")

        formatos = {
            ".jpg", ".jpeg", ".png",
            ".bmp", ".webp"
        }

        imagenes = sorted(
            archivo for archivo in carpeta.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in formatos
        )

        if not imagenes:
            print("[AVISO] No se encontraron imágenes.")
        else:
            print(f"\n[INFO] Imágenes encontradas: {len(imagenes)}")

            for numero, imagen in enumerate(imagenes, start=1):
                print(f"\n\nPROCESANDO IMAGEN {numero}/{len(imagenes)}")
                analizar_botella(imagen)

            print("\n[OK] Procesamiento de carpeta finalizado.")
