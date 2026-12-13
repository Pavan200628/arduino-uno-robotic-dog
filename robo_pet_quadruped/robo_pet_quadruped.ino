#include <Servo.h>
#include <EEPROM.h>
#include <math.h>

// 4 SG90 Legs on Arduino Uno (Full 0-180 deg):
// 0: Front-Left (Pin 13), 1: Front-Right (Pin 12), 2: Back-Left (Pin 11), 3: Back-Right (Pin 9)
int rolePins[4] = {13, 12, 11, 9};
Servo servos[4];

// Calibration stored in EEPROM
const uint8_t EEPROM_MAGIC = 0xA9;
int8_t trimOffset[4] = {0, 0, 0, 0};
int8_t legDir[4]     = {1, -1, 1, -1};

// Full-range SG90 motion parameters
float gaitSpeed = 0.22;
float gaitAmp   = 65.0;

enum Mode {
  MODE_LIVE_PET,   // Default: Always-alive natural breathing + micro-movements
  MODE_STOP,       // Frozen at 90° center (for calibration)
  MODE_FORWARD,
  MODE_BACKWARD,
  MODE_CRAWL_FWD,
  MODE_CRAWL_BACK,
  MODE_GALLOP,
  MODE_LEFT,
  MODE_RIGHT,
  MODE_SIDE_L,
  MODE_SIDE_R,
  MODE_DANCE,
  MODE_WAG,
  MODE_DIG,
  MODE_SLEEP,
  MODE_AUTO,
  MODE_MANUAL_POSE
};

Mode currentMode = MODE_LIVE_PET;
float phase = 0.0;
float currentOff[4] = {0, 0, 0, 0};
float targetOff[4]  = {0, 0, 0, 0};
float smoothAlpha   = 0.25; // Muscle-like smoothing (lower = softer, higher = snappier)

unsigned long lastTick = 0;
unsigned long autoTimer = 0;
unsigned long nextMicroEvent = 0;
unsigned long microEndTime = 0;
int microType = 0;
int autoStep = 0;
String cmdBuf = "";

bool isValidPin(int p) {
  return (p == 13 || p == 12 || p == 11 || p == 9);
}

void attachRoleServos() {
  for (int i = 0; i < 4; i++) {
    if (servos[i].attached()) servos[i].detach();
  }
  for (int i = 0; i < 4; i++) {
    servos[i].attach(rolePins[i], 500, 2500);
  }
}

void saveConfig() {
  EEPROM.update(0, EEPROM_MAGIC);
  for (int i = 0; i < 4; i++) {
    EEPROM.update(1 + i, (uint8_t)trimOffset[i]);
    EEPROM.update(5 + i, (uint8_t)legDir[i]);
    EEPROM.update(9 + i, (uint8_t)rolePins[i]);
  }
}

void loadConfig() {
  if (EEPROM.read(0) == EEPROM_MAGIC) {
    for (int i = 0; i < 4; i++) {
      int8_t t = (int8_t)EEPROM.read(1 + i);
      int8_t d = (int8_t)EEPROM.read(5 + i);
      int p    = (int)EEPROM.read(9 + i);
      trimOffset[i] = constrain(t, -30, 30);
      legDir[i] = (d == -1) ? -1 : 1;
      if (isValidPin(p)) rolePins[i] = p;
    }
  } else {
    saveConfig();
  }
}

void writeLegImmediate(int idx, float offsetDeg) {
  currentOff[idx] = constrain(offsetDeg, -90.0, 90.0);
  targetOff[idx]  = currentOff[idx];
  float angle = 90.0 + (legDir[idx] * currentOff[idx]) + trimOffset[idx];
  servos[idx].write(constrain((int)round(angle), 0, 180));
}

void setTargetOffsets(float f0, float f1, float f2, float f3, float alpha = 0.35) {
  targetOff[0] = constrain(f0, -90.0, 90.0);
  targetOff[1] = constrain(f1, -90.0, 90.0);
  targetOff[2] = constrain(f2, -90.0, 90.0);
  targetOff[3] = constrain(f3, -90.0, 90.0);
  smoothAlpha = alpha;
}

