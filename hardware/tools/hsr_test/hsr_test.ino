// P2HACKS 2026 HSR-5498SG 試験スケッチ（机の上で動かす・「しまう」「立てる」の位置を決める）
// ESP32-DevKitC V4（WROOM-32E）でも ESP32-S3 でも動く。追加ライブラリ不要。
//
// 配線
//   サーボのコネクタ: 真ん中＝＋（電池の＋）、灰色の線＝信号（GPIO 13）、残りの端＝−（電池の−）
//   電池: 新品アルカリ単 3×4（約 6.2V）。サーボの＋と−へ直接つなぐ
//   ESP32 の GND と電池の − を 1 か所でつなぐ
//   GPIO 14 → ボタン → GND（任意。押すたびに「しまう／立てる」を切り替え）
//
// 起動した直後はサーボに信号を出さない（勝手に動かない）。最初に c か pNNNN を送る。
//
// シリアルモニタ（115200bps、改行あり）
//   c        … 真ん中（1500µs）へ
//   pNNNN    … パルス幅 µs へ（例: p1100）。800〜2200 の外は止める
//   s / u    … しまう位置 / 立てる位置へ（ゆっくり）
//   S / U    … 今の位置を「しまう位置」/「立てる位置」として覚える
//   tNNN     … 動く時間 ms（例: t800。HSR は 180°に最低 0.66 秒かかる）
//   o        … 信号を止める（サーボの力が抜ける）
//   ?        … 今の設定を表示
//
// 決まった STOW_US / UP_US は、チームのファーム（hardware/src/main.cpp）の STOW_US / UP_US に移す。
// Arduino IDE 用（Arduino-ESP32 コア 3.x）。PlatformIO のビルドには含まれない。

#include <Arduino.h>

const int SERVO_PIN = 13;
const int BUTTON_PIN = 14;
const int PWM_FREQ = 50, PWM_BITS = 14;
const int LIMIT_LO = 400, LIMIT_HI = 2200;   // 端の止めに押し付けないための上限・下限（800〜2200 は机上試験で確認済み。400〜800 は機構に付けて立てる角度を探すため広げた・未確認）

int STOW_US = 2100;    // しまう位置（「！」が真下）
int UP_US = 500;       // 立てる位置（機構に付けた状態で決めた値。「！」が真上）
int moveMs = 900;
float currentUs = 1500;
bool pwmOn = false;
bool raised = false;

void writeUs(float us) {
  us = constrain(us, LIMIT_LO, LIMIT_HI);
  ledcWrite(SERVO_PIN, (uint32_t)(us * ((1 << PWM_BITS) - 1) / 20000.0f));
  currentUs = us;
  pwmOn = true;
}

void moveTo(int target) {
  target = constrain(target, LIMIT_LO, LIMIT_HI);
  if (!pwmOn) { writeUs(target); Serial.printf("-> %d us（信号開始）\n", target); return; }
  float start = currentUs;
  uint32_t t0 = millis();
  while (true) {
    float k = (millis() - t0) / (float)moveMs;
    if (k >= 1) break;
    float s = k * k * (3 - 2 * k);                 // 動き始めと止まる時をゆっくり
    writeUs(start + (target - start) * s);
    delay(10);
  }
  writeUs(target);
  Serial.printf("-> %d us\n", target);
}

void stopPwm() { ledcWrite(SERVO_PIN, 0); pwmOn = false; Serial.println("信号を止めた（力が抜ける）"); }

void show() {
  Serial.printf("今 %.0f us / しまう STOW_US=%d / 立てる UP_US=%d / 動く時間 %d ms / 信号 %s\n",
                currentUs, STOW_US, UP_US, moveMs, pwmOn ? "ON" : "OFF");
}

void setup() {
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  ledcAttach(SERVO_PIN, PWM_FREQ, PWM_BITS);
  ledcWrite(SERVO_PIN, 0);                         // 起動直後は信号なし
  delay(300);
  Serial.println("\nHSR-5498SG 試験。c で真ん中へ。? で設定表示。");
  show();
}

void loop() {
  static int lastBtn = HIGH;
  static uint32_t lastChange = 0;
  int b = digitalRead(BUTTON_PIN);
  if (b != lastBtn && millis() - lastChange > 30) {
    lastChange = millis();
    lastBtn = b;
    if (b == LOW) { raised = !raised; moveTo(raised ? UP_US : STOW_US); }
  }

  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s.length() == 0) return;
  char c = s[0];
  if (c == 'c') moveTo(1500);
  else if (c == 'p') moveTo(s.substring(1).toInt());
  else if (c == 's') { moveTo(STOW_US); raised = false; }
  else if (c == 'u') { moveTo(UP_US); raised = true; }
  else if (c == 'S') { STOW_US = (int)currentUs; Serial.printf("STOW_US=%d\n", STOW_US); }
  else if (c == 'U') { UP_US = (int)currentUs; Serial.printf("UP_US=%d\n", UP_US); }
  else if (c == 't') { moveMs = max(100L, s.substring(1).toInt()); Serial.printf("動く時間 %d ms\n", moveMs); }
  else if (c == 'o') stopPwm();
  else if (c == '?') show();
  else Serial.println("c / pNNNN / s / u / S / U / tNNN / o / ?");
}
