# Day 14 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found
1. Ghi cứng API Key và thông tin đăng nhập database trong mã nguồn.
2. Thiếu quản lý cấu hình theo môi trường. `DEBUG` và `MAX_TOKENS` được gắn trực tiếp trong file.
3. Dùng print() để ghi log và in dữ liệu nhạy cảm (API Key).
4. Không có health check endpoint.
5. Cấu hình Uvicorn Port cố định — không đọc từ environment, chỉ phù hợp chạy local.


### Exercise 1.3: Comparison table
| Feature | Develop | Production | Why Important? |
|---------|---------|------------|----------------|
| Config | `DEBUG` và `MAX_TOKENS` khai báo trực tiếp trong `app.py`. | `config.py` tập trung cấu hình và đọc từ biến môi trường. | Có thể thay đổi cấu hình theo môi trường mà không sửa mã nguồn. |
| Secrets | Ghi cứng API key giả và chuỗi kết nối database mẫu. | Đọc `OPENAI_API_KEY` và `AGENT_API_KEY` từ biến môi trường. | Giảm nguy cơ đưa thông tin đăng nhập thật vào lịch sử Git. |
| Host, port và reload | Khi chạy `python app.py`, Uvicorn dùng `localhost:8000` và luôn bật reload. | Đọc `HOST` và `PORT`, mặc định dùng `0.0.0.0:8000`, chỉ bật reload khi `DEBUG=true`. | Container có thể nhận kết nối từ bên ngoài và dùng cổng do nền tảng cấp. |
| Logging | Dùng `print()` để in API key, câu hỏi và câu trả lời. | Dùng `logging` với các trường như tên sự kiện và độ dài câu hỏi, câu trả lời. | Dễ lọc log và giảm nguy cơ lộ dữ liệu nhạy cảm. |
| Health check | Không có endpoint `/health` hoặc `/ready`. | `GET /health` báo trạng thái và thời gian hoạt động. `GET /ready` trả `503` khi ứng dụng chưa sẵn sàng. | Nền tảng triển khai có thể kiểm tra dịch vụ còn hoạt động và xác định khi nào nên chuyển lưu lượng vào. |
| Shutdown | Dựa vào cơ chế tắt mặc định của Uvicorn, không có logic dọn dẹp riêng của ứng dụng. | Dùng `lifespan` để đặt trạng thái sẵn sàng về `False` và ghi log khi tắt. Uvicorn xử lý việc chờ các request đang chạy hoàn thành. | Giảm nguy cơ ngắt request giữa chừng và tạo chỗ để giải phóng tài nguyên khi cần. |


## Part 2: Docker

### Exercise 2.1: Dockerfile questions
1. Base image: python:3.11
2. Working directory: /app
3. Copy requirements.txt trước để tận dụng Docker layer cache. Docker copy file này rồi chạy pip install trước khi copy app.py. Nếu chỉ sửa app.py, Docker có thể dùng lại layer đã cài dependencies. Nếu requirements.txt thay đổi, bước cài đặt sẽ chạy lại.
4. `CMD` đặt lệnh hoặc đối số mặc định. File này dùng `CMD ["python", "app.py"]`, nên `docker run my-agent:develop python --version` thay toàn bộ lệnh mặc định. Nếu có `ENTRYPOINT` dạng exec, đối số sau tên image thay phần `CMD` và được truyền vào chương trình chính. Dùng `--entrypoint` để thay chương trình đó.


### Exercise 2.3: Image size comparison

- Develop: 426 MB(content size), 1,67 GB(disk usage)
- Production: 57.4 MB(content size), 250 MB(disk usage)
- Difference: Production nhỏ hơn Develop 86.53% theo content size, theo disk usage, mức giảm khoảng 85.63%


### Exercise 2.4: Docker Compose stack

`docker compose up` khởi động bốn service `nginx`, `agent`, `redis` và `qdrant`.

```mermaid
flowchart LR
    Client -->|localhost:80| Nginx[nginx]
    Nginx -->|agent:8000| Agent[agent]
    Agent -.->|redis:6379| Redis[redis]
    Agent -.->|qdrant:6333| Qdrant[qdrant]
```

Các service dùng chung mạng Compose `internal` và gọi nhau bằng tên service. Nginx chuyển tiếp `/health` và `/ask` đến agent. Compose chờ Redis và Qdrant healthy trước khi khởi động agent. Nét đứt biểu thị các kết nối đã cấu hình. Bản mock hiện chưa gọi Redis hoặc Qdrant khi xử lý `/ask`.

**Kết quả test qua Nginx**