void applySmoothServos() {
  for (int i = 0; i < 4; i++) {
    currentOff[i] += (targetOff[i] - currentOff[i]) * smoothAlpha;
    float angle = 90.0 + (legDir[i] * currentOff[i]) + trimOffset[i];
    servos[i].write(constrain((int)round(angle), 0, 180));
  }
}

void smoothMoveTo(float t0, float t1, float t2, float t3, int steps = 14, int stepMs = 14) {
  float start[4] = {currentOff[0], currentOff[1], currentOff[2], currentOff[3]};
  float goal[4]  = {t0, t1, t2, t3};
  for (int s = 1; s <= steps; s++) {
    float k = (float)s / (float)steps;
    k = k * k * (3.0 - 2.0 * k);
    for (int i = 0; i < 4; i++) {
      writeLegImmediate(i, start[i] + (goal[i] - start[i]) * k);
    }
    delay(stepMs);
  }
}

void standHome() {
  smoothMoveTo(0, 0, 0, 0, 12, 12);
}

void pingPhysicalPin(int pin) {
  if (!isValidPin(pin)) return;
  int roleIdx = -1;
  for (int i = 0; i < 4; i++) {
    if (rolePins[i] == pin) { roleIdx = i; break; }
  }
  if (roleIdx >= 0) {
    Serial.print("Wiggling Pin "); Serial.println(pin);
    for (int k = 0; k < 2; k++) {
      writeLegImmediate(roleIdx, 45);  delay(220);
      writeLegImmediate(roleIdx, -45); delay(220);
    }
    writeLegImmediate(roleIdx, 0);
  }
}

// --- Always-Live Natural Pet Engine (Organic Breathing + Micro-Life) ---
void runLivePet() {
  unsigned long now = millis();
  phase += 0.055;
  if (phase >= TWO_PI) phase -= TWO_PI;

  // Soft chest breathing wave
  float breath = 5.5 * sin(phase);

  // Trigger natural micro-behaviors every 2.5 - 5.5 seconds
  if (now >= nextMicroEvent) {
    microType = random(1, 6);
    microEndTime = now + random(900, 1800);
    nextMicroEvent = now + random(2800, 5800);
  }

  if (now < microEndTime) {
    float m = sin(phase * 3.0);
    switch (microType) {
      case 1: // Curious weight tilt left/right
        setTargetOffsets(18 + breath, -18 + breath, 18 - breath, -18 - breath, 0.14);
        break;
      case 2: // Playful front-right paw tap
        setTargetOffsets(breath, 28 + 16 * m, -12, -12, 0.22);
        break;
      case 3: // Happy mini-wag
        setTargetOffsets(8 * m, -8 * m, 26 * m, -26 * m, 0.25);
        break;
      case 4: // Gentle sniff forward lean
        setTargetOffsets(-14 + breath, -14 + breath, 16 - breath, 16 - breath, 0.14);
        break;
      case 5: // Front-left paw shift
        setTargetOffsets(26 + 14 * m, breath, -10, -10, 0.22);
        break;
    }
  } else {
    // Calm living breathing stance
    setTargetOffsets(breath, breath, -breath, -breath, 0.12);
  }
}

float tractionWave(float p) {
  return sin(p) + 0.35 * sin(2.0 * p);
}

void runTrot(int dir) {
  phase += gaitSpeed * dir;
  if (phase >= TWO_PI) phase -= TWO_PI;
  if (phase < 0) phase += TWO_PI;
  float a = gaitAmp * 0.78;
  setTargetOffsets(
    a * tractionWave(phase),
    a * tractionWave(phase + PI),
    a * tractionWave(phase + PI),
    a * tractionWave(phase),
    0.55
  );
}

float crawlLegCurve(float p) {
  while (p >= TWO_PI) p -= TWO_PI;
  while (p < 0) p += TWO_PI;
  float quarter = HALF_PI;
  if (p < quarter) {
    float u = p / quarter;
    return -gaitAmp + (2.0 * gaitAmp) * (u * u * (3.0 - 2.0 * u));
  } else {
    float u = (p - quarter) / (TWO_PI - quarter);
    return gaitAmp - (2.0 * gaitAmp) * u;
  }
}

