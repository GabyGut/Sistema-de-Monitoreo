"""Monitor de dos entradas digitales para modulos SW-420."""
from collections import deque
import os, threading, time

class MonitorVibracion:
    PINES={"sensor_1":17,"sensor_2":27}
    def __init__(self):
        self.lock=threading.RLock(); self.devices={}
        self.events={n:deque() for n in self.PINES}; self.last={n:None for n in self.PINES}
        self.umbral=8; self.ventana=10
    def init(self):
        if self.devices: return
        from gpiozero import Button
        activa_baja=os.getenv("SIMEL_VIBRACION_ACTIVA_BAJA","1")!="0"
        for nombre,pin in self.PINES.items():
            sensor=Button(pin,pull_up=activa_baja,bounce_time=0.03)
            sensor.when_pressed=lambda n=nombre:self.registrar(n)
            self.devices[nombre]=sensor
    def registrar(self,nombre):
        now=time.time()
        with self.lock:
            self.events[nombre].append(now); self.last[nombre]=now
            self.limpiar(self.events[nombre],now)
    def limpiar(self,items,now):
        while items and now-items[0]>self.ventana: items.popleft()
    def configurar(self,umbral):
        valor=int(umbral)
        if not 2<=valor<=100: raise ValueError("El umbral debe ser de 2 a 100 eventos por 10 segundos.")
        with self.lock: self.umbral=valor
        return self.estado()
    def estado(self):
        try:
            self.init(); now=time.time(); salida={}
            with self.lock:
                for n,pin in self.PINES.items():
                    self.limpiar(self.events[n],now); count=len(self.events[n]); last=self.last[n]
                    salida[n]={"gpio":pin,"pin_fisico":11 if pin==17 else 13,"eventos_10s":count,
                               "vibracion_detectada":last is not None and now-last<=1.5,
                               "excesiva":count>=self.umbral,"ultimo_evento":last}
                return {"ok":True,"sensores":salida,"umbral_eventos_10s":self.umbral,
                        "ventana_segundos":self.ventana,
                        "vibracion_excesiva":any(x["excesiva"] for x in salida.values()),"error":None}
        except Exception as exc:
            return {"ok":False,"sensores":{},"umbral_eventos_10s":self.umbral,
                    "ventana_segundos":self.ventana,"vibracion_excesiva":False,"error":str(exc)}

monitor_vibracion=MonitorVibracion()
