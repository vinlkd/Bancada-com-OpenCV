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

# Configuração da câmera (0 = webcam padrão)
CAMERA_ID = 0

# ==========================
# INICIALIZAÇÃO DO MEDIAPIPE
# ==========================

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,  # Detecta apenas uma mão
    min_detection_confidence=0.7,
    min_tracking_confidence=0.5
)

# ==========================
# FUNÇÃO PARA ENVIAR COMANDO AO ESP32
# ==========================
def enviar_comando(pin, estado):
    """Envia comando para o ESP32 via HTTP"""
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
        print(f"❌ Erro ao enviar comando para GPIO {pin}")
        return False

# ==========================
# FUNÇÃO PARA CONTAR DEDOS LEVANTADOS
# ==========================
def contar_dedos_levantados(landmarks):
    """
    Conta quantos dedos estão levantados
    Retorna: número de dedos (0-5)
    """
    dedos = []
    
    # Polegar (comparação x)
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
# FUNÇÃO PARA DETECTAR GESTOS
# ==========================
def detectar_gesto(landmarks):
    """
    Detecta gestos da mão
    Retorna: nome do gesto
    """
    if landmarks is None:
        return "NENHUM"
    
    dedos_levantados = contar_dedos_levantados(landmarks)
    
    # Posição da mão (y médio)
    y_medio = sum([landmarks[i].y for i in range(21)]) / 21
    
    # Gestos baseados no número de dedos
    if dedos_levantados == 0:
        return "PUNHO_FECHADO"
    elif dedos_levantados == 1:
        return "UM_DEDO"
    elif dedos_levantados == 2:
        return "DOIS_DEDOS"
    elif dedos_levantados == 3:
        return "TRES_DEDOS"
    elif dedos_levantados == 4:
        return "QUATRO_DEDOS"
    elif dedos_levantados == 5:
        return "MAO_ABERTA"
    
    return "OUTRO"

