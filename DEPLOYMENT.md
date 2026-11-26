# Deployment Information

## Public URL

URL gốc dùng làm `BASE`: https://agent-production-ea693941.up.railway.app

Mở [`/health`](https://agent-production-ea693941.up.railway.app/health) để kiểm tra agent hoặc [`/ready`](https://agent-production-ea693941.up.railway.app/ready) để kiểm tra kết nối Redis. App trả HTTP 404 ở đường dẫn gốc `/` vì chưa khai báo route này.

## Platform

Railway, project `day14-agent`, environment `production`. Agent build từ [Dockerfile](06-lab-complete/Dockerfile) với [railway.toml](06-lab-complete/railway.toml). Redis là service riêng trong cùng project. Domain public định tuyến tới cổng `8000`. [Deployment đã kiểm thử](https://railway.com/project/e2ddb2b3-9e2d-4e1d-88d8-265da6da7e5c/service/bdba0e54-ccc1-432e-80f5-5dde06cf386f?id=cffd2672-1bf9-4936-81d9-af33e6c005f7).

## Test Commands

Chạy trong Git Bash hoặc WSL. Nhập API key đã đặt trong Variables của agent. `read -s` ẩn key khi nhập.

```bash
BASE='https://agent-production-ea693941.up.railway.app'
read -rsp 'AGENT_API_KEY: ' AGENT_API_KEY
printf '\n'

printf 'GET /health: '
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
printf 'GET /ready: '
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
printf 'POST /ask without key: '
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
printf 'POST /ask with key: '
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'
unset AGENT_API_KEY
```

| Phép thử | Mã mong đợi | Kết quả public |
|---|---:|---|
| `GET /health` | 200 | 200 |
| `GET /ready` | 200 | 200 |
| `POST /ask` thiếu key | 401 | 401 |
| `POST /ask` có key | 200 | 200 |

## Environment Variables Set

Các biến cần cấu hình khi triển khai:

- `PORT` được Uvicorn đọc khi khởi động. Container đã được xác nhận lắng nghe trên cổng 8000.
- `ENVIRONMENT=production`.
- `REDIS_URL` tham chiếu URL nội bộ của Redis trong cùng project, ví dụ `${{Redis.REDIS_URL}}` nếu service tên `Redis`.
- `AGENT_API_KEY` đặt trực tiếp trong Variables của service agent.
- `RATE_LIMIT_PER_MINUTE` và `DAILY_BUDGET_USD` dùng giá trị mặc định của app hoặc đặt trong Variables.

## Screenshots

- [Railway Dashboard của service agent](https://railway.com/project/e2ddb2b3-9e2d-4e1d-88d8-265da6da7e5c/service/bdba0e54-ccc1-432e-80f5-5dde06cf386f?environmentId=7442d028-74e2-4060-b1f3-9fc5825fd53b) dành cho tài khoản có quyền vào project.
- [Ảnh chụp Railway Dashboard](screenshots/dashboard.png) hiển thị agent và Redis đang online trong môi trường production.
- [Ảnh chụp Railway Deployments](screenshots/running.png) hiển thị domain public và trạng thái **ACTIVE / Deployment successful**.
- [Kết quả bốn request HTTP](screenshots/test.png) được kết xuất từ đầu ra kiểm thử thực tế.
