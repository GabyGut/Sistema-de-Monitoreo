# Dataset YOLO

Este dataset es independiente del dataset histórico ubicado en dataset/. No mover ni renombrar las fotografías existentes.

## Estructura

- images/train, images/val, images/test: fotografías.
- labels/train, labels/val, labels/test: archivos .txt con cajas YOLO correspondientes.

Cada imagen debe tener un archivo de etiqueta con el mismo nombre base. Si una imagen no contiene objetos de las clases objetivo, su archivo .txt puede estar vacío.

## Reglas de captura

- Mantener la misma presentación de botella.
- Capturar botellas buenas y ejemplos reales de cada defecto.
- Variar ligeramente posición, orientación e iluminación sin perder las condiciones reales de la línea.
- Incluir botellas con nivel correcto y con nivel insuficiente para calibrar y probar la medición OpenCV.
- No usar únicamente fotografías repetidas de una misma botella.
