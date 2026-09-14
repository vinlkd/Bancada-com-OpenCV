import cv2
import mediapipe as mp
import numpy as np
import requests
import time

# ==========================
# CONFIGURAÇÃO
# ==========================

# URL do ESP32 - ALTERE AQUI
ESP32_URL = "http://192.168.0.XXX"  # ← IP DO ESP32

# Configuração da câmera
CAMERA_ID = 0  # 0 = webcam padrão

# ==========================
# INICIALIZAÇÃO DO MEDIAPIPE
# ==========================

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

# Configuração otimizada para melhor detecção
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.5,
    model_complexity=1  # 0 = leve, 1 = completo
)

# ==========================
# FUNÇÃO PARA ENVIAR COMANDO AO ESP32
# ==========================
def enviar_comando(pin, estado):
    """Envia comando para o ESP32"""
    try:
        url = f"{ESP32_URL}/toggle?pin={pin}"
        response = requests.get(url, timeout=2)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                estado_str = "LIGADO" if estado else "DESLIGADO"
                print(f"✅ GPIO {pin} -> {estado_str}")
                return True
        return False
    except:
        print(f"❌ Erro ao enviar comando")
        return False

# ==========================
# FUNÇÃO PARA CONTAR DEDOS LEVANTADOS
# ==========================
def contar_dedos(landmarks):
    """
    Conta dedos levantados usando as articulações
    """
    dedos = []
    
    # Polegar (ponto 4 vs ponto 3) - comparando posição X
    if landmarks[4].x < landmarks[3].x:  # Para mão direita
        dedos.append(1)
    else:
        dedos.append(0)
    
    # Indicador (ponto 8)
    if landmarks[8].y < landmarks[6].y:
        dedos.append(1)
    else:
        dedos.append(0)
    
    # Dedo médio (ponto 12)
    if landmarks[12].y < landmarks[10].y:
        dedos.append(1)
    else:
        dedos.append(0)
    
    # Anelar (ponto 16)
    if landmarks[16].y < landmarks[14].y:
        dedos.append(1)
    else:
        dedos.append(0)
    
    # Dedo mínimo (ponto 20)
    if landmarks[20].y < landmarks[18].y:
        dedos.append(1)
    else:
        dedos.append(0)
    
    return sum(dedos)

# ==========================
# FUNÇÃO PARA DETECTAR GESTO
# ==========================
def detectar_gesto(dedos_levantados):
    """
    Detecta o gesto baseado no número de dedos
    """
    if dedos_levantados == 0:
        return "PUNHO_FECHADO", "✊"
    elif dedos_levantados == 1:
        return "UM_DEDO", "👆"
    elif dedos_levantados == 2:
        return "DOIS_DEDOS", "✌️"
    elif dedos_levantados == 3:
        return "TRES_DEDOS", "🤟"
    elif dedos_levantados == 4:
        return "QUATRO_DEDOS", "🖐️"
    elif dedos_levantados == 5:
        return "MAO_ABERTA", "✋"
    else:
        return "DESCONHECIDO", "❓"

