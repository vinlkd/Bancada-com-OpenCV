
import cv2
import json
import time
import math
from paho.mqtt import client as mqtt_client
import mediapipe as mp

# ============================================================
# CONFIGURAÇÕES MQTT - ALTERE PARA O SEU EMQX
# ============================================================

MQTT_BROKER = "broker.emqx.io"
MQTT_PORT = 1883

MQTT_USERNAME = ""
MQTT_PASSWORD = ""

MQTT_TOPIC = "projeto/esp32/saidas"

MQTT_CLIENT_ID = "python-mao-mediapipe"

# ============================================================
# MEDIA PIPE
# ============================================================

MODEL_PATH = "hand_landmarker.task"

BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
VisionRunningMode = mp.tasks.vision.RunningMode

# ============================================================
# VARIÁVEIS DAS SAÍDAS
# ============================================================

saidas = {
    "saida1": False,
    "saida2": False,
    "saida3": False,
    "saida4": False,
    "saida5": False,
    "saida6": False,
}

# ============================================================
# MQTT
# ============================================================

def conectar_mqtt():

    def on_connect(client, userdata, flags, reason_code, properties=None):

        if reason_code == 0:
            print("[MQTT] Conectado ao broker!")
            print(f"[MQTT] Tópico: {MQTT_TOPIC}")

        else:
            print(f"[MQTT] Falha na conexão. Código: {reason_code}")

    client = mqtt_client.Client(
        mqtt_client.CallbackAPIVersion.VERSION2,
        client_id=MQTT_CLIENT_ID
    )

    if MQTT_USERNAME:
        client.username_pw_set(
            MQTT_USERNAME,
            MQTT_PASSWORD
        )

    client.on_connect = on_connect

    client.connect(
        MQTT_BROKER,
        MQTT_PORT,
        keepalive=60
    )

    client.loop_start()

    return client

# ============================================================
# PUBLICAR JSON
# ============================================================

def publicar_estado(client, estados):

    mensagem = json.dumps(estados)

    resultado = client.publish(
        MQTT_TOPIC,
        mensagem,
        qos=0,
        retain=True
    )

    if resultado.rc == mqtt_client.MQTT_ERR_SUCCESS:

        print(f"[MQTT] Enviado: {mensagem}")

    else:

        print(
            f"[MQTT] Erro ao enviar: {resultado.rc}"
        )

# ============================================================
# DETECTAR DEDOS LEVANTADOS
# ============================================================

def detectar_dedos(landmarks, handedness):

    dedos = {
        "saida1": False,   # polegar
        "saida2": False,   # indicador
        "saida3": False,   # médio
        "saida4": False,   # reservado
        "saida5": False,   # mínimo
        "saida6": False    # anelar
    }

    # ========================================================
    # POLEGAR - SAIDA 1
    # ========================================================

    if handedness == "Right":

        if landmarks[4].x > landmarks[3].x:
            dedos["saida1"] = True

    else:

        if landmarks[4].x < landmarks[3].x:
            dedos["saida1"] = True

    # ========================================================
    # INDICADOR - SAIDA 2
    # ========================================================

    if landmarks[8].y < landmarks[6].y:
        dedos["saida2"] = True

    # ========================================================
    # MEDIO - SAIDA 3
    # ========================================================

    if landmarks[12].y < landmarks[10].y:
        dedos["saida3"] = True

    # ========================================================
    # ANELAR - SAIDA 4 E SAIDA 6
    # ========================================================

    if landmarks[16].y < landmarks[14].y:
        dedos["saida4"] = True
        dedos["saida6"] = True

    # ========================================================
    # MINIMO - SAIDA 5
    # ========================================================

    if landmarks[20].y < landmarks[18].y:
        dedos["saida5"] = True

    return dedos

# ============================================================
# CRIAR MEDIAPIPE
# ============================================================

options = HandLandmarkerOptions(

    base_options=BaseOptions(
        model_asset_path=MODEL_PATH
    ),

    running_mode=VisionRunningMode.VIDEO,

    num_hands=1,

    min_hand_detection_confidence=0.6,

    min_hand_presence_confidence=0.6,

    min_tracking_confidence=0.6
)

