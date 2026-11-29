"""Rutas web para servomotores y configuración Wi-Fi de Raspberry Pi."""
import re
import subprocess
import threading

from flask import jsonify, render_template, request

_pca = None
_i2c = None
_servo_lock = threading.Lock()


def _obtener_pca():
    global _pca, _i2c
    if _pca is None:
        import board
        from adafruit_pca9685 import PCA9685
        _i2c = board.I2C()
        _pca = PCA9685(_i2c)
        _pca.frequency = 50
    return _pca


def _nmcli(argumentos, timeout=20):
    return subprocess.run(
        ["nmcli"] + argumentos,
        capture_output=True, text=True, timeout=timeout, check=False
    )


def registrar_rutas(app):
    @app.get("/temperatura")
    def pagina_temperatura():
        return render_template("temperatura.html")

    @app.get("/api/sensor/temperatura")
    def api_sensor_temperatura():
        from datetime import datetime
        try:
            from sensor_temperatura import leer_temperatura
            temperatura = leer_temperatura()
            return jsonify(
                ok=True,
                sensor="DS18B20",
                temperatura=temperatura,
                unidad="°C",
                timestamp=datetime.now().astimezone().isoformat()
            )
        except Exception as exc:
            return jsonify(
                ok=False,
                sensor="DS18B20",
                temperatura=None,
                error=str(exc)
            ), 503

    @app.get("/servos")
    def pagina_servos():
        return render_template("servos.html")

    @app.post("/api/servos/mover")
    def api_mover_servo():
        datos = request.get_json(silent=True) or {}
        try:
            servo = int(datos.get("servo", 0))
            angulo = int(datos.get("angulo", -1))
        except (TypeError, ValueError):
            return jsonify(ok=False, mensaje="Parámetros inválidos."), 400

        if servo not in (1, 2) or not 0 <= angulo <= 180:
            return jsonify(ok=False, mensaje="Selecciona el servo 1 o 2 y un ángulo de 0 a 180°."), 400

        try:
            with _servo_lock:
                pca = _obtener_pca()
                # MG995: pulso conservador de 600 a 2400 microsegundos.
                pulso_us = 600 + (angulo / 180.0) * 1800
                pca.channels[servo - 1].duty_cycle = int(pulso_us * 65535 / 20000)
            return jsonify(ok=True, servo=servo, angulo=angulo,
                           mensaje=f"Servo {servo} movido a {angulo}°.")
        except ImportError:
            return jsonify(ok=False, mensaje=(
                "Faltan las librerías de control PCA9685. Instala adafruit-blinka "
                "y adafruit-circuitpython-pca9685 en el entorno Python del proyecto."
            )), 503
        except Exception as exc:
            return jsonify(ok=False, mensaje=f"No se pudo controlar el PCA9685: {exc}"), 503

    @app.get("/wifi")
    def pagina_wifi():
        return render_template("wifi.html")

    @app.get("/api/wifi/redes")
    def api_wifi_redes():
        try:
            resultado = _nmcli([
                "-t", "-e", "no", "-f", "SSID,SIGNAL,SECURITY",
                "device", "wifi", "list", "ifname", "wlan0", "--rescan", "yes"
            ], timeout=25)
            if resultado.returncode != 0:
                return jsonify(ok=False, mensaje=resultado.stderr.strip() or "No se pudieron consultar las redes."), 503

            redes = {}
            for linea in resultado.stdout.splitlines():
                partes = linea.rsplit(":", 2)
                if len(partes) != 3:
                    continue
                ssid, senal, seguridad = (p.strip() for p in partes)
                if not ssid:
                    continue
                try:
                    nivel = int(senal)
                except ValueError:
                    nivel = 0
                anterior = redes.get(ssid)
                if anterior is None or nivel > anterior["senal"]:
                    redes[ssid] = {
                        "ssid": ssid, "senal": nivel,
                        "seguridad": seguridad or "Abierta",
                        "protegida": bool(seguridad and seguridad != "--")
                    }

            estado = _nmcli(["-t", "-e", "no", "-f", "GENERAL.CONNECTION,IP4.ADDRESS", "device", "show", "wlan0"])
            conexion = ""
            ip = ""
            for linea in estado.stdout.splitlines():
                if linea.startswith("GENERAL.CONNECTION:"):
                    conexion = linea.split(":", 1)[1]
                elif linea.startswith("IP4.ADDRESS[1]:"):
                    ip = linea.split(":", 1)[1].split("/", 1)[0]

            return jsonify(ok=True, redes=sorted(redes.values(), key=lambda r: r["senal"], reverse=True),
                           conexion=conexion, ip=ip)
        except FileNotFoundError:
            return jsonify(ok=False, mensaje="NetworkManager (nmcli) no está instalado en esta Raspberry Pi."), 503
        except subprocess.TimeoutExpired:
            return jsonify(ok=False, mensaje="La búsqueda de redes tardó demasiado. Intenta actualizar otra vez."), 504

    @app.post("/api/wifi/conectar")
    def api_wifi_conectar():
        datos = request.get_json(silent=True) or {}
        ssid = str(datos.get("ssid", "")).strip()
        clave = str(datos.get("clave", ""))

        if not ssid or len(ssid) > 32 or any(c in ssid for c in "\\r\\n"):
            return jsonify(ok=False, mensaje="Selecciona una red Wi-Fi válida."), 400
        if len(clave) > 63 or any(c in clave for c in "\\r\\n"):
            return jsonify(ok=False, mensaje="La contraseña no es válida."), 400

        try:
            # Se usa una lista de argumentos (sin shell=True) para evitar inyección de comandos.
            argumentos = ["--wait", "35", "device", "wifi", "connect", ssid, "ifname", "wlan0"]
            if clave:
                argumentos.extend(["password", clave])
            resultado = _nmcli(argumentos, timeout=40)

            if resultado.returncode != 0:
                mensaje = (resultado.stderr or resultado.stdout).strip()
                return jsonify(ok=False, mensaje=mensaje or "NetworkManager no pudo conectarse a esa red."), 400

            return jsonify(ok=True, mensaje=(
                f"Conexión solicitada para «{ssid}». Si cambiaste de red, esta página puede "
                "desconectarse; vuelve a entrar usando la nueva dirección IP de la Raspberry Pi."
            ))
        except FileNotFoundError:
            return jsonify(ok=False, mensaje="No se encontró nmcli en el sistema."), 503
        except subprocess.TimeoutExpired:
            return jsonify(ok=False, mensaje="La conexión tardó demasiado. Comprueba la contraseña y vuelve a intentarlo."), 504
