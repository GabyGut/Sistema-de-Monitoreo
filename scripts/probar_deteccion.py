
from pathlib import Path
import argparse
import cv2
from ultralytics import YOLO

# ==========================================
# CONFIGURACIÓN
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

MODELO = (
    ROOT / "modelos" / "deteccion"
    / "weights" / "best.pt"
)

RESULTADOS = ROOT / "resultados" / "deteccion"

IMG_SIZE = 640
CONFIANZA = 0.25

CLASES = [
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
]


# ==========================================
# PROBAR DETECCIÓN
# ==========================================

def probar_deteccion(ruta_imagen, mostrar):

    print("\nSISTEMA DE MONITOREO")
    print("PRUEBA YOLO - DETECCIÓN DE DEFECTOS")
    print("=" * 45)

    imagen = Path(ruta_imagen)

    # Comprobar imagen
    if not imagen.exists() or not imagen.is_file():
        print("[ERROR] No se encontró la imagen.")
        return

    if imagen.suffix.lower() not in {
        ".jpg", ".jpeg", ".png",
        ".bmp", ".webp"
    }:
        print("[ERROR] Formato de imagen no compatible.")
        return

    # Comprobar modelo
    if not MODELO.exists():
        print("[ERROR] No se encontró el modelo entrenado.")
        print(f"Ruta esperada: {MODELO}")
        print("Primero será necesario entrenar el modelo.")
        return

    try:

        print("[INFO] Cargando modelo...")

        modelo = YOLO(str(MODELO))

        clases_modelo = list(modelo.names.values())

        if clases_modelo != CLASES:
            print("[AVISO] Las clases del modelo no coinciden.")
            print("Clases encontradas:", clases_modelo)

        print("[INFO] Analizando imagen...")

        resultados = modelo.predict(
            source=str(imagen),
            imgsz=IMG_SIZE,
            conf=CONFIANZA,
            verbose=False
        )

        resultado = resultados[0]

        # Crear carpeta de resultados
        RESULTADOS.mkdir(
            parents=True,
            exist_ok=True
        )

        # Dibujar detecciones
        imagen_resultado = resultado.plot()

        # Guardar imagen
        ruta_salida = (
            RESULTADOS / f"{imagen.stem}_detectada.jpg"
        )

        guardada = cv2.imwrite(
            str(ruta_salida),
            imagen_resultado
        )

        if not guardada:
            print("[ERROR] No se pudo guardar la imagen.")
            return

        print("\nRESULTADO DEL ANÁLISIS")
        print("-" * 45)

        if resultado.boxes is None or len(resultado.boxes) == 0:

            print("No se encontraron defectos.")

        else:

            for numero, caja in enumerate(
                resultado.boxes,
                start=1
            ):

                clase_id = int(caja.cls.item())
                confianza = caja.conf.item()
                nombre = modelo.names[clase_id]

                x1, y1, x2, y2 = (
                    caja.xyxy[0].tolist()
                )

                print(f"\nDetección {numero}")
                print(f"Defecto: {nombre}")
                print(
                    f"Confianza: {confianza * 100:.2f}%"
                )

                print(
                    "Coordenadas: "
                    f"({x1:.1f}, {y1:.1f}, "
                    f"{x2:.1f}, {y2:.1f})"
                )

        print("\n" + "-" * 45)
        print(f"Imagen guardada en: {ruta_salida}")

        # Mostrar imagen
        if mostrar:

            cv2.imshow(
                "Deteccion de defectos",
                imagen_resultado
            )

            print("\nPresiona cualquier tecla para cerrar.")

            cv2.waitKey(0)
            cv2.destroyAllWindows()

        print("\n[OK] Análisis finalizado.")

    except Exception as error:

        print(
            f"\n[ERROR] No se pudo analizar la imagen: {error}"
        )


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Prueba el modelo YOLO de detección."
    )

    parser.add_argument(
        "--imagen",
        required=True,
        help="Ruta de la imagen que se desea analizar."
    )

    parser.add_argument(
        "--mostrar",
        action="store_true",
        help="Muestra la imagen con los defectos detectados."
    )

    args = parser.parse_args()

    probar_deteccion(
        args.imagen,
        args.mostrar
    )
