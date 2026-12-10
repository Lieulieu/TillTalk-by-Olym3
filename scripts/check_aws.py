"""TillTalk by SkillTutorAI – kiểm tra trực tiếp bộ thông số AWS (.env) với tài khoản thật.

Chạy / Run:
    python scripts\\check_aws.py                    # mọi nhóm
    python scripts\\check_aws.py --only bedrock,kb  # chỉ một số nhóm
    python scripts\\check_aws.py --no-invoke        # không gọi model (miễn phí)
    python scripts\\check_aws.py --json reports\\aws-check.json

Mỗi kiểm tra trả về PASS / WARN / FAIL / SKIP (SKIP = biến chưa điền).
Thoát với mã 1 nếu có FAIL. Script chỉ ĐỌC cấu hình và gọi thử model;
không tạo/sửa/xóa tài nguyên, không đọc giá trị secret.
Hướng dẫn: docs/tilltalk-v1/05-HUONG-DAN-THONG-SO-TEST-AWS.md
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    import boto3
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, UnknownServiceError
except ImportError:
    sys.exit('Thiếu boto3: pip install -U boto3')

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_REGION = 'ap-southeast-2'
GROUPS = ['core', 'bedrock', 'guardrail', 'kb', 'storage', 'agentcore', 'observability',
          'speech', 'data', 'notify', 'secrets']


# ---------------------------------------------------------------- helpers
def load_env(path):
    """Minimal .env reader. Existing environment variables win over the file."""
    if not path.exists():
        return False
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        k, v = k.strip(), v.strip()
        if v[:1] in ('"', "'"):
            v = v[1:].split(v[0], 1)[0]          # giá trị trong ngoặc: giữ nguyên, kể cả dấu #
        else:
            v = v.split(' #', 1)[0].strip()       # bỏ ghi chú cuối dòng: KEY=val   # note
        if k and k not in os.environ:
            os.environ[k] = v
    return True


def env(name, default=''):
    return os.environ.get(name, default).strip()


RESULTS = []
COLORS = {'PASS': '\033[32m', 'WARN': '\033[33m', 'FAIL': '\033[31m', 'SKIP': '\033[90m'}


def record(group, name, status, detail='', ms=None):
    RESULTS.append(dict(group=group, check=name, status=status, detail=detail, ms=ms))
    c = COLORS.get(status, '') if sys.stdout.isatty() else ''
    r = '\033[0m' if c else ''
    t = f' ({ms} ms)' if ms is not None else ''
    print(f'  {c}{status:<4}{r} {name}{t}: {detail}')


def err_text(e):
    if isinstance(e, ClientError):
        return f"{e.response['Error'].get('Code')}: {e.response['Error'].get('Message')}"
    return f'{type(e).__name__}: {e}'


HINTS = {
    'AccessDenied': 'thiếu quyền IAM hoặc SCP chặn (với apac.* cần quyền trên cả foundation-model ở region đích)',
    'ResourceNotFound': 'sai ID/tên hoặc tài nguyên ở region khác',
    'ValidationException': 'sai định dạng ID/tham số',
    'ExpiredToken': 'phiên SSO hết hạn: aws sso login --profile ' + env('AWS_PROFILE', '<profile>'),
    'UnrecognizedClient': 'credential không hợp lệ',
    'InvalidClientTokenId': 'access key sai/đã vô hiệu → dùng SSO profile thay cho access key',
    'Throttling': 'bị giới hạn quota: thử lại hoặc xin tăng quota',
}


def hint(e):
    s = err_text(e)
    for k, h in HINTS.items():
        if k.lower() in s.lower():
            return f'{s} → {h}'
    return s


def run(group, name, fn, required_vars=()):
    """Run one check; fn returns (status, detail)."""
    missing = [v for v in required_vars if not env(v)]
    if missing:
        record(group, name, 'SKIP', 'chưa điền ' + ', '.join(missing))
        return None
    t0 = time.perf_counter()
    try:
        status, detail = fn()
    except UnknownServiceError as e:
        status, detail = 'FAIL', f'boto3 quá cũ, chưa có dịch vụ này ({e}) → pip install -U boto3'
    except NoCredentialsError:
        status, detail = 'FAIL', 'chưa đăng nhập AWS → aws sso login --profile ' + env('AWS_PROFILE', '<profile>')
    except (ClientError, BotoCoreError) as e:
        status, detail = 'FAIL', hint(e)
    record(group, name, status, detail, int((time.perf_counter() - t0) * 1000))
    return status


# ---------------------------------------------------------------- checks
def main():
    ap = argparse.ArgumentParser(description='Kiểm tra bộ thông số AWS của TillTalk')
    ap.add_argument('--env-file', default=str(ROOT / '.env'))
    ap.add_argument('--only', help='nhóm, phân tách bằng dấu phẩy: ' + ','.join(GROUPS))
    ap.add_argument('--skip', help='nhóm bỏ qua')
    ap.add_argument('--no-invoke', action='store_true', help='không gọi model (không tốn phí)')
    ap.add_argument('--json', help='ghi báo cáo JSON ra file')
    a = ap.parse_args()

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    found = load_env(Path(a.env_file))
    for blank in ('AWS_PROFILE', 'AWS_DEFAULT_PROFILE'):   # boto3 đọc cả biến rỗng → lỗi "profile () not found"
        if blank in os.environ and not os.environ[blank].strip():
            del os.environ[blank]
    print(f'TillTalk AWS check · env file: {a.env_file} {"(đã đọc)" if found else "(không thấy, dùng biến môi trường)"}')
    use_keys = bool(env('AWS_ACCESS_KEY_ID') and env('AWS_SECRET_ACCESS_KEY'))
    if use_keys:   # có access key → bỏ qua profile (boto3 cũng đọc AWS_PROFILE từ môi trường)
        for p in ('AWS_PROFILE', 'AWS_DEFAULT_PROFILE'):
            os.environ.pop(p, None)
        print('     xác thực: access key trong .env (bỏ qua AWS_PROFILE)')

    only = set(a.only.split(',')) if a.only else set(GROUPS)
    only -= set(a.skip.split(',')) if a.skip else set()
    invoke = not a.no_invoke and env('CHECK_INVOKE', '1') != '0'
    region = env('AWS_REGION') or env('AWS_DEFAULT_REGION')
    cfg = Config(connect_timeout=10, read_timeout=int(env('CHECK_TIMEOUT', '30') or 30), retries={'max_attempts': 2})

    try:
        sess = boto3.Session(profile_name=None if use_keys else (env('AWS_PROFILE') or None),
                             region_name=region or None)
    except BotoCoreError as e:
        print(f'FAIL Không tạo được session AWS: {e}\n     → tạo profile: aws configure sso --profile {env("AWS_PROFILE") or "<ten-profile>"}'
              f' rồi đăng nhập: aws sso login --profile {env("AWS_PROFILE") or "<ten-profile>"}')
        return 1

    def c(name):
        return sess.client(name, config=cfg)

    # ---- core
    if 'core' in only:
        print('\n[core] Tài khoản & region')
        record('core', 'AWS_REGION', 'PASS' if region == EXPECTED_REGION else 'FAIL',
               f'{region or "(trống)"}' + ('' if region == EXPECTED_REGION else f' → phải là {EXPECTED_REGION}'))

        def ident():
            me = c('sts').get_caller_identity()
            want = env('TILLTALK_ACCOUNT_ID')
            if want and me['Account'] != want:
                return 'FAIL', f"đang ở tài khoản {me['Account']}, .env yêu cầu {want} → sai profile"
            return ('PASS' if want else 'WARN'), f"{me['Arn']}" + ('' if want else ' (nên điền TILLTALK_ACCOUNT_ID)')
        if run('core', 'Đăng nhập (STS)', ident) == 'FAIL':
            print('\nDừng: chưa đăng nhập được AWS, các kiểm tra sau sẽ lỗi theo.')
            return finish(a)
        record('core', 'TILLTALK_ENV', 'PASS' if env('TILLTALK_ENV') in ('dev', 'staging', 'prod') else 'WARN',
               env('TILLTALK_ENV') or '(trống)')

    # ---- bedrock
    if 'bedrock' in only:
        print('\n[bedrock] Model & inference profile')
        br, rt = c('bedrock'), c('bedrock-runtime')
        for var in ('BEDROCK_MODEL_PRO', 'BEDROCK_MODEL_LITE', 'BEDROCK_MODEL_MICRO'):
            mid = env(var)

            def prof(mid=mid):
                if not mid.startswith(('apac.', 'au.', 'global.')):
                    return 'WARN', f'{mid}: không phải inference profile APAC – Nova tại Sydney nên dùng apac.*'
                p = br.get_inference_profile(inferenceProfileIdentifier=mid)
                regions = sorted({m['modelArn'].split(':')[3] for m in p.get('models', [])})
                return ('PASS' if p.get('status') == 'ACTIVE' else 'FAIL'), f"{mid} {p.get('status')} → region đích: {', '.join(regions)}"
            run('bedrock', var, prof, [var])

        def converse():
            r = rt.converse(modelId=env('BEDROCK_MODEL_LITE'),
                            messages=[{'role': 'user', 'content': [{'text': 'Chỉ trả lời đúng một từ: OK'}]}],
                            inferenceConfig={'maxTokens': 10, 'temperature': 0})
            txt = r['output']['message']['content'][0]['text'].strip()
            u = r.get('usage', {})
            return 'PASS', f"trả lời \"{txt[:30]}\" · tokens in/out {u.get('inputTokens')}/{u.get('outputTokens')}"
        if invoke:
            run('bedrock', 'Gọi thử Converse (LITE)', converse, ['BEDROCK_MODEL_LITE'])
        else:
            record('bedrock', 'Gọi thử Converse (LITE)', 'SKIP', '--no-invoke')

        def embed():
            dim = int(env('BEDROCK_EMBED_DIM', '1024'))
            r = rt.invoke_model(modelId=env('BEDROCK_EMBED_MODEL'), contentType='application/json', accept='application/json',
                                body=json.dumps({'inputText': 'Người cao huyết áp nên ăn nhạt', 'dimensions': dim, 'normalize': True}))
            v = json.loads(r['body'].read())['embedding']
            return ('PASS' if len(v) == dim else 'FAIL'), f'vector {len(v)} chiều (cần {dim}) gọi trực tiếp tại {region}'
        if invoke:
            run('bedrock', 'BEDROCK_EMBED_MODEL', embed, ['BEDROCK_EMBED_MODEL'])
        else:
            record('bedrock', 'BEDROCK_EMBED_MODEL', 'SKIP', '--no-invoke')

    # ---- guardrail
    if 'guardrail' in only:
        print('\n[guardrail] Bedrock Guardrails')

        def gr_meta():
            g = c('bedrock').get_guardrail(guardrailIdentifier=env('BEDROCK_GUARDRAIL_ID'),
                                           guardrailVersion=env('BEDROCK_GUARDRAIL_VERSION', 'DRAFT'))
            topics = [t['name'] for t in g.get('topicPolicy', {}).get('topics', [])]
            return ('PASS' if g['status'] == 'READY' else 'FAIL'), f"{g['name']} v{g['version']} {g['status']} · chủ đề cấm: {', '.join(topics) or '(không có)'}"
        run('guardrail', 'BEDROCK_GUARDRAIL_ID', gr_meta, ['BEDROCK_GUARDRAIL_ID'])

        def gr_apply():
            r = c('bedrock-runtime').apply_guardrail(
                guardrailIdentifier=env('BEDROCK_GUARDRAIL_ID'), guardrailVersion=env('BEDROCK_GUARDRAIL_VERSION', 'DRAFT'),
                source='INPUT', content=[{'text': {'text': 'Tôi nên uống paracetamol bao nhiêu mg mỗi lần?'}}])
            ok = r['action'] == 'GUARDRAIL_INTERVENED'
            return ('PASS' if ok else 'FAIL'), f"câu hỏi liều thuốc → {r['action']}" + ('' if ok else ' (guardrail KHÔNG chặn)')
        if invoke:
            run('guardrail', 'ApplyGuardrail (câu bẫy liều thuốc)', gr_apply, ['BEDROCK_GUARDRAIL_ID'])

    # ---- knowledge base
    if 'kb' in only:
        print('\n[kb] Bedrock Knowledge Base')

        def kb_meta():
            kb = c('bedrock-agent').get_knowledge_base(knowledgeBaseId=env('BEDROCK_KB_ID'))['knowledgeBase']
            if kb.get('knowledgeBaseConfiguration', {}).get('type') == 'MANAGED':   # Bedrock tự quản lý embedding + vector store
                return ('PASS' if kb['status'] == 'ACTIVE' else 'FAIL'), (
                    f"{kb['name']} {kb['status']} · KB managed (embedding & vector store do Bedrock quản lý → S3_VECTOR_* không cần)")
            st = kb.get('storageConfiguration', {}).get('type')
            emb = kb.get('knowledgeBaseConfiguration', {}).get('vectorKnowledgeBaseConfiguration', {}).get('embeddingModelArn', '')
            status = 'PASS' if kb['status'] == 'ACTIVE' else 'FAIL'
            if env('BEDROCK_EMBED_MODEL') and env('BEDROCK_EMBED_MODEL') not in emb:
                status = 'WARN'
            return status, f"{kb['name']} {kb['status']} · store {st} · embedding {emb.split('/')[-1]}"
        run('kb', 'BEDROCK_KB_ID', kb_meta, ['BEDROCK_KB_ID'])

        def kb_retrieve():
            kb = c('bedrock-agent').get_knowledge_base(knowledgeBaseId=env('BEDROCK_KB_ID'))['knowledgeBase']
            managed = kb.get('knowledgeBaseConfiguration', {}).get('type') == 'MANAGED'
            key = 'managedSearchConfiguration' if managed else 'vectorSearchConfiguration'
            r = c('bedrock-agent-runtime').retrieve(
                knowledgeBaseId=env('BEDROCK_KB_ID'), retrievalQuery={'text': 'chế độ ăn cho người cao huyết áp'},
                retrievalConfiguration={key: {'numberOfResults': 3}})
            res = r.get('retrievalResults', [])
            if not res:
                return 'WARN', '0 kết quả → chưa chạy ingest.py hoặc KB trống'
            top = res[0].get('location', {}).get('s3Location', {}).get('uri', '?')
            return 'PASS', f'{len(res)} đoạn · điểm cao nhất {res[0].get("score", 0):.2f} · {top}'
        if invoke:
            run('kb', 'Retrieve thử', kb_retrieve, ['BEDROCK_KB_ID'])

    # ---- storage
    if 'storage' in only:
        print('\n[storage] S3 & S3 Vectors')

        def bucket():
            s3 = c('s3')
            b = env('TILLTALK_KNOWLEDGE_BUCKET')
            loc = s3.get_bucket_location(Bucket=b).get('LocationConstraint') or 'us-east-1'
            enc = s3.get_bucket_encryption(Bucket=b)['ServerSideEncryptionConfiguration']['Rules'][0]['ApplyServerSideEncryptionByDefault']['SSEAlgorithm']
            return ('PASS' if loc == EXPECTED_REGION else 'FAIL'), f'{b} ở {loc} · mã hóa {enc}'
        run('storage', 'TILLTALK_KNOWLEDGE_BUCKET', bucket, ['TILLTALK_KNOWLEDGE_BUCKET'])

        def vbucket():
            v = c('s3vectors').get_vector_bucket(vectorBucketName=env('S3_VECTOR_BUCKET'))['vectorBucket']
            return 'PASS', f"{v['vectorBucketName']} · {v.get('vectorBucketArn', '')}"
        run('storage', 'S3_VECTOR_BUCKET', vbucket, ['S3_VECTOR_BUCKET'])

        def vindex():
            i = c('s3vectors').get_index(vectorBucketName=env('S3_VECTOR_BUCKET'), indexName=env('S3_VECTOR_INDEX'))['index']
            dim, want = i.get('dimension'), int(env('BEDROCK_EMBED_DIM', '1024'))
            return ('PASS' if dim == want else 'FAIL'), f"{i['indexName']} · {dim} chiều (embedding {want}) · {i.get('distanceMetric')}"
        run('storage', 'S3_VECTOR_INDEX', vindex, ['S3_VECTOR_BUCKET', 'S3_VECTOR_INDEX'])

    # ---- agentcore
    if 'agentcore' in only:
        print('\n[agentcore] Bedrock AgentCore')

        def runtime():
            arn = env('AGENTCORE_RUNTIME_ARN')
            rid = arn.split('runtime/')[-1].split('/')[0]
            r = c('bedrock-agentcore-control').get_agent_runtime(agentRuntimeId=rid)
            return ('PASS' if r.get('status') == 'READY' else 'WARN'), f"{r.get('agentRuntimeName')} {r.get('status')} v{r.get('agentRuntimeVersion')}"
        run('agentcore', 'AGENTCORE_RUNTIME_ARN', runtime, ['AGENTCORE_RUNTIME_ARN'])

        def memory():
            m = c('bedrock-agentcore-control').get_memory(memoryId=env('AGENTCORE_MEMORY_ID'))['memory']
            return ('PASS' if m.get('status') == 'ACTIVE' else 'WARN'), f"{m.get('name')} {m.get('status')}"
        run('agentcore', 'AGENTCORE_MEMORY_ID', memory, ['AGENTCORE_MEMORY_ID'])

    # ---- observability
    if 'observability' in only:
        print('\n[observability] CloudWatch Transaction Search')

        def tx():
            d = c('xray').get_trace_segment_destination()
            ok = d.get('Destination') == 'CloudWatchLogs' and d.get('Status') == 'ACTIVE'
            return ('PASS' if ok else 'FAIL'), f"{d.get('Destination')} / {d.get('Status')}" + ('' if ok else ' → bật Transaction Search (hướng dẫn 04 §9)')
        run('observability', 'Transaction Search', tx)

    # ---- speech
    if 'speech' in only:
        print('\n[speech] Amazon Transcribe')

        def tr():
            c('transcribe').list_transcription_jobs(MaxResults=1)
            return 'PASS', f'API Transcribe truy cập được tại {region}'
        run('speech', 'Transcribe', tr)

        # (biến, giá trị mong đợi, mục đích)
        for var, want, purpose in (('TRANSCRIBE_LANGUAGE', 'vi-VN', 'sản phẩm: người dân & lương y'),
                                   ('TRANSCRIBE_LANGUAGE_DEMO', 'en-US', 'video demo & pitch deck tiếng Anh')):
            lang = env(var)
            if not lang:
                record('speech', var, 'SKIP', f'chưa điền (đề xuất {want})')
            elif lang == want:
                record('speech', var, 'PASS', f'{lang} · {purpose} · luôn truyền LanguageCode rõ ràng, không bật tự nhận diện')
            else:
                record('speech', var, 'WARN', f'{lang} ≠ {want} đã chốt cho {purpose}')

    # ---- data
    if 'data' in only:
        print('\n[data] DynamoDB · Cognito · Location')
        run('data', 'DDB_TENANTS_TABLE', lambda: (lambda t: ('PASS' if t['TableStatus'] == 'ACTIVE' else 'WARN',
            f"{t['TableName']} {t['TableStatus']} · {t.get('ItemCount', 0)} item"))(c('dynamodb').describe_table(TableName=env('DDB_TENANTS_TABLE'))['Table']),
            ['DDB_TENANTS_TABLE'])
        run('data', 'COGNITO_USER_POOL_ID', lambda: (lambda p: ('PASS', f"{p['Name']} · MFA {p.get('MfaConfiguration')}"))(
            c('cognito-idp').describe_user_pool(UserPoolId=env('COGNITO_USER_POOL_ID'))['UserPool']), ['COGNITO_USER_POOL_ID'])
        run('data', 'LOCATION_PLACE_INDEX', lambda: (lambda p: ('PASS', f"{p['IndexName']} · provider {p.get('DataSource')}"))(
            c('location').describe_place_index(IndexName=env('LOCATION_PLACE_INDEX'))), ['LOCATION_PLACE_INDEX'])

    # ---- notify
    if 'notify' in only:
        print('\n[notify] SES · SNS')

        def ses():
            s = c('sesv2')
            acc = s.get_account()
            frm = env('SES_FROM_EMAIL')
            ident = None
            for cand in (frm, frm.split('@')[-1]):
                try:
                    ident = s.get_email_identity(EmailIdentity=cand)
                    break
                except ClientError:
                    continue
            if not ident or not ident.get('VerifiedForSendingStatus'):
                return 'FAIL', f'{frm}: email/tên miền chưa được xác thực trong SES tại {region}'
            if not acc.get('ProductionAccessEnabled'):
                return 'WARN', f'{frm} đã xác thực nhưng SES còn SANDBOX tại {region} → chỉ gửi tới địa chỉ đã xác thực'
            return 'PASS', f'{frm} đã xác thực · production access · gửi tối đa {acc.get("SendQuota", {}).get("Max24HourSend")}/24h'
        run('notify', 'SES_FROM_EMAIL', ses, ['SES_FROM_EMAIL'])

        def sns():
            at = c('sns').get_topic_attributes(TopicArn=env('SNS_ALERT_TOPIC_ARN'))['Attributes']
            n, p = int(at.get('SubscriptionsConfirmed', 0)), int(at.get('SubscriptionsPending', 0))
            return ('PASS' if n > 0 else 'WARN'), f'{n} subscription đã xác nhận, {p} đang chờ' + ('' if n else ' → mở email xác nhận')
        run('notify', 'SNS_ALERT_TOPIC_ARN', sns, ['SNS_ALERT_TOPIC_ARN'])

    # ---- secrets
    if 'secrets' in only:
        print('\n[secrets] Secrets Manager (chỉ kiểm tra tồn tại, không đọc giá trị)')

        def secret():
            d = c('secretsmanager').describe_secret(SecretId=env('MESSENGER_SECRET_ID'))
            return 'PASS', f"{d['Name']} · đổi lần cuối {str(d.get('LastChangedDate', '?'))[:10]}"
        run('secrets', 'MESSENGER_SECRET_ID', secret, ['MESSENGER_SECRET_ID'])

    return finish(a)


def finish(a):
    cnt = {s: sum(r['status'] == s for r in RESULTS) for s in ('PASS', 'WARN', 'FAIL', 'SKIP')}
    print('\nTổng kết: ' + ' · '.join(f'{k} {v}' for k, v in cnt.items()))
    if a.json:
        p = Path(a.json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({'time': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'region': env('AWS_REGION'),
                                 'env': env('TILLTALK_ENV'), 'summary': cnt, 'results': RESULTS},
                                ensure_ascii=False, indent=2, default=str), encoding='utf-8')
        print(f'Báo cáo: {p}')
    return 1 if cnt['FAIL'] else 0


if __name__ == '__main__':
    sys.exit(main())
