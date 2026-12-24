// Bang chan va thong so. Khop XYZ_moi/dien/tao_so_do.py (so do 20/12/2026).
// Doi chan o day thi phai doi ca docs/02_LAM_DIEN_TUNG_BUOC.md va giao_dien/index.html.
#pragma once
#include <Arduino.h>

// ---- 4 cong tac hanh trinh KW11-3Z-2: COM -> GND.
// true  = day tin hieu han vao NO: cham = LOW. DUT DAY = "chua cham", truc KHONG tu dung.
// false = day tin hieu o NC: cham hoac dut day = HIGH (an toan hon).
#define CONG_TAC_NO    true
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
#define Z_DAO_CHIEU    true    // 23/12/2026: chay that thay nguoc, da dao
#define Y_DAO_CHIEU    false
#define TRAI_DAO_CHIEU false
#define PHAI_DAO_CHIEU false

#define BUOC_MOI_MM    40     // 1/8 vi buoc, puli GT2 20 rang: 1600 / 40 mm
#define TOC_DO_BUOC    500    // buoc/giay khi bam tay (12,5 mm/s)
// Toc do tu chay chinh bang lenh "V Z|Y <mm/s>"; tang giam toc em
#define TOC_DO_MIN     5
#define TOC_DO_DO      40     // mm/s toi da khi chua biet chac con bao xa toi cong tac
#define GIA_TOC_MIN    100
#define GIA_TOC_MAX    6000
// Z phai nang ca ban: giu dung kieu chay cua thu-1.4 (khoi dong va toi cong tac o 12,5 mm/s, gia toc 500).
// Khoi dong/ha canh 40 mm/s + gia toc 1000 thi Z khong tu len noi tu day (23/12/2026).
#define Z_TOC_DAU      12.5f  // mm/s luc bat dau di
#define Z_TOC_CUOI     12.5f  // mm/s o doan cuoi truoc cong tac
#define Z_DOAN_CUOI    10     // mm, dai doan cuoi
#define Z_TOC_DAT      200    // mm/s, luc bat mach
#define Z_TOC_MAX      400    // da chay that 400 (khi duoc nang tay luc dau)
#define Z_GIA_TOC      500    // mm/s2, chinh bang lenh "G Z <mm/s2>"
#define Y_TOC_DAU      40     // giu toi khi cong tac nha roi moi tang toc
#define Y_TOC_CUOI     40
#define Y_DOAN_CUOI    5
#define Y_TOC_DAT      400
#define Y_TOC_MAX      600    // 400 da chay that em
#define Y_GIA_TOC      2000
#define LECH_MAX_MM    5      // cham cong tac lech qua chung nay so voi so dem = truot buoc
#define NHIP_HZ        100000 // ngat phat buoc
#define MM_MOI_LENH    10.0f  // moi lenh chi di toi da 10 mm
#define MM_KHI_CHAM    5.0f   // cong tac dang cham: chi cho di them 5 mm cho toi khi nha
// Tu chay (lenh "A Z 1|2"): cong tac hai dau cach nhau 972 mm (Z), 365 mm (Y) theo mo hinh 20/12.
#define Z_LUOT_MAX_MM  985    // di qua chung nay ma chua cham cong tac: dung, bao loi
#define Y_LUOT_MAX_MM  380
#define Y_VUON_MAX_MM  362    // Y vuon toi da tinh tu cong tac Y sau: toi day thi quay dau, KHONG tang
#define NGHI_DOI_CHIEU 300    // ms dung lai truoc khi doi chieu
#define PWM_BANH_MAX   45     // %. GA25 12V chay pin 24V: KHONG tang
#define SERVO_US_MIN   500
#define SERVO_US_MAX   2500
