# Benchmark & Observability Report — Day 14

**Họ tên:** Võ Thị Kim Ý  
**Ngày chạy:** 26/11/2026 (UTC+7)  
**Môi trường:** Windows, Python 3.13.17, một process Uvicorn mỗi agent. Client và server chạy trên cùng máy qua loopback.

> CP7 đo agent develop trên Windows. CP8 đo stack production cục bộ trong Docker Desktop. Cả hai dùng LLM mô phỏng.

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

Throughput tăng từ 3.76 RPS ở concurrency 1 lên 95.55 RPS ở 50, rồi giảm còn 72.38 RPS ở 100. Từ 50 lên 100, p95 tăng từ 509.8 lên 3051.4 ms. Ở mức 100, client và server chạy chung máy nên cả hai có thể góp phần làm thời gian chờ tăng. Kết quả này chưa đủ để xác định bên nào là nút thắt. Error rate đạt ngưỡng ở cả bốn mức. SLO tổng thể chỉ đạt ở 1 và 10 vì hai mức còn lại vượt ngưỡng p95.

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

Retrieval giúp v2 tăng accuracy từ 4.3% lên 91.3%. Đổi lại, trung bình tăng từ 57.3 lên 109.3 token mỗi câu và p95 trong lượt eval tăng từ 189.4 lên 239.6 ms. Dù tổng chi phí mô phỏng của v2 cao hơn, chi phí mỗi câu đúng giảm từ 0.00040695 xuống 0.00003639 USD. Nếu chia chi phí cho tất cả câu trả lời, câu sai cũng được tính như câu đúng. Mình dùng tổng chi phí chia cho số câu đúng để so hai phiên bản.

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

- [Dashboard Grafana chụp khi chạy lại kịch bản mô phỏng lỗi](screenshots/grafana-dashboard.png) hiển thị 4.0 request/s, error rate 24.23%, p95 1.92 giây, 7 request đang xử lý và 3 replica. Các số trong bảng scaling ở mục 5 lấy từ hai lượt Locust riêng.
- [Trace chậm trong Jaeger](screenshots/jaeger-slow-trace.png) hiển thị timeline của request và span gọi LLM.
- [Trace lỗi trong Jaeger](screenshots/jaeger-error-trace.png) hiển thị HTTP 503 và event `exception`.
- [Prometheus Alerts chụp khi chạy lại](screenshots/prometheus-alert-firing.png) ghi lại `AgentHighErrorRate` và `AgentHighLatencyP95` cùng firing.

Stack chạy với project Compose `k5-day14-observability`. Lúc đầu container lỗi import Uvicorn. Sau khi chuyển dependencies vào `/opt/venv` và copy thư mục đó sang runtime, agent khởi động được.

**Đọc dashboard (Exercise 7.4).** Ở mẫu Prometheus lúc 22:04:30 UTC+7, trên lượt tải quan sát có hai replica, p95 của `/ask` là **294.50 ms** và trung bình là **232.30 ms**. Cặp replica xử lý **31.55** và **30.89 request/s**, cho thấy lưu lượng gần cân bằng tại thời điểm đó. Input đạt **4571.82 token/s**, output đạt **2427.49 token/s**. Input gồm câu hỏi, prompt và tài liệu do v2 truy xuất, còn output chỉ gồm câu trả lời. Nginx trả **404** cho `/metrics` vì Prometheus scrape trực tiếp qua mạng nội bộ Docker.

### 4.2 Thí nghiệm "phá hệ thống"

A và B được bật cùng lúc trong một lần tạo lại ba replica, dưới tải Locust 30 user. Mình giữ cả hai thiết lập để xem hai alert cùng firing. Thời gian được đo từ lúc áp dụng cấu hình đến lần đầu Prometheus API báo `firing`, với chu kỳ đọc khoảng 4 giây. `promtool test rules` báo `SUCCESS`.

Rule production dùng error rate trên 5% liên tục 1 phút và p95 trên 1 giây liên tục 2 phút. Hai rule dùng cửa sổ dữ liệu 1 phút, với scrape và evaluation mỗi 5 giây.

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | 102 giây | Error rate · 19.74% khi ghi nhận firing |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | 150 giây | Latency p95 · 1.889 giây khi ghi nhận firing |
| C | `LLM_MODEL=mock-llm-large` | Ngoài hai thí nghiệm đã chọn | — | — |
| D | `docker pause` 1 instance | Ngoài hai thí nghiệm đã chọn | — | — |
| E | `AGENT_VERSION=v1` | Phân tích theo đề bài | — | Retrieval hit ratio và eval theo phiên bản |

