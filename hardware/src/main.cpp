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
const int SERVO_CHANNEL = 0;   // Arduino-ESP32 コア 2.x のときだけ使う

// サーボは Hitec HSR-5498SG（SG92R から交換）。電源はサーボ専用の単3アルカリ×4（約6.2V）、GNDはESP32と共通。
// 2100→500 で「！」が背中から離れる側を回って立つ。値は機構に付けた状態で hsr_test で決めた。
const int STOW_US           = 2100;   // しまう位置（「！」が真下に垂れる）
const int UP_US             = 500;    // 立てる位置（「！」が真上に立つ）
const int SERVO_LIMIT_LO_US = 480;
const int SERVO_LIMIT_HI_US = 2200;
const unsigned long SERVO_UP_MS   = 500;   // 立てるのにかける時間（0 の最速だと電池の電圧が下がって途中で止まった。0.3 秒も止まり、0.4・0.5 秒は上がった）
const unsigned long SERVO_DOWN_MS = 900;   // しまうのにかける時間（ゆっくり下ろす）

const unsigned long BUTTON_DEBOUNCE_MS = 30;   // この時間ずっと同じ状態なら確定（チャタリング対策）
const unsigned long ACTIVATE_HOLD_MS  = 2000;  // 立ち上がり終えてから戻し始めるまで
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

// サーボの動き（servoMutex で保護）。buttonTask が5msごとに stepServo() で少しずつ進める。
float servoNowUs = STOW_US;
float servoFromUs = STOW_US;
int servoToUs = STOW_US;
unsigned long servoMoveStartedAt = 0;
unsigned long servoMoveMs = 0;
bool servoMoving = false;

void writeServoUs(float us) {
  us = constrain(us, (float)SERVO_LIMIT_LO_US, (float)SERVO_LIMIT_HI_US);
  const uint32_t duty = (uint32_t)(us * 16383 / 20000.0f + 0.5f);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(SERVO_PIN, duty);
#else
  ledcWrite(SERVO_CHANNEL, duty);
#endif
  servoNowUs = us;
}

// 今の位置から目標へ動き始める。時間は距離に比例（しまう⇔立てるで SERVO_UP_MS / SERVO_DOWN_MS）。
void startServoMove(int targetUs) {
  targetUs = constrain(targetUs, SERVO_LIMIT_LO_US, SERVO_LIMIT_HI_US);
  if (servoMoving && targetUs == servoToUs) return;   // 同じ目標へ動いている途中なら続ける
  const float span = fabsf((float)(UP_US - STOW_US));
  const float dist = fabsf(targetUs - servoNowUs);
  const unsigned long fullMs = (targetUs == UP_US) ? SERVO_UP_MS : SERVO_DOWN_MS;
  servoFromUs = servoNowUs;
  servoToUs = targetUs;
  servoMoveStartedAt = millis();
  servoMoveMs = span > 0 ? (unsigned long)(fullMs * dist / span) : 0;
  servoMoving = true;
}

// 動き終えた回だけ true を返す。
bool stepServo(unsigned long now) {
  if (!servoMoving) return false;
  const unsigned long elapsed = now - servoMoveStartedAt;
  if (elapsed >= servoMoveMs) {
    writeServoUs(servoToUs);
    servoMoving = false;
    return true;
  }
  const float k = (float)elapsed / servoMoveMs;
  const float s = k * k * (3 - 2 * k);   // 動き始めと止まる時をゆっくり（hsr_test と同じ）
  writeServoUs(servoFromUs + (servoToUs - servoFromUs) * s);
  return false;
}

// タスク開始後は servoMutex を取得してから呼ぶ。
void setUp(bool newUp) {
  up = newUp;
  startServoMove(newUp ? UP_US : STOW_US);
}

void updateServo(bool buttonPressed) {
  xSemaphoreTake(servoMutex, portMAX_DELAY);
  const unsigned long now = millis();
  const bool arrived = stepServo(now);
  if (arrived && up && servoReturnPending) {
    activatedAt = now;   // 保持時間は立ち上がり終えてから数える
  }
  const int arrivedUs = servoToUs;
  const bool returnDue = servoReturnPending && !servoMoving && now - activatedAt >= ACTIVATE_HOLD_MS;
  if (!buttonPressed && !returnDue) {
    xSemaphoreGive(servoMutex);
    if (arrived) Serial.printf("[SERVO] arrived -> %d us\n", arrivedUs);
    return;
  }

  const bool newUp = buttonPressed ? !up : false;
  servoReturnPending = false;
  setUp(newUp);
  xSemaphoreGive(servoMutex);

  if (arrived) Serial.printf("[SERVO] arrived -> %d us\n", arrivedUs);
  if (buttonPressed) {
    Serial.printf("[BTN] toggled -> %d us\n", newUp ? UP_US : STOW_US);
  } else {
    Serial.printf("[SERVO] returned PWM -> %d us\n", STOW_US);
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

  Serial.printf("[CMD] activate -> servo %d us (command_id=%s)\n",
                UP_US, commandId);
  xSemaphoreTake(servoMutex, portMAX_DELAY);
  setUp(true);
  activatedAt = millis();
  servoReturnPending = true;
  xSemaphoreGive(servoMutex);
  Serial.printf("[SERVO] PWM set -> %d us (command_id=%s)\n", UP_US, commandId);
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
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  if (!ledcAttach(SERVO_PIN, 50, 14)) {
#else
  if (ledcSetup(SERVO_CHANNEL, 50, 14) == 0) {
#endif
    Serial.printf("[BOOT] servo PWM initialization failed\n");
    return;
  }
#if ESP_ARDUINO_VERSION_MAJOR < 3
  ledcAttachPin(SERVO_PIN, SERVO_CHANNEL);
#endif
  writeServoUs(STOW_US);   // 起動時の位置は分からないので、しまう位置へ直接出す
  up = false;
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
