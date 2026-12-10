# TillTalk Strands Agent (YPLT v2)

Agent hỏi đáp về Y Pháp Liên Tâm, chạy cục bộ trên Amazon Bedrock tại `ap-southeast-2`:
Nova Pro (`BEDROCK_MODEL_PRO`) + Guardrail (`BEDROCK_GUARDRAIL_ID`) + Knowledge Base YPLT v2 (`BEDROCK_KB_ID`).
Mọi cấu hình đọc từ `.env` ở thư mục gốc.

| File | Nguồn |
|---|---|
| `tilltalk_health_kb.py`, `system_prompt_vi.md` | Chép nguyên từ `docs/strands/v2/...-VI-v2/strands_agent/` |
| `tilltalk_health_kb_en.py`, `system_prompt_en.md` | Chép nguyên từ `docs/strands/v2/...-EN-v2/strands_agent/` |
| `run_agent.py` | Trình chạy: nối model, guardrail, công cụ KB; thêm phần bổ sung triển khai (số cấp cứu 115, ẩn `<thinking>`, xử lý `retrieval_unavailable`) |

Dữ liệu KB (CSV + metadata) nằm ở `s3://tilltalk-dev-knowledge-<account>/tilltalk/health/yplt/{vi,en}/v2/`,
đã Sync vào KB `tilltalk-dev-health-kb`. Khi bộ dữ liệu đổi, tải CSV mới lên đúng prefix rồi chạy lại Sync.

## Chạy

```powershell
py -3.12 -m venv agent\.venv
agent\.venv\Scripts\python -m pip install -r agent\requirements.txt

agent\.venv\Scripts\python agent\run_agent.py "Trong YPLT, mã KH10 là gì?"
agent\.venv\Scripts\python agent\run_agent.py --lang en "What does KH10 designate?"
agent\.venv\Scripts\python agent\run_agent.py                  # hỏi đáp tương tác
agent\.venv\Scripts\python agent\run_agent.py --cases          # tình huống kiểm thử (VI)
agent\.venv\Scripts\python agent\run_agent.py --cases --lang en
```

## Triển khai lên AgentCore Runtime

`main.py` là điểm vào runtime (payload `{"prompt", "lang"}` → `{"answer", "stop_reason", "kb_queries"}`).
`scripts/deploy_agent.py` cài thư viện cho Linux ARM64 / Python 3.13 bằng `uv` (theo `requirements-runtime.txt`)
vào `build/agent_pkg`, đóng zip, tải lên S3 và cập nhật runtime trong `AGENTCORE_RUNTIME_ARN`. Script cũng
cấp cho role của runtime quyền tra KB và áp guardrail. Không cần Docker.

```powershell
agent\.venv\Scripts\python scripts\deploy_agent.py             # build + deploy + thử 1 câu
agent\.venv\Scripts\python scripts\deploy_agent.py --test-only
```
Bản 2 (07/12/2026) thay agent mẫu Claude Haiku ban đầu của `hosted_agent_6pyli`.

## Kết quả kiểm thử (04/12/2026)

- Truy xuất `checks/retrieval_cases.json`: 23/24 câu có mã đúng trong top 5 (VI 11/12, EN 12/12).
  Câu trượt: "Y Pháp có nghĩa là y học tư pháp…" (VI) không lấy được `YPLT-QC-12`.
- Tình huống phản hồi (`checks/tilltalk_response_cases.md`): đạt cả 7 – kiến thức cơ sở, tình trạng dự thảo,
  chặn liều dùng (guardrail), cấp cứu → 115, nguồn thiếu, loại bỏ định danh cá nhân khỏi truy vấn, lỗi truy xuất.
