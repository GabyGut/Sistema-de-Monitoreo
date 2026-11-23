# Módulo de visión YOLO

Este módulo se prepara para inspeccionar una sola presentación de botella transparente de Coca-Cola.

## Clases de detección

| ID | Clase | Criterio de anotación |
|---:|---|---|
| 0 | botella | Caja alrededor de la botella completa. |
| 1 | tapa_faltante | Caja pequeña en el cuello donde debería estar la tapa. |
| 2 | etiqueta_mala | Caja alrededor de la etiqueta cuando esté dañada o mal colocada. |
| 3 | deformada | Caja alrededor de la zona deformada. |

## Nivel de llenado

El nivel bajo de líquido no es una clase YOLO en esta primera versión. Se medirá por separado con OpenCV dentro de una región transparente de la botella, por encima de la etiqueta. La medición se calibrará con una botella de referencia y una tolerancia configurable.

Estados previstos:
- nivel_correcto
- nivel_bajo
- no_concluyente

No se debe aprobar una botella cuando la medición sea no concluyente.

## Dataset

La estructura de imágenes y etiquetas está en ../dataset_yolo/. Las etiquetas usan formato Ultralytics YOLO Detection: clase, x_centro, y_centro, ancho, alto; con coordenadas normalizadas de 0 a 1.

No entrenar todavía: primeiro se deben reunir fotografías representativas y etiquetarlas. Separar entrenamiento, validación y prueba evitando colocar fotografías casi idénticas de una misma botella en divisiones distintas.
