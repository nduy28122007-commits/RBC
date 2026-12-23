# Hướng dẫn cho AI agent làm việc trong repo này

Robot hái trái cây, thi ngày **24/12/2026**. Kho: <https://github.com/antutran/RBC> (riêng tư). Người dùng viết tiếng Việt: **trả lời bằng tiếng Việt, ngắn, rõ**.

## Cách làm việc

- AI thiết kế và viết code; nhóm trả lời câu hỏi, mua, lắp, đo, chạy thử. AI không nhìn thấy phần cứng: xin ảnh, video, số đo.
- Thiếu thông tin thì hỏi bằng **danh sách đánh số** kèm gợi ý đáp án (đánh số tiếp từ 65). Không hỏi về luật thi.
- "Sao không…?" là câu hỏi: giải thích trước, chỉ sửa file khi được bảo.
- Đi điện **từng bước** theo `docs/02_LAM_DIEN_TUNG_BUOC.md`; chưa đạt bước trước thì không sang bước sau.
- Trước khi sửa: `git pull --rebase`. Sửa xong và biên dịch được: ghi vào `docs/NHAT_KY.md`; chỉ commit/push khi người dùng bảo.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `src/main.cpp`, `include/chan.h` | firmware thử điện (Arduino STM32, board `blackpill_f411ce`) |
| `giao_dien/server.py`, `index.html` | máy chủ (stdlib + pyserial) và trang web |
| `docs/01_HAI_MAY.md` | cách làm việc 2 máy, cài đặt, mạng |
| `docs/02_LAM_DIEN_TUNG_BUOC.md` | bảng cắm dây từng bước |
| `docs/so_do/` | sơ đồ nguyên lý + breadboard (nguồn gốc nằm ở máy thiết kế, không sửa tay) |

## Lệnh (PowerShell, máy cắm robot)

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run
```

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -t upload
```

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" giao_dien\server.py
```

Nạp qua DFU: người dùng phải giữ BOOT0, bấm NRST, thả BOOT0 trước khi nạp; nạp xong bấm NRST.
Server đang chạy giữ cổng COM: không mở Serial Monitor cùng lúc.

## Phần cứng và chân

WeAct Black Pill STM32F411CE, lấy điện từ USB laptop. Pin 6S 24 V → cầu chì 10 A → công tắc → cầu đấu.

| Chức năng | Chân | Ghi chú |
|---|---|---|
| Công tắc Z dưới / Z trên | PB0 / PB1 | KW11: COM→GND, NC→chân, HIGH = chạm hoặc đứt dây |
| Công tắc Y sau / Y trước | PB10 / PA5 | như trên |
| Nút CHẠY / DỪNG / VỀ GỐC | PA2 (NO) / PA3 (NC) / PA4 (NO) | DỪNG: HIGH = nhấn |
| Cảm biến trong ngàm | PA0 | 3V3, LOW = có vật (chưa xác nhận bằng mạch thật) |
| Servo | PA1 | nguồn 6,0 V từ XL4016 |
| Encoder trái / phải | PA6, PA7 (TIM3) / PA8, PA9 (TIM1) | cấp 3V3 |
| Z STEP/DIR, Y STEP/DIR | PB12/PB13, PB14/PB15 | TMC2209 standalone, 1/8 bước, EN→GND, 40 bước/mm |
| Bánh trái IN1/IN2, phải IN1/IN2 | PB6/PB7, PB8/PB9 (TIM4, 20 kHz) | DRV8871 |

## Luật an toàn (không được nới lỏng nếu người dùng không yêu cầu rõ)

- PWM bánh **≤ 45 %**: động cơ 12 V, pin 24 V.
- Động cơ chỉ chạy sau `ARM 1`; nút DỪNG, mất lệnh > 1,5 s → khóa. Bánh không có lệnh mới trong 0,5 s → dừng.
- Trục dừng khi công tắc vừa chạm; hành trình Y tối đa **362 mm** tính từ công tắc Y sau.
- Không chặn vòng lặp (`delay` dài) trong firmware; kiểm tra an toàn nằm trong ngắt TIM5 1 kHz.
- TIM đang dùng: 1, 3 (encoder), 4 (PWM), 5 (nhịp), 11 (Servo).
- Không nối +24 V / +6 V vào chân Black Pill; không rút dây động cơ bước khi có điện.

## Giao thức USB (115200, mỗi lệnh một dòng)

Máy tính → mạch: `P` (giữ kết nối) · `X` (dừng hết) · `ARM 1|0` · `J Z|Y <mm>` (±10; 0 = dừng trục đó) · `S <0..180>|OFF` · `B L|R <-45..45>` · `RESET`.

Mạch → máy tính, khoảng 10 dòng/giây:

```json
{"fw":"thu-1.0","t":123,"in":[zd,zt,ys,yt,chay,dung,vegoc,cambien],"cnt":[8 số lần],"el":0,"er":0,"z":0,"y":0,"sv":-1,"bl":0,"br":0,"arm":0,"mid":0,"msg":""}
```

`in` = 1 là đang chạm/nhấn/có vật. `z`, `y` đơn vị 0,1 mm, tính từ lúc bật (chưa phải vị trí thật). `msg` là mã, dịch trong `index.html` (bảng `TIN`).

## Tình trạng (23/12/2026)

- Đã có: firmware thử điện biên dịch được; giao diện đã chạy thử ở chế độ mô phỏng.
- **Chưa thử trên mạch thật** (cả nạp DFU, đọc chân, động cơ).
- **Chưa có:** chương trình chạy thi (về gốc tự động, giới hạn mềm, đi theo ray), nhận dạng trái bằng 2 webcam (YOLO + màu, chưa có ảnh mẫu), phối hợp laptop ↔ mạch. Thiết kế cơ khí đầy đủ ở máy thiết kế (`RB_contest/XYZ_moi/THIET_KE_XYZ.md`), không nằm trong repo này.