void runCrawl(int dir) {
  phase += (gaitSpeed * 0.85) * dir;
  if (phase >= TWO_PI) phase -= TWO_PI;
  if (phase < 0) phase += TWO_PI;
  setTargetOffsets(
    crawlLegCurve(phase),
    crawlLegCurve(phase + PI),
    crawlLegCurve(phase + 3.0 * HALF_PI),
    crawlLegCurve(phase + HALF_PI),
    0.50
  );
}

void runGallop() {
  phase += gaitSpeed * 1.2;
  if (phase >= TWO_PI) phase -= TWO_PI;
  float front = gaitAmp * 0.85 * sin(phase);
  float back  = gaitAmp * 0.85 * sin(phase + 1.2);
  setTargetOffsets(front, front, back, back, 0.60);
}

void runTankTurn(int dir) {
  phase += gaitSpeed * 1.1;
  if (phase >= TWO_PI) phase -= TWO_PI;
  float a = gaitAmp;
  float l = a * sin(phase) * dir;
  float r = -a * sin(phase + 0.55) * dir;
  setTargetOffsets(l, r, l, r, 0.55);
}

void runSideShuffle(int dir) {
  phase += gaitSpeed * 1.15;
  if (phase >= TWO_PI) phase -= TWO_PI;
  float a = gaitAmp * 0.9;
  float f = a * sin(phase) * dir;
  float b = -a * sin(phase) * dir;
  setTargetOffsets(f, -f, b, -b, 0.55);
}

void runDance() {
  phase += gaitSpeed * 1.35;
  if (phase >= TWO_PI) phase -= TWO_PI;
  float s = min(75.0f, gaitAmp * 1.1f) * sin(phase);
  setTargetOffsets(s, -s, -s, s, 0.55);
}

void runWag() {
  phase += gaitSpeed * 1.6;
  if (phase >= TWO_PI) phase -= TWO_PI;
  setTargetOffsets(15.0 * sin(phase), -15.0 * sin(phase), 55.0 * sin(phase + PI), -55.0 * sin(phase + PI), 0.60);
}

void runDig() {
  phase += gaitSpeed * 1.8;
  if (phase >= TWO_PI) phase -= TWO_PI;
  setTargetOffsets(25.0 + 45.0 * sin(phase), 25.0 + 45.0 * sin(phase + PI), -55, -55, 0.65);
}

void runSleepBreath() {
  phase += 0.05;
  if (phase >= TWO_PI) phase -= TWO_PI;
  float breath = 8.0 * sin(phase);
  setTargetOffsets(-72 + breath, -72 + breath, -72 - breath, -72 - breath, 0.15);
}

// --- Expressive Pet Actions ---
void actionSit()       { smoothMoveTo(35, 35, -70, -70, 14, 14); }
void actionLie()       { smoothMoveTo(-75, -75, -75, -75, 14, 14); }
void actionPlayBow()   { smoothMoveTo(-68, -68, 45, 45, 12, 14); }
void actionBeg()       { smoothMoveTo(75, 75, -72, -72, 14, 14); }
void actionHighFive()  { smoothMoveTo(25, 88, -65, -65, 8, 11); delay(450); standHome(); }

void actionHandshake() {
  // Real puppy handshake: sit back on hind legs, plant FL, offer FR paw forward & gently shake
  smoothMoveTo(15, 20, -65, -65, 14, 15);
  smoothMoveTo(15, 62, -65, -65, 12, 15);
  delay(220); // Offer paw
  for (int i = 0; i < 3; i++) {
    smoothMoveTo(15, 72, -65, -65, 8, 16);
    smoothMoveTo(15, 44, -65, -65, 8, 16);
  }
  delay(200);
  standHome();
}

void actionWaveHello() {
  smoothMoveTo(25, 80, -60, -60, 12, 14);
  for (int i = 0; i < 3; i++) {
    smoothMoveTo(25, 40, -60, -60, 6, 12);
    smoothMoveTo(25, 85, -60, -60, 6, 12);
  }
  standHome();
}

