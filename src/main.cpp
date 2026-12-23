// Firmware THU DIEN robot XYZ: bao trang thai moi ngo vao qua USB (JSON moi dong)
// va chay thu dong co theo lenh tu giao dien. Giao thuc: xem AGENTS.md.
//
// An toan:
//  - Dong co chi chay sau lenh "ARM 1" va khi nut DUNG khong nhan (dut day = nhan).
//  - Mat lenh tu may tinh qua 1,5 s -> tu khoa.
//  - Truc buoc dung ngay khi mot cong tac cua truc do vua cham.
//  - Banh xe: PWM toi da PWM_BANH_MAX %, khong co lenh moi trong 0,5 s thi dung.
#include <Arduino.h>
#include <Servo.h>
#include "chan.h"

#define FW "thu-1.0"

// ====================================================== ngo vao so (chong rung)
struct Ngo {
  uint32_t pin;
  uint8_t mucBat;          // muc dien khi "dang nhan / dang cham"
  volatile bool bat;       // trang thai da chong rung
  bool tho;
  uint32_t tDoi;
  uint32_t dem;            // so lan chuyen tu nha sang nhan
};

enum { ZD, ZT, YS, YT, CHAY, DUNG, VEGOC, CB, SO_NGO };
static Ngo ngo[SO_NGO] = {
  {PIN_CT_Z_DUOI, HIGH}, {PIN_CT_Z_TREN, HIGH}, {PIN_CT_Y_SAU, HIGH}, {PIN_CT_Y_TRUOC, HIGH},
  {PIN_NUT_CHAY, LOW}, {PIN_NUT_DUNG, HIGH}, {PIN_NUT_VEGOC, LOW}, {PIN_CAM_BIEN, LOW},
};

static inline bool docTho(int i) { return digitalRead(ngo[i].pin) == ngo[i].mucBat; }

static bool quetNgo() {
  bool doi = false;
  uint32_t now = millis();
  for (int i = 0; i < SO_NGO; i++) {
    Ngo &n = ngo[i];
    bool v = docTho(i);
    if (v != n.tho) { n.tho = v; n.tDoi = now; }
    if (v != n.bat && now - n.tDoi >= 8) {
      n.bat = v;
      if (v) n.dem++;
      doi = true;
    }
  }
  return doi;
}

// ====================================================== thong bao gui len giao dien
static volatile uint32_t maTin = 0;
static const char *volatile tin = "";
static void bao(const char *s) { tin = s; maTin++; }

// ====================================================== dong co buoc
// Trong ngat: "cham" khi doc 3 lan lien tiep; chi coi la da nha sau 30 ms (bo qua nay tiep diem).
struct CongTac {
  uint8_t soCham, soNha;
  bool dangCham;
  void datLai(bool cham) { soCham = cham ? 3 : 0; soNha = cham ? 0 : 30; dangCham = cham; }
  bool vuaCham(bool tho) {
    if (tho) { soNha = 0; if (soCham < 3) soCham++; }
    else     { soCham = 0; if (soNha < 30) soNha++; }
    if (soCham >= 3 && !dangCham) { dangCham = true; return true; }
    if (soNha >= 30) dangCham = false;
    return false;
  }
};

struct Truc {
  uint32_t pinStep, pinDir;
  bool daoChieu;
  int ctAm, ctDuong;            // cong tac o dau "-" va dau "+"
  volatile int32_t conLai;      // so buoc con phai di
  volatile int8_t huong;        // +1 / -1
  volatile int32_t viTri;       // buoc, tinh tu luc bat mach
  volatile int32_t buocKhiCham; // so buoc da di trong luc mot cong tac cua truc dang cham
  CongTac am, duong;            // theo doi "vua cham" trong luc chay
};

static Truc trucZ = {PIN_Z_STEP, PIN_Z_DIR, Z_DAO_CHIEU, ZD, ZT};
static Truc trucY = {PIN_Y_STEP, PIN_Y_DIR, Y_DAO_CHIEU, YS, YT};
static const int32_t BUOC_KHI_CHAM_MAX = (int32_t)(MM_KHI_CHAM * BUOC_MOI_MM);

static volatile bool duocPhep = false;
static volatile uint32_t tLenhCuoi = 0;
static volatile uint32_t tBanh[2] = {0, 0};
static volatile int8_t pwmBanh[2] = {0, 0};

static HardwareTimer *pwm;
static HardwareTimer *nhip;

