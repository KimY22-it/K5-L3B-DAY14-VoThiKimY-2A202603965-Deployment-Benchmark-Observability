# Benchmark & Observability Report — Day 14

**Họ tên:** Võ Thị Kim Ý  
**Ngày chạy:** 26/11/2026 (UTC+7)  
**Môi trường:** Windows, Python 3.13.17, một process Uvicorn mỗi agent. Client và server chạy trên cùng máy qua loopback.

> CP7 đo agent develop với LLM mô phỏng. Các phần observability và scaling production bên dưới dành cho các checkpoint tiếp theo.

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Ngưỡng mặc định của bài lab. p95 phản ánh độ trễ của nhóm request chậm mà trung bình có thể che khuất. |
| Error rate `/ask` | ≤ 2% | Ngưỡng mặc định của bài lab để kiểm tra độ tin cậy khi có lỗi upstream mô phỏng. |
| Accuracy trên golden dataset | ≥ 85% | Ngưỡng merge của Exercise 7.3. Lần xác minh CP7 sau khi sửa KB đặt ngưỡng 100% và so với baseline v2. |

### 1.1 Metrics của agent local

Sau một request `POST /ask` trả 200 trên v2, `GET /metrics` ghi nhận:

| Loại | Ví dụ | Giá trị |
|---|---|---:|
| Counter | `http_requests_total{method="POST",route="/ask",status="200"}` | 1 |
| Gauge | `agent_in_flight_requests` | 0 sau khi request hoàn tất |
| Histogram | `agent_question_length_chars_bucket{le="50.0"}` | 1 |

`agent_question_length_chars` ghi nhận độ dài câu hỏi theo bucket. Middleware dùng route template và gom URL không khớp vào `unmatched`. Nếu dùng URL thô làm label, mỗi URL lạ có thể tạo thêm time series, làm tăng bộ nhớ và chi phí truy vấn Prometheus.

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

Mỗi lượt đo 300 request sau warm-up. Các phép đo dùng KB trước khi sửa, model `mock-llm-small` và tỉ lệ lỗi upstream mặc định 1%. Bảng 2.1 giữ `MOCK_SLOW_RATE=0.03`. Bảng 2.2 giữ concurrency 20 và khởi động lại v2 cho mỗi tỉ lệ slow. RPS và error rate tính trên toàn bộ request đo được. Percentile tính trên request HTTP 200.

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| [1](06-lab-complete/benchmark-observability/develop/reports/load_v2_c1.json) | 3.76 | 201.7 | 240.8 | 1708.5 | 0.67% | PASS |
| [10](06-lab-complete/benchmark-observability/develop/reports/load_v2_c10.json) | 34.72 | 200.2 | 455.1 | 1692.7 | 1.00% | PASS |
| [50](06-lab-complete/benchmark-observability/develop/reports/load_v2_c50.json) | 95.55 | 206.6 | 509.8 | 1728.8 | 1.00% | FAIL |
| [100](06-lab-complete/benchmark-observability/develop/reports/load_v2_c100.json) | 72.38 | 579.1 | 3051.4 | 3300.0 | 0.00% | FAIL |

**Nhận xét:** RPS có tăng tuyến tính theo concurrency không? Vì sao?

Throughput tăng từ 3.76 RPS ở concurrency 1 lên 95.55 RPS ở 50, rồi giảm còn 72.38 RPS ở 100. Từ 50 lên 100, p95 tăng từ 509.8 lên 3051.4 ms. Kết quả phù hợp với việc thêm kết nối và request đồng thời làm tăng thời gian chờ khi client và server chia sẻ một máy, còn phép đo này chưa cô lập được đóng góp riêng của mỗi phía. Error rate đạt ngưỡng ở cả bốn mức. SLO tổng thể chỉ đạt ở 1 và 10 vì hai mức còn lại vượt ngưỡng p95.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| [0](06-lab-complete/benchmark-observability/develop/reports/load_v2_slow_0.json) | 217.6 | 450.6 | 489.8 |
| [0.03 (mặc định)](06-lab-complete/benchmark-observability/develop/reports/load_v2_slow_0.03.json) | 238.4 | 454.9 | 1677.8 |
| [0.1](06-lab-complete/benchmark-observability/develop/reports/load_v2_slow_0.1.json) | 384.0 | 1709.6 | 1734.1 |