# ==========================
# FUNÇÃO PARA DETECTAR MOVIMENTO (POSIÇÃO DA MÃO)
# ==========================
def detectar_posicao(landmarks, frame_width, frame_height):
    """Detecta a posição da mão na tela"""
    if landmarks is None:
        return "CENTRO"
    
    # Ponto central da mão (pulso - ponto 0)
    x = landmarks[0].x * frame_width
    y = landmarks[0].y * frame_height
    
    # Divide a tela em 3x3
    if x < frame_width / 3:
        if y < frame_height / 3:
            return "CANTOR_SUPERIOR_ESQUERDO"
        elif y < 2 * frame_height / 3:
            return "LADO_ESQUERDO"
        else:
            return "CANTOR_INFERIOR_ESQUERDO"
    elif x < 2 * frame_width / 3:
        if y < frame_height / 3:
            return "SUPERIOR"
        elif y < 2 * frame_height / 3:
            return "CENTRO"
        else:
            return "INFERIOR"
    else:
        if y < frame_height / 3:
            return "CANTOR_SUPERIOR_DIREITO"
        elif y < 2 * frame_height / 3:
            return "LADO_DIREITO"
        else:
            return "CANTOR_INFERIOR_DIREITO"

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
    print("  ✊ PUNHO FECHADO  -> Desliga GPIO 23")
    print("  ✋ MÃO ABERTA     -> Liga GPIO 23")
    print("  👆 1 DEDO         -> Liga GPIO 22")
    print("  ✌️ 2 DEDOS        -> Liga GPIO 21")
    print("  🤟 3 DEDOS        -> Liga GPIO 19")
    print("  🖐️ 4 DEDOS        -> Liga GPIO 18")
    print("  🖐️ 5 DEDOS        -> Liga GPIO 5")
    print("=" * 60)
    print("📋 POSIÇÕES DA MÃO:")
    print("  Mão para ESQUERDA -> Desliga tudo")
    print("  Mão para DIREITA  -> Liga tudo")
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
            print("✅ ESP32 conectado!")
        else:
            print("⚠️ ESP32 respondeu, mas com status inesperado")
    except:
        print("❌ ESP32 não está acessível!")
        print("💡 Verifique:")
        print(f"   1 - O ESP32 está conectado ao Wi-Fi?")
        print(f"   2 - O IP está correto? {ESP32_URL}")
        print("   3 - O servidor web está rodando?")
        return
    
    print()
    print("🎬 Iniciando captura de vídeo...")
    
    # Abre a webcam
    cap = cv2.VideoCapture(CAMERA_ID)
    
    if not cap.isOpened():
        print("❌ Erro ao abrir a webcam!")
        return
    
    # Variáveis de controle
    ultimo_gesto = "NENHUM"
    ultima_posicao = "CENTRO"
    frame_count = 0
    gesto_confirmado = False
    contador_confirmacao = 0
    
    while True:
        # Captura frame
        ret, frame = cap.read()
        if not ret:
            print("❌ Erro ao capturar frame")
            break
        
        # Espelha a imagem para ficar como espelho
        frame = cv2.flip(frame, 1)
        
        # Converte para RGB (MediaPipe usa RGB)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Processa a imagem
        results = hands.process(frame_rgb)
        
        # Dimensões do frame
        height, width = frame.shape[:2]
        
        # Desenha as informações na tela
        info_y = 30
        cv2.putText(frame, f"Frame: {frame_count}", (10, info_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Variáveis para detectar gesto
        gesto_atual = "NENHUM"
        posicao_atual = "CENTRO"
        dedos = 0
        
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                # Desenha os landmarks da mão
                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS,
                    mp_drawing_styles.get_default_hand_landmarks_style(),
                    mp_drawing_styles.get_default_hand_connections_style()
                )
                
                # Detecta o gesto
                gesto_atual = detectar_gesto(hand_landmarks.landmark)
                posicao_atual = detectar_posicao(hand_landmarks.landmark, width, height)
                dedos = contar_dedos_levantados(hand_landmarks.landmark)
                
                # Mostra o número de dedos na mão
                cv2.putText(frame, f"Dedos: {dedos}", (10, info_y + 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                
                # Mostra o gesto na tela
                cv2.putText(frame, f"Gesto: {gesto_atual}", (10, info_y + 60), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                
                # Mostra a posição
                cv2.putText(frame, f"Posicao: {posicao_atual}", (10, info_y + 90), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 2)
                
                # ==========================
                # AÇÕES BASEADAS NO GESTO
                # ==========================
                
                # Confirmação do gesto (evita mudanças rápidas)
                if gesto_atual == ultimo_gesto:
                    contador_confirmacao += 1
                else:
                    contador_confirmacao = 0
                    gesto_confirmado = False
                
                # Confirma após 5 frames consecutivos
                if contador_confirmacao >= 5 and not gesto_confirmado:
                    gesto_confirmado = True
                    
                    # AÇÃO: GESTO DA MÃO
                    if gesto_atual == "MAO_ABERTA":
                        print("✋ Mão aberta - Ligando GPIO 23")
                        enviar_comando(23, True)
                    elif gesto_atual == "PUNHO_FECHADO":
                        print("✊ Punho fechado - Desligando GPIO 23")
                        enviar_comando(23, False)
                    elif gesto_atual == "UM_DEDO":
                        print("👆 1 dedo - Ligando GPIO 22")
                        enviar_comando(22, True)
                    elif gesto_atual == "DOIS_DEDOS":
                        print("✌️ 2 dedos - Ligando GPIO 21")
                        enviar_comando(21, True)
                    elif gesto_atual == "TRES_DEDOS":
                        print("🤟 3 dedos - Ligando GPIO 19")
                        enviar_comando(19, True)
                    elif gesto_atual == "QUATRO_DEDOS":
                        print("🖐️ 4 dedos - Ligando GPIO 18")
                        enviar_comando(18, True)
                    elif gesto_atual == "MAO_ABERTA" and dedos == 5:
                        print("🖐️ 5 dedos - Ligando GPIO 5")
                        enviar_comando(5, True)
                    
                    # AÇÃO: POSIÇÃO DA MÃO
                    if posicao_atual == "LADO_ESQUERDO" or posicao_atual == "CANTOR_SUPERIOR_ESQUERDO":
                        print("⬅️ Mão à esquerda - Desligando tudo!")
                        enviar_comando(23, False)
                        enviar_comando(22, False)
                        enviar_comando(21, False)
                        enviar_comando(19, False)
                        enviar_comando(18, False)
                        enviar_comando(5, False)
                    elif posicao_atual == "LADO_DIREITO" or posicao_atual == "CANTOR_SUPERIOR_DIREITO":
                        print("➡️ Mão à direita - Ligando tudo!")
                        enviar_comando(23, True)
                        enviar_comando(22, True)
                        enviar_comando(21, True)
                        enviar_comando(19, True)
                        enviar_comando(18, True)
                        enviar_comando(5, True)
                
                # Atualiza o último gesto
                ultimo_gesto = gesto_atual
                ultima_posicao = posicao_atual
                
                # Mostra o status atual na tela
                cv2.putText(frame, f"Status: {'CONFIRMADO' if gesto_confirmado else 'AGUARDANDO...'}", 
                           (10, info_y + 120), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 
                           (0, 255, 0) if gesto_confirmado else (0, 0, 255), 2)
        else:
            # Nenhuma mão detectada
            cv2.putText(frame, "Nenhuma mao detectada", (10, info_y + 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            contador_confirmacao = 0
            gesto_confirmado = False
        
        # Mostra informações de debug
        cv2.putText(frame, f"Conf: {contador_confirmacao}/5", (10, info_y + 150), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # Mostra o frame
        cv2.imshow("✋ Controle por Gestos", frame)
        
        # Teclas de atalho
        key = cv2.waitKey(1) & 0xFF
        
        if key == ord('q'):
            print("👋 Encerrando...")
            break
        elif key == ord('r'):
            print("🔄 Resetando...")
            # Desliga tudo
            enviar_comando(23, False)
            enviar_comando(22, False)
            enviar_comando(21, False)
            enviar_comando(19, False)
            enviar_comando(18, False)
            enviar_comando(5, False)
            ultimo_gesto = "NENHUM"
            contador_confirmacao = 0
            gesto_confirmado = False
        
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