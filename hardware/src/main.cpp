#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>

// WIFI_SSID / WIFI_PASSWORD / BACKEND_HOST
// include/secrets.example.h をコピーして include/secrets.h を作り、実際の値を入れる。
#if __has_include("secrets.h")
#include "secrets.h"
#else
#warning "include/secrets.h がないため、プレースホルダー (secrets.example.h) でビルドします"
#include "secrets.example.h"
#endif

// 設定
const uint16_t BACKEND_PORT = 8000;
const char* HAT_ID        = "hat-01";

const int SERVO_PIN  = 13;
const int BUTTON_PIN = 14;

const int DOWN_ANGLE = 0;
const int UP_ANGLE   = 180;

const unsigned long BUTTON_DEBOUNCE_MS = 30;   // この時間ずっと同じ状態なら確定（チャタリング対策）
const unsigned long WS_RECONNECT_MS   = 3000;
const unsigned long WIFI_RETRY_MS     = 5000;

WebSocketsClient webSocket;
String wsPath;

volatile bool up = false;
portMUX_TYPE servoMux = portMUX_INITIALIZER_UNLOCKED;

bool wifiWasConnected = false;
bool wsStarted = false;
unsigned long lastWifiAttemptMs = 0;

void setServoAngle(int angle) {
  int pulseUs = map(angle, 0, 180, 500, 2400);
  int duty = pulseUs * 16383 / 20000;
  ledcWrite(SERVO_PIN, duty);
}

void setUp(bool newUp) {
  portENTER_CRITICAL(&servoMux);
  up = newUp;
  portEXIT_CRITICAL(&servoMux);
  setServoAngle(newUp ? UP_ANGLE : DOWN_ANGLE);
}

bool toggleUp() {
  portENTER_CRITICAL(&servoMux);
  bool newUp = !up;
  up = newUp;
  portEXIT_CRITICAL(&servoMux);
  setServoAngle(newUp ? UP_ANGLE : DOWN_ANGLE);
  return newUp;
}

void handleCommand(const uint8_t* payload, size_t length) {
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload, length);
  if (err) {
    Serial.printf("[CMD] JSON parse error: %s\n", err.c_str());
    return;
  }

  const char* commandId = doc["command_id"] | "";
  const char* hatId     = doc["hat_id"] | "";
  const char* action    = doc["action"] | "";

  Serial.printf("[CMD] received command_id=%s hat_id=%s action=%s\n",
                commandId, hatId, action);

  if (strcmp(hatId, HAT_ID) != 0) {
    Serial.printf("[CMD] ignored: hat_id mismatch (mine=%s)\n", HAT_ID);
    return;
  }
  if (strcmp(action, "activate") != 0) {
    Serial.printf("[CMD] ignored: unsupported action '%s'\n", action);
    return;
  }

  Serial.printf("[CMD] activate -> servo %d deg (command_id=%s)\n",
                UP_ANGLE, commandId);
  setUp(true);
}

void webSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
  switch (type) {
    case WStype_CONNECTED:
      Serial.printf("[WS] connected: ws://%s:%u%s\n",
                    BACKEND_HOST, BACKEND_PORT, wsPath.c_str());
      break;
    case WStype_DISCONNECTED:
      Serial.println("[WS] disconnected (auto reconnect)");
      break;
    case WStype_TEXT:
      Serial.printf("[WS] text: %.*s\n", (int)length, (const char*)payload);
      handleCommand(payload, length);
      break;
    case WStype_ERROR:
      Serial.println("[WS] error");
      break;
    default:
      break;
  }
}

void startWebSocket() {
  Serial.printf("[WS] connecting to ws://%s:%u%s\n",
                BACKEND_HOST, BACKEND_PORT, wsPath.c_str());
  webSocket.begin(BACKEND_HOST, BACKEND_PORT, wsPath.c_str());
  webSocket.onEvent(webSocketEvent);
  webSocket.setReconnectInterval(WS_RECONNECT_MS);
  wsStarted = true;
}

void scanWifi() {
  Serial.println("[WiFi] scanning...");
  int n = WiFi.scanNetworks();
  bool found = false;
  for (int i = 0; i < n; i++) {
    bool match = WiFi.SSID(i) == WIFI_SSID;
    found |= match;
    Serial.printf("[WiFi]  %s '%s' rssi=%d ch=%d\n",
                  match ? "*" : " ",
                  WiFi.SSID(i).c_str(), (int)WiFi.RSSI(i), (int)WiFi.channel(i));
  }
  if (!found) {
    Serial.printf("[WiFi] SSID '%s' not found (2.4GHz only)\n", WIFI_SSID);
  }
  WiFi.scanDelete();
}

void startWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.onEvent([](WiFiEvent_t event, WiFiEventInfo_t info) {
    uint8_t reason = info.wifi_sta_disconnected.reason;
    Serial.printf("[WiFi] connect failed, reason=%u (%s)\n", reason,
                  WiFi.disconnectReasonName((wifi_err_reason_t)reason));
  }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);

  scanWifi();
  Serial.printf("[WiFi] connecting to SSID '%s'...\n", WIFI_SSID);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiAttemptMs = millis();
}

void updateWifi() {
  bool connected = WiFi.status() == WL_CONNECTED;

  if (connected && !wifiWasConnected) {
    Serial.printf("[WiFi] connected, IP=%s\n",
                  WiFi.localIP().toString().c_str());
    if (!wsStarted) startWebSocket();
  } else if (!connected && wifiWasConnected) {
    Serial.println("[WiFi] disconnected");
    lastWifiAttemptMs = millis();
  }

  if (!connected && millis() - lastWifiAttemptMs >= WIFI_RETRY_MS) {
    Serial.println("[WiFi] retrying...");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    lastWifiAttemptMs = millis();
  }

  wifiWasConnected = connected;
}

// ボタンは専用タスクで5msごとに監視する。
// Wi-Fi / WebSocket の接続待ちで loop() が止まっても取りこぼさない。
void buttonTask(void*) {
  bool stable = HIGH;        // 確定した状態
  bool lastRaw = HIGH;       // 直前に読んだ生の値
  unsigned long changedAt = 0;

  for (;;) {
    bool raw = digitalRead(BUTTON_PIN);
    unsigned long now = millis();

    if (raw != lastRaw) {
      lastRaw = raw;
      changedAt = now;
    } else if (raw != stable && now - changedAt >= BUTTON_DEBOUNCE_MS) {
      stable = raw;
      if (stable == LOW) {   // 押し込みが確定した瞬間だけ切り替える
        bool newUp = toggleUp();
        Serial.printf("[BTN] toggled -> %d deg\n", newUp ? UP_ANGLE : DOWN_ANGLE);
      }
    }
    vTaskDelay(pdMS_TO_TICKS(5));
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.printf("\n[BOOT] hat_id=%s\n", HAT_ID);

  pinMode(BUTTON_PIN, INPUT_PULLUP);
  ledcAttach(SERVO_PIN, 50, 14);
  setUp(false);
  xTaskCreatePinnedToCore(buttonTask, "button", 4096, nullptr, 2, nullptr, 1);

  wsPath = String("/ws/control/") + HAT_ID;
  startWifi();
}

void loop() {
  updateWifi();
  if (wsStarted) webSocket.loop();
  delay(1);
}