# AI Invoice Processing System

Hệ thống tự động trích xuất thông tin hóa đơn PDF bằng mô hình ngôn ngữ lớn (LLM), sử dụng n8n để điều phối workflow, Google Gemini Cloud API để xử lý bằng mô hình AI và PostgreSQL để chuẩn bị lưu trữ dữ liệu có cấu trúc.

## 1. Tính năng

- Tiếp nhận hóa đơn PDF thông qua REST API (Webhook).
- Trích xuất văn bản từ PDF có lớp văn bản.
- Sử dụng Google Gemini để chuyển nội dung hóa đơn thành JSON có cấu trúc.
- Chuẩn hóa kết quả AI bằng JSON parser.
- Khởi tạo bảng hóa đơn trong PostgreSQL.
- Gọi Gemini Cloud API trực tiếp từ n8n, sử dụng API key được lưu trong n8n Credentials. Không cần GPU hoặc máy chủ inference riêng.

## 2. Kiến trúc hệ thống

```mermaid
flowchart TD
    A[Client / PDF] -->|POST multipart/form-data| B[n8n Webhook]
    B --> C[Extract from File]
    C -->|Text| D[Basic LLM Chain]
    E[Google Gemini Cloud API] -.->|AI language model| D
    D -->|JSON text| F[Edit Fields - JSON.parse]
    F --> G[PostgreSQL - CREATE TABLE]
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
- Mô hình Gemini hỗ trợ sinh văn bản. Workflow mặc định chọn `models/gemini-3.6-flash`; có thể thay đổi trong node Google Gemini Chat Model theo danh sách mô hình khả dụng của tài khoản.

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
2. Mở node **Google Gemini Chat Model**, tạo hoặc chọn credential **Google Gemini(PaLM) API**, nhập API key và chọn mô hình Gemini (`models/gemini-3.6-flash` theo mặc định). Giữ kết nối `AI Language Model` với node Basic LLM Chain.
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

### Dữ liệu trích xuất mẫu

JSON bên dưới minh họa cấu trúc dữ liệu sau bước chuẩn hóa, lấy từ `examples/invoice.json`:

```json
{
  "vendor": "Nova Tech",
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

## 7. Trạng thái triển khai

- Workflow đã có các bước tiếp nhận PDF, trích xuất văn bản, gọi LLM, parse JSON và khởi tạo bảng.
- Node PostgreSQL hiện chỉ thực hiện `CREATE TABLE IF NOT EXISTS`. Cần bổ sung `INSERT` hoặc `UPSERT` có tham số để lưu hóa đơn thực tế. Webhook hiện trả kết quả từ node SQL cuối luồng, chưa được cấu hình trả trực tiếp JSON hóa đơn như mẫu ở trên.
- PDF scan và ảnh hóa đơn cần bổ sung OCR. Workflow hiện tại chỉ trích xuất lớp văn bản PDF.
- Cần bổ sung kiểm tra JSON schema, đối chiếu tổng tiền, xử lý trùng hóa đơn và lỗi đầu vào trước khi triển khai production.

## 8. Hình ảnh minh họa

Các ảnh dưới đây là minh họa từ phiên bản workflow trước khi chuyển sang Gemini Cloud API. Sơ đồ ở mục 2 phản ánh cấu hình hiện tại.

![Workflow n8n](screenshots/workflow.png)

![JSON output](screenshots/json-output.png)

![PostgreSQL](screenshots/postgres.png)

## 9. License

Dự án sử dụng [MIT License](LICENSE).
