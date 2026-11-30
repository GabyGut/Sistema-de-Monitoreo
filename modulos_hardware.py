"""Rutas web para servomotores y configuración Wi-Fi de Raspberry Pi."""
import subprocess
import threading
import time

from flask import jsonify, render_template, request

_servos = None
_servo_lock = threading.Lock()
_motion_lock = threading.Lock()

# Calibración del punto de parada de cada MG995 de rotación continua.
# Ajusta cada valor por separado si el servo se mueve al pulsar Detener.
# Rango permitido por gpiozero: -1.0 a 1.0.
# Empieza en 0.0; prueba cambios pequeños de 0.01 en 0.01.
SERVO_NEUTRAL_GPIO18 = -0.05
SERVO_NEUTRAL_GPIO19 = -0.05

_motion = {
    "running": False,
    "speed": 5,
    "direction": 1,
}


def _neutrales_servos():
    """Devuelve el punto neutro configurado para GPIO18 y GPIO19."""
    return (SERVO_NEUTRAL_GPIO18, SERVO_NEUTRAL_GPIO19)


def _limitar_valor_servo(valor):
    return max(-1.0, min(1.0, valor))


def _iniciar_registro_temperatura(app):
    """Registra una lectura del DS18B20 cada minuto, aunque nadie abra la pagina."""
    if app.extensions.get("simel_registro_temperatura_iniciado"):
        return

    app.extensions["simel_registro_temperatura_iniciado"] = True

    def registrar_periodicamente():
        from sensor_temperatura import guardar_lectura, leer_temperatura

        while True:
            try:
                temperatura = leer_temperatura()
                guardar_lectura(temperatura)
            except Exception:
                app.logger.exception("No se pudo guardar la lectura del DS18B20.")
            time.sleep(60)

    hilo = threading.Thread(
        target=registrar_periodicamente,
        daemon=True,
        name="registro-temperatura",
    )
    hilo.start()


def _obtener_servos():
    """Inicializa dos MG995 en GPIO18 y GPIO19."""
    global _servos

    if _servos is None:
        from gpiozero import Servo

        _servos = [
            Servo(
                18,
                min_pulse_width=0.0010,
                max_pulse_width=0.0020,
                frame_width=0.020,
                initial_value=None,
            ),
            Servo(
                19,
                min_pulse_width=0.0010,
                max_pulse_width=0.0020,
                frame_width=0.020,
                initial_value=None,
            ),
        ]

    return _servos


def _escribir_servos(velocidad, direccion):
    """Ordena giro continuo a ambos servos usando su neutro calibrado."""
    # Los servos de rotación continua interpretan el pulso central como detenido.
    # Se usa un mínimo del 10 % para vencer la zona muerta habitual del motor.
    magnitud = 0.10 + ((velocidad - 1) / 9.0) * 0.90
    neutrales = _neutrales_servos()

    with _servo_lock:
        for servo, neutro in zip(_obtener_servos(), neutrales):
            valor = _limitar_valor_servo(neutro + magnitud * direccion)
            servo.value = valor


