#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <atomic>
#include <esp_system.h>
#include <freertos/semphr.h>

// WIFI_SSID / WIFI_PASSWORD / BACKEND_HOST
// include/secrets.example.h をコピーして include/secrets.h を作り、実際の値を入れる。
#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "include/secrets.h を作成し、WIFI_SSID、WIFI_PASSWORD、BACKEND_HOST を設定してください"
#endif

// 設定
const uint16_t BACKEND_PORT = 8000;
const char* HAT_ID        = "hat-01";

const int SERVO_PIN     = 13;
const int BUTTON_PIN    = 14;
const int SERVO_CHANNEL = 0;

const int DOWN_ANGLE = 0;
const int UP_ANGLE   = 180;

const unsigned long BUTTON_DEBOUNCE_MS = 30;   // この時間ずっと同じ状態なら確定（チャタリング対策）
const unsigned long ACTIVATE_HOLD_MS  = 2000;
const unsigned long WS_RECONNECT_MS   = 3000;
const unsigned long WIFI_WAIT_LOG_MS  = 20000;

WebSocketsClient webSocket;
String wsPath;
String wsUrl;

SemaphoreHandle_t servoMutex = nullptr;
bool up = false;
bool servoReturnPending = false;
unsigned long activatedAt = 0;

std::atomic<bool> wifiIpLost{false};
bool wifiStarted = false;
bool wsStarted = false;
unsigned long lastWifiWaitLogMs = 0;

void setServoAngle(int angle) {
  int pulseUs = map(angle, 0, 180, 500, 2400);
  int duty = pulseUs * 16383 / 20000;
  ledcWrite(SERVO_CHANNEL, duty);
}

// タスク開始後は servoMutex を取得してから呼ぶ。
void setUp(bool newUp) {
  up = newUp;
  setServoAngle(newUp ? UP_ANGLE : DOWN_ANGLE);
}

void updateServo(bool buttonPressed) {
  xSemaphoreTake(servoMutex, portMAX_DELAY);
  const bool returnDue = servoReturnPending && millis() - activatedAt >= ACTIVATE_HOLD_MS;
  if (!buttonPressed && !returnDue) {
    xSemaphoreGive(servoMutex);
    return;
  }

  const bool newUp = buttonPressed ? !up : false;
  servoReturnPending = false;
  setUp(newUp);
  xSemaphoreGive(servoMutex);

  if (buttonPressed) {
    Serial.printf("[BTN] toggled -> %d deg\n", newUp ? UP_ANGLE : DOWN_ANGLE);
  } else {
    Serial.printf("[SERVO] returned PWM -> %d deg\n", DOWN_ANGLE);
  }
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

  if (commandId[0] == '\0') {
    Serial.printf("[CMD] ignored: command_id must be a nonempty string\n");
    return;
  }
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
  xSemaphoreTake(servoMutex, portMAX_DELAY);
  setUp(true);
  activatedAt = millis();
  servoReturnPending = true;
  xSemaphoreGive(servoMutex);
  Serial.printf("[SERVO] PWM set -> %d deg (command_id=%s)\n", UP_ANGLE, commandId);
}

void webSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
  switch (type) {
    case WStype_CONNECTED:
      Serial.printf("[WS] connected: %s\n", wsUrl.c_str());
      break;
    case WStype_DISCONNECTED:
      Serial.printf("[WS] disconnected; retry with Wi-Fi IP: %s local_ip=%s\n",
                    wsUrl.c_str(), WiFi.localIP().toString().c_str());
      break;
    case WStype_TEXT:
      Serial.printf("[WS] text: %.*s\n", (int)length, (const char*)payload);
      handleCommand(payload, length);
      break;
    case WStype_BIN:
      Serial.printf("[WS] ignored binary message (%u bytes)\n", (unsigned)length);
      break;
    case WStype_ERROR:
      if (payload && length) {
        Serial.printf("[WS] error: %.*s (%s)\n", (int)length, (const char*)payload, wsUrl.c_str());
      } else {
        Serial.printf("[WS] error: %s\n", wsUrl.c_str());
      }
      break;
    default:
      break;
  }
}

