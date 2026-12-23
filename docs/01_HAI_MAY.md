# Code ở máy này, nạp và chạy ở máy kia, xem giao diện cả hai

- **Máy A**: máy viết code. **Máy B**: máy cắm robot (USB).
- Code đi qua **GitHub**. Giao diện đi qua **mạng Wi-Fi**: máy B chạy máy chủ, máy A mở trình duyệt vào máy B.

## Cài máy B (một lần)

1. Git: <https://git-scm.com/download/win>
2. VS Code + tiện ích **PlatformIO IDE** (mở VS Code một lần cho PlatformIO cài xong).
3. Tải code (đăng nhập GitHub khi cửa sổ hiện ra):

```powershell
git clone https://github.com/antutran/RBC.git
```

Kho để **riêng tư**: máy B phải đăng nhập đúng tài khoản `antutran`. Muốn máy B (hoặc AI trên đó) commit được thì đặt tên một lần:

```powershell
git config --global user.name "Ten may B"
```

```powershell
git config --global user.email "antutran@users.noreply.github.com"
```

4. Driver nạp USB: đưa Black Pill vào chế độ nạp (giữ BOOT0, bấm NRST, thả BOOT0), mở **Zadig** (<https://zadig.akeo.ie>), chọn **STM32 BOOTLOADER**, cài **WinUSB**. Máy đã có STM32CubeProgrammer thì bỏ bước này. Có mạch ST-Link thì khỏi cần: `pio run -e stlink -t upload`.

Lần nạp đầu PlatformIO tải bộ công cụ, **cần có mạng**. Làm trước ở nhà, đừng đợi tới chỗ thi.

## Vòng làm việc hằng ngày

**Máy A** (sửa xong thì đẩy lên):

```powershell
git add -A
git commit -m "mo ta ngan"
git push
```

**Máy B** (bấm đúp theo thứ tự):

| File | Việc |
|---|---|
| `1_cap_nhat.bat` | kéo code mới về |
| `2_nap.bat` | nạp vào Black Pill (nhớ BOOT0 + NRST trước) |
| `3_giao_dien.bat` | mở giao diện, in ra địa chỉ cho máy A |

Chỉ sửa giao diện thì không cần nạp: kéo code rồi tải lại trang (sửa `server.py` thì tắt chạy lại).

Máy B sửa gì (ví dụ đổi chiều động cơ) thì cũng `git add`, `commit`, `push`; máy A `git pull` trước khi sửa tiếp.

## Máy A xem giao diện của máy B

1. Hai máy vào **cùng một Wi-Fi**.
2. Chạy `3_giao_dien.bat` trên máy B, nó in `May khac : http://192.168.x.x:8000`.
3. Lần đầu Windows hỏi tường lửa: chọn **Allow** (mạng Private). Nếu lỡ bấm Cancel: Windows Security → Firewall → Allow an app → bật Python.
4. Máy A mở địa chỉ đó. Điện thoại cũng mở được.

Máy A mặc định **chỉ xem và bấm DỪNG**. Muốn máy A bấm chạy động cơ: trên máy B chạy `3_giao_dien.bat --dieu-khien-tu-xa`. Chỉ làm vậy khi mạng là của mình và có người đứng cạnh robot.

Không vào được dù cùng Wi-Fi: nhiều Wi-Fi trường/hội trường chặn các máy nhìn nhau → dùng **điểm phát sóng của điện thoại**.

Hai máy ở hai nơi khác nhau: cài **Tailscale** (miễn phí) trên cả hai, đăng nhập cùng một tài khoản, mở `http://<địa chỉ 100.x của máy B>:8000`.

## Thử giao diện khi không có mạch

```powershell
python giao_dien/server.py --mo-phong
```
