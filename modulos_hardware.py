"""Rutas web para servomotores y configuración Wi-Fi de Raspberry Pi."""
import subprocess
import threading
import time

from flask import jsonify, render_template, request

_servos = None
_servo_lock = threading.Lock()
_motion_lock = threading.Lock()

_motion = {
    "running": False,
    "speed": 5,
    "direction": 1,
}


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
    """Ordena giro continuo a ambos servos."""
    # Se usa un mínimo del 10 % para vencer la zona muerta habitual del motor.
    magnitud = 0.10 + ((velocidad - 1) / 9.0) * 0.90

    with _servo_lock:
        for servo in _obtener_servos():
            servo.value = magnitud * direccion


def _liberar_servos():
    """Deja de enviar pulsos PWM a ambos servos, sin cortar su alimentación."""
    with _servo_lock:
        if _servos is not None:
            for servo in _servos:
                servo.value = None


_telemetria_lock = threading.RLock()
_telemetria_cache = {
    "temperatura": {"ok": False, "valor": None, "error": "Esperando lectura del DS18B20."},
    "vibracion": {"ok": False, "sensores": {}, "error": "Esperando lectura de los SW-420."},
    "bomba": {"ok": True, "encendida": False, "modo": "apagada", "error": None},
    "servos": {"ok": True, "running": False, "speed": 5, "direction": 1},
    "actualizado": None,
}


def obtener_telemetria():
    """Devuelve una copia segura de las últimas lecturas reales de hardware."""
    import copy
    with _telemetria_lock:
        return copy.deepcopy(_telemetria_cache)


def _iniciar_telemetria(app):
    """Lee sensores en segundo plano para que una petición web no bloquee otra."""
    if app.extensions.get("simel_telemetria_iniciada"):
        return
    app.extensions["simel_telemetria_iniciada"] = True

    def consultar_hardware():
        from datetime import datetime
        ultima_temperatura = 0.0
        while True:
            ahora = time.monotonic()
            if ahora - ultima_temperatura >= 5:
                try:
                    from sensor_temperatura import leer_temperatura
                    temperatura = leer_temperatura()
                    dato_temperatura = {
                        "ok": True, "valor": temperatura, "unidad": "°C",
                        "error": None,
                    }
                except Exception as exc:
                    dato_temperatura = {
                        "ok": False, "valor": None, "unidad": "°C",
                        "error": str(exc),
                    }
                with _telemetria_lock:
                    _telemetria_cache["temperatura"] = dato_temperatura
                ultima_temperatura = ahora

            try:
                from sensor_vibracion import monitor_vibracion
                vibracion = monitor_vibracion.estado()
            except Exception as exc:
                vibracion = {"ok": False, "sensores": {}, "error": str(exc)}

            try:
                from control_bomba import control_bomba
                bomba = control_bomba.estado()
                bomba_dato = {
                    "ok": True,
                    "encendida": bool(bomba.get("encendida")),
                    "modo": bomba.get("modo", "desconocido"),
                    "mensaje": bomba.get("mensaje"),
                    "error": bomba.get("error"),
                }
            except Exception as exc:
                bomba_dato = {"ok": False, "encendida": False, "modo": "desconocido", "error": str(exc)}

            try:
                with _motion_lock:
                    servos_dato = {
                        "ok": True,
                        "running": bool(_motion["running"]),
                        "speed": _motion["speed"],
                        "direction": _motion["direction"],
                    }
            except Exception as exc:
                servos_dato = {"ok": False, "running": False, "error": str(exc)}

            with _telemetria_lock:
                _telemetria_cache["vibracion"] = vibracion
                _telemetria_cache["bomba"] = bomba_dato
                _telemetria_cache["servos"] = servos_dato
                _telemetria_cache["actualizado"] = datetime.now().astimezone().isoformat(timespec="seconds")

            time.sleep(1)

    threading.Thread(
        target=consultar_hardware,
        daemon=True,
        name="simel-telemetria-hardware",
    ).start()


def registrar_rutas(app):
    _iniciar_registro_temperatura(app)
    _iniciar_telemetria(app)

    @app.get("/bomba")
    def pagina_bomba():
        return render_template("bomba.html")

    @app.get("/api/bomba/estado")
    def api_estado_bomba():
        from control_bomba import control_bomba
        estado = control_bomba.estado()
        return jsonify(**estado)

    @app.post("/api/bomba/manual")
    def api_bomba_manual():
        from control_bomba import control_bomba
        datos = request.get_json(silent=True) or {}
        encender = datos.get("encender")
        if not isinstance(encender, bool):
            return jsonify(ok=False, mensaje="El campo encender debe ser verdadero o falso."), 400
        try:
            return jsonify(**control_bomba.manual(encender))
        except Exception as exc:
            app.logger.exception("No se pudo controlar la bomba.")
            return jsonify(ok=False, mensaje=f"No se pudo controlar la bomba: {exc}"), 503

    @app.post("/api/bomba/automatico")
    def api_bomba_automatico():
        from control_bomba import control_bomba
        datos = request.get_json(silent=True) or {}
        try:
            return jsonify(**control_bomba.automatico(datos.get("duracion_segundos", 5), datos.get("pausa_segundos", 30)))
        except (TypeError, ValueError) as exc:
            return jsonify(ok=False, mensaje=str(exc)), 400
        except Exception as exc:
            app.logger.exception("No se pudo iniciar el ciclo automatico.")
            return jsonify(ok=False, mensaje=f"No se pudo iniciar la bomba: {exc}"), 503

    @app.post("/api/bomba/detener")
    def api_detener_bomba():
        from control_bomba import control_bomba
        try:
            return jsonify(**control_bomba.detener())
        except Exception as exc:
            app.logger.exception("No se pudo detener la bomba.")
            return jsonify(ok=False, mensaje=str(exc)), 503

    @app.get("/vibracion")
    def pagina_vibracion():
        return render_template("vibracion.html")

    @app.get("/api/sensores/vibracion/estado")
    def api_estado_vibracion():
        from sensor_vibracion import monitor_vibracion
        estado = monitor_vibracion.estado()
        return (jsonify(**estado), 200 if estado["ok"] else 503)

    @app.get("/api/sensores/vibracion/historial")
    def api_historial_vibracion():
        try:
            from sensor_vibracion import monitor_vibracion
            return jsonify(ok=True, **monitor_vibracion.obtener_historial(horas=24))
        except Exception as exc:
            app.logger.exception("No se pudo consultar el historial de vibracion.")
            return jsonify(ok=False, error=str(exc)), 500

    @app.post("/api/sensores/vibracion/umbral")
    def api_umbral_vibracion():
        from sensor_vibracion import monitor_vibracion
        datos = request.get_json(silent=True) or {}
        try:
            return jsonify(**monitor_vibracion.configurar(datos.get("umbral", 8)))
        except (TypeError, ValueError) as exc:
            return jsonify(ok=False, mensaje=str(exc)), 400

    @app.get("/temperatura")
    def pagina_temperatura():
        return render_template("temperatura.html")

    @app.get("/api/sensor/temperatura")
    def api_sensor_temperatura():
        dato = obtener_telemetria()["temperatura"]
        if not dato.get("ok"):
            return jsonify(
                ok=False,
                sensor="DS18B20",
                temperatura=None,
                error=dato.get("error") or "Sin lectura del sensor."
            ), 503
        return jsonify(
            ok=True,
            sensor="DS18B20",
            temperatura=dato.get("valor"),
            unidad="°C",
            timestamp=obtener_telemetria().get("actualizado")
        )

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
                mensaje="Se detuvo la señal PWM de ambos servos. La alimentación permanece conectada.",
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
