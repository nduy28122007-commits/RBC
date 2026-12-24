# Làm điện từng bước

Làm đúng thứ tự. Bước nào giao diện chưa báo đúng thì dừng lại sửa, chưa sang bước sau.
Sơ đồ đầy đủ (hình breadboard, dây nguồn): `docs/so_do/so_do_cam_breadboard.html`, mở bằng trình duyệt.

## GND của pin có nối chung với GND của STM32 không?

**Có, bắt buộc.** Chân STEP, DIR, IN1, IN2 là điện áp so với GND. Không chung GND thì driver không hiểu tín hiệu, động cơ đứng hoặc giật lung tung.

Nối như sau:

- Âm pin → cầu đấu **J1** (cầu GND). Mọi dây âm công suất (2 DRV8871, 2 đế driver, XL4016, quạt) về thẳng J1.
- Từ J1 kéo **đúng 1 dây** về dải GND của breadboard (chân G của Black Pill). Không cho dòng động cơ đi qua breadboard.
- **Chỉ nối chung cực âm.** Dây +24 V và +6 V không được chạm vào bất kỳ chân nào của Black Pill.
- Black Pill lấy điện từ USB laptop. **Chân 5V để trống.**
- Khi nối: GND trước, tín hiệu sau. Trước khi đổi dây: tắt công tắc KCD4.

## Chuẩn bị (breadboard)

Black Pill cắm vắt qua rãnh giữa: dãy B12…3V3 ở hàng **c**, dãy VB…5V ở hàng **g**, chữ B12 và VB ở **cột 1**.

| Dây ngắn | Từ lỗ | Tới |
|---|---|---|
| GND (đen) | a19 (chân G) | dải − trên |
| GND (đen) | i19 (chân G) | dải − dưới |
| 3V3 (đỏ) | a20 | dải + trên |
| 3V3 (đỏ) | i18 | dải + dưới |

Không có breadboard: cắm thẳng dây dupont cái vào chân Black Pill theo tên chân in trên mạch.

---

## Bước 0 – Nạp chương trình, mở giao diện (chỉ cắm USB, chưa nối dây nào)

1. Vào chế độ nạp: **giữ BOOT0 → bấm rồi thả NRST → thả BOOT0**.
2. Chạy `2_nap.bat`.
3. Bấm NRST một lần, chạy `3_giao_dien.bat`, mở `http://localhost:8000`.

**Đạt khi:** giao diện hiện "Robot: COMx · thu-1.8". Chân đang hở thì 4 công tắc báo **nhả** (firmware đang đặt kiểu NO), nút DỪNG báo **NHẤN** là đúng.

## Bước 1 – 4 công tắc hành trình (chỉ USB, **không cần pin**)

Robot hiện tại đã **hàn chết vào NO** (23/12/2026), firmware đặt `CONG_TAC_NO true` trong `include/chan.h`: nối **COM + NO**, chân NC để trống.

**Kiểu NO không phát hiện được đứt dây:** đứt dây thì mạch vẫn báo "nhả" và trục **không tự dừng**. Mỗi lần bật mạch, bấm tay đủ công tắc của trục, thấy "CHẠM" rồi mới cho trục chạy. Khi hàn lại sang NC thì đổi `CONG_TAC_NO` thành `false` và nạp lại.

| Công tắc (vị trí) | Chân công tắc | Nối vào | Lỗ breadboard |
|---|---|---|---|
| **Z dưới** (gốc Z) | NO | chân **B0** | i14 |
| | COM | GND | dải − dưới |
| **Z trên** | NO | chân **B1** | i15 |
| | COM | GND | dải − dưới |
| **Y sau** (tay rút hết, gốc Y) | NO | chân **B10** | i17 |
| | COM | GND | dải − dưới |
| **Y trước** (tay vươn hết, phía cây) | NO | chân **A5** | i11 |
| | COM | GND | dải − dưới |

Điện trở 10 kΩ kéo lên (nên gắn vì dây trên xe dài): một chân vào lỗ j14, j15, j17, j11; chân kia vào dải + dưới (3V3). Thử trên bàn mà chưa gắn vẫn chạy.

**Tìm chân COM, NO:** đồng hồ thang kêu bíp, cặp chân **chỉ kêu khi bấm** là COM và NO. Không có đồng hồ: cứ cắm 2 chân rồi nhìn giao diện.

| Giao diện báo | Nghĩa là |
|---|---|
| chưa bấm "nhả", bấm "CHẠM" | **đúng** |
| chưa bấm "CHẠM", bấm "nhả" | đang nối vào NC mà firmware đặt kiểu NO |
| luôn "nhả" | đứt dây, hở GND, hoặc sai chân |
| luôn "CHẠM" | 2 dây chạm nhau, hoặc NO chạm GND |

**Đạt khi:** bấm từng công tắc, đúng ô đó sáng, không ô nào khác sáng. LED trên Black Pill cũng sáng khi có công tắc chạm.

## Bước 2 – 3 nút bấm (chỉ USB)

| Nút | Chân nút | Nối vào | Lỗ | Giao diện khi đúng |
|---|---|---|---|---|
| CHẠY (xanh) | NO | **A2** | i8 | nhấn → "NHẤN" |
| DỪNG (nấm đỏ) | **NC** | **A3** | i9 | nhấn → "NHẤN" |
| VỀ GỐC (vàng) | NO | **A4** | i10 | nhấn → "NHẤN" |
| cả 3 | COM | GND | dải − dưới | |

