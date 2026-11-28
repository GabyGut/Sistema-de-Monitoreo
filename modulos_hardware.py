"""Rutas web para servomotores y configuración Wi-Fi de Raspberry Pi."""
import subprocess
import threading
import time

from flask import jsonify, render_template, request

_servos = None
_servo_lock = threading.Lock()
_motion_lock = threading.Lock()
_motion = {"running": False, "speed": 5, "angle": 90, "direction": 1}
_motion_thread = None


def _obtener_servos():
    """Inicializa dos MG995 mediante GPIO de la Raspberry Pi 5, sin PCA9685."""
    global _servos
    if _servos is None:
        from gpiozero import Servo
        # Numeración BCM: GPIO18 y GPIO19. Pulsos iniciales conservadores.
        _servos = [
            Servo(18, min_pulse_width=0.0010, max_pulse_width=0.0020,
                  frame_width=0.020, initial_value=None),
            Servo(19, min_pulse_width=0.0010, max_pulse_width=0.0020,
                  frame_width=0.020, initial_value=None),
        ]
    return _servos


def _escribir_servos(angulo):
    """Envía la misma posición a ambos MG995 (GPIO18 y GPIO19)."""
    with _servo_lock:
        servos = _obtener_servos()
        valor = max(-1.0, min(1.0, (angulo / 90.0) - 1.0))
        for servo in servos:
            servo.value = valor


def _bucle_movimiento():
    """Barrido repetido entre 0° y 180°. La pausa determina la velocidad aparente."""
    while True:
        with _motion_lock:
            if not _motion["running"]:
                break
            angulo = _motion["angle"]
            velocidad = _motion["speed"]

        try:
            _escribir_servos(angulo)
        except Exception:
            with _motion_lock:
                _motion["running"] = False
            break

        # Velocidad 1 = lenta; 10 = rápida. Se envían pasos de 1 grado.
        pausa = 0.16 - ((velocidad - 1) * (0.14 / 9))
        time.sleep(pausa)

        with _motion_lock:
            if not _motion["running"]:
                break
            siguiente = _motion["angle"] + _motion["direction"]
            if siguiente >= 180:
                siguiente = 180
                _motion["direction"] = -1
            elif siguiente <= 0:
                siguiente = 0
                _motion["direction"] = 1
            _motion["angle"] = siguiente

    # No se pone duty_cycle en cero: el servo conserva la última posición.
    with _motion_lock:
        _motion["running"] = False


def registrar_rutas(app):
    @app.get("/servos")
    def pagina_servos():
        return render_template("servos.html")

    @app.get("/api/servos/estado")
    def api_estado_servos():
        with _motion_lock:
            return jsonify(ok=True, **_motion)

    @app.post("/api/servos/iniciar")
    def api_iniciar_servos():
        global _motion_thread
        datos = request.get_json(silent=True) or {}
        try:
            velocidad = int(datos.get("velocidad", 5))
        except (TypeError, ValueError):
            return jsonify(ok=False, mensaje="La velocidad debe ser un número del 1 al 10."), 400
        if not 1 <= velocidad <= 10:
            return jsonify(ok=False, mensaje="La velocidad debe estar entre 1 y 10."), 400

        try:
            with _motion_lock:
                _motion["speed"] = velocidad
                if _motion["running"]:
                    return jsonify(ok=True, running=True, speed=velocidad,
                                   mensaje=f"Velocidad actualizada a {velocidad}/10.")
                _motion["running"] = True
                _motion["angle"] = 90
                _motion["direction"] = 1
                _escribir_servos(90)
                _motion_thread = threading.Thread(target=_bucle_movimiento, daemon=True,
                                                  name="mg995-motion")
                _motion_thread.start()
            return jsonify(ok=True, running=True, speed=velocidad,
                           mensaje="Movimiento de ambos servomotores iniciado.")
        except ImportError:
            with _motion_lock:
                _motion["running"] = False
            return jsonify(ok=False, mensaje=(
                "Falta gpiozero o el controlador GPIO. En la Raspberry instalaremos las dependencias "
                "y configuraremos GPIO18 y GPIO19 antes de probar los servos."
            )), 503
        except Exception as exc:
            with _motion_lock:
                _motion["running"] = False
            return jsonify(ok=False, mensaje=f"No se pudo inicializar el control GPIO: {exc}"), 503

    @app.post("/api/servos/detener")
    def api_detener_servos():
        with _motion_lock:
            _motion["running"] = False
        return jsonify(ok=True, running=False,
                       mensaje="Movimiento detenido. Los servos conservan la última posición.")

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


def _nmcli(argumentos, timeout=20):
    return subprocess.run(
        ["nmcli"] + argumentos,
        capture_output=True, text=True, timeout=timeout, check=False
    )