def _liberar_servos():
    """Envía a cada servo su punto neutro calibrado y mantiene el PWM activo."""
    with _servo_lock:
        if _servos is not None:
            for servo, neutro in zip(_servos, _neutrales_servos()):
                servo.value = _limitar_valor_servo(neutro)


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

    @app.get("/api/sensor/temperatura/historial")
    def api_historial_temperatura():
        try:
            from sensor_temperatura import (
                obtener_historial,
                obtener_promedios_por_hora,
            )
            historial = obtener_historial(horas=24)
            promedios = obtener_promedios_por_hora(horas=24)
            return jsonify(
                ok=True,
                historial=historial,
                promedios=promedios,
                total=len(historial),
                periodo_horas=24,
            )
        except Exception as exc:
            app.logger.exception("No se pudo consultar el historial de temperatura.")
            return jsonify(ok=False, error=str(exc)), 500

    @app.get("/servos")
    def pagina_servos():
        return render_template("servos.html")

    @app.get("/api/servos/estado")
    def api_estado_servos():
        with _motion_lock:
            return jsonify(ok=True, **_motion)

    @app.post("/api/servos/iniciar")
    def api_iniciar_servos():
        datos = request.get_json(silent=True) or {}

        try:
            velocidad = int(datos.get("velocidad", 5))
        except (TypeError, ValueError):
            return jsonify(
                ok=False,
                mensaje="La velocidad debe ser un número del 1 al 10.",
            ), 400

        if not 1 <= velocidad <= 10:
            return jsonify(
                ok=False,
                mensaje="La velocidad debe estar entre 1 y 10.",
            ), 400

        direccion_texto = str(datos.get("direccion", "derecha")).lower()
        direcciones = {"derecha": 1, "izquierda": -1}
        if direccion_texto not in direcciones:
            return jsonify(
                ok=False,
                mensaje="Selecciona derecha o izquierda.",
            ), 400

        direccion = direcciones[direccion_texto]
        sentido = "derecha" if direccion == 1 else "izquierda"

        try:
            # El proceso Flask mantiene el PWM: cerrar el navegador no lo detiene.
            with _motion_lock:
                _escribir_servos(velocidad, direccion)
                _motion["running"] = True
                _motion["speed"] = velocidad
                _motion["direction"] = direccion

            return jsonify(
                ok=True,
                running=True,
                speed=velocidad,
                direction=direccion,
                mensaje=f"Giro continuo iniciado hacia la {sentido}. Pulsa Detener para pararlo.",
            )

        except ImportError:
            with _motion_lock:
                _motion["running"] = False
            try:
                _liberar_servos()
            except Exception:
                pass
            return jsonify(
                ok=False,
                mensaje="Falta gpiozero o el controlador GPIO.",
            ), 503

        except Exception as exc:
            with _motion_lock:
                _motion["running"] = False
            try:
                _liberar_servos()
            except Exception:
                pass
            app.logger.exception("No se pudo iniciar el giro continuo de los MG995.")
            return jsonify(
                ok=False,
                mensaje=f"No se pudo inicializar el control GPIO: {exc}",
            ), 503

    @app.post("/api/servos/detener")
    def api_detener_servos():
        try:
            with _motion_lock:
                _liberar_servos()
                _motion["running"] = False

            return jsonify(
                ok=True,
                running=False,
                mensaje="Banda detenida. Se envió el punto neutro calibrado a ambos servos.",
            )
        except Exception as exc:
            app.logger.exception("No se pudieron detener los MG995.")
            return jsonify(
                ok=False,
                running=False,
                mensaje=f"Error al detener los servos: {exc}",
            ), 500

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
                return jsonify(
                    ok=False,
                    mensaje=resultado.stderr.strip()
                    or "No se pudieron consultar las redes.",
                ), 503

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
                        "ssid": ssid,
                        "senal": nivel,
                        "seguridad": seguridad or "Abierta",
                        "protegida": bool(seguridad and seguridad != "--"),
                    }

            estado = _nmcli([
                "-t", "-e", "no",
                "-f", "GENERAL.CONNECTION,IP4.ADDRESS",
                "device", "show", "wlan0"
            ])
            conexion = ""
            ip = ""

            for linea in estado.stdout.splitlines():
                if linea.startswith("GENERAL.CONNECTION:"):
                    conexion = linea.split(":", 1)[1]
                elif linea.startswith("IP4.ADDRESS[1]:"):
                    ip = linea.split(":", 1)[1].split("/", 1)[0]

            return jsonify(
                ok=True,
                redes=sorted(
                    redes.values(),
                    key=lambda r: r["senal"],
                    reverse=True,
                ),
                conexion=conexion,
                ip=ip,
            )

        except FileNotFoundError:
            return jsonify(
                ok=False,
                mensaje="NetworkManager (nmcli) no está instalado en esta Raspberry Pi.",
            ), 503

        except subprocess.TimeoutExpired:
            return jsonify(
                ok=False,
                mensaje="La búsqueda de redes tardó demasiado. Intenta actualizar otra vez.",
            ), 504

    @app.post("/api/wifi/conectar")
    def api_wifi_conectar():
        datos = request.get_json(silent=True) or {}
        ssid = str(datos.get("ssid", "")).strip()
        clave = str(datos.get("clave", ""))

        if not ssid or len(ssid) > 32 or any(c in ssid for c in "\r\n"):
            return jsonify(
                ok=False,
                mensaje="Selecciona una red Wi-Fi válida.",
            ), 400

        if len(clave) > 63 or any(c in clave for c in "\r\n"):
            return jsonify(
                ok=False,
                mensaje="La contraseña no es válida.",
            ), 400

        try:
            argumentos = [
                "--wait", "35", "device", "wifi", "connect",
                ssid, "ifname", "wlan0",
            ]
            if clave:
                argumentos.extend(["password", clave])

            resultado = _nmcli(argumentos, timeout=40)

            if resultado.returncode != 0:
                mensaje = (resultado.stderr or resultado.stdout).strip()
                return jsonify(
                    ok=False,
                    mensaje=mensaje
                    or "NetworkManager no pudo conectarse a esa red.",
                ), 400

            return jsonify(
                ok=True,
                mensaje=(
                    f"Conexión solicitada para «{ssid}». Si cambiaste de red, "
                    "esta página puede desconectarse; vuelve a entrar usando "
                    "la nueva dirección IP de la Raspberry Pi."
                ),
            )

        except FileNotFoundError:
            return jsonify(
                ok=False,
                mensaje="No se encontró nmcli en el sistema.",
            ), 503

        except subprocess.TimeoutExpired:
            return jsonify(
                ok=False,
                mensaje="La conexión tardó demasiado. Comprueba la contraseña y vuelve a intentarlo.",
            ), 504

    _iniciar_registro_temperatura(app)


def _nmcli(argumentos, timeout=20):
    return subprocess.run(
        ["nmcli"] + argumentos,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
