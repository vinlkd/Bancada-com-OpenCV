
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>

// ============================================================
// WIFI
// ============================================================

const char* WIFI_SSID = "FIERGS-CHROMEBOOK";
const char* WIFI_PASSWORD = "chromefiergs";

// ============================================================
// MQTT - EMQX
// ============================================================

// Broker público de teste do EMQX
const char* MQTT_BROKER = "broker.emqx.io";
const int MQTT_PORT = 1883;

// Se seu broker exigir usuário/senha, coloque aqui.
// Para o broker público de teste, normalmente pode usar:
// usuário: emqx
// senha: public
const char* MQTT_USERNAME = "";
const char* MQTT_PASSWORD = "";

// IMPORTANTE:
// Deve ser exatamente o mesmo tópico usado pelo Python.
const char* MQTT_TOPIC = "projeto/esp32/saidas";

// ============================================================
// GPIO
// ============================================================

const int PINO_1 = 23;
const int PINO_2 = 17;
const int PINO_3 = 21;
const int PINO_4 = 19;
const int PINO_5 = 18;
const int PINO_6 = 5;

// ============================================================
// OBJETOS WIFI / MQTT
// ============================================================

WiFiClient espClient;
PubSubClient mqttClient(espClient);

// ============================================================
// ESTADOS
// ============================================================

bool estado1 = false;
bool estado2 = false;
bool estado3 = false;
bool estado4 = false;
bool estado5 = false;
bool estado6 = false;

// ============================================================
// APLICAR ESTADOS AOS GPIOs
// ============================================================

void aplicarEstados() {

  digitalWrite(PINO_1, estado1 ? HIGH : LOW);
  digitalWrite(PINO_2, estado2 ? HIGH : LOW);
  digitalWrite(PINO_3, estado3 ? HIGH : LOW);
  digitalWrite(PINO_4, estado4 ? HIGH : LOW);
  digitalWrite(PINO_5, estado5 ? HIGH : LOW);
  digitalWrite(PINO_6, estado6 ? HIGH : LOW);
}

// ============================================================
// MOSTRAR ESTADOS
// ============================================================

void mostrarEstados() {

  Serial.println();
  Serial.println("===== ESTADOS =====");

  Serial.print("GPIO 23 -> ");
  Serial.println(estado1 ? "ON" : "OFF");

  Serial.print("GPIO 22 -> ");
  Serial.println(estado2 ? "ON" : "OFF");

  Serial.print("GPIO 21 -> ");
  Serial.println(estado3 ? "ON" : "OFF");

  Serial.print("GPIO 19 -> ");
  Serial.println(estado4 ? "ON" : "OFF");

  Serial.print("GPIO 18 -> ");
  Serial.println(estado5 ? "ON" : "OFF");

  Serial.print("GPIO 5  -> ");
  Serial.println(estado6 ? "ON" : "OFF");

  Serial.println("===================");
}

// ============================================================
// PARSER SIMPLES DO JSON
// ============================================================
//
// Recebe:
//
// {
//   "saida1": true,
//   "saida2": false,
//   "saida3": true,
//   "saida4": false,
//   "saida5": false,
//   "saida6": false
// }
//
// Não precisamos de ArduinoJson para esse formato simples.
// ============================================================

bool lerBooleanoJSON(String json, String chave) {

  String procurar = "\"" + chave + "\"";

  int pos = json.indexOf(procurar);

  if (pos == -1) {
    return false;
  }

  int doisPontos = json.indexOf(":", pos);

  if (doisPontos == -1) {
    return false;
  }

  String valor = json.substring(doisPontos + 1);

  valor.trim();

  if (valor.startsWith("true")) {
    return true;
  }

  return false;
}

// ============================================================
// RECEBER MENSAGEM MQTT
// ============================================================

void mqttCallback(char* topic, byte* payload, unsigned int length) {

  Serial.println();
  Serial.println("========================================");
  Serial.println("NOVA MENSAGEM MQTT");
  Serial.println("========================================");

  Serial.print("Topic: ");
  Serial.println(topic);

  // ----------------------------------------------------------
  // Transformar payload em String
  // ----------------------------------------------------------

  String mensagem = "";

  for (unsigned int i = 0; i < length; i++) {

    mensagem += (char)payload[i];
  }

  Serial.print("JSON recebido: ");
  Serial.println(mensagem);

  // ----------------------------------------------------------
  // Ler as seis saídas
  // ----------------------------------------------------------

  estado1 = lerBooleanoJSON(mensagem, "saida1");
  estado2 = lerBooleanoJSON(mensagem, "saida2");
  estado3 = lerBooleanoJSON(mensagem, "saida3");
  estado4 = lerBooleanoJSON(mensagem, "saida4");
  estado5 = lerBooleanoJSON(mensagem, "saida5");
  estado6 = lerBooleanoJSON(mensagem, "saida6");

  // ----------------------------------------------------------
  // Aplicar aos GPIOs
  // ----------------------------------------------------------

  aplicarEstados();

  // ----------------------------------------------------------
  // Mostrar no Serial
  // ----------------------------------------------------------

  mostrarEstados();

  Serial.println("========================================");
}

