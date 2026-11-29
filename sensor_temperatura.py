"""Lectura y almacenamiento historico del sensor DS18B20."""
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import time

RUTA_SENSORES = Path("/sys/bus/w1/devices")
RUTA_BASE_DATOS = Path(__file__).resolve().parent / "datos" / "temperaturas.db"


def leer_temperatura():
    """Devuelve la temperatura en grados Celsius o genera una excepcion."""
    sensores = sorted(RUTA_SENSORES.glob("28-*/w1_slave"))
    if not sensores:
        raise RuntimeError(
            "No se detecta el DS18B20. Revisa GPIO 4, alimentacion, GND "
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
                raise ValueError("La lectura esta fuera del rango del DS18B20.")
            return round(temperatura, 2)
        except (OSError, ValueError):
            time.sleep(0.2)

    raise RuntimeError("El DS18B20 no entrego una lectura valida.")


def inicializar_base_datos():
    """Crea la base SQLite y el indice si todavia no existen."""
    RUTA_BASE_DATOS.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS lecturas_temperatura (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                temperatura REAL NOT NULL
            )
        """)
        conexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_temperatura_timestamp
            ON lecturas_temperatura(timestamp)
        """)


def guardar_lectura(temperatura, timestamp=None):
    """Guarda una medicion con fecha y hora local, conservando el historial."""
    inicializar_base_datos()
    momento = timestamp or datetime.now().astimezone().isoformat(timespec="seconds")
    with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
        conexion.execute(
            "INSERT INTO lecturas_temperatura (timestamp, temperatura) VALUES (?, ?)",
            (momento, float(temperatura)),
        )


def obtener_historial(horas=24, limite=1440):
    """Devuelve las mediciones mas recientes del periodo solicitado."""
    inicializar_base_datos()
    desde = (datetime.now().astimezone() - timedelta(hours=horas)).isoformat(timespec="seconds")
    with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
        conexion.row_factory = sqlite3.Row
        filas = conexion.execute(
            """
            SELECT id, timestamp, temperatura
            FROM lecturas_temperatura
            WHERE timestamp >= ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (desde, int(limite)),
        ).fetchall()

    return [
        {
            "id": fila["id"],
            "timestamp": fila["timestamp"],
            "temperatura": round(float(fila["temperatura"]), 2),
        }
        for fila in reversed(filas)
    ]


def obtener_promedios_por_hora(horas=24):
    """Calcula promedio, minimo, maximo y cantidad de lecturas por hora local."""
    inicializar_base_datos()
    desde = (datetime.now().astimezone() - timedelta(hours=horas)).isoformat(timespec="seconds")
    with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
        conexion.row_factory = sqlite3.Row
        filas = conexion.execute(
            """
            SELECT
                substr(timestamp, 1, 13) AS hora,
                ROUND(AVG(temperatura), 2) AS promedio,
                ROUND(MIN(temperatura), 2) AS minima,
                ROUND(MAX(temperatura), 2) AS maxima,
                COUNT(*) AS lecturas
            FROM lecturas_temperatura
            WHERE timestamp >= ?
            GROUP BY substr(timestamp, 1, 13)
            ORDER BY hora ASC
            """,
            (desde,),
        ).fetchall()

    return [dict(fila) for fila in filas]
