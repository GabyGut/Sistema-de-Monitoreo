"""Gestor web de imágenes y anotaciones YOLO."""
import os
from pathlib import Path

from flask import Blueprint, jsonify, request, send_from_directory, current_app
from werkzeug.utils import secure_filename

bp_dataset = Blueprint("dataset_manager", __name__)
ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "dataset_yolo"
SPLITS = {"train", "val", "test"}
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
CLASSES = ["botella", "tapa_faltante", "etiqueta_mala", "deformada"]


def _split(value):
    return value if value in SPLITS else None


@bp_dataset.get("/dataset")
def page():
    return send_from_directory(ROOT, "dataset_manager.html")


@bp_dataset.get("/api/dataset/images")
def list_images():
    split = _split(request.args.get("split", "train"))
    if not split:
        return jsonify(error="División no válida."), 400
    image_dir = DATASET / "images" / split
    label_dir = DATASET / "labels" / split
    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(image_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in EXTENSIONS:
            label_path = label_dir / (path.stem + ".txt")
            boxes = []
            if label_path.exists():
                for line in label_path.read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if len(parts) == 5:
                        try:
                            cls, xc, yc, w, h = map(float, parts)
                            if cls.is_integer() and 0 <= int(cls) < len(CLASSES):
                                boxes.append({"class_id": int(cls), "x": xc, "y": yc, "w": w, "h": h})
                        except ValueError:
                            pass
            items.append({"name": path.name, "url": f"/dataset-images/{split}/{path.name}",
                          "annotated": label_path.exists(), "boxes": boxes})
    return jsonify(classes=CLASSES, split=split, images=items)


@bp_dataset.get("/dataset-images/<split>/<path:filename>")
def image_file(split, filename):
    if not _split(split):
        return jsonify(error="División no válida."), 400
    safe_name = secure_filename(filename)
    if not safe_name or safe_name != filename or Path(safe_name).suffix.lower() not in EXTENSIONS:
        return jsonify(error="Nombre de archivo no válido."), 400
    return send_from_directory(DATASET / "images" / split, safe_name)


@bp_dataset.post("/api/dataset/upload")
def upload_images():
    split = _split(request.form.get("split", "train"))
    if not split:
        return jsonify(error="División no válida."), 400
    files = request.files.getlist("images")
    if not files or all(not f.filename for f in files):
        return jsonify(error="Selecciona al menos una imagen."), 400
    image_dir = DATASET / "images" / split
    image_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for file in files:
        if not file.filename:
            continue
        name = secure_filename(file.filename)
        if not name or Path(name).suffix.lower() not in EXTENSIONS:
            continue
        target = image_dir / name
        if target.exists():
            stem, suffix, n = target.stem, target.suffix, 1
            while (image_dir / f"{stem}_{n}{suffix}").exists():
                n += 1
            target = image_dir / f"{stem}_{n}{suffix}"
        file.save(target)
        saved.append(target.name)
    if not saved:
        return jsonify(error="No se encontraron archivos JPG, PNG o WEBP válidos."), 400
    return jsonify(ok=True, saved=saved)


@bp_dataset.post("/api/dataset/annotations")
def save_annotations():
    data = request.get_json(silent=True) or {}
    split = _split(data.get("split"))
    name = secure_filename(data.get("name", ""))
    boxes = data.get("boxes")
    if not split or not name or Path(name).suffix.lower() not in EXTENSIONS or not isinstance(boxes, list):
        return jsonify(error="Datos de anotación no válidos."), 400
    image_path = DATASET / "images" / split / name
    if not image_path.is_file():
        return jsonify(error="La imagen no existe."), 404
    lines = []
    try:
        for box in boxes:
            cls = int(box["class_id"])
            x, y, w, h = (float(box[k]) for k in ("x", "y", "w", "h"))
            if cls < 0 or cls >= len(CLASSES) or not all(0 <= v <= 1 for v in (x, y, w, h)) or w <= 0 or h <= 0 or x-w/2 < 0 or x+w/2 > 1 or y-h/2 < 0 or y+h/2 > 1:
                raise ValueError
            lines.append(f"{cls} {x:.6f} {y:.6f} {w:.6f} {h:.6f}")
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Una o más cajas tienen coordenadas inválidas."), 400
    label_dir = DATASET / "labels" / split
    label_dir.mkdir(parents=True, exist_ok=True)
    (label_dir / (Path(name).stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return jsonify(ok=True, count=len(lines), file=Path(name).stem + ".txt")
