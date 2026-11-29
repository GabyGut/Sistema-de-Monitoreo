"""Lectura del sensor digital DS18B20 mediante 1-Wire en Raspberry Pi."""
from pathlib import Path
import time

RUTA_SENSORES = Path("/sys/bus/w1/devices")


def leer_temperatura():
    """Devuelve la temperatura en grados Celsius o genera una excepción."""
    sensores = sorted(RUTA_SENSORES.glob("28-*/w1_slave"))
    if not sensores:
        raise RuntimeError(
            "No se detecta el DS18B20. Revisa GPIO 4, alimentación, GND "
            "y la resistencia pull-up entre DATA y 3.3 V."
        )

    for _ in range(3):
        try:
            lineas = sensores[0].read_text(encoding="ascii").strip().splitlines()
            if len(lineas) < 2 or not lineas[0].rstrip().endswith("YES"):
                time.sleep(0.2)
                continue

            marca = lineas[1].find("t=")
            if marca < 0:
                time.sleep(0.2)
                continue

            temperatura = int(lineas[1][marca + 2:]) / 1000.0
            if not -55 <= temperatura <= 125:
                raise ValueError("La lectura está fuera del rango del DS18B20.")

            return round(temperatura, 2)

        except (OSError, ValueError):
            time.sleep(0.2)

    raise RuntimeError("El DS18B20 no entregó una lectura válida (CRC o lectura fallida).")