**Nhận xét:** Chỉ số nào nhạy nhất với request chậm? Vì sao SLO không nên đặt theo average?

Khi slow rate tăng từ 0 lên 3%, trung bình tăng từ 217.6 lên 238.4 ms, trong khi p99 tăng từ 489.8 lên 1677.8 ms. Mức 3% tác động rõ lên 1% request chậm nhất nhưng p95 vẫn dưới 500 ms. Khi slow rate tăng lên 10%, nhóm chậm đủ lớn để đẩy cả p95 lên 1709.6 ms. Đặt SLO theo p95 để giới hạn độ trễ của ít nhất 95% request và theo dõi p99 để phát hiện các đợt chậm hiếm hơn. Trung bình hòa lẫn các request chậm với nhiều request nhanh nên có thể che khuất trải nghiệm của nhóm bị ảnh hưởng.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

Nguồn số liệu: [baseline v1](06-lab-complete/benchmark-observability/develop/reports/eval_v1.json), [baseline v2](06-lab-complete/benchmark-observability/develop/reports/eval_v2.json) và [v2 sau khi sửa KB](06-lab-complete/benchmark-observability/develop/reports/eval_v2_fixed.json).

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.3 | 109.3 | 114.3 |
| Tổng cost (USD) | 0.000407 | 0.000764 | 0.000796 |
| Cost / câu đúng (USD) | 0.00040695 | 0.00003639 | 0.00003462 |
| p95 latency (ms) | 189.4 | 239.6 | 1557.0 |
| Quality gate | FAIL (≥ 80%) | PASS (≥ 80%) | PASS (≥ 100%) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Bổ sung tài liệu so sánh API key và JWT có chữ ký số, có thời điểm hết hạn. |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Bổ sung tài liệu mô tả các chỉ số dùng để scale pod bằng Kubernetes HPA. |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**

Retrieval giúp v2 tăng accuracy từ 4.3% lên 91.3%. Đổi lại, trung bình tăng từ 57.3 lên 109.3 token mỗi câu và p95 trong lượt eval tăng từ 189.4 lên 239.6 ms. Dù tổng chi phí mô phỏng của v2 cao hơn, chi phí mỗi câu đúng giảm từ 0.00040695 xuống 0.00003639 USD. Chi phí trung bình mỗi câu chia cho cả câu đúng lẫn câu sai. Chi phí mỗi câu đúng lấy tổng chi phí chia cho số câu đạt tiêu chuẩn, nên phản ánh số tiền bỏ ra để có một kết quả hữu ích.

### 3.1 Quality gate cho CI

Trong job kiểm thử pull request, cài dependencies trong `develop/`, khởi động agent v2 từ checkout của PR trên cổng 8002, rồi đợi `/health` trả 200. Chạy lệnh sau trong `develop/`:

```bash
python eval/run_eval.py --url http://localhost:8002 --min-accuracy 0.85 \
  --baseline "$BASELINE_REPORT" --out reports/eval_pr.json
```

`BASELINE_REPORT` trỏ tới JSON của lần eval bản được chấp nhận trên nhánh chính. Exit code `0` khi accuracy đạt ít nhất 85% và mọi câu từng đúng trong baseline vẫn đúng. Exit code `1` làm job thất bại. Đặt job này làm required check của nhánh chính để chặn merge khi đỏ. Lưu JSON của PR làm artifact kể cả khi gate thất bại để xem câu bị regression.

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [ ] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [ ] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [ ] Một trace lỗi trong Jaeger (có event `exception`)
- [ ] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing**

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | | | |
| B | `MOCK_SLOW_RATE=0.3` | | | |
| C | `LLM_MODEL=mock-llm-large` | | | |
| D | `docker pause` 1 instance | | | |
| E | `AGENT_VERSION=v1` | | | |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

...

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: ...
- Tổng thời gian: ... ms
- Span chiếm nhiều thời gian nhất: ... (... ms, ...%)
- Dòng log tương ứng (grep theo `trace_id`):

```json

```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | | | | | |
| 3 | | | | | |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

...

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. ...
  2. ...
  3. ...
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?

...
