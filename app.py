"""
app.py - Monitor de línea de embotellado con visión real (Flask + OpenCV).

Colócalo en la MISMA carpeta que captura.py y monitor_linea.html.
Uso:   python app.py --camara 1
Luego abre http://localhost:5000
(No ejecutes captura.py al mismo tiempo: solo un programa puede usar la cámara.)
"""
import argparse
import json
import os
import pickle
import threading
import time
from collections import deque
from datetime import datetime

import cv2
import numpy as np
from flask import (Flask, Response, jsonify, redirect, request, send_from_directory,
                   session, url_for)

AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)
import captura as cm  # reutiliza cámara, carpetas, categorías, guía y numeración

BASE = cm.CARPETA_BASE
FONDO_PATH = os.path.join(BASE, "fondo.jpg")
MODELO_PATH = "modelo.pkl"
STATS_PATH = "estadisticas.json"

# ---------------- Parámetros ajustables ----------------
UMBRAL_DIF = 30        # diferencia mínima contra el fondo para considerar "botella"
AREA_MIN = 0.06        # fracción mínima de la guía que debe ocupar la botella
FRAMES_ESTABLE = 6     # cuadros seguidos con botella antes de inspeccionar
FRAMES_AUSENTE = 8     # cuadros sin botella para rearmar el conteo
# Límites mínimos por prueba (se ajustan solos con tus fotos al entrenar)
PISOS = {"tapa_color": 15, "tapa_alto": 3, "et_color": 15, "et_forma": 0.15, "forma": 2.0}
RELEVANTES = {"tapa_faltante": ["tapa_color", "tapa_alto"],
              "etiqueta_mala": ["et_color", "et_forma"],
              "deformada": ["forma"]}
DEF_DE = {"tapa_color": "tapa", "tapa_alto": "tapa", "et_color": "etiqueta",
          "et_forma": "etiqueta", "forma": "deformada"}
USUARIO = "admin"      # usuario del login
CLAVE = "admin"        # contraseña del login
# --------------------------------------------------------

lock = threading.RLock()
E = {"ultimo": None, "anotado": None, "camara_ok": False, "conteo_activo": True,
     "fondo": None, "modelo": None, "resultado": None}
marcas = deque(maxlen=500)


# ======================= Visión =======================
def recortar(img):
    h, w = img.shape[:2]
    return img[int(h * cm.GUIA_Y1):int(h * cm.GUIA_Y2), int(w * cm.GUIA_X1):int(w * cm.GUIA_X2)]


def segmentar(frame, fondo):
    a = cv2.GaussianBlur(recortar(frame), (7, 7), 0)
    b = cv2.GaussianBlur(recortar(fondo), (7, 7), 0)
    d = cv2.cvtColor(cv2.absdiff(a, b), cv2.COLOR_BGR2GRAY)
    m = (d > UMBRAL_DIF).astype(np.uint8) * 255
    k = np.ones((9, 9), np.uint8)
    return cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, k), cv2.MORPH_OPEN, k)


def botella(mask):
    """Devuelve (x, y, w, h, silueta_llena) de la botella o None."""
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None
    c = max(cs, key=cv2.contourArea)
    if cv2.contourArea(c) < AREA_MIN * mask.size:
        return None
    lleno = np.zeros_like(mask)
    cv2.drawContours(lleno, [c], -1, 255, -1)
    return (*cv2.boundingRect(c), lleno)


def _norm(p):
    return (p - p.mean()) / (p.std() + 1e-6)


def caracteristicas(frame, x, y, w, h, lleno):
    roi = recortar(frame)
    lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    filas = np.linspace(y + h * 0.05, y + h * 0.95, 12).astype(int)
    perfil = np.array([np.count_nonzero(lleno[r]) for r in filas], np.float32) / h
    tapa = lab[y:y + max(1, int(.12 * h)), x + int(.3 * w):x + int(.7 * w)]
    sl = (slice(y + int(.40 * h), y + int(.75 * h)), slice(x + int(.1 * w), x + int(.9 * w)))
    et = lab[sl]
    gris = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)[sl]
    patch = _norm(cv2.resize(gris, (48, 32)).astype(np.float32))
    return {"perfil": perfil, "tapa_lab": tapa.mean((0, 1)), "alto": h / lleno.shape[0] * 100,
            "et_lab": et.mean((0, 1)), "et_patch": patch}