void actionStretch() {
  smoothMoveTo(75, 75, -55, -55, 15, 14); delay(350);
  smoothMoveTo(-55, -55, 75, 75, 15, 14); delay(350);
  standHome();
}

void actionHop() {
  for (int i = 0; i < 3; i++) {
    smoothMoveTo(-65, -65, -65, -65, 6, 10);
    smoothMoveTo(60, 60, 60, 60, 6, 10);
  }
  standHome();
}

void actionWetShake() {
  for (int i = 0; i < 5; i++) {
    setTargetOffsets(-45, 45, 45, -45, 0.9); applySmoothServos(); delay(65);
    setTargetOffsets(45, -45, -45, 45, 0.9); applySmoothServos(); delay(65);
  }
  standHome();
}

void actionShy() {
  smoothMoveTo(-60, -60, -60, -60, 10, 14);
  for (int i = 0; i < 3; i++) {
    smoothMoveTo(-68, -50, -68, -50, 4, 15);
    smoothMoveTo(-50, -68, -50, -68, 4, 15);
  }
  smoothMoveTo(-60, -60, -60, -60, 8, 12);
}

void actionCuriousTilt() {
  smoothMoveTo(22, -22, 22, -22, 12, 14); delay(450);
  smoothMoveTo(-22, 22, -22, 22, 12, 14); delay(450);
  standHome();
}

void actionSadLow() {
  smoothMoveTo(-65, -65, -75, -75, 20, 18);
}

void actionStartle() {
  smoothMoveTo(50, 50, -50, -50, 4, 15);
  smoothMoveTo(-55, -55, -55, -55, 8, 12);
  delay(250);
  standHome();
}

void actionComboTrick() {
  actionSit(); delay(220);
  actionHandshake(); delay(120);
  actionHighFive(); delay(120);
  actionPlayBow(); delay(280);
  standHome();
}

void actionSpin360() {
  unsigned long endT = millis() + 1800;
  while (millis() < endT) {
    runTankTurn(1);
    applySmoothServos();
    delay(18);
  }
  standHome();
}

void testAllLegs() {
  standHome();
  delay(200);
  const char* names[4] = {"FL", "FR", "BL", "BR"};
  for (int i = 0; i < 4; i++) {
    Serial.print("Full 0-180 Test "); Serial.print(names[i]);
    Serial.print(" on Pin "); Serial.println(rolePins[i]);
    writeLegImmediate(i, 90);  delay(380);
    writeLegImmediate(i, -90); delay(380);
    writeLegImmediate(i, 0);   delay(220);
  }
  Serial.println("TEST COMPLETE");
}

void printConfig() {
  Serial.print("CFG:PINS=");
  for (int i = 0; i < 4; i++) { Serial.print(rolePins[i]); if (i < 3) Serial.print(","); }
  Serial.print(";TRIM=");
  for (int i = 0; i < 4; i++) { Serial.print(trimOffset[i]); if (i < 3) Serial.print(","); }
  Serial.print(";DIR=");
  for (int i = 0; i < 4; i++) { Serial.print(legDir[i]); if (i < 3) Serial.print(","); }
  Serial.print(";SPD="); Serial.print((int)round(gaitSpeed / 0.025));
  Serial.print(";AMP="); Serial.println((int)round(gaitAmp));
}