Các thời gian và giá trị trong bảng lấy từ lượt đo ban đầu qua Prometheus API. Khi xác nhận A và B cùng firing ở lượt đó, error rate là **17.99%** và p95 là **1.889 giây**. Ảnh do học viên chụp ở lượt chạy lại cũng cho thấy cả hai alert cùng firing.

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

Chạy golden dataset định kỳ và khi deploy, theo dõi accuracy theo phiên bản và so với baseline đã chấp nhận. Dùng quality gate để chặn bản có regression, sau đó theo dõi các tín hiệu như retrieval hit ratio và đánh giá của người dùng. Agent v1 vẫn có thể trả HTTP 200 và đáp ứng SLO kỹ thuật dù nội dung sai.

### 4.3 Debug bằng trace

**Trace chậm chụp khi chạy lại.** `66e54dfc39e836cd4ad1c4c7d7bd2499`, root `POST /ask` trả HTTP 200 trong **1710.839 ms**. Span `chat mock-llm-small` mất **1692.139 ms** (98.9% thời gian root), còn `agent.retrieve_context` mất **15.436 ms**. Dòng `llm_call` có cùng trace ID:

```json
{"ts":"2026-11-26T15:30:24.334180+00:00","level":"INFO","service":"observable-agent","instance":"75d508daa5bf","event":"llm_call","trace_id":"66e54dfc39e836cd4ad1c4c7d7bd2499","span_id":"b459617315068c69","request_id":"7713df97db4a","model":"mock-llm-small","agent_version":"v2","input_tokens":83,"output_tokens":44,"cost_usd":0.000039,"llm_ms":1691.3}
```

**Trace lỗi chụp khi chạy lại.** `febcd455de17a4f4b8aa7fea469f7ede`, root `POST /ask` mất **98.810 ms** và trả HTTP **503**. Span `chat mock-llm-small` mất **76.556 ms** và có event `exception` do upstream mock trả lỗi. Dòng `llm_error` có cùng trace ID:

```json
{"ts":"2026-11-26T15:30:21.952050+00:00","level":"INFO","service":"observable-agent","instance":"b373eb4d1905","event":"llm_error","trace_id":"febcd455de17a4f4b8aa7fea469f7ede","span_id":"396a757e8452126d","request_id":"aa5d38106d4d","error":"Upstream LLM error: 503 Service Unavailable (mock)"}
```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

Hai lượt chạy cùng tốc độ tăng 10 user/giây và dùng cấu hình mock mặc định. Lệnh headless thêm `--no-deps` để Compose giữ số replica đã đặt. Đã xác minh số agent trước và sau mỗi lượt. Bảng lấy dòng `POST /ask` trong CSV.

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| [1](benchmark-results/scale_1_stats.csv) | 59.90 | 190 | 270 | 1700 | 67/7164 (0.94%) |
| [3](benchmark-results/scale_3_stats.csv) | 60.70 | 190 | 220 | 1700 | 76/7261 (1.05%) |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

Scale từ 1 lên 3 instance giảm p95 **50 ms**, nhưng throughput chỉ tăng từ **59.90** lên **60.70 request/s** và p99 giữ ở **1700 ms**. Với 100 người dùng có thời gian nghỉ giữa các request, bài đo này chưa chứng minh được trần throughput của ba replica. Trace chậm cho thấy phần lớn độ trễ nằm ở lời gọi LLM mô phỏng. Thêm replica có thể giảm chờ trong agent, còn độ trễ của từng lời gọi upstream vẫn hiện rõ ở p99. Các lỗi trong báo cáo Locust là HTTP 503 với tỉ lệ gần mức mô phỏng 1%.

---

## 6. Kết luận

1. p95 và p99 cho thấy ảnh hưởng của nhóm request chậm mà latency trung bình có thể che khuất. Cần giữ cùng workload khi so sánh các lần đo.
2. Trace và log chung `trace_id` giúp xác định lời gọi upstream chiếm thời gian hoặc phát sinh HTTP 503.
3. Scale replica có thể cải thiện p95 nhưng độ trễ upstream vẫn chi phối p99. Eval và chi phí trên mỗi câu đúng bổ sung thông tin về chất lượng mà metrics hạ tầng không đo.

Nếu đưa agent lên production, bổ sung synthetic check qua Nginx và alert theo tỉ lệ 502/504 ở tầng proxy. Chạy eval định kỳ theo phiên bản để phát hiện giảm chất lượng sau deploy.