static void datPwm(int banh, int phanTram) {   // banh: 0 trai, 1 phai
  bool dao = banh == 0 ? TRAI_DAO_CHIEU : PHAI_DAO_CHIEU;
  int v = dao ? -phanTram : phanTram;
  uint32_t ch = banh == 0 ? 1 : 3;
  pwm->setCaptureCompare(ch, v > 0 ? v : 0, PERCENT_COMPARE_FORMAT);
  pwm->setCaptureCompare(ch + 1, v < 0 ? -v : 0, PERCENT_COMPARE_FORMAT);
  pwmBanh[banh] = phanTram;
}

static void dungServo();   // giu nguyen goc hien tai

static void khoaHet(const char *lyDo) {
  bool dangChay = duocPhep;
  duocPhep = false;
  trucZ.conLai = 0;
  trucY.conLai = 0;
  datPwm(0, 0);
  datPwm(1, 0);
  dungServo();
  if (dangChay) bao(lyDo);
}

// Goi trong ngat 1000 lan/giay
static void buocTruc(Truc &t) {
  if (t.conLai <= 0) return;
  bool am = t.am.vuaCham(docTho(t.ctAm));
  bool duong = t.duong.vuaCham(docTho(t.ctDuong));
  if (am || duong) {                     // cong tac vua cham: dung ngay
    t.conLai = 0;
    bao("DUNG_DO_CONG_TAC");
  }
}

static void phatBuoc(Truc &t) {
  if (t.conLai <= 0) return;
  if (docTho(t.ctAm) || docTho(t.ctDuong)) {
    if (t.buocKhiCham >= BUOC_KHI_CHAM_MAX) {
      t.conLai = 0;
      bao("CONG_TAC_KHONG_NHA");
      return;
    }
    t.buocKhiCham++;
  } else {
    t.buocKhiCham = 0;
  }
  digitalWrite(t.pinStep, HIGH);
  delayMicroseconds(2);
  digitalWrite(t.pinStep, LOW);
  t.viTri += t.huong;
  t.conLai--;
}

static void ngatNhip() {
  static uint16_t tichLuy = 0;
  uint32_t now = millis();
  if (duocPhep) {
    static uint8_t dungLienTiep = 0;
    dungLienTiep = docTho(DUNG) ? dungLienTiep + 1 : 0;
    if (dungLienTiep >= 5) { khoaHet("NUT_DUNG"); dungLienTiep = 0; }
    else if (now - tLenhCuoi > 1500) khoaHet("MAT_KET_NOI");
  }
  for (int i = 0; i < 2; i++)
    if (pwmBanh[i] != 0 && now - tBanh[i] > 500) datPwm(i, 0);
  buocTruc(trucZ);
  buocTruc(trucY);
  tichLuy += TOC_DO_BUOC;
  if (tichLuy >= 1000) {
    tichLuy -= 1000;
    phatBuoc(trucZ);
    phatBuoc(trucY);
  }
}

static void chayTruc(Truc &t, float mm) {
  if (mm == 0) { t.conLai = 0; return; }        // dung rieng truc nay
  if (!duocPhep) { bao("CHUA_CHO_PHEP"); return; }
  mm = constrain(mm, -MM_MOI_LENH, MM_MOI_LENH);
  if (mm < 0 && ngo[t.ctAm].bat) { bao("DANG_CHAM_CONG_TAC"); return; }
  if (mm > 0 && ngo[t.ctDuong].bat) { bao("DANG_CHAM_CONG_TAC"); return; }
  noInterrupts();
  if (t.conLai <= 0) {            // dang dung: ghi lai trang thai cong tac luc bat dau
    t.am.datLai(docTho(t.ctAm));
    t.duong.datLai(docTho(t.ctDuong));
  }
  t.huong = mm > 0 ? 1 : -1;
  digitalWrite(t.pinDir, ((mm > 0) != t.daoChieu) ? HIGH : LOW);
  t.conLai = (int32_t)(fabsf(mm) * BUOC_MOI_MM);
  interrupts();
}

// ====================================================== servo
static Servo servo;
static float gocHienTai = -1, gocDich = -1;

static void dungServo() { gocDich = gocHienTai; }

