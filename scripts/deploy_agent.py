"""Đóng gói agent/ và cập nhật AgentCore Runtime (AGENTCORE_RUNTIME_ARN trong .env).

Runtime dùng kiểu triển khai mã nguồn (zip trên S3, Python 3.13, ARM64), không cần Docker.
Thư viện được cài cho Linux ARM64 bằng uv:

    uv pip install --target build/agent_pkg --python-platform aarch64-manylinux2014 \
        --python-version 3.13 --only-binary :all: -r agent/requirements-runtime.txt

Chạy:
    agent\\.venv\\Scripts\\python scripts\\deploy_agent.py            # build + deploy + thử 1 câu
    agent\\.venv\\Scripts\\python scripts\\deploy_agent.py --test-only
"""
import argparse
import io
import json
import os
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / 'agent'
PKG = ROOT / 'build' / 'agent_pkg'
AGENT_FILES = ['main.py', 'run_agent.py', 'tilltalk_health_kb.py', 'tilltalk_health_kb_en.py',
               'system_prompt_vi.md', 'system_prompt_en.md']
ENV_KEYS = ['BEDROCK_MODEL_PRO', 'BEDROCK_KB_ID', 'BEDROCK_GUARDRAIL_ID', 'BEDROCK_GUARDRAIL_VERSION']
POLICY_NAME = 'tilltalk-agent-kb-guardrail'

sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(AGENT))


def build_pkg():
    if PKG.exists() and any(PKG.iterdir()):
        return
    subprocess.check_call(['uv', 'pip', 'install', '-q', '--target', str(PKG),
                           '--python-platform', 'aarch64-manylinux2014', '--python-version', '3.13',
                           '--only-binary', ':all:', '-r', str(AGENT / 'requirements-runtime.txt')])


def build_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in PKG.rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                z.write(p, p.relative_to(PKG).as_posix())
        for f in AGENT_FILES:
            z.write(AGENT / f, f)
    return buf.getvalue()


def ensure_policy(iam, role_name, region, account):
    doc = {'Version': '2012-10-17', 'Statement': [
        {'Sid': 'KbRetrieve', 'Effect': 'Allow', 'Action': ['bedrock:Retrieve'],
         'Resource': f"arn:aws:bedrock:{region}:{account}:knowledge-base/{os.environ['BEDROCK_KB_ID']}"},
        {'Sid': 'Guardrail', 'Effect': 'Allow', 'Action': ['bedrock:ApplyGuardrail'],
         'Resource': f"arn:aws:bedrock:{region}:{account}:guardrail/{os.environ['BEDROCK_GUARDRAIL_ID']}"},
        {'Sid': 'NovaApacProfiles', 'Effect': 'Allow',
         'Action': ['bedrock:InvokeModel', 'bedrock:InvokeModelWithResponseStream'],
         'Resource': ['arn:aws:bedrock:*::foundation-model/amazon.nova-*',
                      f'arn:aws:bedrock:{region}:{account}:inference-profile/apac.amazon.nova-*']},
    ]}
    iam.put_role_policy(RoleName=role_name, PolicyName=POLICY_NAME, PolicyDocument=json.dumps(doc))


def invoke(client, arn, prompt, lang='vi', session=None):
    r = client.invoke_agent_runtime(agentRuntimeArn=arn, runtimeSessionId=session or f'tilltalk-test-{uuid.uuid4()}',
                                    payload=json.dumps({'prompt': prompt, 'lang': lang}).encode())
    return json.loads(r['response'].read())


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--test-only', action='store_true')
    a = ap.parse_args()

    import run_agent
    run_agent.load_env()
    import boto3
    region = os.environ['AWS_REGION']
    arn = os.environ['AGENTCORE_RUNTIME_ARN']
    rid = arn.split('/')[-1]
    sess = boto3.Session(region_name=region)
    ctl = sess.client('bedrock-agentcore-control')
    data = sess.client('bedrock-agentcore')

    if not a.test_only:
        cur = ctl.get_agent_runtime(agentRuntimeId=rid)
        account = arn.split(':')[4]
        role_arn = cur['roleArn']
        ensure_policy(sess.client('iam'), role_arn.split('/')[-1], region, account)

        build_pkg()
        blob = build_zip()
        bucket = cur['agentRuntimeArtifact']['codeConfiguration']['code']['s3']['bucket']
        key = f'tilltalk/agent-{time.strftime("%Y%m%d-%H%M%S")}.zip'
        sess.client('s3').put_object(Bucket=bucket, Key=key, Body=blob)
        print(f'zip {len(blob) / 1e6:.1f} MB -> s3://{bucket}/{key}')

        env = {k: os.environ[k] for k in ENV_KEYS if os.environ.get(k)}
        env['AWS_REGION'] = region
        ctl.update_agent_runtime(
            agentRuntimeId=rid,
            description='TillTalk YPLT v2 agent (Nova Pro + KB + Guardrail)',
            roleArn=role_arn,
            networkConfiguration=cur['networkConfiguration'],
            protocolConfiguration=cur.get('protocolConfiguration', {'serverProtocol': 'HTTP'}),
            lifecycleConfiguration=cur.get('lifecycleConfiguration', {}),
            environmentVariables=env,
            agentRuntimeArtifact={'codeConfiguration': {
                'code': {'s3': {'bucket': bucket, 'prefix': key}},
                'runtime': 'PYTHON_3_13', 'entryPoint': ['main.py']}},
        )
        for _ in range(90):
            st = ctl.get_agent_runtime(agentRuntimeId=rid)
            print(' trạng thái:', st['status'], 'phiên bản', st['agentRuntimeVersion'])
            if st['status'] in ('READY', 'UPDATE_FAILED', 'CREATE_FAILED'):
                break
            time.sleep(10)
        if st['status'] != 'READY':
            sys.exit(f"Triển khai lỗi: {st.get('failureReason', st['status'])}")

    t = time.time()
    out = invoke(data, arn, 'Trong YPLT, mã KH10 là gì?')
    print(f'\nthử (vi, {time.time() - t:.1f}s):', json.dumps(out, ensure_ascii=False)[:600])


if __name__ == '__main__':
    main()
