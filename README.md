# AI Invoice Processing System

Hệ thống tự động trích xuất thông tin hóa đơn PDF bằng mô hình ngôn ngữ lớn (LLM), sử dụng n8n để điều phối workflow, Google Gemini Cloud API để xử lý bằng mô hình AI và PostgreSQL để lưu trữ dữ liệu có cấu trúc.

## 1. Tính năng

- Tiếp nhận hóa đơn PDF thông qua REST API (Webhook).
- Trích xuất văn bản từ PDF có lớp văn bản.
- Sử dụng Google Gemini để chuyển nội dung hóa đơn thành JSON có cấu trúc.
- Chuẩn hóa kết quả AI bằng JSON parser.
- Lưu hóa đơn vào PostgreSQL bằng truy vấn UPSERT có tham số và trả kết quả qua webhook.
- Gọi Gemini Cloud API trực tiếp từ n8n, sử dụng API key được lưu trong n8n Credentials. Không cần GPU hoặc máy chủ inference riêng.

## 2. Kiến trúc hệ thống

```mermaid
flowchart TD
    A[Client / PDF] -->|POST multipart/form-data| B[n8n Webhook]
    B -->|Binary data| C[Extract from File - PDF parser]
    C -->|Text| D[Basic LLM Chain]
    E[Google Gemini Cloud API] -.->|AI language model| D
    D -->|JSON text| F[Edit Fields - JSON.parse]
    F --> G[PostgreSQL - UPSERT]
    G --> H[Respond to Webhook]
```

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| Workflow orchestration | n8n | Điều phối các bước xử lý hóa đơn |
| Document extraction | Extract from File | Trích xuất nội dung văn bản PDF |
| AI extraction | Google Gemini Cloud API | Nhận diện và cấu trúc hóa thông tin hóa đơn |
| Data transformation | JavaScript | Phân tích chuỗi JSON do LLM sinh ra |
| Database | PostgreSQL 16 | Quản lý dữ liệu hóa đơn |
| Database UI | Adminer | Kiểm tra dữ liệu PostgreSQL (cấu hình Docker đầy đủ) |
| Infrastructure | Docker Compose | Triển khai các dịch vụ |

## 3. Cấu trúc thư mục

```text
ai-invoice-processing/
├── workflow/
│   ├── workflow.json          # Workflow n8n chính
│   └── workflow.backup.json   # Bản sao dự phòng
├── sql/
│   └── schema.sql             # Schema bảng invoices
├── benchmark/                 # Gold labels, execution evidence, scorer, results
├── examples/                  # JSON đầu ra mẫu
├── invoices/                  # PDF hóa đơn mẫu
├── screenshots/               # Hình ảnh minh họa
├── invoice3.pdf               # PDF kiểm thử
├── invoice4.pdf               # PDF kiểm thử
├── docker-compose.yml         # Cấu hình n8n, PostgreSQL, Adminer
├── compose.local.yml          # PostgreSQL cho n8n đang chạy sẵn
├── .env.example               # Biến môi trường mẫu
├── .gitignore
├── LICENSE
└── README.md
```

## 4. Cài đặt và triển khai

### Yêu cầu