void startWebSocket() {
  Serial.printf("[WS] connecting to %s\n", wsUrl.c_str());
  webSocket.onEvent(webSocketEvent);
  webSocket.setReconnectInterval(WS_RECONNECT_MS);
  webSocket.begin(BACKEND_HOST, BACKEND_PORT, wsPath.c_str(), "");
  webSocket.enableHeartbeat(15000, 3000, 2);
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
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
    Serial.printf("[WiFi] AP associated (ch=%u)\n", info.wifi_sta_connected.channel);
  }, ARDUINO_EVENT_WIFI_STA_CONNECTED);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
    const auto& ip = info.got_ip.ip_info;
    Serial.printf("[WiFi] DHCP IP=%s gateway=%s mask=%s rssi=%d\n",
                  IPAddress(ip.ip.addr).toString().c_str(),
                  IPAddress(ip.gw.addr).toString().c_str(),
                  IPAddress(ip.netmask.addr).toString().c_str(), WiFi.RSSI());
  }, ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.onEvent([](WiFiEvent_t event, WiFiEventInfo_t info) {
    if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
      wifiIpLost.store(true);
      uint8_t reason = info.wifi_sta_disconnected.reason;
      Serial.printf("[WiFi] disconnected, reason=%u (%s)\n", reason,
                    WiFi.disconnectReasonName((wifi_err_reason_t)reason));
    } else if (event == ARDUINO_EVENT_WIFI_STA_LOST_IP) {
      wifiIpLost.store(true);
      Serial.printf("[WiFi] lost IP\n");
    }
  });

  scanWifi();
  Serial.printf("[WiFi] connecting to SSID '%s'...\n", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiWaitLogMs = millis();
  wifiStarted = true;
}

void updateConnection() {
  const bool ipLost = wifiIpLost.exchange(false);
  const bool hasIp = WiFi.status() == WL_CONNECTED;

  if (wsStarted && (ipLost || !hasIp)) {
    webSocket.disconnect();
    wsStarted = false;
    lastWifiWaitLogMs = millis();
  }

  if (hasIp) {
    if (!wsStarted) startWebSocket();
    webSocket.loop();
  } else if (millis() - lastWifiWaitLogMs >= WIFI_WAIT_LOG_MS) {
    Serial.printf("[WiFi] waiting for IP on SSID '%s' (status=%d)\n", WIFI_SSID, WiFi.status());
    lastWifiWaitLogMs = millis();
  }
}

// ボタンは専用タスクで5msごとに監視する。
// Wi-Fi / WebSocket の接続待ちの間も、ボタンとサーボ復帰を処理する。
void buttonTask(void*) {
  bool stable = HIGH;        // 確定した状態
  bool lastRaw = HIGH;       // 直前に読んだ生の値
  unsigned long changedAt = 0;

  for (;;) {
    bool raw = digitalRead(BUTTON_PIN);
    unsigned long now = millis();
    bool buttonPressed = false;

    if (raw != lastRaw) {
      lastRaw = raw;
      changedAt = now;
    } else if (raw != stable && now - changedAt >= BUTTON_DEBOUNCE_MS) {
      stable = raw;
      buttonPressed = stable == LOW;
    }
    updateServo(buttonPressed);
    vTaskDelay(pdMS_TO_TICKS(5));
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  wsPath = String("/ws/control/") + HAT_ID;
  wsUrl = String("ws://") + BACKEND_HOST + ':' + BACKEND_PORT + wsPath;
  Serial.printf("[BOOT] hat_id=%s ssid='%s' url=%s reset_reason=%d\n",
                HAT_ID, WIFI_SSID, wsUrl.c_str(), (int)esp_reset_reason());

  pinMode(BUTTON_PIN, INPUT_PULLUP);
  if (ledcSetup(SERVO_CHANNEL, 50, 14) == 0) {
    Serial.printf("[BOOT] servo PWM initialization failed\n");
    return;
  }
  ledcAttachPin(SERVO_PIN, SERVO_CHANNEL);
  setUp(false);
  servoMutex = xSemaphoreCreateMutex();
  if (!servoMutex || xTaskCreatePinnedToCore(buttonTask, "button", 4096, nullptr, 2, nullptr, 1) != pdPASS) {
    Serial.printf("[BOOT] servo task initialization failed\n");
    return;
  }

  startWifi();
}

void loop() {
  if (wifiStarted) updateConnection();
  delay(1);
}
