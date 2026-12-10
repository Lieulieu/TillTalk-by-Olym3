# TillTalk web – giai đoạn 0

Trang hỏi đáp một màn hình cho điện thoại: mở link hoặc quét QR là dùng, không cài đặt, không đăng nhập.
Menu ☰ có thêm **đặt lịch phòng khám** (cần tài khoản email) và trang quản lý cho phòng khám `/clinic.html`.
Thiết kế theo mục 6 của tài liệu 07-PHAN-TICH-TILLTALK-CHO-MOI-NGUOI.docx (tài liệu nội bộ, không có trong kho).

```
Điện thoại ─ https://tilltalk.olym3.com ─ CloudFront ─┬─ /*      S3 tilltalk-dev-web-<account> (riêng tư)
                                                       └─ /api/*  API Gateway (5 yêu cầu/giây) ─ Lambda tilltalk-dev-web-api
                                                                    ├─ /api/chat     → AgentCore Runtime (agent/main.py)
                                                                    ├─ /api/warm     → khởi động sẵn phiên agent khi trang mở
                                                                    ├─ /api/stt-url  → URL WebSocket Transcribe đã ký (5 phút)
                                                                    ├─ /api/feedback → chỉ ghi log 👍/👎
                                                                    └─ /api/auth/*, /api/appointments, /api/clinic/*  (booking.py)
                                                                         → Cognito tilltalk-dev-users · DynamoDB tilltalk-dev-booking · SES
Micro: trình duyệt gửi PCM 16 kHz thẳng tới Amazon Transcribe streaming (vi-VN / en-US) qua URL đã ký.
Đọc to: giọng có sẵn của điện thoại (Web Speech API), vì Amazon Polly chưa có giọng tiếng Việt.
```

| Thư mục | Nội dung |
|---|---|
| `site/` | `index.html`, `styles.css`, `app.js` (giao diện), `stt.js` (mã hóa luồng âm thanh Transcribe), `booking.js` (menu ☰, đặt lịch, tài khoản), `clinic.html` + `clinic.js` (trang phòng khám), `sw.js`, `manifest.webmanifest`, `assets/` |
| `api/handler.py` | Lambda cho `/api/*`; không ghi nội dung câu hỏi vào log |
| `api/booking.py` | Tài khoản, đặt lịch, trang phòng khám; không ghi họ tên, số điện thoại, lý do khám hay email vào log |

## Triển khai

```powershell
agent\.venv\Scripts\python scripts\deploy_agent.py      # đóng gói agent/ (Linux ARM64, cần uv) → AgentCore Runtime
agent\.venv\Scripts\python scripts\deploy_web.py        # S3, Lambda, API, chứng chỉ, CloudFront, tải trang
agent\.venv\Scripts\python scripts\deploy_web.py --site # chỉ tải lại trang sau khi sửa site/
agent\.venv\Scripts\python scripts\make_qr.py           # QR + thẻ in A6 → docs/tilltalk-v1/brand/qr/
```
Kết quả (ID tài nguyên, bản ghi DNS cần thêm) ghi ở `reports/web-deploy.json`.

## Tên miền tilltalk.olym3.com

Đã hoạt động từ 07/12/2026. Hai bản ghi CNAME tại DNS của olym3.com (giá trị chính xác trong `reports/web-deploy.json`):
1. Bản ghi xác thực chứng chỉ ACM `_xxxx.tilltalk.olym3.com` → `_yyyy.acm-validations.aws` (giữ lâu dài để chứng chỉ tự gia hạn).
2. `tilltalk.olym3.com` → `<id>.cloudfront.net`.

Không xóa bản ghi 1: ACM cần nó để tự gia hạn chứng chỉ.

## Dữ liệu

- Lambda và AgentCore Runtime giữ log 30 ngày; log Lambda chỉ có số liệu (độ dài câu hỏi, độ trễ, kết quả).
- Ngữ cảnh hội thoại nằm trong bộ nhớ phiên AgentCore, mất khi phiên rảnh 15 phút.
- Âm thanh không được lưu; trình duyệt gửi thẳng tới Transcribe.

## Đặt lịch phòng khám (menu ☰)

**Người dùng:** ☰ › Đặt lịch khám → đăng nhập hoặc tạo tài khoản (email + mật khẩu ≥ 8 ký tự có chữ số, kích hoạt bằng mã 6 số gửi qua email) → chọn phòng khám → ngày, giờ → họ tên, số điện thoại, lý do (không bắt buộc), đánh dấu đồng ý → **Chờ xác nhận**. Theo dõi, hủy ở ☰ › Lịch hẹn của tôi. Xóa tài khoản ở ☰ › Tài khoản (xóa luôn mọi lịch hẹn).

**Phòng khám:** `https://tilltalk.olym3.com/clinic.html`. Nhân viên đăng nhập bằng email được cấp (lần đầu đổi mật khẩu tạm), chọn ngày, bấm **Xác nhận / Từ chối**, sau đó **Đã khám / Không đến**. Mỗi lịch mới gửi email báo tới `notifyEmail` của phòng khám, **không kèm thông tin người bệnh**.

**Quy tắc:** đặt trước tối đa 14 ngày và ít nhất 60 phút; mỗi khung giờ có số chỗ theo phòng khám; mỗi người tối đa 3 lịch chưa khám, 1 lịch/phòng khám/ngày; hủy hoặc từ chối thì trả lại chỗ; lịch hẹn tự xóa (DynamoDB TTL) 30 ngày sau ngày hẹn.

**Phiên đăng nhập:** cookie `HttpOnly; Secure; SameSite=Strict; Path=/api` (access token 1 giờ, tự gia hạn bằng refresh token 30 ngày). Trang web không giữ token.

**Quản trị** (`scripts/manage_booking.py`, cấu hình ở `reports/booking.json`):
```powershell
python scripts\manage_booking.py setup                     # bảng, user pool tilltalk-dev-users, ứng dụng, nhóm (chạy lại được)
python scripts\manage_booking.py seed-demo                 # 3 phòng khám THỬ NGHIỆM ở Cần Thơ, Vĩnh Long, Cà Mau
python scripts\manage_booking.py clinic-add --file scripts\clinics.example.json   # phòng khám thật (mẫu đang để active=false)
python scripts\manage_booking.py clinic-list
python scripts\manage_booking.py clinic-off --id demo-camau
python scripts\manage_booking.py staff-add --email nhanvien@phongkham.vn --clinic demo-cantho   # Cognito gửi mật khẩu tạm
python scripts\manage_booking.py admin-add --email quantri@olym3.com                            # xem mọi phòng khám
python scripts\manage_booking.py staff-list
python scripts\manage_booking.py judge-setup --email judge.clinic@olym3.com   # phòng khám thử demo-judges (mở mọi ngày) + tài khoản nhân viên cho giám khảo, mật khẩu đặt sẵn, không gửi email
```
Sau `setup` lần đầu, chạy lại `scripts\deploy_web.py` để Lambda nhận cấu hình và quyền mới.

**Giới hạn hiện tại:** email kích hoạt do Cognito gửi (người gửi no-reply của AWS, khoảng 50 email/ngày). SES còn ở chế độ thử nên email báo phòng khám chỉ tới được địa chỉ đã xác minh trong SES; khi AWS duyệt SES thì chuyển Cognito sang gửi bằng tilltalk@olym3.com và gửi được tới mọi phòng khám.
