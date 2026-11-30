
from pathlib import Path
import random
import shutil
import hashlib
import yaml
import math

ROOT = Path(__file__).resolve().parent.parent

ORIGINALES = ROOT / "dataset" / "originales"
IMAGENES_CVAT = ROOT / "dataset" / "cvat" / "imagenes"
ETIQUETAS_CVAT = (
    ROOT / "dataset" / "cvat" / "exportado"
    / "anotaciones_botellas" / "labels" / "train"
)
DESTINO = ROOT / "dataset" / "deteccion"

CATEGORIAS = [
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada",
]

CLASES = [
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada",
]

EXTENSIONES = {".jpg", ".jpeg", ".png"}
SEMILLA = 42


def calcular_hash(archivo):
    sha = hashlib.sha256()

    with archivo.open("rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(bloque)

    return sha.hexdigest()


def obtener_negativas():
    negativas = {
        f"buenas_{i:03d}"
        for i in range(1, 41)
    }

    negativas.update({
        "etiqueta_mala_019",
        "etiqueta_mala_020",
        "etiqueta_mala_026",
    })

    return negativas


def obtener_archivos(carpeta):
    return sorted(
        archivo for archivo in carpeta.iterdir()
        if archivo.is_file()
        and archivo.suffix.lower() in EXTENSIONES
    )


def verificar_destino():
    if DESTINO.exists():
        archivos = [
            archivo for archivo in DESTINO.rglob("*")
            if archivo.is_file()
        ]

        if archivos:
            raise FileExistsError(
                "El destino ya contiene archivos. "
                "No se sobrescribirá ningún dato:\n"
                f"{DESTINO}"
            )


def relacionar_imagenes():
    originales = []

    for categoria in CATEGORIAS:
        carpeta = ORIGINALES / categoria

        if not carpeta.exists():
            raise FileNotFoundError(
                f"No existe la carpeta: {carpeta}"
            )

        archivos = obtener_archivos(carpeta)

        if not archivos:
            raise ValueError(
                f"No hay imágenes en {carpeta}"
            )

        for archivo in archivos:
            originales.append(archivo)

    imagenes_cvat = obtener_archivos(IMAGENES_CVAT)

    if len(originales) != 189 or len(imagenes_cvat) != 189:
        raise ValueError(
            "Se esperaban 189 imágenes originales y 189 de CVAT."
        )

    # Crear índice de imágenes originales por hash
    mapa_originales = {}

    for archivo in originales:
        hash_imagen = calcular_hash(archivo)

        if hash_imagen in mapa_originales:
            raise ValueError(
                "Hay fotografías originales duplicadas: "
                f"{archivo.name}"
            )

        mapa_originales[hash_imagen] = archivo

    registros = []

    for imagen_cvat in imagenes_cvat:
        hash_imagen = calcular_hash(imagen_cvat)

        if hash_imagen not in mapa_originales:
            raise ValueError(
                f"No se encontró la imagen original de "
                f"{imagen_cvat.name}"
            )

        original = mapa_originales[hash_imagen]

        registros.append({
            "categoria": original.parent.name,
            "imagen": original,
            "nombre_cvat": imagen_cvat.stem,
        })

    if len(registros) != 189:
        raise ValueError("No se pudieron relacionar las 189 imágenes.")

    return registros


def verificar_etiquetas(registros):
    negativas = obtener_negativas()

    nombres_cvat = {
        registro["nombre_cvat"]
        for registro in registros
    }

    if len(nombres_cvat) != 189:
        raise ValueError(
            "Hay nombres duplicados en las imágenes de CVAT."
        )

    etiquetas = {
        archivo.stem
        for archivo in ETIQUETAS_CVAT.glob("*.txt")
    }

    esperadas = nombres_cvat - negativas

    faltantes = esperadas - etiquetas
    inesperadas = etiquetas - esperadas

    if faltantes or inesperadas:
        raise ValueError(
            "Las anotaciones no coinciden.\n"
            f"Etiquetas faltantes: {sorted(faltantes)}\n"
            f"Etiquetas inesperadas: {sorted(inesperadas)}"
        )

    if len(etiquetas) != 146:
        raise ValueError(
            f"Se esperaban 146 etiquetas, hay {len(etiquetas)}"
        )

    # Validar contenido de las etiquetas YOLO
    for archivo in ETIQUETAS_CVAT.glob("*.txt"):
        for numero, linea in enumerate(
            archivo.read_text(encoding="utf-8").splitlines(), 1
        ):
            if not linea.strip():
                continue

            partes = linea.split()

            if len(partes) != 5:
                raise ValueError(
                    f"Formato incorrecto: {archivo.name}, "
                    f"línea {numero}"
                )

            try:
                clase = int(partes[0])
                valores = [float(x) for x in partes[1:]]
            except ValueError:
                raise ValueError(
                    f"Valores inválidos en {archivo.name}"
                )

            if not 0 <= clase < len(CLASES):
                raise ValueError(
                    f"ID de clase inválido en {archivo.name}"
                )

            if any(not math.isfinite(x) or x < 0 or x > 1
                   for x in valores):
                raise ValueError(
                    f"Coordenadas inválidas en {archivo.name}"
                )

            if valores[2] <= 0 or valores[3] <= 0:
                raise ValueError(
                    f"Ancho o alto inválido en {archivo.name}"
                )

    return len(negativas), len(etiquetas)


def dividir_categoria(registros):
    generador = random.Random(SEMILLA)

    conjuntos = {
        "train": [],
        "val": [],
        "test": [],
    }

    for categoria in CATEGORIAS:
        grupo = [
            registro for registro in registros
            if registro["categoria"] == categoria
        ]

        generador.shuffle(grupo)

        total = len(grupo)

        cantidades = {
            "train": math.floor(total * 0.70),
            "val": math.floor(total * 0.20),
            "test": math.floor(total * 0.10),
        }

        # Distribuir los elementos restantes
        fracciones = {
            "train": total * 0.70 - cantidades["train"],
            "val": total * 0.20 - cantidades["val"],
            "test": total * 0.10 - cantidades["test"],
        }

        restantes = total - sum(cantidades.values())

        for nombre in sorted(
            fracciones,
            key=lambda x: fracciones[x],
            reverse=True
        )[:restantes]:
            cantidades[nombre] += 1

        inicio = 0

        for nombre in ("train", "val", "test"):
            cantidad = cantidades[nombre]

            conjuntos[nombre].extend(
                grupo[inicio:inicio + cantidad]
            )

            inicio += cantidad

    return conjuntos


def preparar():
    print("=" * 55)
    print("PREPARACIÓN DEL DATASET DE DETECCIÓN YOLO")
    print("=" * 55)

    verificar_destino()

    print("\nRelacionando fotografías mediante SHA-256...")

    registros = relacionar_imagenes()

    print("[OK] 189 fotografías relacionadas.")

    negativas, anotadas = verificar_etiquetas(registros)

    print("[OK] 146 anotaciones verificadas.")
    print("[OK] 43 imágenes negativas verificadas.")

    conjuntos = dividir_categoria(registros)

    # Crear estructura
    for conjunto in ("train", "val", "test"):
        for tipo in ("images", "labels"):
            (DESTINO / tipo / conjunto).mkdir(
                parents=True,
                exist_ok=True
            )

    total_anotadas = 0
    total_negativas = 0

    for conjunto, elementos in conjuntos.items():
        for registro in elementos:
            imagen = registro["imagen"]
            nombre_cvat = registro["nombre_cvat"]

            destino_imagen = (
                DESTINO / "images" / conjunto / imagen.name
            )

            destino_etiqueta = (
                DESTINO / "labels" / conjunto
                / f"{imagen.stem}.txt"
            )

            shutil.copy2(imagen, destino_imagen)

            etiqueta_origen = (
                ETIQUETAS_CVAT / f"{nombre_cvat}.txt"
            )

            if etiqueta_origen.exists():
                shutil.copy2(
                    etiqueta_origen,
                    destino_etiqueta
                )
                total_anotadas += 1
            else:
                destino_etiqueta.write_text(
                    "",
                    encoding="utf-8"
                )
                total_negativas += 1

    # Configuración YOLO
    configuracion = {
        "path": ".",
        "train": "images/train",
        "val": "images/val",
        "test": "images/test",
        "nc": len(CLASES),
        "names": CLASES,
    }

    with (DESTINO / "data.yaml").open(
        "w", encoding="utf-8"
    ) as archivo:
        yaml.safe_dump(
            configuracion,
            archivo,
            sort_keys=False,
            allow_unicode=True
        )

    print("\n" + "=" * 55)
    print("RESUMEN DEL DATASET")
    print("=" * 55)

    for conjunto in ("train", "val", "test"):
        print(
            f"{conjunto}: "
            f"{len(conjuntos[conjunto])} imágenes"
        )

    print(f"\nImágenes anotadas: {total_anotadas}")
    print(f"Imágenes negativas: {total_negativas}")
    print(f"Total: {total_anotadas + total_negativas}")

    print("\n[OK] Dataset de detección preparado.")
    print(f"Ubicación: {DESTINO}")


if __name__ == "__main__":
    try:
        preparar()
    except Exception as error:
        print(f"\n[ERROR] {error}")
