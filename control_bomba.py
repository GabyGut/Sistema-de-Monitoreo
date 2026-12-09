"""Control de bomba peristáltica por MOSFET en GPIO22.

El modo manual queda enclavado en el proceso Flask: cambiar de ruta o cerrar
el navegador no apaga la salida. Solo una orden de apagado, un ciclo
automático que entra en pausa o el cierre/reinicio del proceso cambia GPIO22.
"""
import threading


class ControlBomba:
    GPIO = 22

    def __init__(self):
        self.lock = threading.RLock()
        self.device = None
        self.stop_event = None
        self.state = {
            "ok": True, "modo": "apagada", "encendida": False,
            "gpio": self.GPIO, "pin_fisico": 15,
            "duracion_segundos": 5, "pausa_segundos": 30, "ciclo": 0,
            "mensaje": "Bomba apagada.", "error": None,
        }

    def output(self):
        if self.device is None:
            from gpiozero import OutputDevice
            self.device = OutputDevice(
                self.GPIO, active_high=True, initial_value=False
            )
        return self.device

    def set_output(self, on):
        dev = self.output()
        dev.on() if on else dev.off()
        self.state["encendida"] = bool(on)

    def cancel(self):
        """Cancela el ciclo anterior sin liberar ni apagar la salida manual."""
        if self.stop_event is not None:
            self.stop_event.set()
        self.stop_event = None

    def manual(self, on):
        with self.lock:
            self.cancel()
            self.set_output(bool(on))
            self.state.update(
                modo="manual" if on else "apagada",
                error=None,
                mensaje=(
                    "Bomba encendida en modo manual; permanece activa al navegar."
                    if on else "Bomba apagada."
                ),
            )
            return dict(self.state)

    def automatico(self, duracion, pausa):
        duracion, pausa = int(duracion), int(pausa)
        if not 1 <= duracion <= 3600:
            raise ValueError("La duración debe estar entre 1 y 3600 segundos.")
        if not 1 <= pausa <= 86400:
            raise ValueError("La pausa debe estar entre 1 y 86400 segundos.")
        with self.lock:
            self.cancel()
            ev = threading.Event()
            self.stop_event = ev
            self.state.update(
                modo="automatico", duracion_segundos=duracion,
                pausa_segundos=pausa, ciclo=0, error=None,
                mensaje="Ciclo automático iniciado.",
            )
            threading.Thread(
                target=self._ciclo, args=(ev, duracion, pausa),
                daemon=True, name="ciclo-bomba",
            ).start()
            return dict(self.state)

    def _ciclo(self, ev, duracion, pausa):
        n = 0
        try:
            while not ev.is_set():
                with self.lock:
                    if ev.is_set():
                        break
                    n += 1
                    self.state["ciclo"] = n
                    self.state["mensaje"] = f"Ciclo {n}: encendida {duracion} s."
                    self.set_output(True)

                if ev.wait(duracion):
                    break

                with self.lock:
                    # Evita que un ciclo viejo apague una orden manual recién dada.
                    if ev.is_set():
                        break
                    self.set_output(False)
                    self.state["mensaje"] = f"Ciclo {n}: pausa {pausa} s."

                if ev.wait(pausa):
                    break
        except Exception as exc:
            with self.lock:
                # No apagar una salida que ya haya pasado a control manual.
                if not ev.is_set() and self.state["modo"] == "automatico":
                    try:
                        if self.device:
                            self.device.off()
                    except Exception:
                        pass
                    self.state.update(
                        modo="error", encendida=False, error=str(exc),
                        mensaje=f"Fallo GPIO: {exc}",
                    )

    def detener(self):
        with self.lock:
            self.cancel()
            self.set_output(False)
            self.state.update(
                modo="apagada", error=None,
                mensaje="Bomba apagada; ciclo automático cancelado.",
            )
            return dict(self.state)

    def estado(self):
        with self.lock:
            return dict(self.state)


control_bomba = ControlBomba()