def distancias(c, mu):
    return {"tapa_color": float(np.linalg.norm(c["tapa_lab"] - mu["tapa_lab"])),
            "tapa_alto": abs(c["alto"] - mu["alto"]),
            "et_color": float(np.linalg.norm(c["et_lab"] - mu["et_lab"])),
            "et_forma": 1 - float(np.mean(c["et_patch"] * mu["et_patch"])),
            "forma": float(np.abs(c["perfil"] - mu["perfil"]).mean() * 100)}


def evaluar(car):
    m = E["modelo"]
    fallas = []
    for k, v in distancias(car, m["mu"]).items():
        if v > m["lim"][k] and DEF_DE[k] not in fallas:
            fallas.append(DEF_DE[k])
    return fallas


def _cargar(cat, fondo):
    salida, carpeta = [], os.path.join(BASE, cat)
    for f in sorted(os.listdir(carpeta)):
        img = cv2.imread(os.path.join(carpeta, f)) if f.lower().endswith(".jpg") else None
        if img is None:
            continue
        if img.shape != fondo.shape:
            img = cv2.resize(img, (fondo.shape[1], fondo.shape[0]))
        b = botella(segmentar(img, fondo))
        if b:
            salida.append(caracteristicas(img, *b))
    return salida


def construir_modelo():
    """'Entrenar': aprende la botella de referencia y los límites a partir del dataset."""
    fondo = cv2.imread(FONDO_PATH)
    if fondo is None:
        return "Falta el fondo: quita la botella y captura la foto 'fondo'."
    buenas = _cargar("buenas", fondo)
    if len(buenas) < 5:
        return f"Necesito al menos 5 fotos 'buenas' donde se detecte la botella (van {len(buenas)})."
    mu = {"perfil": np.mean([b["perfil"] for b in buenas], 0),
          "tapa_lab": np.mean([b["tapa_lab"] for b in buenas], 0),
          "alto": float(np.mean([b["alto"] for b in buenas])),
          "et_lab": np.mean([b["et_lab"] for b in buenas], 0),
          "et_patch": _norm(np.mean([b["et_patch"] for b in buenas], 0))}
    dg = [distancias(b, mu) for b in buenas]
    lim = {k: max(max(d[k] for d in dg) * 1.5, PISOS[k]) for k in PISOS}
    usados = []
    for cat, claves in RELEVANTES.items():
        malas = _cargar(cat, fondo)
        if not malas:
            continue
        usados.append(f"{cat}: {len(malas)}")
        dm = [distancias(m, mu) for m in malas]
        for k in claves:
            mg, md = max(d[k] for d in dg), min(d[k] for d in dm)
            if md > mg * 1.1:           # defecto separable de lo bueno: ajusta el límite
                lim[k] = max((mg + md) / 2, mg * 1.05)
    modelo = {"mu": mu, "lim": lim}
    with open(MODELO_PATH, "wb") as f:
        pickle.dump(modelo, f)
    E["modelo"] = modelo
    extra = f" Defectos usados: {', '.join(usados)}." if usados else " (sin fotos de defectos todavía)."
    return f"Modelo entrenado con {len(buenas)} fotos buenas.{extra}"


# ======================= Estadísticas =======================
def _horas():
    return [{"b": 0, "d": 0} for _ in range(24)]


def cargar_stats():
    hoy = datetime.now().strftime("%Y-%m-%d")
    if os.path.exists(STATS_PATH):
        with open(STATS_PATH, encoding="utf-8") as f:
            s = json.load(f)
        if s.get("fecha") != hoy:
            s["fecha"], s["por_hora"] = hoy, _horas()
        return s
    return {"fecha": hoy, "total": 0, "buenas": 0, "danadas": 0,
            "defectos": {"tapa": 0, "etiqueta": 0, "deformada": 0},
            "por_hora": _horas(), "eventos": []}


S = cargar_stats()