void handleCommand(String c) {
  c.trim();
  c.toUpperCase();
  if (c.length() == 0) return;

  if (c == "F")        { currentMode = MODE_FORWARD;    Serial.println("Fast Trot Forward"); }
  else if (c == "B")   { currentMode = MODE_BACKWARD;   Serial.println("Fast Trot Backward"); }
  else if (c == "CR")  { currentMode = MODE_CRAWL_FWD;  Serial.println("4-Beat Crawl Forward"); }
  else if (c == "CB")  { currentMode = MODE_CRAWL_BACK; Serial.println("4-Beat Crawl Backward"); }
  else if (c == "GA")  { currentMode = MODE_GALLOP;     Serial.println("Gallop Bound"); }
  else if (c == "L")   { currentMode = MODE_LEFT;       Serial.println("Turn Left"); }
  else if (c == "R")   { currentMode = MODE_RIGHT;      Serial.println("Turn Right"); }
  else if (c == "SL")  { currentMode = MODE_SIDE_L;     Serial.println("Side Shuffle Left"); }
  else if (c == "SR")  { currentMode = MODE_SIDE_R;     Serial.println("Side Shuffle Right"); }
  else if (c == "D")   { currentMode = MODE_DANCE;      Serial.println("Happy Dance"); }
  else if (c == "SW")  { currentMode = MODE_WAG;        Serial.println("Happy Wag"); }
  else if (c == "DIG") { currentMode = MODE_DIG;        Serial.println("Digging Paws"); }
  else if (c == "Z")   { currentMode = MODE_SLEEP;      Serial.println("Sleeping"); }
  else if (c == "IDL" || c == "LIVE") { currentMode = MODE_LIVE_PET; Serial.println("Always-Live Natural Pet ON"); }
  else if (c == "A")   { currentMode = MODE_AUTO; autoTimer = millis(); Serial.println("Auto Living Pet ON"); }
  else if (c == "S")   { currentMode = MODE_STOP; standHome(); Serial.println("Hold 90° Center"); }
  else if (c == "SIT") { actionSit();       currentMode = MODE_STOP; Serial.println("Sitting"); }
  else if (c == "LIE") { actionLie();       currentMode = MODE_STOP; Serial.println("Lying Down"); }
  else if (c == "BOW") { actionPlayBow();   currentMode = MODE_LIVE_PET; Serial.println("Play Bow"); }
  else if (c == "BEG") { actionBeg();       currentMode = MODE_LIVE_PET; Serial.println("Begging Tall"); }
  else if (c == "HS")  { actionHandshake(); currentMode = MODE_LIVE_PET; Serial.println("Handshake"); }
  else if (c == "HI5") { actionHighFive();  currentMode = MODE_LIVE_PET; Serial.println("High Five!"); }
  else if (c == "H")   { actionWaveHello(); currentMode = MODE_LIVE_PET; Serial.println("Wave Hello"); }
  else if (c == "ST")  { actionStretch();   currentMode = MODE_LIVE_PET; Serial.println("Full Stretch"); }
  else if (c == "JU")  { actionHop();       currentMode = MODE_LIVE_PET; Serial.println("Excited Hop"); }
  else if (c == "WK")  { actionWetShake();  currentMode = MODE_LIVE_PET; Serial.println("Wet-Dog Shake"); }
  else if (c == "SP")  { actionSpin360();   currentMode = MODE_LIVE_PET; Serial.println("Spin 360!"); }
  else if (c == "SH")  { actionShy();       currentMode = MODE_STOP;     Serial.println("Shy / Scared"); }
  else if (c == "CUR") { actionCuriousTilt(); currentMode = MODE_LIVE_PET; Serial.println("Curious Tilt"); }
  else if (c == "SAD") { actionSadLow();    currentMode = MODE_STOP;     Serial.println("Sad Crouch"); }
  else if (c == "STR") { actionStartle();   currentMode = MODE_LIVE_PET; Serial.println("Startled!"); }
  else if (c == "TRK") { actionComboTrick();currentMode = MODE_LIVE_PET; Serial.println("Combo Trick Complete!"); }
  else if (c == "T")   { currentMode = MODE_STOP; testAllLegs(); }
  else if (c == "GETCFG") { printConfig(); }
  else if (c.startsWith("PING:")) {
    currentMode = MODE_STOP;
    pingPhysicalPin(c.substring(5).toInt());
  } else if (c.startsWith("PINMAP:")) {
    int vals[4] = {0, 0, 0, 0}, idx = 0;
    String rest = c.substring(7);
    while (idx < 4) {
      int comma = rest.indexOf(',');
      if (comma == -1) { vals[idx++] = rest.toInt(); break; }
      vals[idx++] = rest.substring(0, comma).toInt();
      rest = rest.substring(comma + 1);
    }
    if (idx == 4 && isValidPin(vals[0]) && isValidPin(vals[1]) && isValidPin(vals[2]) && isValidPin(vals[3])) {
      for (int i = 0; i < 4; i++) rolePins[i] = vals[i];
      saveConfig();
      attachRoleServos();
      standHome();
      printConfig();
    }
  } else if (c.startsWith("SPEED:")) {
    int v = constrain(c.substring(6).toInt(), 1, 16);
    gaitSpeed = v * 0.025;
  } else if (c.startsWith("AMP:")) {
    int v = constrain(c.substring(4).toInt(), 15, 85);
    gaitAmp = (float)v;
  } else if (c.startsWith("TRIM:")) {
    int comma = c.indexOf(',', 5);
    if (comma > 5) {
      int idx = c.substring(5, comma).toInt();
      int val = constrain(c.substring(comma + 1).toInt(), -30, 30);
      if (idx >= 0 && idx < 4) {
        trimOffset[idx] = (int8_t)val;
        saveConfig();
        writeLegImmediate(idx, currentOff[idx]);
        printConfig();
      }
    }
  } else if (c.startsWith("DIR:")) {
    int comma = c.indexOf(',', 4);
    if (comma > 4) {
      int idx = c.substring(4, comma).toInt();
      int val = (c.substring(comma + 1).toInt() < 0) ? -1 : 1;
      if (idx >= 0 && idx < 4) {
        legDir[idx] = (int8_t)val;
        saveConfig();
        writeLegImmediate(idx, currentOff[idx]);
        printConfig();
      }
    }
  } else if (c.startsWith("POSE:")) {
    int vals[4] = {0, 0, 0, 0}, idx = 0;
    String rest = c.substring(5);
    while (idx < 4) {
      int comma = rest.indexOf(',');
      if (comma == -1) { vals[idx++] = rest.toInt(); break; }
      vals[idx++] = rest.substring(0, comma).toInt();
      rest = rest.substring(comma + 1);
    }
    if (idx == 4) {
      currentMode = MODE_MANUAL_POSE;
      setTargetOffsets(vals[0], vals[1], vals[2], vals[3], 0.85);
    }
  } else {
    Serial.println("Unknown cmd: " + c);
  }
}