static void datServo(float goc) {
  goc = constrain(goc, 0.0f, 180.0f);
  gocDich = goc;
  if (!servo.attached()) {
    gocHienTai = goc;
    servo.attach(PIN_SERVO, SERVO_US_MIN, SERVO_US_MAX);
    servo.writeMicroseconds(SERVO_US_MIN + (int)((SERVO_US_MAX - SERVO_US_MIN) * goc / 180.0f));
  }
}

static void capNhatServo() {
  static uint32_t t = 0;
  if (!servo.attached() || millis() - t < 20) return;
  t = millis();
  if (gocHienTai == gocDich) return;
  gocHienTai += constrain(gocDich - gocHienTai, -2.0f, 2.0f);   // 100 do/giay
  servo.writeMicroseconds(SERVO_US_MIN + (int)((SERVO_US_MAX - SERVO_US_MIN) * gocHienTai / 180.0f));
}

// ====================================================== encoder (bo dem phan cung)
static TIM_HandleTypeDef encT, encP;

static void khoiTaoEncoder(TIM_HandleTypeDef &h, TIM_TypeDef *tim, uint16_t chan, uint8_t af) {
  GPIO_InitTypeDef g = {};
  g.Pin = chan;
  g.Mode = GPIO_MODE_AF_PP;
  g.Pull = GPIO_PULLUP;
  g.Speed = GPIO_SPEED_FREQ_LOW;
  g.Alternate = af;
  HAL_GPIO_Init(GPIOA, &g);
  h.Instance = tim;
  h.Init.Prescaler = 0;
  h.Init.CounterMode = TIM_COUNTERMODE_UP;
  h.Init.Period = 0xFFFF;
  h.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  TIM_Encoder_InitTypeDef e = {};
  e.EncoderMode = TIM_ENCODERMODE_TI12;
  e.IC1Polarity = TIM_ICPOLARITY_RISING;
  e.IC1Selection = TIM_ICSELECTION_DIRECTTI;
  e.IC1Prescaler = TIM_ICPSC_DIV1;
  e.IC1Filter = 6;
  e.IC2Polarity = TIM_ICPOLARITY_RISING;
  e.IC2Selection = TIM_ICSELECTION_DIRECTTI;
  e.IC2Prescaler = TIM_ICPSC_DIV1;
  e.IC2Filter = 6;
  HAL_TIM_Encoder_Init(&h, &e);
  HAL_TIM_Encoder_Start(&h, TIM_CHANNEL_ALL);
}

static int32_t demT = 0, demP = 0;

static void docEncoder() {
  static uint16_t truocT = 0, truocP = 0;
  uint16_t t = __HAL_TIM_GET_COUNTER(&encT);
  uint16_t p = __HAL_TIM_GET_COUNTER(&encP);
  demT += (int16_t)(t - truocT);
  demP += (int16_t)(p - truocP);
  truocT = t;
  truocP = p;
}

// ====================================================== lenh tu may tinh
static void xuLyLenh(char *s) {
  tLenhCuoi = millis();
  if (!strcmp(s, "P")) return;                       // giu ket noi
  if (!strcmp(s, "X")) { khoaHet("DA_DUNG"); return; }
  if (!strcmp(s, "ARM 0")) { khoaHet("DA_KHOA"); return; }
  if (!strcmp(s, "ARM 1")) {
    if (ngo[DUNG].bat) { bao("NUT_DUNG"); return; }
    trucZ.buocKhiCham = 0;
    trucY.buocKhiCham = 0;
    duocPhep = true;
    bao("DA_CHO_PHEP");
    return;
  }
  if (!strcmp(s, "RESET")) {
    demT = demP = 0;
    trucZ.viTri = trucY.viTri = 0;
    for (int i = 0; i < SO_NGO; i++) ngo[i].dem = 0;
    return;
  }
  if (!strncmp(s, "J Z ", 4)) { chayTruc(trucZ, atof(s + 4)); return; }
  if (!strncmp(s, "J Y ", 4)) { chayTruc(trucY, atof(s + 4)); return; }
  if (!strcmp(s, "S OFF")) { servo.detach(); gocHienTai = gocDich = -1; return; }
  if (!strncmp(s, "S ", 2)) {
    if (!duocPhep) { bao("CHUA_CHO_PHEP"); return; }
    datServo(atof(s + 2));
    return;
  }
  if (!strncmp(s, "B L ", 4) || !strncmp(s, "B R ", 4)) {
    int banh = s[2] == 'L' ? 0 : 1;
    int v = constrain(atoi(s + 4), -PWM_BANH_MAX, PWM_BANH_MAX);
    if (!duocPhep && v != 0) { bao("CHUA_CHO_PHEP"); return; }
    tBanh[banh] = millis();
    datPwm(banh, v);
    return;
  }
  bao("LENH_LA");
}

