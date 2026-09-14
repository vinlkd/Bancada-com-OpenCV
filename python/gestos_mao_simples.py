import cv2
import numpy as np
import requests
import time

# ==========================
# CONFIGURAÇÃO
# ==========================

# URL do ESP32 - ALTERE AQUI
ESP32_URL = "http://192.168.191.234"  # ← IP DO ESP32

# Configuração da câmera
CAMERA_ID = 0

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
# FUNÇÃO PARA DETECTAR MÃO POR COR DA PELE
# ==========================
def detectar_mao(frame):
    """
    Detecta a mão baseado na cor da pele (HSV)
    Retorna: máscara da mão, bounding box
    """
    # Converte para HSV
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    # Range de cor de pele (HSV)
    # Valores ajustáveis para diferentes tons de pele
    lower_skin = np.array([0, 20, 70], dtype=np.uint8)
    upper_skin = np.array([20, 255, 255], dtype=np.uint8)
    
    # Cria máscara da pele
    mask = cv2.inRange(hsv, lower_skin, upper_skin)
    
    # Aplica operações morfológicas para limpar a máscara
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.erode(mask, kernel, iterations=1)
    mask = cv2.dilate(mask, kernel, iterations=2)
    mask = cv2.medianBlur(mask, 5)
    
    # Encontra contornos
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        # Pega o maior contorno (mão)
        max_contour = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(max_contour)
        
        # Ignora áreas muito pequenas (ruído)
        if area > 5000:
            x, y, w, h = cv2.boundingRect(max_contour)
            return mask, (x, y, w, h)
    
    return None, None

# ==========================
# FUNÇÃO PARA CONTAR DEDOS
# ==========================
def contar_dedos(contour, hull):
    """
    Conta dedos usando defeitos da convexidade
    """
    if len(contour) < 10:
        return 0
    
    # Encontra defeitos da convexidade
    hull_indices = cv2.convexHull(contour, returnPoints=False)
    
    if len(hull_indices) < 3:
        return 0
    
    defects = cv2.convexityDefects(contour, hull_indices)
    
    if defects is None:
        return 0
    
    dedos = 0
    
    for i in range(defects.shape[0]):
        s, e, f, d = defects[i, 0]
        start = tuple(contour[s][0])
        end = tuple(contour[e][0])
        far = tuple(contour[f][0])
        
        # Calcula o ângulo entre os pontos
        a = np.sqrt((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2)
        b = np.sqrt((far[0] - start[0]) ** 2 + (far[1] - start[1]) ** 2)
        c = np.sqrt((end[0] - far[0]) ** 2 + (end[1] - far[1]) ** 2)
        
        # Calcula o ângulo
        try:
            angle = np.arccos((b**2 + c**2 - a**2) / (2 * b * c))
        except:
            continue
        
        # Se o ângulo for menor que 90 graus, é um dedo
        if angle < np.pi / 2:
            dedos += 1
    
    return dedos

# ==========================
# FUNÇÃO PRINCIPAL
# ==========================
def main():
    print("=" * 60)
    print("✋ CONTROLE POR GESTOS (OPENCV)")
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
    
    # Verifica ESP32
    print("🔍 Verificando conexão com ESP32...")
    try:
        response = requests.get(f"{ESP32_URL}/ip", timeout=2)
        if response.status_code == 200:
            print("✅ ESP32 conectado!\n")
        else:
            print("⚠️ ESP32 respondeu, mas com status inesperado\n")
    except:
        print("❌ ESP32 não está acessível!")
        print("💡 Verifique o IP e se o ESP32 está ligado\n")
        return
    
    # Abre webcam
    print("🎬 Iniciando captura de vídeo...")
    cap = cv2.VideoCapture(CAMERA_ID)
    
    if not cap.isOpened():
        print("❌ Erro ao abrir a webcam!")
        return
    
    # Variáveis
    frame_count = 0
    ultimo_gesto = None
    contador_confirmacao = 0
    gesto_confirmado = False
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        # Espelha
        frame = cv2.flip(frame, 1)
        frame_display = frame.copy()
        height, width = frame.shape[:2]
        
        # Detecta mão
        mask, bbox = detectar_mao(frame)
        
        dedos = 0
        gesto_nome = "NENHUMA_MAO"
        
        if mask is not None and bbox is not None:
            x, y, w, h = bbox
            
            # Desenha retângulo da mão
            cv2.rectangle(frame_display, (x, y), (x+w, y+h), (0, 255, 0), 2)
            
            # Extrai a região da mão
            roi = frame[y:y+h, x:x+w]
            roi_mask = mask[y:y+h, x:x+w]
            
            # Encontra contornos da mão
            contours, _ = cv2.findContours(roi_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # Pega o maior contorno
                hand_contour = max(contours, key=cv2.contourArea)
                
                # Aproxima o contorno para reduzir pontos
                epsilon = 0.01 * cv2.arcLength(hand_contour, True)
                approx = cv2.approxPolyDP(hand_contour, epsilon, True)
                
                # Convex hull
                hull = cv2.convexHull(hand_contour, returnPoints=False)
                
                # Conta dedos
                dedos = contar_dedos(hand_contour, hull)
                
                # Nome do gesto
                if dedos == 0:
                    gesto_nome = "PUNHO_FECHADO"
                elif dedos == 1:
                    gesto_nome = "UM_DEDO"
                elif dedos == 2:
                    gesto_nome = "DOIS_DEDOS"
                elif dedos == 3:
                    gesto_nome = "TRES_DEDOS"
                elif dedos == 4:
                    gesto_nome = "QUATRO_DEDOS"
                elif dedos == 5:
                    gesto_nome = "MAO_ABERTA"
        
        # Mostra informações na tela
        cv2.putText(frame_display, f"Frame: {frame_count}", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame_display, f"Dedos: {dedos}", (10, 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.putText(frame_display, f"Gesto: {gesto_nome}", (10, 90), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        # ==========================
        # AÇÕES BASEADAS NO GESTO
        # ==========================
        
        # Confirmação
        if gesto_nome == ultimo_gesto and gesto_nome != "NENHUMA_MAO":
            contador_confirmacao += 1
        else:
            contador_confirmacao = 0
            gesto_confirmado = False
        
        if contador_confirmacao >= 10:
            gesto_confirmado = True
            cv2.putText(frame_display, "✅ CONFIRMADO!", (10, 120), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Ações
            if gesto_nome == "MAO_ABERTA" and dedos == 5:
                print(f"✋ Mão aberta - Ligando GPIO 23")
                enviar_comando(23, True)
                contador_confirmacao = 0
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
            if gesto_nome != "NENHUMA_MAO":
                cv2.putText(frame_display, f"Confirmando... {contador_confirmacao}/10", (10, 120), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # Atualiza último gesto
        if gesto_nome != "NENHUMA_MAO":
            ultimo_gesto = gesto_nome
        
        # Mostra a máscara (opcional)
        if mask is not None:
            mask_resized = cv2.resize(mask, (200, 150))
            cv2.imshow("Mascara", mask_resized)
        
        # Mostra o frame
        cv2.imshow("✋ Controle por Gestos", frame_display)
        
        # Teclas
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('r'):
            print("🔄 Resetando...")
            enviar_comando(23, False)
            enviar_comando(22, False)
            enviar_comando(21, False)
            enviar_comando(19, False)
            enviar_comando(18, False)
            contador_confirmacao = 0
        
        frame_count += 1
    
    cap.release()
    cv2.destroyAllWindows()
    print("✅ Sistema encerrado")

if __name__ == "__main__":
    main()