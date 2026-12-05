# Oracle Cloud Always Free VPS Auto-Provisioner

Công cụ tự động thử tạo máy ảo **Oracle Cloud Always Free** theo chu kỳ (mặc định `VM.Standard.A1.Flex`, 2 OCPU / 12 GB RAM / 50 GB Boot Volume) cho đến khi Oracle có sẵn tài nguyên, sau đó gửi thông báo kèm Public IP qua Telegram.

## Cấu trúc dự án

```text
.
├── bot.py              # Entrypoint: health server, kiểm tra cấu hình (--check) và vòng lặp tạo VPS
├── Dockerfile          # Image Docker (python:3.11-slim)
├── docker-compose.yml  # Chạy local bằng Docker Compose
├── render.yaml         # Blueprint deploy lên Render
├── requirements.txt    # Thư viện Python
├── .env.example        # File cấu hình biến môi trường mẫu
└── core/
    ├── config.py       # Đọc cấu hình từ biến môi trường / .env
    ├── health.py       # HTTP health endpoint (/health)
    ├── logger.py       # Ghi log ra stdout
    ├── notify.py       # Gửi thông báo Telegram
    ├── oci_client.py   # Khởi tạo credentials OCI từ biến môi trường
    ├── oci_ops.py      # Thao tác OCI API (AD, subnet, image, launch, public IP)
    └── sniper.py       # Vòng lặp thử tạo instance và xử lý retry
```

## 1. Chuẩn bị thông tin

### OCI API Key
1. Vào **Oracle Cloud Console** → **Profile** → **My profile** → **API keys** → **Add API key** → **Generate API key pair**.
2. Tải file private key (`.pem`) về máy.
3. Nhấn **Add**, rồi lưu lại các giá trị `user`, `fingerprint`, `tenancy`, `region` trong phần **Configuration file preview**.
4. Chuyển nội dung file `.pem` sang chuỗi Base64 (một dòng):
   ```powershell
   # Windows (PowerShell)
   [Convert]::ToBase64String([IO.File]::ReadAllBytes("$HOME\Downloads\oci_api_key.pem"))
   ```
   ```bash
   # Linux / macOS
   base64 -w 0 ~/Downloads/oci_api_key.pem          # Linux
   base64 -i ~/Downloads/oci_api_key.pem | tr -d '\n' # macOS
   ```

### Các OCID và SSH Key
- **`COMPARTMENT_ID`**: **Identity & Security → Compartments** (hoặc dùng trực tiếp `tenancy` OCID).
- **`SUBNET_ID`**: **Networking → Virtual Cloud Networks** → chọn VCN → **Public Subnet** → copy OCID.
- **`IMAGE_ID`**: **Compute → Instances → Create instance** → chọn OS (bắt buộc là bản **`aarch64`** nếu dùng `VM.Standard.A1.Flex`) → copy OCID image.
- **`SSH_PUBLIC_KEY`**: tạo bằng `ssh-keygen -t ed25519` và copy toàn bộ nội dung file `.pub`.

### Telegram (tùy chọn)
- **`TELEGRAM_BOT_TOKEN`**: tạo bot qua `@BotFather`.
- **`TELEGRAM_CHAT_ID`**: nhắn tin cho bot rồi lấy `chat_id` (qua `@userinfobot` hoặc API `getUpdates`).
- Nếu bỏ trống, chương trình vẫn chạy bình thường và chỉ tắt thông báo Telegram.

## 2. Biến môi trường

### Bắt buộc
| Biến | Mô tả |
|---|---|
| `OCI_USER` | User OCID từ config preview |
| `OCI_FINGERPRINT` | Fingerprint của API key |
| `OCI_TENANCY` | Tenancy OCID |
| `OCI_REGION` | Region của tài khoản (ví dụ: `ap-singapore-1`) |
| `OCI_KEY_B64` | Private key `.pem` dạng Base64 (cũng nhận PEM thô hoặc PEM escape `\n`) |
| `COMPARTMENT_ID` | OCID compartment |
| `SUBNET_ID` | OCID Public Subnet |
| `IMAGE_ID` | OCID OS image |
| `SSH_PUBLIC_KEY` | Nội dung file SSH public key (`.pub`) |