- Docker và Docker Compose v2.
- Kết nối Internet từ n8n đến Google Gemini API.
- Gemini API key từ [Google AI Studio](https://aistudio.google.com/apikey).
- Mô hình Gemini hỗ trợ sinh văn bản. Workflow mặc định chọn `models/gemini-3-flash-preview`; có thể thay đổi trong node Google Gemini Chat Model theo danh sách mô hình khả dụng của tài khoản.

API key được thiết lập trong n8n Credentials, không ghi vào workflow JSON, `.env.example` hoặc Git. Văn bản trích xuất từ hóa đơn được gửi đến dịch vụ Gemini của Google để xử lý. Hạn mức và chi phí phụ thuộc vào mô hình và gói API đang sử dụng.

Từ thư mục dự án, tạo file cấu hình nếu chưa có:

```bash
cp -n .env.example .env
```

Thay đổi mật khẩu PostgreSQL trong `.env` theo môi trường sử dụng.

### Cách A — Sử dụng n8n đang chạy sẵn

Cấu hình này chỉ khởi động PostgreSQL và kết nối vào Docker network `n8n_default` đã tồn tại.

```bash
docker compose -f compose.local.yml up -d
```

Cấu hình PostgreSQL credential trong n8n với host `invoice-postgres`, port `5432` và database, user, password tương ứng trong `.env`.

### Cách B — Triển khai n8n, PostgreSQL và Adminer

`docker-compose.yml` sử dụng volume n8n external có tên `n8n-ai-customer-support_n8n_data`. Với cài đặt mới, tạo volume nếu chưa tồn tại:

```bash
docker volume create n8n-ai-customer-support_n8n_data
docker compose up -d
```

| Dịch vụ | Địa chỉ |
| --- | --- |
| n8n | `http://localhost:5678` |
| PostgreSQL | `localhost:5432` (từ host) |
| Adminer | `http://localhost:8081` |

Chọn một trong hai cách triển khai. Kiểm tra các cổng trên chưa được dịch vụ khác sử dụng trước khi chọn cách B. Trong mạng Docker của cách B, dùng host `postgres` khi cấu hình PostgreSQL credential hoặc đăng nhập Adminer.

### Import workflow

1. Mở giao diện n8n và import `workflow/workflow.json`.
2. Mở node **Google Gemini Chat Model**, tạo hoặc chọn credential **Google Gemini(PaLM) API**, nhập API key và chọn mô hình Gemini (`models/gemini-3-flash-preview` theo mặc định). Giữ kết nối `AI Language Model` với node Basic LLM Chain.
3. Thiết lập credential cho node **Execute a SQL query** theo cách triển khai đã chọn.
4. Lưu và kích hoạt/publish workflow để sử dụng production webhook.

## 5. Sử dụng API

**Endpoint:** `POST /webhook/invoice-upload`

Gửi hóa đơn PDF bằng `multipart/form-data` với trường binary `data` (tên mặc định mà node Extract from File sử dụng).

```bash
curl -X POST http://localhost:5678/webhook/invoice-upload \
  -F 'data=@invoices/invoice.pdf;type=application/pdf'
```

Khi kiểm thử trong trình chỉnh sửa n8n, chọn Listen for test event và thay `/webhook/` bằng `/webhook-test/`.

### Xử lý PDF đầu vào

1. **Webhook** tiếp nhận file PDF qua HTTP POST multipart/form-data, lưu file ở binary property `data`.
2. **Extract from File** chạy operation `pdf` để đọc lớp văn bản có sẵn và trả JSON gồm `text`, `numpages` và thông tin PDF.
3. **Basic LLM Chain** đưa `{{ $json.text }}` vào prompt yêu cầu Gemini Cloud API trích xuất nhà cung cấp, mã hóa đơn, ngày, tiền tệ, tổng tiền và danh sách hàng hóa.
4. **Edit Fields** loại bỏ Markdown code fences nếu có, dùng JavaScript `JSON.parse` để chuyển phản hồi thành object. PostgreSQL nhận các tham số SQL và lưu dữ liệu, sau đó webhook trả dòng đã lưu.

Workflow hiện hỗ trợ PDF có text layer. PDF scan hoặc ảnh cần thêm OCR. Chưa có bước kiểm tra riêng MIME/magic bytes, kích thước file hoặc văn bản rỗng trước khi gọi LLM.

### Dữ liệu trích xuất mẫu

JSON bên dưới minh họa cấu trúc dữ liệu sau bước chuẩn hóa, lấy từ `examples/invoice.json`. Phản hồi HTTP thành công là dòng PostgreSQL, có thêm `id` và `created_at`. Tên trường trong từng item có thể thay đổi theo đầu ra LLM (ví dụ `amount` hoặc `total`).

```json
{
  "vendor": "Nova Tech Store Ltd.",
  "invoice_number": "#INV-2026-0842",
  "invoice_date": "2026-08-03",
  "currency": "USD",
  "total": 271.11,
  "items": [
    {
      "description": "Wireless Noise-Canceling Headphones",
      "quantity": 1,
      "unit_price": 149.99,
      "amount": 149.99
    },
    {
      "description": "Ergonomic Mechanical Keyboard",
      "quantity": 1,
      "unit_price": 89.5,
      "amount": 89.5
    },
    {
      "description": "Braided USB-C Fast Charging Cable (2m)",
      "quantity": 2,
      "unit_price": 12,
      "amount": 24
    }
  ]
}
```

## 6. Cơ sở dữ liệu

Schema tại `sql/schema.sql` định nghĩa bảng `invoices`:

| Trường | Kiểu dữ liệu |
| --- | --- |
| `id` | SERIAL PRIMARY KEY |
| `vendor` | TEXT NOT NULL |
| `invoice_number` | TEXT UNIQUE NOT NULL |
| `invoice_date` | DATE |
| `currency` | VARCHAR(10) |
| `total` | NUMERIC(12,2) |
| `items` | JSONB |
| `created_at` | TIMESTAMP |

PostgreSQL thực thi schema tự động khi khởi tạo volume dữ liệu mới. Với database đã tồn tại, cần kiểm tra schema hiện hành.

## 7. Benchmark

Đánh giá ngày 03/12/2026 trên 3 PDF mẫu có text layer (mỗi file 1 trang), sử dụng n8n 3.4.2 và Gemini Cloud API `models/gemini-3-flash-preview`.

| PDF | Ký tự trích xuất | Header đúng | Item field đúng | Số dòng trích xuất/kỳ vọng | Nguồn kết quả |
| --- | ---: | ---: | ---: | ---: | --- |
| invoice.pdf | 1,122 | 5/5 | 12/12 | 3/3 | Chạy mới #28 |
| invoice3.pdf | 900 | 5/5 | 28/28 | 7/7 | Lịch sử #27 |
| invoice4.pdf | 705 | 3/3 | 28/28 | 7/7 | Lịch sử #19 |
| **Tổng** | **2,727** | **13/13** | **68/68** | **17/17** | **81/81 field (100%)** |

**Phương pháp:** gán nhãn thủ công từ PDF gốc, đối chiếu từng trường với kết quả thực thi. Chuẩn hóa khoảng trắng, chữ hoa/thường, ngày và giá trị số. So khớp item theo thứ tự dòng, chấp nhận `amount` hoặc `total` là thành tiền từng dòng. Loại hai trường vendor và currency của invoice4.pdf khỏi mẫu chấm do thông tin nhà cung cấp là placeholder và ký hiệu tiền tệ không xác định rõ.

**Kết quả chạy mới:** 3/3 file trích xuất text thành công. 1/3 request hoàn tất end-to-end (HTTP 200, 15.04 giây và đã lưu PostgreSQL). Hai request còn lại (#29, #30) gặp Gemini HTTP 429 do hết quota Free Tier, webhook trả HTTP 500. Để chấm chất lượng trích xuất trên cả ba file, sử dụng hai execution thành công trước đó có cùng model, hash prompt và hash text trích xuất. Kết quả 81/81 chỉ phản ánh ba đầu ra thành công được chấm, với tập mẫu nhỏ, chưa đại diện cho hóa đơn thực tế hoặc PDF scan.

Dữ liệu và mã đánh giá: [gold labels](benchmark/gold.json), [execution evidence](benchmark/evidence.json), [results](benchmark/results.json), [scorer](benchmark/evaluate.py).

Chấm lại offline từ evidence đã lưu:

```bash
python3 benchmark/evaluate.py
```

Chạy benchmark mới qua webhook đang hoạt động (cần quota Gemini):

```bash
python3 benchmark/evaluate.py --url http://localhost:5678/webhook/invoice-upload --output benchmark/live-results.json
```

## 8. Trạng thái triển khai

- Workflow đã có các bước tiếp nhận PDF, trích xuất văn bản, gọi LLM, parse JSON và lưu hóa đơn.
- Workflow export sử dụng UPSERT có tham số theo khóa duy nhất invoice_number và RETURNING *. Lần chạy benchmark mới thành công sử dụng phiên bản đã publish với INSERT có tham số. Nhánh UPSERT trong bản export lấy từ bản draft đã lưu, chưa kiểm thử end-to-end do hết quota Gemini.
- PDF scan và ảnh hóa đơn cần bổ sung OCR. Workflow hiện tại chỉ trích xuất lớp văn bản PDF.
- Cần bổ sung kiểm tra JSON schema, đối chiếu tổng tiền, kiểm thử cập nhật hóa đơn trùng và xử lý lỗi đầu vào/API trước khi triển khai production.

## 9. Hình ảnh minh họa

Các ảnh dưới đây là minh họa từ phiên bản workflow trước khi chuyển sang Gemini Cloud API. Sơ đồ ở mục 2 phản ánh cấu hình hiện tại.

![Workflow n8n](screenshots/workflow.png)

![JSON output](screenshots/json-output.png)

![PostgreSQL](screenshots/postgres.png)

## 10. License

Dự án sử dụng [MIT License](LICENSE).
