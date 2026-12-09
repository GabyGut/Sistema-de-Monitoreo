
from pathlib import Path
from threading import Lock
from ultralytics import YOLO
import numpy as np


# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

ROOT = Path(__file__).resolve().parent

MODELO_CLASIFICACION = (
    ROOT / "modelos" / "clasificacion"
    / "weights" / "best.pt"
)

MODELO_DETECCION = (
    ROOT / "modelos" / "deteccion"
    / "weights" / "best.pt"
)

IMG_SIZE_CLASIFICACION = 224
IMG_SIZE_DETECCION = 512

CONFIANZA_DETECCION = 0.30
CONFIANZA_DETECCION_FINAL = 0.55
CONFIANZA_CLASIFICACION = 0.50

DEVICE = "cpu"

CATEGORIAS = {
    "buenas",
    "deformada",
    "etiqueta_mala",
    "nivel_alto",
    "nivel_bajo",
    "tapa_faltante",
    "tapa_mal_colocada"
}


# ==========================================
# MOTOR DE INSPECCIÓN YOLO
# ==========================================

class InspeccionYOLO:

    def __init__(self):

        self.modelo_clasificacion = None
        self.modelo_deteccion = None
        self.lock = Lock()


    # ======================================
    # CARGAR MODELOS
    # ======================================

    def cargar(self):

        with self.lock:

            if self.disponible():
                return

            if not MODELO_CLASIFICACION.is_file():
                raise FileNotFoundError(
                    f"No se encontró: {MODELO_CLASIFICACION}"
                )

            if not MODELO_DETECCION.is_file():
                raise FileNotFoundError(
                    f"No se encontró: {MODELO_DETECCION}"
                )

            print("[YOLO] Cargando modelo de clasificación...")

            clasificacion = YOLO(
                str(MODELO_CLASIFICACION)
            )

            print("[YOLO] Cargando modelo de detección...")

            deteccion = YOLO(
                str(MODELO_DETECCION)
            )

            if clasificacion.task != "classify":
                raise RuntimeError(
                    "El modelo de clasificación no es válido."
                )

            if deteccion.task != "detect":
                raise RuntimeError(
                    "El modelo de detección no es válido."
                )

            if set(clasificacion.names.values()) != CATEGORIAS:
                raise RuntimeError(
                    "Categorías de clasificación incorrectas."
                )

            if set(deteccion.names.values()) != (
                CATEGORIAS - {"buenas"}
            ):
                raise RuntimeError(
                    "Categorías de detección incorrectas."
                )

            self.modelo_clasificacion = clasificacion
            self.modelo_deteccion = deteccion

            print("[YOLO] Ambos modelos cargados correctamente.")


    # ======================================
    # VERIFICAR DISPONIBILIDAD
    # ======================================

    def disponible(self):

        return (
            self.modelo_clasificacion is not None
            and self.modelo_deteccion is not None
        )


    # ======================================
    # ANALIZAR FOTOGRAMA
    # ======================================

    def analizar(self, frame, recorte=None):

        if not self.disponible():
            raise RuntimeError(
                "Los modelos YOLO no están cargados."
            )

        if (
            not isinstance(frame, np.ndarray)
            or frame.size == 0
            or frame.ndim != 3
            or frame.shape[2] != 3
        ):
            raise ValueError("Fotograma no válido.")

        with self.lock:

            # Clasificación general
            resultado_cls = (
                self.modelo_clasificacion.predict(
                    source=(recorte if recorte is not None and recorte.size else frame),
                    imgsz=IMG_SIZE_CLASIFICACION,
                    device=DEVICE,
                    verbose=False
                )[0]
            )

            if resultado_cls.probs is None:
                raise RuntimeError(
                    "No se obtuvo una clasificación."
                )

            indice = resultado_cls.probs.top1

            categoria = (
                self.modelo_clasificacion.names[indice]
            )

            confianza = float(
                resultado_cls.probs.top1conf.item()
            )

            probabilidades = {
                self.modelo_clasificacion.names[i]: float(p)
                for i, p in enumerate(
                    resultado_cls.probs.data.tolist()
                )
            }

            # Detección de defectos
            resultado_det = (
                self.modelo_deteccion.predict(
                    source=frame,
                    imgsz=IMG_SIZE_DETECCION,
                    conf=CONFIANZA_DETECCION,
                    device=DEVICE,
                    verbose=False
                )[0]
            )

            detecciones = []

            for caja in resultado_det.boxes:

                clase_id = int(caja.cls[0].item())

                nombre = (
                    self.modelo_deteccion.names[clase_id]
                )

                confianza_caja = float(
                    caja.conf[0].item()
                )

                coordenadas = [
                    int(valor)
                    for valor in caja.xyxy[0].tolist()
                ]

                detecciones.append({
                    "categoria": nombre,
                    "confianza": confianza_caja,
                    "coordenadas": coordenadas
                })

            defectos = sorted({
                d["categoria"]
                for d in detecciones
            })

            # Priorizar defectos localizados con confianza alta.
            mejor_deteccion = max(
                detecciones,
                key=lambda d: d["confianza"],
                default=None
            )

            origen = "clasificacion"
            if (
                mejor_deteccion is not None
                and mejor_deteccion["confianza"] >= CONFIANZA_DETECCION_FINAL
            ):
                categoria = mejor_deteccion["categoria"]
                confianza = mejor_deteccion["confianza"]
                origen = "deteccion"

            estado, motivo = self.decidir(
                categoria,
                confianza,
                defectos
            )

            return {
                "estado": estado,
                "motivo": motivo,
                "categoria": categoria,
                "origen": origen,
                "confianza": confianza,
                "probabilidades": probabilidades,
                "defectos": defectos,
                "detecciones": detecciones
            }


    # ======================================
    # DECISIÓN DEL SISTEMA
    # ======================================

    def decidir(self, categoria, confianza, defectos):

        if categoria == "buenas":
            return ("aceptada", "Botella clasificada como buena")

        return ("rechazada", f"Defecto identificado: {categoria}")


# ==========================================
# INSTANCIA GLOBAL
# ==========================================

inspector = InspeccionYOLO()
