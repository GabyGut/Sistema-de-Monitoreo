
from pathlib import Path
import cv2

ROOT = Path(__file__).resolve().parent.parent

IMAGENES = ROOT / "dataset" / "deteccion" / "images" / "train"
ETIQUETAS = ROOT / "dataset" / "deteccion" / "labels" / "train"

SALIDA = ROOT / "resultados" / "revision_anotaciones" / "nivel_alto"

SALIDA.mkdir(parents=True, exist_ok=True)

CLASE_OBJETIVO = 2

FORMATOS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

contador = 0

for archivo in sorted(ETIQUETAS.glob("*.txt")):

    lineas = archivo.read_text().splitlines()

    anotaciones = [
        linea.split()
        for linea in lineas
        if linea.strip()
        and linea.split()[0] == str(CLASE_OBJETIVO)
    ]

    if not anotaciones:
        continue

    ruta_imagen = next(
        (
            imagen for imagen in IMAGENES.iterdir()
            if imagen.stem == archivo.stem
            and imagen.suffix.lower() in FORMATOS
        ),
        None
    )

    if ruta_imagen is None:
        print(f"[ERROR] Imagen no encontrada: {archivo.stem}")
        continue

    imagen = cv2.imread(str(ruta_imagen))

    if imagen is None:
        print(f"[ERROR] No se pudo abrir: {ruta_imagen}")
        continue

    alto, ancho = imagen.shape[:2]

    for anotacion in anotaciones:

        clase, x, y, w, h = map(float, anotacion)

        x1 = int((x - w / 2) * ancho)
        y1 = int((y - h / 2) * alto)

        x2 = int((x + w / 2) * ancho)
        y2 = int((y + h / 2) * alto)

        cv2.rectangle(
            imagen,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            3
        )

        cv2.putText(
            imagen,
            "nivel_alto - ANOTACION ORIGINAL",
            (x1, max(20, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
        )

    contador += 1

    destino = SALIDA / f"nivel_alto_{contador:02d}.jpg"

    cv2.imwrite(str(destino), imagen)

    print(f"[OK] {destino.name}")

print("\n" + "=" * 50)
print(f"Imagenes generadas: {contador}")
print(f"Resultados: {SALIDA}")
print("=" * 50)