void setup() {
  Serial.begin(115200);
  randomSeed(analogRead(A0));
  loadConfig();
  attachRoleServos();
  standHome();
  nextMicroEvent = millis() + 2000;
  currentMode = MODE_LIVE_PET; // Always naturally alive on boot!
  Serial.println("ALWAYS-LIVE NATURAL ROBO PET READY");
  printConfig();
}

void loop() {
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      handleCommand(cmdBuf);
      cmdBuf = "";
    } else {
      cmdBuf += ch;
    }
  }

  if (millis() - lastTick < 20) return;
  lastTick = millis();

  switch (currentMode) {
    case MODE_LIVE_PET:   runLivePet(); break;
    case MODE_FORWARD:    runTrot(1); break;
    case MODE_BACKWARD:   runTrot(-1); break;
    case MODE_CRAWL_FWD:  runCrawl(1); break;
    case MODE_CRAWL_BACK: runCrawl(-1); break;
    case MODE_GALLOP:     runGallop(); break;
    case MODE_LEFT:       runTankTurn(-1); break;
    case MODE_RIGHT:      runTankTurn(1); break;
    case MODE_SIDE_L:     runSideShuffle(-1); break;
    case MODE_SIDE_R:     runSideShuffle(1); break;
    case MODE_DANCE:      runDance(); break;
    case MODE_WAG:        runWag(); break;
    case MODE_DIG:        runDig(); break;
    case MODE_SLEEP:      runSleepBreath(); break;
    case MODE_AUTO:
      if (millis() - autoTimer > 2800) {
        autoTimer = millis();
        autoStep = (autoStep + 1) % 6;
      }
      if (autoStep == 0) runCrawl(1);
      else if (autoStep == 1) runWag();
      else if (autoStep == 2) runTankTurn(-1);
      else if (autoStep == 3) runDance();
      else if (autoStep == 4) runGallop();
      else runLivePet();
      break;
    case MODE_MANUAL_POSE:
      applySmoothServos();
      return;
    case MODE_STOP:
    default:
      return;
  }

  applySmoothServos();
}
