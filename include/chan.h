// Bang chan va thong so. Khop XYZ_moi/dien/tao_so_do.py (so do 20/12/2026).
// Doi chan o day thi phai doi ca docs/02_LAM_DIEN_TUNG_BUOC.md va giao_dien/index.html.
#pragma once
#include <Arduino.h>

// ---- 4 cong tac hanh trinh KW11-3Z-2: COM -> GND, NC -> chan, NO de trong.
// Doc HIGH = dang cham (hoac dut day).
#define PIN_CT_Z_DUOI  PB0   // goc cua truc Z
#define PIN_CT_Z_TREN  PB1
#define PIN_CT_Y_SAU   PB10  // Y trong: tay rut het (goc cua truc Y)
#define PIN_CT_Y_TRUOC PA5   // Y ngoai: tay vuon het ve phia cay

// ---- 3 nut LA16 (chan COM -> GND)
#define PIN_NUT_CHAY   PA2   // NO: nhan = LOW
#define PIN_NUT_DUNG   PA3   // NC: nhan hoac dut day = HIGH
#define PIN_NUT_VEGOC  PA4   // NO: nhan = LOW

// ---- cam bien hong ngoai trong ngam (cap 3V3)
#define PIN_CAM_BIEN   PA0   // LOW = co vat

// ---- servo ngam
#define PIN_SERVO      PA1

// ---- dong co buoc (A4988/TMC2209)
#define PIN_Z_STEP     PB12
#define PIN_Z_DIR      PB13
#define PIN_Y_STEP     PB14
#define PIN_Y_DIR      PB15

// ---- DRV8871 banh xe (TIM4 CH1..CH4)
#define PIN_L_IN1      PB6
#define PIN_L_IN2      PB7
#define PIN_R_IN1      PB8
#define PIN_R_IN2      PB9
// Encoder: trai PA6/PA7 (TIM3), phai PA8/PA9 (TIM1) - cau hinh trong main.cpp

#define PIN_LED        PC13  // LED tren mach, muc LOW = sang

// ---- thong so: chay thu thay nguoc chieu thi doi false <-> true roi nap lai
#define Z_DAO_CHIEU    false
#define Y_DAO_CHIEU    false
#define TRAI_DAO_CHIEU false
#define PHAI_DAO_CHIEU false

#define BUOC_MOI_MM    40     // 1/8 vi buoc, puli GT2 20 rang: 1600 / 40 mm
#define TOC_DO_BUOC    500    // buoc/giay khi thu (12,5 mm/s)
#define MM_MOI_LENH    10.0f  // moi lenh chi di toi da 10 mm
#define MM_KHI_CHAM    5.0f   // cong tac dang cham: chi cho di them 5 mm cho toi khi nha
#define PWM_BANH_MAX   45     // %. GA25 12V chay pin 24V: KHONG tang
#define SERVO_US_MIN   500
#define SERVO_US_MAX   2500
