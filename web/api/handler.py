"""API cho trang web TillTalk (Lambda sau API Gateway HTTP API, đường dẫn /api/*).

POST /api/chat       {"prompt", "lang": "vi"|"en", "session", "recent"?}  -> {"answer", "blocked", "follow_ups"}
GET  /api/stt-url    ?lang=vi-VN|en-US&rate=16000            -> {"url"}  (WebSocket Transcribe đã ký, hạn 5 phút)
POST /api/warm       {"lang", "session"}                       -> 204  (khởi động sẵn phiên agent)
POST /api/feedback   {"session", "vote": "up"|"down"}         -> 204
Tài khoản, đặt lịch phòng khám, trang quản lý cho phòng khám: xem booking.py (/api/auth/*, /api/appointments, /api/clinic/*).

Không ghi nội dung câu hỏi hay câu trả lời vào log: chỉ ghi số liệu (độ dài, độ trễ, kết quả).
"""
import base64
import json
import logging
import os
import re
import time

import boto3
from botocore.auth import SigV4QueryAuth
from botocore.awsrequest import AWSRequest
from botocore.config import Config

import booking

REGION = os.environ.get('AWS_REGION', 'ap-southeast-2')
RUNTIME_ARN = os.environ['AGENT_RUNTIME_ARN']
MAX_PROMPT = 800
SESSION = re.compile(r'^[A-Za-z0-9-]{20,64}$')
STT_LANGS = {'vi-VN', 'en-US'}

log = logging.getLogger()
log.setLevel(logging.INFO)
agentcore = boto3.client('bedrock-agentcore', region_name=REGION,
                         config=Config(read_timeout=27, connect_timeout=3, retries={'max_attempts': 1}))


def _invoke(session, payload, wait_s=12):
    """Gọi agent; nếu phiên đang bận (vd. đang làm nóng) thì chờ và thử lại trong tối đa wait_s giây."""
    deadline = time.time() + wait_s
    delay = 0.5
    while True:
        try:
            r = agentcore.invoke_agent_runtime(agentRuntimeArn=RUNTIME_ARN, runtimeSessionId=f'tilltalk-web-{session}',
                                               payload=json.dumps(payload).encode())
            return json.loads(r['response'].read() or b'{}')
        except agentcore.exceptions.RetryableConflictException:
            if time.time() + delay > deadline:
                raise
            time.sleep(delay)
            delay = min(delay * 1.5, 2)


def _resp(code, body=None):
    return {'statusCode': code,
            'headers': {'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store'},
            'body': '' if body is None else json.dumps(body, ensure_ascii=False)}


def _body(event):
    raw = event.get('body') or '{}'
    if event.get('isBase64Encoded'):
        raw = base64.b64decode(raw).decode('utf-8')
    data = json.loads(raw)
    return data if isinstance(data, dict) else {}


def chat(data):
    prompt = str(data.get('prompt') or '').strip()
    lang = 'en' if data.get('lang') == 'en' else 'vi'
    session = str(data.get('session') or '')
    if not prompt or len(prompt) > MAX_PROMPT or not SESSION.match(session):
        return _resp(400, {'error': 'bad_request'})
    t = time.time()
    recent = data.get('recent')
    recent = [x.strip()[:200] for x in recent if isinstance(x, str) and x.strip()][-3:] if isinstance(recent, list) else []
    payload = {'prompt': prompt, 'lang': lang}
    if recent:
        payload['recent'] = recent      # không ghi vào nhật ký
    out = _invoke(session, payload)
    stop = out.get('stop_reason', '')
    log.info(json.dumps({'route': 'chat', 'lang': lang, 'q_len': len(prompt), 'ms': int((time.time() - t) * 1000),
                         'stop': stop, 'kb_queries': out.get('kb_queries'), 'recent': len(recent)}))
    fu = [str(x)[:90] for x in (out.get('follow_ups') or [])][:2]
    return _resp(200, {'answer': out.get('answer', ''), 'blocked': stop == 'guardrail_intervened', 'follow_ups': fu})


def warm(data):
    """Khởi động sẵn phiên AgentCore khi trang vừa mở để câu hỏi đầu không phải chờ."""
    lang = 'en' if data.get('lang') == 'en' else 'vi'
    session = str(data.get('session') or '')
    if not SESSION.match(session):
        return _resp(400, {'error': 'bad_request'})
    t = time.time()
    try:
        _invoke(session, {'warm': True, 'lang': lang}, wait_s=6)
    except agentcore.exceptions.RetryableConflictException:
        pass                     # phiên đang bận tức là đã chạy sẵn: coi như làm nóng xong
    log.info(json.dumps({'route': 'warm', 'lang': lang, 'ms': int((time.time() - t) * 1000)}))
    return _resp(204)


def stt_url(params):
    lang = params.get('lang', 'vi-VN')
    try:
        rate = int(params.get('rate', '16000'))
    except ValueError:
        rate = 0
    if lang not in STT_LANGS or not 8000 <= rate <= 48000:
        return _resp(400, {'error': 'bad_request'})
    creds = boto3.Session().get_credentials().get_frozen_credentials()
    url = (f'https://transcribestreaming.{REGION}.amazonaws.com:8443/stream-transcription-websocket'
           f'?language-code={lang}&media-encoding=pcm&sample-rate={rate}')
    req = AWSRequest(method='GET', url=url)
    SigV4QueryAuth(creds, 'transcribe', REGION, expires=300).add_auth(req)
    log.info(json.dumps({'route': 'stt-url', 'lang': lang, 'rate': rate}))
    return _resp(200, {'url': 'wss://' + req.url[len('https://'):]})


def feedback(data):
    vote = data.get('vote')
    if vote not in ('up', 'down'):
        return _resp(400, {'error': 'bad_request'})
    log.info(json.dumps({'route': 'feedback', 'vote': vote, 'lang': data.get('lang')}))
    return _resp(204)


def event_route(data):
    """Đếm thao tác giao diện (chia sẻ, đọc to, hỏi tiếp) để đo chức năng; không nhận nội dung."""
    name = data.get('name')
    if name not in ('share_zalo', 'share_messenger', 'share_copy', 'auto_read', 'followup', 'simpler', 'voice_edit', 'clear',
                    'menu', 'book_open'):
        return _resp(400, {'error': 'bad_request'})
    log.info(json.dumps({'route': 'event', 'name': name, 'lang': data.get('lang')}))
    return _resp(204)


BOOKING_ROUTES = set(booking.ROUTES)


def handler(event, context):
    route = event.get('routeKey', '')
    try:
        if route == 'POST /api/chat':
            return chat(_body(event))
        if route == 'POST /api/warm':
            return warm(_body(event))
        if route == 'GET /api/stt-url':
            return stt_url(event.get('queryStringParameters') or {})
        if route == 'POST /api/feedback':
            return feedback(_body(event))
        if route == 'POST /api/event':
            return event_route(_body(event))
        if route in BOOKING_ROUTES:
            return booking.handle(event)
        return _resp(404, {'error': 'not_found'})
    except json.JSONDecodeError:
        return _resp(400, {'error': 'bad_request'})
    except Exception:  # lỗi agent/mạng: trang web hiển thị "chưa tra cứu được, thử lại sau"
        log.exception('route %s failed', route)
        return _resp(502, {'error': 'unavailable'})
