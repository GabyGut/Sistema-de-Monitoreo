
from pathlib import Path
import argparse
import cv2
from ultralytics import YOLO

# Rutas principales
ROOT = Path(__file__).resolve().parent.parent
MODELO = ROOT / "modelos" / "deteccion" / "weights" / "best.pt"
RESULTADOS = ROOT / "resultados" / "deteccion"


def probar_deteccion(ruta_imagen, mostrar):
    print("\nSISTEMA DE MONITOREO")
    print("PRUEBA YOLO - DETECCIÓN DE DEFECTOS")
    print("=" * 45)

    imagen = Path(ruta_imagen)

    # Comprobar que exista la imagen
    if not imagen.exists() or not imagen.is_file():
        print("[ERROR] No se encontró la imagen.")
        return

    # Comprobar que exista el modelo entrenado
    if not MODELO.exists():
        print("[ERROR] No se encontró el modelo entrenado.")
        print(f"Ruta esperada: {MODELO}")
        print("Primero será necesario entrenar el modelo.")
        return

    try:
        print("[INFO] Cargando modelo...")
        modelo = YOLO(str(MODELO))

        print("[INFO] Analizando imagen...")
        resultados = modelo.predict(
            source=str(imagen),
            imgsz=640,
            conf=0.25,
            verbose=False
        )

        resultado = resultados[0]

        # Crear carpeta de resultados
        RESULTADOS.mkdir(parents=True, exist_ok=True)

        # Dibujar los recuadros de detección
        imagen_resultado = resultado.plot()

        # Guardar imagen procesada
        ruta_salida = RESULTADOS / f"{imagen.stem}_detectada.jpg"
        cv2.imwrite(str(ruta_salida), imagen_resultado)

        print("\nRESULTADO DEL ANÁLISIS")
        print("-" * 45)

        if resultado.boxes is None or len(resultado.boxes) == 0:
            print("No se encontraron defectos.")
        else:
            for caja in resultado.boxes:
                clase_id = int(caja.cls.item())
                confianza = caja.conf.item()
                nombre = modelo.names[clase_id]

                print(
                    f"Defecto: {nombre} | "
                    f"Confianza: {confianza * 100:.2f}%"
                )

        print("-" * 45)
        print(f"Imagen guardada en: {ruta_salida}")

        # Mostrar imagen si se solicita
        if mostrar:
            cv2.imshow("Deteccion de defectos", imagen_resultado)
            print("\nPresiona cualquier tecla para cerrar la ventana.")
            cv2.waitKey(0)
            cv2.destroyAllWindows()

    except Exception as error:
        print(f"[ERROR] No se pudo analizar la imagen: {error}")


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
    probar_deteccion(args.imagen, args.mostrar)