def registrar(fallas, frame):
    ahora, ok = datetime.now(), not fallas
    with lock:
        if S["fecha"] != ahora.strftime("%Y-%m-%d"):
            S["fecha"], S["por_hora"] = ahora.strftime("%Y-%m-%d"), _horas()
        S["total"] += 1
        S["buenas" if ok else "danadas"] += 1
        S["por_hora"][ahora.hour]["b" if ok else "d"] += 1
        for f in fallas:
            S["defectos"][f] += 1
        S["eventos"].append({"hora": ahora.strftime("%H:%M:%S"), "ok": ok,
                             "detalle": "Botella aprobada" if ok else "Defecto: " + ", ".join(fallas)})
        del S["eventos"][:-30]
        marcas.append(time.time())
        with open(STATS_PATH, "w", encoding="utf-8") as f:
            json.dump(S, f)
    if not ok:  # guarda la imagen para revisarla y reentrenar después
        os.makedirs(os.path.join(BASE, "rechazadas"), exist_ok=True)
        cv2.imwrite(os.path.join(BASE, "rechazadas", ahora.strftime("%Y%m%d_%H%M%S") + ".jpg"), frame)


# ======================= Bucle de cámara =======================
def bucle(indice):
    cap, presentes, ausentes, contada = None, 0, 0, False
    while True:
        if cap is None:
            cap = cm.abrir_camara(indice)
            if cap is None:
                E["camara_ok"] = False
                time.sleep(2)
                continue
        ok, frame = cap.read()
        if not ok:
            E["camara_ok"] = False
            cap.release()
            cap = None
            time.sleep(1)
            continue
        E["camara_ok"], E["ultimo"] = True, frame
        H, W = frame.shape[:2]
        x0, y0 = int(W * cm.GUIA_X1), int(H * cm.GUIA_Y1)
        anotado = frame.copy()
        cm.dibujar_guia(anotado)

        fondo = E["fondo"]
        if fondo is not None:
            if fondo.shape != frame.shape:
                fondo = cv2.resize(fondo, (W, H))
            b = botella(segmentar(frame, fondo))
            if b:
                presentes, ausentes = presentes + 1, 0
                if presentes >= FRAMES_ESTABLE and not contada and E["modelo"] and E["conteo_activo"]:
                    fallas = evaluar(caracteristicas(frame, *b))
                    registrar(fallas, frame)
                    contada = True
                    E["resultado"] = (not fallas, ", ".join(fallas), time.time())
            else:
                presentes, ausentes = 0, ausentes + 1
                if ausentes >= FRAMES_AUSENTE:
                    contada = False
            if b:
                res, color = E["resultado"], (0, 255, 255)
                if res and time.time() - res[2] < 2.5 and contada:
                    color = (0, 200, 0) if res[0] else (0, 0, 255)
                    txt = "OK" if res[0] else "DEFECTO: " + res[1]
                    cv2.putText(anotado, txt, (x0, max(30, y0 + b[1] - 12)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
                cv2.rectangle(anotado, (x0 + b[0], y0 + b[1]),
                              (x0 + b[0] + b[2], y0 + b[1] + b[3]), color, 2)
        E["anotado"] = cv2.imencode(".jpg", anotado, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()


# ======================= Servidor =======================
app = Flask(__name__)
from dataset_manager import bp_dataset
app.register_blueprint(bp_dataset)
app.secret_key = "monitor-linea-clave-secreta"

# Rutas adicionales para hardware y configuración de red desde la interfaz web.
from modulos_hardware import registrar_rutas
registrar_rutas(app)

LOGIN_HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Iniciar sesión - Monitor de línea</title>
<style>
:root{--bg:#0C1B1C;--panel:#132627;--panel2:#1B3335;--line:#2A4547;--txt:#E6F2EF;--mut:#8FADA7;--bad:#F0605A;--acc:#4FC3CF}
*{box-sizing:border-box;margin:0;padding:0}
body{min-height:100vh;display:grid;place-items:center;padding:20px;background:var(--bg);color:var(--txt);
font:15px/1.45 "Segoe UI",system-ui,sans-serif}
form{width:100%;max-width:380px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:32px 30px}
.marca{width:46px;height:46px;border-radius:50%;margin:0 auto 18px;position:relative;
background:repeating-conic-gradient(#F0605A 0 9deg,#B22A23 9deg 18deg)}
.marca::after{content:"";position:absolute;inset:9px;border-radius:50%;background:var(--panel);box-shadow:inset 0 0 0 3px #F0605A}
h1{font:600 22px/1.2 Bahnschrift,"Segoe UI Semibold",system-ui,sans-serif;text-align:center}
p{color:var(--mut);text-align:center;font-size:14px;margin:6px 0 24px}
label{display:block;font-size:13px;color:var(--mut);margin-bottom:6px}
input{width:100%;padding:11px 12px;margin-bottom:16px;border-radius:8px;border:1px solid var(--line);
background:var(--panel2);color:var(--txt);font-size:15px}
input:focus{outline:2px solid var(--acc);outline-offset:1px;border-color:transparent}
button{width:100%;padding:12px;border:0;border-radius:8px;background:var(--acc);color:#062123;
font:600 15px "Segoe UI",system-ui,sans-serif;cursor:pointer}
button:hover{filter:brightness(1.1)}
button:focus-visible{outline:3px solid var(--txt);outline-offset:2px}
.err{background:rgba(240,96,90,.14);color:var(--bad);font-size:14px;text-align:center;padding:9px 12px;
border-radius:8px;margin-bottom:16px}
</style></head><body>
<form method="post">
<div class="marca" aria-hidden="true"></div>
<h1>Monitor de línea de embotellado</h1>
<p>Inicia sesión para continuar</p>
{ERROR}
<label for="usuario">Usuario</label>
<input id="usuario" name="usuario" autocomplete="username" autofocus required>
<label for="clave">Contraseña</label>
<input id="clave" name="clave" type="password" autocomplete="current-password" required>
<button type="submit">Entrar</button>
</form></body></html>"""


@app.before_request
def exigir_login():
    if request.endpoint in ("login", "static") or session.get("auth"):
        return None
    if request.path.startswith("/api/"):
        return jsonify(mensaje="No autorizado. Inicia sesión."), 401
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if request.form.get("usuario") == USUARIO and request.form.get("clave") == CLAVE:
            session["auth"] = True
            return redirect(url_for("inicio"))
        error = '<div class="err">Usuario o contraseña incorrectos</div>'
    return LOGIN_HTML.replace("{ERROR}", error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def inicio():
    return send_from_directory(AQUI, "monitor_linea.html")


@app.route("/video_feed")
def video_feed():
    def generar():
        while True:
            jpg = E["anotado"]
            if jpg:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(0.07)
    return Response(generar(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/estadisticas")
def api_estadisticas():
    with lock:
        por_min = sum(1 for t in marcas if time.time() - t < 60)
        return jsonify({**S, "botellas_por_min": por_min, "sistema": {
            "camara_ok": E["camara_ok"], "fondo": E["fondo"] is not None,
            "modelo": E["modelo"] is not None, "conteo_activo": E["conteo_activo"],
            "fotos": {c: cm.contar_fotos(c) for c in cm.CATEGORIAS.values()}}})


@app.post("/api/capturar")
def api_capturar():
    cat = (request.get_json(silent=True) or {}).get("categoria", "")
    frame = E["ultimo"]
    if frame is None:
        return jsonify(mensaje="No hay imagen de la cámara.")
    if cat == "fondo":
        cv2.imwrite(FONDO_PATH, frame)
        E["fondo"] = frame.copy()
        return jsonify(mensaje="Fondo guardado. Ahora pulsa Entrenar modelo.")
    if cat not in cm.CATEGORIAS.values():
        return jsonify(mensaje="Categoría no válida.")
    archivo = cm.siguiente_nombre(cat)
    cv2.imwrite(archivo, frame)
    return jsonify(mensaje=f"Guardada: {os.path.basename(archivo)}")


@app.post("/api/entrenar")
def api_entrenar():
    return jsonify(mensaje=construir_modelo())


@app.post("/api/conteo")
def api_conteo():
    E["conteo_activo"] = bool((request.get_json(silent=True) or {}).get("activo", True))
    return jsonify(ok=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--camara", type=int, default=cm.CAMARA_INDEX)
    ap.add_argument("--puerto", type=int, default=5000)
    a = ap.parse_args()
    cm.preparar_carpetas()
    E["fondo"] = cv2.imread(FONDO_PATH)
    if os.path.exists(MODELO_PATH):
        with open(MODELO_PATH, "rb") as f:
            E["modelo"] = pickle.load(f)
    threading.Thread(target=bucle, args=(a.camara,), daemon=True).start()
    print(f"Abre http://localhost:{a.puerto}")
    app.run(host="0.0.0.0", port=a.puerto, threaded=True)
