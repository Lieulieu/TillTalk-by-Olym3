"""Điểm vào AgentCore Runtime cho TillTalk Strands Agent (YPLT v2).

Payload vào:  {"prompt": "câu hỏi", "lang": "vi" | "en", "recent": ["câu hỏi trước", ...]}
              recent (tùy chọn): tối đa 3 câu hỏi gần nhất trong ngày, chỉ dùng khi phiên chưa có ngữ cảnh
              (máy chủ đã quên sau 15 phút nghỉ). Chỉ là câu hỏi, không có câu trả lời cũ.
Kết quả ra:   {"answer": "...", "stop_reason": "...", "kb_queries": 1, "follow_ups": ["...", "..."]}

Cấu hình lấy từ biến môi trường của runtime (đặt bởi scripts/deploy_agent.py):
AWS_REGION, BEDROCK_MODEL_PRO, BEDROCK_KB_ID, BEDROCK_GUARDRAIL_ID, BEDROCK_GUARDRAIL_VERSION.
"""
from bedrock_agentcore import BedrockAgentCoreApp
from starlette.responses import JSONResponse
from starlette.routing import Route

import run_agent

MAX_PROMPT = 800          # ký tự; câu dài hơn bị cắt để giới hạn chi phí
MAX_RECENT, RECENT_LEN = 3, 200
RECENT_HEAD = {'vi': ('Trước đó trong hôm nay, người dùng đã hỏi:', 'Câu hỏi hiện tại:'),
               'en': ('Earlier today the user asked:', 'Current question:')}
app = BedrockAgentCoreApp()
_agents = {}              # mỗi phiên AgentCore chạy trong microVM riêng; giữ agent theo ngôn ngữ để nhớ ngữ cảnh


def _agent(session_id, lang):
    key = (session_id, lang)
    if key not in _agents:
        _agents[key] = run_agent.build_agent(lang)
    return _agents[key]


def _with_recent(agent, q, recent, lang):
    """Nối lại mạch khi phiên mới (chưa có tin nhắn): chèn các câu hỏi trước đó của người dùng."""
    if getattr(agent, 'messages', None) or not isinstance(recent, list):
        return q
    items = [str(x).strip()[:RECENT_LEN] for x in recent if isinstance(x, str) and str(x).strip()][-MAX_RECENT:]
    if not items:
        return q
    head, tail = RECENT_HEAD[lang]
    return head + '\n' + '\n'.join('- ' + x for x in items) + '\n\n' + tail + ' ' + q


@app.entrypoint
def invoke(payload, context=None):
    q = str(payload.get('prompt') or '').strip()[:MAX_PROMPT]
    lang = 'en' if payload.get('lang') == 'en' else 'vi'
    sid = getattr(context, 'session_id', None) or 'default'
    if payload.get('warm'):          # trang vừa mở: khởi động phiên, nạp thư viện, không gọi model
        _agent(sid, lang)
        return {'answer': '', 'stop_reason': 'warm', 'kb_queries': 0}
    if not q:
        return {'answer': '', 'stop_reason': 'empty', 'kb_queries': 0}
    agent = _agent(sid, lang)
    answer, queries, stop = run_agent.ask(agent, _with_recent(agent, q, payload.get('recent'), lang))
    answer, follow_ups = run_agent.split_followups(answer, q)
    if str(stop) == 'guardrail_intervened' or not queries:   # bị chặn hoặc không tra tư liệu (vd. cấp cứu)
        follow_ups = []
    return {'answer': answer, 'stop_reason': str(stop), 'kb_queries': len(queries), 'follow_ups': follow_ups}


async def warmup(request):
    """Nạp sẵn thư viện nặng khi runtime khởi động."""
    import strands.models.bedrock  # noqa: F401
    return JSONResponse({'status': 'warm'})


app.router.routes.append(Route('/warmup', warmup, methods=['POST']))

if __name__ == '__main__':
    app.run()