# ==========================
# FUNÇÃO PRINCIPAL
# ==========================
def main():
    print("=" * 60)
    print("✋ CONTROLE POR GESTOS DA MÃO")
    print("=" * 60)
    print(f"🔌 ESP32: {ESP32_URL}")
    print("=" * 60)
    print("📋 GESTOS:")
    print("  ✊ 0 dedos  -> Desliga GPIO 23")
    print("  ✋ 5 dedos  -> Liga GPIO 23")
    print("  👆 1 dedo   -> Liga GPIO 22")
    print("  ✌️ 2 dedos  -> Liga GPIO 21")
    print("  🤟 3 dedos  -> Liga GPIO 19")
    print("  🖐️ 4 dedos  -> Liga GPIO 18")
    print("=" * 60)
    print("Pressione 'q' para sair")
    print("Pressione 'r' para resetar")
    print("=" * 60)
    print()
    
    # Verifica conexão com ESP32
    print("🔍 Verificando conexão com ESP32...")
    try:
        response = requests.get(f"{ESP32_URL}/ip", timeout=2)
        if response.status_code == 200:
            print("✅ ESP32 conectado!\n")
        else:
            print("⚠️ ESP32 respondeu, mas com status inesperado\n")
    except:
        print("❌ ESP32 não está acessível!")
        print("💡 Verifique:")
        print(f"   1 - O ESP32 está conectado ao Wi-Fi?")
        print(f"   2 - O IP está correto? {ESP32_URL}")
        print("   3 - O servidor web está rodando?\n")
        return
    
    # Abre a webcam
    print("🎬 Iniciando captura de vídeo...")
    cap = cv2.VideoCapture(CAMERA_ID)
    
    if not cap.isOpened():
        print("❌ Erro ao abrir a webcam!")
        return
    
    # Variáveis de controle
    ultimo_comando = None
    contador_confirmacao = 0
    frame_count = 0
    
    while True:
        # Captura frame
        ret, frame = cap.read()
        if not ret:
            print("❌ Erro ao capturar frame")
            break
        
        # Espelha a imagem
        frame = cv2.flip(frame, 1)
        
        # Converte para RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Processa a imagem
        results = hands.process(frame_rgb)
        
        # Dimensões
        height, width = frame.shape[:2]
        
        # Desenha informações na tela
        cv2.putText(frame, f"Frame: {frame_count}", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Variáveis de detecção
        gesto_nome = "NENHUMA_MAO"
        gesto_emoji = "❌"
        dedos = 0
        gesto_detectado = False
        
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                # Desenha a mão
                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS,
                    mp_drawing_styles.get_default_hand_landmarks_style(),
                    mp_drawing_styles.get_default_hand_connections_style()
                )
                
                # Conta dedos
                dedos = contar_dedos(hand_landmarks.landmark)
                gesto_nome, gesto_emoji = detectar_gesto(dedos)
                gesto_detectado = True
                
                # Mostra informações na mão
                cv2.putText(frame, f"Dedos: {dedos}", (10, 60), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                cv2.putText(frame, f"Gesto: {gesto_nome}", (10, 90), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                
                # ==========================
                # AÇÕES BASEADAS NO GESTO
                # ==========================
                
                # Confirmação do gesto
                if gesto_nome == ultimo_comando:
                    contador_confirmacao += 1
                else:
                    contador_confirmacao = 0
                    ultimo_comando = gesto_nome
                
                # Confirma após 5 frames
                if contador_confirmacao >= 5:
                    # Mostra "CONFIRMADO" na tela
                    cv2.putText(frame, "✅ CONFIRMADO!", (10, 120), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    
                    # Ações dos gestos
                    if gesto_nome == "MAO_ABERTA" and dedos == 5:
                        print(f"✋ Mão aberta - Ligando GPIO 23")
                        enviar_comando(23, True)
                        contador_confirmacao = 0  # Evita spam
                    elif gesto_nome == "PUNHO_FECHADO" and dedos == 0:
                        print(f"✊ Punho fechado - Desligando GPIO 23")
                        enviar_comando(23, False)
                        contador_confirmacao = 0
                    elif gesto_nome == "UM_DEDO" and dedos == 1:
                        print(f"👆 1 dedo - Ligando GPIO 22")
                        enviar_comando(22, True)
                        contador_confirmacao = 0
                    elif gesto_nome == "DOIS_DEDOS" and dedos == 2:
                        print(f"✌️ 2 dedos - Ligando GPIO 21")
                        enviar_comando(21, True)
                        contador_confirmacao = 0
                    elif gesto_nome == "TRES_DEDOS" and dedos == 3:
                        print(f"🤟 3 dedos - Ligando GPIO 19")
                        enviar_comando(19, True)
                        contador_confirmacao = 0
                    elif gesto_nome == "QUATRO_DEDOS" and dedos == 4:
                        print(f"🖐️ 4 dedos - Ligando GPIO 18")
                        enviar_comando(18, True)
                        contador_confirmacao = 0
                else:
                    cv2.putText(frame, f"Confirmando... {contador_confirmacao}/5", (10, 120), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # Se não detectar mão
        if not gesto_detectado:
            cv2.putText(frame, "Nenhuma mao detectada", (10, 60), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            contador_confirmacao = 0
        
        # Mostra o frame
        cv2.imshow("✋ Controle por Gestos", frame)
        
        # Teclas de atalho
        key = cv2.waitKey(1) & 0xFF
        
        if key == ord('q'):
            print("\n👋 Encerrando...")
            break
        elif key == ord('r'):
            print("\n🔄 Resetando...")
            # Desliga tudo
            enviar_comando(23, False)
            enviar_comando(22, False)
            enviar_comando(21, False)
            enviar_comando(19, False)
            enviar_comando(18, False)
            enviar_comando(5, False)
            contador_confirmacao = 0
            ultimo_comando = None
        
        frame_count += 1
    
    # Libera recursos
    cap.release()
    cv2.destroyAllWindows()
    hands.close()
    print("✅ Sistema encerrado")

# ==========================
# EXECUTA O SISTEMA
# ==========================
if __name__ == "__main__":
    main()