// ============================================================
// CONECTAR WIFI
// ============================================================

void conectarWiFi() {

  Serial.println();
  Serial.println("========================================");
  Serial.println("CONECTANDO AO WIFI");
  Serial.println("========================================");

  Serial.print("SSID: ");
  Serial.println(WIFI_SSID);

  WiFi.mode(WIFI_STA);

  WiFi.begin(
    WIFI_SSID,
    WIFI_PASSWORD
  );

  int tentativas = 0;

  while (
    WiFi.status() != WL_CONNECTED &&
    tentativas < 30
  ) {

    delay(500);

    Serial.print(".");

    tentativas++;
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {

    Serial.println("WiFi conectado!");

    Serial.print("IP da ESP32: ");
    Serial.println(WiFi.localIP());

    Serial.print("RSSI: ");
    Serial.print(WiFi.RSSI());
    Serial.println(" dBm");

  } else {

    Serial.println("ERRO: não foi possível conectar ao WiFi.");
  }
}

// ============================================================
// CONECTAR MQTT
// ============================================================

void conectarMQTT() {

  while (!mqttClient.connected()) {

    Serial.println();
    Serial.println("Conectando ao MQTT...");

    // ID único para a ESP32
    String clientID =
      "ESP32-GESTOS-" +
      String((uint32_t)ESP.getEfuseMac(), HEX);

    Serial.print("Client ID: ");
    Serial.println(clientID);

    bool conectado;

    // --------------------------------------------------------
    // Com usuário e senha
    // --------------------------------------------------------

    if (
      MQTT_USERNAME != nullptr &&
      strlen(MQTT_USERNAME) > 0
    ) {

      conectado = mqttClient.connect(
        clientID.c_str(),
        MQTT_USERNAME,
        MQTT_PASSWORD
      );

    }

    // --------------------------------------------------------
    // Sem usuário e senha
    // --------------------------------------------------------

    else {

      conectado = mqttClient.connect(
        clientID.c_str()
      );
    }

    // --------------------------------------------------------
    // Resultado
    // --------------------------------------------------------

    if (conectado) {

      Serial.println("MQTT conectado!");

      // Assinar o tópico
      if (
        mqttClient.subscribe(MQTT_TOPIC)
      ) {

        Serial.print("Inscrito no tópico: ");
        Serial.println(MQTT_TOPIC);

      } else {

        Serial.println("ERRO ao assinar o tópico!");
      }

      Serial.println();
      Serial.println("Aguardando comandos do Python...");

    } else {

      Serial.print("Falha MQTT. Código: ");
      Serial.println(
        mqttClient.state()
      );

      Serial.println(
        "Tentando novamente em 5 segundos..."
      );

      delay(5000);
    }
  }
}

// ============================================================
// SETUP
// ============================================================

void setup() {

  Serial.begin(115200);

  delay(1000);

  Serial.println();
  Serial.println("########################################");
  Serial.println("#     ESP32 CONTROLE POR GESTOS        #");
  Serial.println("########################################");

  // ----------------------------------------------------------
  // GPIO
  // ----------------------------------------------------------

  pinMode(PINO_1, OUTPUT);
  pinMode(PINO_2, OUTPUT);
  pinMode(PINO_3, OUTPUT);
  pinMode(PINO_4, OUTPUT);
  pinMode(PINO_5, OUTPUT);
  pinMode(PINO_6, OUTPUT);

  // Tudo desligado inicialmente
  estado1 = false;
  estado2 = false;
  estado3 = false;
  estado4 = false;
  estado5 = false;
  estado6 = false;

  aplicarEstados();

  // ----------------------------------------------------------
  // WIFI
  // ----------------------------------------------------------

  conectarWiFi();

  // ----------------------------------------------------------
  // MQTT
  // ----------------------------------------------------------

  mqttClient.setServer(
    MQTT_BROKER,
    MQTT_PORT
  );

  mqttClient.setCallback(
    mqttCallback
  );

  // Tamanho máximo da mensagem MQTT
  mqttClient.setBufferSize(1024);

  // ----------------------------------------------------------
  // CONECTAR AO BROKER
  // ----------------------------------------------------------

  conectarMQTT();

  mostrarEstados();
}

// ============================================================
// LOOP
// ============================================================

void loop() {

  // ----------------------------------------------------------
  // Verificar WiFi
  // ----------------------------------------------------------

  if (WiFi.status() != WL_CONNECTED) {

    Serial.println("WiFi desconectado!");

    conectarWiFi();
  }

  // ----------------------------------------------------------
  // Verificar MQTT
  // ----------------------------------------------------------

  if (!mqttClient.connected()) {

    conectarMQTT();
  }

  // ----------------------------------------------------------
  // Processar mensagens MQTT
  // ----------------------------------------------------------

  mqttClient.loop();

  delay(10);
}