### Tùy chọn
| Biến | Mặc định | Mô tả |
|---|---|---|
| `OCI_PASSPHRASE` | *(trống)* | Passphrase giải mã OCI private key (chỉ cần điền nếu file `.pem` có đặt mật khẩu) |
| `AVAILABILITY_DOMAIN` | `AUTO` | `AUTO` để tự lấy tất cả AD, hoặc liệt kê thủ công cách nhau bằng dấu `,` |
| `DISPLAY_NAME` | `free-vps-singapore` | Tên VPS (dùng để kiểm tra tránh tạo trùng nếu máy đã tồn tại) |
| `SHAPE` | `VM.Standard.A1.Flex` | Loại instance |
| `OCPUS` | `2` | Số OCPU (áp dụng cho shape `Flex`) |
| `MEMORY_IN_GBS` | `12` | Dung lượng RAM tính bằng GB (áp dụng cho shape `Flex`) |
| `BOOT_VOLUME_SIZE_IN_GBS` | `50` | Dung lượng ổ cứng boot (GB) |
| `RETRY_INTERVAL_SECONDS` | `90` | Thời gian chờ giữa các chu kỳ (giây, tối thiểu `15`) |
| `RETRY_JITTER_SECONDS` | `15` | Thời gian ngẫu nhiên cộng thêm mỗi chu kỳ (giây) |
| `TELEGRAM_BOT_TOKEN` | *(trống)* | Token bot Telegram |
| `TELEGRAM_CHAT_ID` | *(trống)* | Chat ID nhận thông báo |
| `PORT` | `8080` | Cổng HTTP health server (Render tự cấp khi deploy) |

## 3. Chạy Local

### Chạy trực tiếp bằng Python (3.11+)

1. Tạo môi trường ảo và cài thư viện:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Tạo file `.env` và điền thông tin:
   ```powershell
   Copy-Item .env.example .env    # Linux/macOS: cp .env.example .env
   ```

3. Kiểm tra kết nối OCI và cấu hình:
   ```powershell
   python bot.py --check
   ```
   Khi log báo `Subnet hợp lệ`, `Image hợp lệ`, `Cấu hình sẵn sàng!` là đã sẵn sàng.

4. Khởi chạy:
   ```powershell
   python bot.py
   ```

### Hoặc chạy local bằng Docker Compose

Sau khi đã điền file `.env`:

```powershell
# Kiểm tra cấu hình
docker compose run --rm bot python bot.py --check

# Chạy nền và xem log
docker compose up -d --build
docker compose logs -f
```

## 4. Deploy lên Render

1. Push source code lên GitHub (`.gitignore` đã loại trừ `.env`, `*.pem`, `*.key`).
2. Trên **Render**, chọn **New** → **Blueprint** → kết nối repository. Render sẽ tự đọc `render.yaml`, build từ `Dockerfile` và kiểm tra sức khỏe qua `/health`.
3. Điền giá trị cho các biến `sync: false` (các biến OCI, tài nguyên và Telegram) trong màn hình cấu hình của Render rồi bấm **Deploy**.

### Giữ service Render gói Free không bị sleep

Web service gói Free của Render sẽ tự ngủ sau **15 phút** không có request. Cấu hình **UptimeRobot** để ping định kỳ:

1. Tạo monitor loại **HTTP(s)**.
2. **URL**: `https://<ten-service>.onrender.com/health`
3. **Monitoring Interval**: **5 phút**.

*(Nếu dùng gói Starter trở lên trên Render thì không cần bước này.)*

## 5. Lưu ý khi vận hành

- **Tránh tạo trùng**: trước mỗi lần thử, chương trình kiểm tra xem đã có instance trùng `DISPLAY_NAME` (bao gồm cả trạng thái `STOPPED`) chưa. Nếu có rồi sẽ báo Telegram và dừng tạo mới.
- **Xử lý lỗi**: tự động thử lại khi gặp `Out of host capacity` hoặc `429 TooManyRequests` (nghỉ thêm 60 giây khi bị rate-limit). Nếu lỗi cấu hình/quyền hạn, chương trình sẽ báo Telegram và thoát với mã lỗi `1`.
- **Sau khi tạo thành công**: lấy Public IP, gửi thông báo Telegram rồi giữ tiến trình chạy ở trạng thái chờ để Render/Docker không khởi động lại vòng lặp.