# ============================================================
# MAIN
# ============================================================

def main():

    print("----------------------------------------")
    print("CONTROLE ESP32 POR GESTOS")
    print("----------------------------------------")

    # --------------------------------------------------------
    # MQTT
    # --------------------------------------------------------

    mqtt_client_instance = conectar_mqtt()

    # --------------------------------------------------------
    # CÂMERA
    # --------------------------------------------------------

    # Câmera do celular conectada ao PC
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():

        print("[ERRO] Não foi possível abrir a câmera.")

        return

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    # --------------------------------------------------------
    # MEDIAPIPE
    # --------------------------------------------------------

    with HandLandmarker.create_from_options(options) as landmarker:

        timestamp = 0

        ultimo_estado = None

        while True:

            ret, frame = camera.read()

            if not ret:

                print("[ERRO] Não foi possível capturar imagem.")

                break

            # ------------------------------------------------
            # ESPELHAR CÂMERA
            # ------------------------------------------------

            frame = cv2.flip(frame, 1)

            # OpenCV usa BGR
            # MediaPipe usa RGB

            rgb = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            # ------------------------------------------------
            # CONVERTER PARA MEDIAPIPE
            # ------------------------------------------------

            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb
            )

            timestamp += 1

            # ------------------------------------------------
            # DETECTAR MÃO
            # ------------------------------------------------

            resultado = landmarker.detect_for_video(
                mp_image,
                timestamp
            )

            # ------------------------------------------------
            # NENHUMA MÃO
            # ------------------------------------------------

            if not resultado.hand_landmarks:

                estado_atual = {
                    "saida1": False,
                    "saida2": False,
                    "saida3": False,
                    "saida4": False,
                    "saida5": False,
                    "saida6": False
                }

            else:

                # ------------------------------------------------
                # PRIMEIRA MÃO DETECTADA
                # ------------------------------------------------

                landmarks = resultado.hand_landmarks[0]

                handedness = (
                    resultado.handedness[0][0].category_name
                )

                estado_atual = detectar_dedos(
                    landmarks,
                    handedness
                )

                # ------------------------------------------------
                # DESENHAR LANDMARKS
                # ------------------------------------------------

                for ponto in landmarks:

                    x = int(
                        ponto.x * frame.shape[1]
                    )

                    y = int(
                        ponto.y * frame.shape[0]
                    )

                    cv2.circle(
                        frame,
                        (x, y),
                        5,
                        (0, 255, 0),
                        -1
                    )

            # ------------------------------------------------
            # PUBLICAR SOMENTE QUANDO O ESTADO MUDAR
            # ------------------------------------------------

            if estado_atual != ultimo_estado:

                publicar_estado(
                    mqtt_client_instance,
                    estado_atual
                )

                ultimo_estado = estado_atual.copy()

            # ------------------------------------------------
            # MOSTRAR ESTADO NA TELA
            # ------------------------------------------------

            nomes = [
                "saida1",
                "saida2",
                "saida3",
                "saida4",
                "saida5",
                "saida6"
            ]

            y_texto = 30

            for nome in nomes:

                estado = estado_atual[nome]

                texto = (
                    f"{nome}: "
                    f"{'ON' if estado else 'OFF'}"
                )

                cv2.putText(
                    frame,
                    texto,
                    (20, y_texto),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0) if estado else (0, 0, 255),
                    2
                )

                y_texto += 35

            # ------------------------------------------------
            # MOSTRAR IMAGEM
            # ------------------------------------------------

            cv2.imshow(
                "Controle ESP32 - MediaPipe",
                frame
            )

            # ESC PARA SAIR

            tecla = cv2.waitKey(1) & 0xFF

            if tecla == 27:
                break

    # --------------------------------------------------------
    # ENCERRAR
    # --------------------------------------------------------

    camera.release()

    cv2.destroyAllWindows()

    mqtt_client_instance.loop_stop()

    mqtt_client_instance.disconnect()

    print("[INFO] Programa encerrado.")


# ============================================================
# EXECUTAR
# ============================================================

if __name__ == "__main__":
    main()