| Request | Kết quả |
|---|---|
| `GET /health` | `200 OK`, JSON có `"status": "ok"` |
| `POST /ask` với câu hỏi `Explain microservices` | `200 OK`, JSON có `answer` từ mock LLM |

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment
- Kiểm tra trực tiếp [Agent đang chạy (/health)](https://agent-production-ea693941.up.railway.app/health) và [Kết nối Redis (/ready)](https://agent-production-ea693941.up.railway.app/ready). Cả hai trả HTTP 200.
- URL gốc dùng làm `BASE`: https://agent-production-ea693941.up.railway.app
- [Railway Dashboard của service agent](https://railway.com/project/e2ddb2b3-9e2d-4e1d-88d8-265da6da7e5c/service/bdba0e54-ccc1-432e-80f5-5dde06cf386f?environmentId=7442d028-74e2-4060-b1f3-9fc5825fd53b) dành cho tài khoản có quyền vào project.
- Agent Part 6 được build từ Dockerfile trong `06-lab-complete/`. Cấu hình, lệnh kiểm thử và bằng chứng nằm trong [DEPLOYMENT.md](DEPLOYMENT.md).

### Exercise 3.2: So sánh Railway và Render

| Cấu hình | Railway | Render |
|---|---|---|
| Build và start | [`railway.toml` của Part 6](06-lab-complete/railway.toml) chọn Dockerfile. Dockerfile cài dependencies và khởi động `uvicorn app.main:app` theo `PORT`. | [Blueprint mẫu](03-cloud-deployment/render/render.yaml) chọn Python runtime, khai báo `buildCommand` và `startCommand`. Khi áp dụng cho Part 6 cần dùng module `app.main:app`. |
| Health check | `[deploy].healthcheckPath = "/health"`. | `healthCheckPath: /health` trong cấu hình web service. |
| Redis và API key | Tạo Redis riêng trong cùng project. Service agent tham chiếu `REDIS_URL` của Redis và lấy API key từ Variables. | Blueprint mẫu khai báo Redis và sinh `AGENT_API_KEY` bằng `generateValue`. Khi triển khai Part 6 cần nối thêm `REDIS_URL` từ Redis vào web service. |

### Exercise 3.3: Pipeline Cloud Run

1. Cloud Build chạy theo trigger khi push lên `main`, cài dependencies rồi chạy pytest bằng Python 3.11.
2. Bước build đóng gói Docker image với hai tag `$COMMIT_SHA` và `latest`, sau đó đẩy cả hai tag lên registry.
3. Bước deploy dùng image theo commit để cập nhật Cloud Run tại `asia-southeast1`, chạy 1–10 instance và lấy secret từ Secret Manager.
4. `service.yaml` là manifest triển khai riêng, khai báo cổng 8000, concurrency 80, probe khởi động `/ready` và probe liveness `/health`.

## Part 4: API Security

### Exercise 4.1: API Key authentication

- Kiểm tra key: `POST /ask` gọi `Depends(verify_api_key)`. Hàm `verify_api_key()` đọc header `X-API-Key` và so sánh với giá trị lấy từ biến môi trường `AGENT_API_KEY` khi app khởi động.
- Key sai: App trả `403 Forbidden` với `Invalid API key.`. Nếu thiếu header hoặc key rỗng, app trả `401 Unauthorized`.
- Rotate key: Cập nhật `AGENT_API_KEY`, khởi động lại app và cập nhật key ở client. Phiên bản này chỉ chấp nhận một key tại một thời điểm.

**Output test:**
curl -H "X-API-Key: my-secret-key" -X POST  -H "Content-Type: application/json"    -d '{"question":"hello"}'    http://localhost:8000/ask
{"question":"hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}  
-> 127.0.0.1:52979 - "POST /ask HTTP/1.1" 200 OK

curl -X POST -H "Content-Type: application/json"   -d '{"question":"hello"}'  http://localhost:8000/ask
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
->  127.0.0.1:53797 - "POST /ask HTTP/1.1" 401 Unauthorized

### Exercise 4.2: JWT authentication

Gửi `POST /auth/token` với tài khoản demo `student` để lấy `access_token`. Dùng `Authorization: Bearer <token>` khi gọi `POST /ask`. 

**Output test(lệnh trong app.py)**: 
{"question":"what is docker?","answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!","usage":{"requests_remaining":9,"budget_remaining_usd":1.9e-05}}
-> 127.0.0.1:50537 - "POST /ask HTTP/1.1" 200 OK

### Exercise 4.3: Rate limiting

- Thuật toán: Sliding window log. Bộ giới hạn lưu thời điểm của từng request theo tài khoản, bỏ các mốc cũ hơn 60 giây rồi đếm số request còn lại.
- Hạn mức: User thường được 10 requests/phút, admin được 100 requests/phút, tính riêng theo tài khoản. Vượt hạn mức trả 429 Too Many Requests.
- Admin dùng hạn mức nào? Khi JWT hợp lệ có role="admin", app chọn rate_limiter_admin. Admin được miễn ngưỡng 10 requests/phút của user thường và vẫn chịu ngưỡng 100 requests/phút.

**Output test:**
{"question":"Test 1","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","usage":{"requests_remaining":9,"budget_remaining_usd":3.7e-05}}
{"question":"Test 2","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":8,"budget_remaining_usd":5.8e-05}}
{"question":"Test 3","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","usage":{"requests_remaining":7,"budget_remaining_usd":7.5e-05}}
{"question":"Test 4","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":6,"budget_remaining_usd":9.6e-05}}
{"question":"Test 5","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":5,"budget_remaining_usd":0.000117}}
{"question":"Test 6","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","usage":{"requests_remaining":4,"budget_remaining_usd":0.000133}}
{"question":"Test 7","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":3,"budget_remaining_usd":0.000154}}
{"question":"Test 8","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","usage":{"requests_remaining":2,"budget_remaining_usd":0.000172}}
{"question":"Test 9","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","usage":{"requests_remaining":1,"budget_remaining_usd":0.000191}}
{"question":"Test 10","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":0,"budget_remaining_usd":0.000212}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":57}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":57}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":57}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":57}}
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":57}}

