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
- URL: https://your-app.railway.app
- Screenshot: [Link to screenshot in repo]

## Part 4: API Security

### Exercise 4.1-4.3: Test results
[Paste your test outputs]

### Exercise 4.4: Cost guard implementation
[Explain your approach]

## Part 5: Scaling & Reliability

### Exercise 5.1-5.5: Implementation notes
[Your explanations and test results]
