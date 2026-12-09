"""Monitor de entradas digitales SW-420 y registro historico de eventos."""
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
import os
import sqlite3
import threading
import time

RUTA_BASE_DATOS = Path(__file__).resolve().parent / "datos" / "vibraciones.db"


class MonitorVibracion:
    PINES = {"sensor_1": 17, "sensor_2": 27}

    def __init__(self):
        self.lock = threading.RLock()
        self.devices = {}
        self.events = {nombre: deque() for nombre in self.PINES}
        self.last = {nombre: None for nombre in self.PINES}
        self.pending = deque()
        self.umbral = 8
        self.ventana = 10
        self.writer_started = False

    def inicializar_base_datos(self):
        RUTA_BASE_DATOS.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
            conexion.execute("""
                CREATE TABLE IF NOT EXISTS eventos_vibracion (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    sensor TEXT NOT NULL
                )
            """)
            conexion.execute("""
                CREATE INDEX IF NOT EXISTS idx_vibracion_timestamp
                ON eventos_vibracion(timestamp)
            """)

    def _guardar_pendientes(self):
        with self.lock:
            lote = list(self.pending)
            self.pending.clear()
        if not lote:
            return
        try:
            self.inicializar_base_datos()
            with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
                conexion.executemany(
                    "INSERT INTO eventos_vibracion (timestamp, sensor) VALUES (?, ?)",
                    lote,
                )
        except Exception:
            with self.lock:
                self.pending.extendleft(reversed(lote))

    def _iniciar_guardado(self):
        if self.writer_started:
            return
        self.writer_started = True

        def trabajador():
            while True:
                time.sleep(2)
                self._guardar_pendientes()

        threading.Thread(
            target=trabajador,
            daemon=True,
            name="simel-registro-vibracion",
        ).start()

    def init(self):
        if self.devices:
            return
        from gpiozero import Button

        activa_baja = os.getenv("SIMEL_VIBRACION_ACTIVA_BAJA", "1") != "0"
        for nombre, pin in self.PINES.items():
            sensor = Button(pin, pull_up=activa_baja, bounce_time=0.03)
            sensor.when_pressed = lambda n=nombre: self.registrar(n)
            self.devices[nombre] = sensor
        self.inicializar_base_datos()
        self._iniciar_guardado()

    def registrar(self, nombre):
        ahora = time.time()
        marca = datetime.now().astimezone().isoformat(timespec="seconds")
        with self.lock:
            self.events[nombre].append(ahora)
            self.last[nombre] = ahora
            self.pending.append((marca, nombre))
            self.limpiar(self.events[nombre], ahora)

    def limpiar(self, items, ahora):
        while items and ahora - items[0] > self.ventana:
            items.popleft()

    def configurar(self, umbral):
        valor = int(umbral)
        if not 2 <= valor <= 100:
            raise ValueError("El umbral debe ser de 2 a 100 eventos por 10 segundos.")
        with self.lock:
            self.umbral = valor
        return self.estado()

    def obtener_historial(self, horas=24):
        self.inicializar_base_datos()
        self._guardar_pendientes()
        ahora = datetime.now().astimezone()
        inicio = (ahora - timedelta(hours=horas)).replace(minute=0, second=0, microsecond=0)
        with sqlite3.connect(RUTA_BASE_DATOS, timeout=10) as conexion:
            filas = conexion.execute(
                """
                SELECT substr(timestamp, 1, 13) AS hora, sensor, COUNT(*) AS eventos
                FROM eventos_vibracion
                WHERE timestamp >= ?
                GROUP BY substr(timestamp, 1, 13), sensor
                ORDER BY hora ASC
                """,
                (inicio.isoformat(timespec="seconds"),),
            ).fetchall()

        agrupados = {}
        for hora, sensor, cantidad in filas:
            agrupados.setdefault(hora, {"sensor_1": 0, "sensor_2": 0})
            agrupados[hora][sensor] = int(cantidad)

        serie = []
        for desplazamiento in range(horas - 1, -1, -1):
            momento = (ahora.replace(minute=0, second=0, microsecond=0)
                       - timedelta(hours=desplazamiento))
            clave = momento.strftime("%Y-%m-%dT%H")
            conteos = agrupados.get(clave, {"sensor_1": 0, "sensor_2": 0})
            serie.append({
                "hora": momento.isoformat(timespec="seconds"),
                "sensor_1": conteos["sensor_1"],
                "sensor_2": conteos["sensor_2"],
                "total": conteos["sensor_1"] + conteos["sensor_2"],
            })

        totales = [fila["total"] for fila in serie]
        return {
            "historial": serie,
            "total_eventos": sum(totales),
            "minimo_por_hora": min(totales) if totales else 0,
            "maximo_por_hora": max(totales) if totales else 0,
            "promedio_por_hora": round(sum(totales) / len(totales), 2) if totales else 0,
            "periodo_horas": horas,
        }

    def estado(self):
        try:
            self.init()
            ahora = time.time()
            salida = {}
            with self.lock:
                for nombre, pin in self.PINES.items():
                    self.limpiar(self.events[nombre], ahora)
                    cantidad = len(self.events[nombre])
                    ultimo = self.last[nombre]
                    salida[nombre] = {
                        "gpio": pin,
                        "pin_fisico": 11 if pin == 17 else 13,
                        "eventos_10s": cantidad,
                        "vibracion_detectada": ultimo is not None and ahora - ultimo <= 1.5,
                        "excesiva": cantidad >= self.umbral,
                        "ultimo_evento": ultimo,
                    }
                return {
                    "ok": True,
                    "sensores": salida,
                    "umbral_eventos_10s": self.umbral,
                    "ventana_segundos": self.ventana,
                    "vibracion_excesiva": any(item["excesiva"] for item in salida.values()),
                    "error": None,
                }
        except Exception as exc:
            return {
                "ok": False,
                "sensores": {},
                "umbral_eventos_10s": self.umbral,
                "ventana_segundos": self.ventana,
                "vibracion_excesiva": False,
                "error": str(exc),
            }


monitor_vibracion = MonitorVibracion()