**Phải làm xong bước này trước khi thử động cơ:** nút DỪNG chưa cắm thì firmware khóa động cơ.

## Bước 3 – Cảm biến trong ngàm (chỉ USB)

| Chân cảm biến | Nối vào |
|---|---|
| VCC | 3V3 (**không cấp 5 V**) |
| GND | GND |
| OUT | **A0** (lỗ i6) |

Đưa tay vào gần → "CÓ VẬT". Vặn biến trở để báo ở khoảng 5 cm. Nếu báo ngược (trống khi có vật) thì báo lại để đổi trong code.

## Bước 4 – Encoder 2 bánh (chỉ USB, quay bánh bằng tay)

| Dây encoder | Bánh trái | Bánh phải |
|---|---|---|
| C1 (A) | **A6** (i12) | **A8** (a5) |
| C2 (B) | **A7** (i13) | **A9** (a6) |
| VCC | 3V3 | 3V3 |
| GND | GND | GND |

Đọc chữ trên mạch encoder trước khi nối. Chưa nối 2 dây động cơ. **Đạt khi:** quay bánh, số xung tăng/giảm đúng bên.

## Bước 5 – Nguồn 24 V, chưa cắm module nào

1. Cầu chì 10 A → KCD4 → cầu đấu J2 (+24 V); âm pin → J1 (GND). Dây 18 AWG.
2. **Trước khi cắm pin:** đo thông mạch âm pin ↔ J1 ↔ dải − breadboard phải kêu; J2 ↔ J1 **không** được kêu liên tục.
3. Cắm pin, bật KCD4: đo J2–J1 được 22–25 V.
4. **Chỉnh XL4016 ra đúng 6,0 V** (chưa nối servo). Tắt KCD4.

## Bước 6 – Servo ngàm

| Dây servo | Nối vào |
|---|---|
| cam (tín hiệu) | **A1** (i7) |
| đỏ | XL4016 OUT+ (6,0 V) |
| nâu/đen | XL4016 OUT− |

Tháo tay quay khỏi ngàm khi thử lần đầu (servo nhảy tới góc đặt ngay). Bấm "Cho phép chạy động cơ", kéo góc, bấm "Đặt góc". Ghi lại góc mở và góc kẹp.

## Bước 7 – Động cơ bước Z và Y

Trước khi cắm TMC2209: cấp 24 V cho đế, đo chân 5V của đế. Gần 0 V thì được nối 3V3 vào; khoảng 5 V thì **không nối**, chụp ảnh gửi lại.

| Đế driver | Trục Z | Trục Y |
|---|---|---|
| STEP | **B12** (a1) | **B14** (a3) |
| DIR | **B13** (a2) | **B15** (a4) |
| EN | GND | GND |
| GND (cạnh STEP/DIR) | dải − | dải − |
| 5V (VIO) | 3V3 | 3V3 |
| nguồn động cơ | J2 / J1, tụ 470 µF sát đế | J2 / J1, tụ 470 µF |

Công tắc vi bước: **cả 3 OFF** (1/8 bước). Cắm TMC2209 theo chữ in (EN trùng EN). Chỉnh Vref theo mục 6 của sơ đồ breadboard. **Không rút/cắm dây động cơ khi đang có điện.**

Thử: đưa bàn Z vào giữa cột, "Cho phép", chọn 1 mm, bấm "▲ Lên".

- Đi **xuống** thay vì lên → sửa `Z_DAO_CHIEU` trong `include/chan.h` thành `true`, nạp lại. Trục Y: `Y_DAO_CHIEU`.
- Trục Z đã đảo ngày 23/12/2026 (`Z_DAO_CHIEU true`).
- Trong lúc trục đang chạy, bấm tay công tắc của trục đó → phải dừng ngay. **Thử điều này trước khi cho đi gần công tắc.**

**Chạy hết hành trình:** bấm tay thử 2 công tắc của trục, "Cho phép", rồi "▶ Z đi rồi về" hoặc "▶ Y đi rồi về": trục đi hết hành trình, về gốc rồi dừng. Tích "Lặp lại" thì chạy mãi. Tốc độ và gia tốc chỉnh riêng từng trục (Z tối đa 400 mm/s, Y tối đa 600 mm/s); lượt đầu sau khi bật mạch tối đa 40 mm/s để dò hai đầu. Y quay đầu ở 362 mm. Tăng tốc độ từng nấc, nghe động cơ trượt bước (kêu rè, đứng) thì giảm lại. Giữ trang web hiện trên màn hình, che khuất lâu thì động cơ tự khóa.

## Bước 8 – Động cơ bánh (kê bánh hổng khỏi mặt đất)

| DRV8871 | Bánh trái | Bánh phải |
|---|---|---|
| IN1 | **B6** (a14) | **B8** (a16) |
| IN2 | **B7** (a15) | **B9** (a17) |
| VM / GND | J2 / J1 | J2 / J1 |
| OUT1 / OUT2 | 2 dây động cơ | 2 dây động cơ |

Động cơ **12 V** chạy pin 24 V: firmware khóa PWM 45 %, **không nối thẳng động cơ vào pin**. Dây IN1/IN2 phải cắm chắc: tuột một dây lúc đang chạy thì động cơ có thể nhận đủ 24 V. Đo OUT1–OUT2 không được quá 12 V. Giữ nút "Tiến"; quay ngược thì đổi `TRAI_DAO_CHIEU` / `PHAI_DAO_CHIEU`.

## Bước 9 – Webcam

2 webcam cắm thẳng vào laptop, không qua breadboard.
