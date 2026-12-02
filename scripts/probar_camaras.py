
import cv2

INDICE = 1

METODOS = [
    ("DirectShow", cv2.CAP_DSHOW),
    ("Media Foundation", cv2.CAP_MSMF),
    ("Automatico", cv2.CAP_ANY)
]

print("=" * 55)
print("PRUEBA DE TRANSMISION DROIDCAM")
print("=" * 55)

for nombre, metodo in METODOS:

    print(f"\nProbando metodo: {nombre}")

    camara = cv2.VideoCapture(INDICE, metodo)

    if not camara.isOpened():

        print("[ERROR] No se pudo abrir la camara.")

        camara.release()

        continue

    camara.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    print("[OK] Camara abierta.")
    print("Presiona Q para probar el siguiente metodo.")
    print("Presiona ESC para finalizar.")

    errores = 0

    while True:

        correcto, frame = camara.read()

        if not correcto or frame is None:

            errores += 1

            if errores >= 30:

                print("[ERROR] No se reciben imagenes.")

                break

            continue

        errores = 0

        cv2.imshow(f"DroidCam - {nombre}", frame)

        tecla = cv2.waitKey(30) & 0xFF

        if tecla == ord("q"):
            break

        if tecla == 27:

            camara.release()
            cv2.destroyAllWindows()

            print("\nPrueba finalizada.")

            raise SystemExit

    camara.release()
    cv2.destroyAllWindows()

print("\nTodos los metodos fueron probados.")