static void docLenh() {
  static char dong[32];
  static uint8_t n = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (n) { dong[n] = 0; xuLyLenh(dong); n = 0; }
    } else if (n < sizeof(dong) - 1) {
      dong[n++] = c;
    } else {
      n = 0;
    }
  }
}

static void guiTrangThai() {
  char b[420];
  int n = snprintf(b, sizeof(b),
    "{\"fw\":\"" FW "\",\"t\":%lu,"
    "\"in\":[%d,%d,%d,%d,%d,%d,%d,%d],"
    "\"cnt\":[%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu],"
    "\"el\":%ld,\"er\":%ld,\"z\":%ld,\"y\":%ld,\"sv\":%d,\"bl\":%d,\"br\":%d,"
    "\"arm\":%d,\"mid\":%lu,\"msg\":\"%s\"}\n",
    millis(),
    ngo[0].bat, ngo[1].bat, ngo[2].bat, ngo[3].bat, ngo[4].bat, ngo[5].bat, ngo[6].bat, ngo[7].bat,
    ngo[0].dem, ngo[1].dem, ngo[2].dem, ngo[3].dem, ngo[4].dem, ngo[5].dem, ngo[6].dem, ngo[7].dem,
    demT, demP,
    // vi tri theo 0,1 mm
    (long)(trucZ.viTri * 10 / BUOC_MOI_MM), (long)(trucY.viTri * 10 / BUOC_MOI_MM),
    servo.attached() ? (int)gocHienTai : -1, pwmBanh[0], pwmBanh[1],
    duocPhep ? 1 : 0, maTin, tin);
  // bo dem day (may tinh khong doc) thi bo qua, khong duoc doi: tranh treo vong lap
  if (n > 0 && n < (int)sizeof(b) && Serial.availableForWrite() >= n) Serial.write((const uint8_t *)b, n);
}

// ====================================================== khoi dong
void setup() {
  // ngo ra ve muc an toan truoc tien
  const uint32_t ra[] = {PIN_Z_STEP, PIN_Z_DIR, PIN_Y_STEP, PIN_Y_DIR, PIN_L_IN1, PIN_L_IN2, PIN_R_IN1, PIN_R_IN2};
  for (uint32_t p : ra) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  pinMode(PIN_LED, OUTPUT);
  for (int i = 0; i < SO_NGO; i++) pinMode(ngo[i].pin, INPUT_PULLUP);
  delay(20);
  for (int i = 0; i < SO_NGO; i++) { ngo[i].tho = ngo[i].bat = docTho(i); ngo[i].tDoi = millis(); }

  Serial.begin(115200);

  pwm = new HardwareTimer(TIM4);
  pwm->setPWM(1, PIN_L_IN1, 20000, 0);
  pwm->setPWM(2, PIN_L_IN2, 20000, 0);
  pwm->setPWM(3, PIN_R_IN1, 20000, 0);
  pwm->setPWM(4, PIN_R_IN2, 20000, 0);

  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_TIM3_CLK_ENABLE();
  __HAL_RCC_TIM1_CLK_ENABLE();
  khoiTaoEncoder(encT, TIM3, GPIO_PIN_6 | GPIO_PIN_7, GPIO_AF2_TIM3);
  khoiTaoEncoder(encP, TIM1, GPIO_PIN_8 | GPIO_PIN_9, GPIO_AF1_TIM1);

  nhip = new HardwareTimer(TIM5);
  nhip->setOverflow(1000, HERTZ_FORMAT);
  nhip->attachInterrupt(ngatNhip);
  nhip->resume();
}

void loop() {
  static uint32_t tGui = 0;
  bool doi = quetNgo();
  docLenh();
  docEncoder();
  capNhatServo();
  // LED tren mach sang khi co cong tac hanh trinh dang cham
  digitalWrite(PIN_LED, (ngo[ZD].bat || ngo[ZT].bat || ngo[YS].bat || ngo[YT].bat) ? LOW : HIGH);
  static bool choGui = false;
  choGui |= doi;
  uint32_t now = millis();
  if (now - tGui >= 100 || (choGui && now - tGui >= 20)) {
    tGui = now;
    choGui = false;
    guiTrangThai();
  }
}