-> 127.0.0.1:49684 - "POST /ask HTTP/1.1" 200 OK
    127.0.0.1:49686 - "POST /ask HTTP/1.1" 429 Too Many Requests

### Exercise 4.4: Cost guard implementation
Trước khi gọi agent, `check_budget()` kiểm tra chi phí đã ghi nhận trong ngày. Hạn mức là 1 USD mỗi tài khoản và 10 USD toàn hệ thống. App ghi cảnh báo khi tài khoản dùng từ 80% ngân sách, trả `402` khi tài khoản hết ngân sách và `503` khi toàn hệ thống hết ngân sách. Sau mỗi lần gọi, `record_usage()` cộng token đầu vào và đầu ra ước tính theo giá của từng loại token. Số liệu của bài lab nằm trong bộ nhớ.

Rate limit bảo vệ tốc độ xử lý, còn cost guard bảo vệ ngân sách. Một người có thể gửi chậm nhưng tích lũy chi phí cao, hoặc gửi dồn nhiều request rẻ và làm quá tải hệ thống. Hai cơ chế xử lý hai tình huống này.

## Part 5: Scaling & Reliability

### Exercise 5.1: Health checks

`GET /health` là liveness probe, cho biết tiến trình còn hoạt động. `GET /ready` là readiness probe, cho biết agent có thể nhận lưu lượng. Bản develop dùng cờ `_is_ready`. Bản production kiểm tra Redis khi đang dùng Redis và trả `503` nếu mất kết nối. Kiểm thử bản develop sau khi khởi động cho kết quả `/health` → `200`, `/ready` → `200`.

### Exercise 5.2: Graceful shutdown

Uvicorn nhận `SIGTERM`, ngừng nhận kết nối mới và đợi request đang xử lý hoàn tất trước khi chạy phần shutdown của `lifespan`. Trong Ubuntu WSL, mình gửi `SIGTERM` khoảng 0,5 giây sau khi gọi `/ask`. Request vẫn trả `200 OK`, log ghi `Shutdown complete` và tiến trình thoát với mã `0`.

### Exercise 5.3: Stateless design

Mỗi instance có RAM riêng. Nếu instance A giữ lịch sử trong RAM, instance B không đọc được lịch sử đó khi nhận lượt tiếp theo. Bản production trong stack Compose lưu session theo `session_id` vào Redis dùng chung, nên các replica đọc cùng một lịch sử. Bản demo có chế độ dự phòng trong RAM khi Redis không sẵn sàng lúc khởi động. Chế độ đó chỉ giữ state cục bộ.

### Exercise 5.4: Load balancing

Chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` trong `05-scaling-reliability/production/`. `docker compose ps` xác nhận cả ba replica agent và Redis đều `healthy`. Nginx nhận request tại `localhost:8080` và chuyển tiếp `/chat` đến các replica trên cổng nội bộ `8000`.

### Exercise 5.5: Test stateless

`python test_stateless.py` gửi năm câu hỏi qua Nginx trong cùng một session. `served_by` lần lượt là `instance-4ffce1`, `instance-fe8631`, `instance-b58c68`, `instance-4ffce1`, `instance-fe8631`. Lịch sử trả về đủ **10 tin nhắn** gồm năm câu hỏi và năm câu trả lời. Kết quả xác nhận cùng một session được duy trì khi request đi qua ba replica. Phép thử này giữ cả ba replica chạy.

Đã dọn stack bằng `docker compose -p k5-day14-scaling down` sau kiểm thử.

## Part 6: Final Project (CP5)

Kết quả chạy `check_production_ready.py` bằng Python 3.11 trong Ubuntu WSL với Docker:

```text
📋 Checklist Deliverable
    ✅ Dockerfile (multi-stage, < 500 MB)
    ✅ docker-compose.yml (agent + redis)
    ✅ .dockerignore
    ✅ Health check endpoint (GET /health)
    ✅ Readiness endpoint (GET /ready)
    ✅ API Key authentication
    ✅ Rate limiting
    ✅ Cost guard
    ✅ Config từ environment variables
    ✅ Structured logging
    ✅ Graceful shutdown
    ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
Result: 12/12 tiêu chí đạt · 41/41 checks passed
🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
```

Khi Redis mất kết nối, `/health` vẫn trả `200` vì tiến trình API còn hoạt động. `/ready` trả `503` để hệ thống điều phối biết agent chưa sẵn sàng nhận lưu lượng. Bài thử `SIGTERM` xác nhận request đang xử lý vẫn trả `200` và tiến trình thoát với mã `0`.
