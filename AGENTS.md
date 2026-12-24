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
| `giao_dien/robot3d.js` | hình 3D chạy theo số liệu mạch; `CAU_HINH` đầu file: xung encoder, chiều bánh, chiều servo |
| `giao_dien/robot3d.bin.gz` | lưới 3D, tạo bằng `tao_robot3d.py` từ `lap_rap_3d.html` của máy thiết kế, không sửa tay |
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
| Công tắc Z dưới / Z trên | PB0 / PB1 | KW11: COM→GND, **NO→chân** (đã hàn chết), LOW = chạm; **đứt dây không phát hiện được**. Đổi kiểu: `CONG_TAC_NO` trong `chan.h` |
| Công tắc Y sau / Y trước | PB10 / PA5 | như trên |
| Nút CHẠY / DỪNG / VỀ GỐC | PA2 (NO) / PA3 (NC) / PA4 (NO) | DỪNG: HIGH = nhấn |
| Cảm biến trong ngàm | PA0 | 3V3, LOW = có vật (chưa xác nhận bằng mạch thật) |
| Servo | PA1 | nguồn 6,0 V từ XL4016 |
| Encoder trái / phải | PA6, PA7 (TIM3) / PA8, PA9 (TIM1) | cấp 3V3 |
| Z STEP/DIR, Y STEP/DIR | PB12/PB13, PB14/PB15 | TMC2209 standalone, 1/8 bước, EN→GND, 40 bước/mm |
| Bánh trái IN1/IN2, phải IN1/IN2 | PB6/PB7, PB8/PB9 (TIM4, 20 kHz) | DRV8871 |

## Luật an toàn (không được nới lỏng nếu người dùng không yêu cầu rõ)

- PWM bánh **≤ 45 %**: động cơ 12 V, pin 24 V. Đóng cắt kiểu chạy/phanh (chân IN theo chiều quay giữ 100 %, chân kia 100 − v %): tuột dây IN đang phanh thì động cơ nhận đủ 24 V, nên IN1/IN2 phải cắm chắc.
- Động cơ chỉ chạy sau `ARM 1`; nút DỪNG, mất lệnh > 1,5 s → khóa. Bánh không có lệnh mới trong 0,5 s → dừng.
- Trục dừng khi công tắc vừa chạm; hành trình Y tối đa **362 mm** tính từ công tắc Y sau.
- Không chặn vòng lặp (`delay` dài) trong firmware; kiểm tra an toàn nằm trong ngắt TIM5 (100 kHz phát bước, `moiMs()` mỗi 1 ms).
- TIM đang dùng: 1, 3 (encoder), 4 (PWM), 5 (nhịp), 11 (Servo).
- Không nối +24 V / +6 V vào chân Black Pill; không rút dây động cơ bước khi có điện.

## Giao thức USB (115200, mỗi lệnh một dòng)

Máy tính → mạch: `P` (giữ kết nối) · `X` (dừng hết) · `ARM 1|0` · `J Z|Y <mm>` (±10; 0 = dừng trục đó) · `A Z|Y 2|1|0` (2 = đi hết hành trình rồi về gốc và dừng, 1 = lặp mãi, 0 = dừng) · `V Z|Y <mm/s>` (tốc độ tự chạy, Z tối đa 400, Y tối đa 600) · `G Z|Y <100..6000>` (gia tốc mm/s²) · `S <0..180>|OFF` · `B L|R <-45..45>` · `RESET`.

Mạch → máy tính, khoảng 10 dòng/giây:

```json
{"fw":"thu-1.8","t":123,"in":[zd,zt,ys,yt,chay,dung,vegoc,cambien],"cnt":[8 số lần],"el":0,"er":0,"z":0,"y":0,"sv":-1,"bl":0,"br":0,"tc":[0,0],"v":[200,400],"g":[500,2000],"arm":0,"mid":0,"msg":""}
```

`tc` = kiểu tự chạy của Z, Y; `v` = tốc độ đặt (mm/s). Chưa biết khoảng cách tới công tắc thì không quá 40 mm/s; Z khởi động và chạy 10 mm cuối ở 12,5 mm/s (kiểu `thu-1.4`, đừng làm gắt hơn: Z không tự lên nổi); Y khởi động và chạy 5 mm cuối ở 40 mm/s. Chạm công tắc lệch số đếm > 5 mm → dừng, báo `TRUOT_BUOC`. Bấm tay (`J`) luôn 12,5 mm/s. Tự chạy chỉ bật được khi cả 2 công tắc của trục đã từng chạm từ lúc bật mạch; Y quay đầu ở 362 mm; lệnh `J` hoặc bất kỳ lần khóa nào cũng dừng tự chạy.

`in` = 1 là đang chạm/nhấn/có vật. `z`, `y` đơn vị 0,1 mm, tính từ lúc bật (chưa phải vị trí thật). `msg` là mã, dịch trong `index.html` (bảng `TIN`).

Máy chủ thêm `vt` trước khi gửi trình duyệt: `{"z":mm,"y":mm,"zk":bool,"yk":bool}` = vị trí thật tính từ công tắc gốc; `zk`/`yk` = đã khớp nhờ trục chạy chạm công tắc (lớp `ViTri`), chưa khớp thì chỉ là ước lượng. Lệnh `KHOP Z|Y <mm>` chỉ đổi hình vẽ, **không gửi xuống mạch**.

## Tình trạng (23/12/2026)

- Đã có: firmware thử điện biên dịch được; giao diện đã chạy thử ở chế độ mô phỏng.
- Mạch thật: **bước 0 đạt** (nạp bằng ST-Link `-e stlink`, COM và giao diện chạy). Bước 1 (công tắc hành trình) đã đổi firmware `thu-1.1` sang kiểu NO, **chờ bấm thử lại từng cái**. Trục Z đã chạy (bước 7), đã đảo chiều bằng `Z_DAO_CHIEU`; Z và Y đã chạy thật "đi rồi về" đủ một vòng ở 400 mm/s; Y êm, **Z có lúc không tự lên nổi từ đáy** (`CONG_TAC_KHONG_NHA`, có lần cả khi bấm tay 12,5 mm/s): đã trả Z về kiểu chạy cũ, chờ thử lại; vẫn không lên thì kiểm Vref và độ trơn của trục. A3 đang nối tạm GND thay nút DỪNG. Chưa thử nạp DFU, nút, cảm biến, động cơ bánh; hành trình Y đo được khoảng 270 mm, ngắn hơn thiết kế (365), chờ đo bằng thước.
- **Chưa có:** chương trình chạy thi (về gốc tự động, giới hạn mềm, đi theo ray), nhận dạng trái bằng 2 webcam (YOLO + màu, chưa có ảnh mẫu), phối hợp laptop ↔ mạch. Thiết kế cơ khí đầy đủ ở máy thiết kế (`RB_contest/XYZ_moi/THIET_KE_XYZ.md`), không nằm trong repo này.
