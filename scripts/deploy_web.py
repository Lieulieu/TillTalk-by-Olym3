"""Dựng và cập nhật trang web TillTalk giai đoạn 0 (chạy lại nhiều lần được).

  CloudFront ─┬─ /*      → S3 tilltalk-<env>-web-<account> (riêng tư, Origin Access Control)
              └─ /api/*  → API Gateway HTTP API (giới hạn 5 yêu cầu/giây) → Lambda web/api/handler.py
                                                                        → AgentCore Runtime / Transcribe
Tên miền: WEB_DOMAIN (mặc định tilltalk.olym3.com), chứng chỉ ACM ở us-east-1, xác thực bằng bản ghi DNS.

    agent\\.venv\\Scripts\\python scripts\\deploy_web.py          # hạ tầng + tải trang lên
    agent\\.venv\\Scripts\\python scripts\\deploy_web.py --site   # chỉ tải lại trang
Kết quả ghi vào reports/web-deploy.json.
"""
import argparse
import io
import json
import mimetypes
import os
import sys
import time
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / 'web' / 'site'
API_SRC = ROOT / 'web' / 'api' / 'handler.py'
API_FILES = ('handler.py', 'booking.py')
BOOKING = ROOT / 'reports' / 'booking.json'   # do scripts/manage_booking.py setup tạo
REPORT = ROOT / 'reports' / 'web-deploy.json'
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'agent'))

# Chính sách CloudFront có sẵn của AWS
CACHE_OPTIMIZED = '658327ea-f89d-4fab-a63d-7e88639e58f6'
CACHE_DISABLED = '4135ea2d-6df8-44a3-9df3-4b5a84be39ad'
ALL_VIEWER_EXCEPT_HOST = 'b689b0a8-53d0-40ab-baf2-68738e2966ac'
SECURITY_HEADERS = '67f7725c-6f97-4210-82d7-5512b31e9d03'
NO_CACHE = {'.html', '.webmanifest'}
mimetypes.add_type('application/manifest+json', '.webmanifest')
mimetypes.add_type('image/svg+xml', '.svg')
mimetypes.add_type('text/javascript', '.js')


def log(*a):
    print(*a, flush=True)


class Deployer:
    def __init__(self, sess, env_name, account, region, domain):
        self.s = sess
        self.env, self.account, self.region, self.domain = env_name, account, region, domain
        self.name = f'tilltalk-{env_name}-web'
        self.bucket = f'{self.name}-{account}'
        self.out = json.loads(REPORT.read_text(encoding='utf-8')) if REPORT.exists() else {}

    @staticmethod
    def booking():
        return json.loads(BOOKING.read_text(encoding='utf-8')) if BOOKING.exists() else None

    def c(self, svc, region=None):
        return self.s.client(svc, region_name=region or self.region)

    # ---------- S3 ----------
    def bucket_up(self):
        s3 = self.c('s3')
        try:
            s3.head_bucket(Bucket=self.bucket)
        except s3.exceptions.ClientError:
            s3.create_bucket(Bucket=self.bucket, CreateBucketConfiguration={'LocationConstraint': self.region})
            log('tạo bucket', self.bucket)
        s3.put_public_access_block(Bucket=self.bucket, PublicAccessBlockConfiguration={
            'BlockPublicAcls': True, 'IgnorePublicAcls': True, 'BlockPublicPolicy': True, 'RestrictPublicBuckets': True})
        s3.put_bucket_encryption(Bucket=self.bucket, ServerSideEncryptionConfiguration={
            'Rules': [{'ApplyServerSideEncryptionByDefault': {'SSEAlgorithm': 'AES256'}}]})

    def bucket_policy(self, dist_arn):
        self.c('s3').put_bucket_policy(Bucket=self.bucket, Policy=json.dumps({'Version': '2012-10-17', 'Statement': [{
            'Sid': 'CloudFrontRead', 'Effect': 'Allow', 'Principal': {'Service': 'cloudfront.amazonaws.com'},
            'Action': 's3:GetObject', 'Resource': f'arn:aws:s3:::{self.bucket}/*',
            'Condition': {'StringEquals': {'AWS:SourceArn': dist_arn}}}]}))

    def upload_site(self):
        s3 = self.c('s3')
        n = 0
        for p in sorted(SITE.rglob('*')):
            if not p.is_file():
                continue
            key = p.relative_to(SITE).as_posix()
            ctype = mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
            if ctype.startswith('text/') or ctype in ('application/manifest+json', 'image/svg+xml'):
                ctype += '; charset=utf-8'
            cache = 'no-cache' if p.suffix in NO_CACHE or p.name == 'sw.js' else 'public, max-age=300'
            s3.put_object(Bucket=self.bucket, Key=key, Body=p.read_bytes(), ContentType=ctype, CacheControl=cache)
            n += 1
        log(f'tải {n} tệp lên s3://{self.bucket}')

    # ---------- Lambda + API ----------
    def role_up(self):
        iam = self.c('iam')
        name = f'{self.name}-api-role'
        try:
            arn = iam.get_role(RoleName=name)['Role']['Arn']
            fresh = False
        except iam.exceptions.NoSuchEntityException:
            arn = iam.create_role(RoleName=name, AssumeRolePolicyDocument=json.dumps({'Version': '2012-10-17', 'Statement': [{
                'Effect': 'Allow', 'Principal': {'Service': 'lambda.amazonaws.com'}, 'Action': 'sts:AssumeRole'}]}),
                Description='TillTalk web API Lambda')['Role']['Arn']
            fresh = True
            log('tạo role', name)
        rt = os.environ['AGENTCORE_RUNTIME_ARN']
        extra = []
        bk = self.booking()
        if bk:
            pool_arn = f"arn:aws:cognito-idp:{self.region}:{self.account}:userpool/{bk['user_pool_id']}"
            tbl = f"arn:aws:dynamodb:{self.region}:{self.account}:table/{bk['table']}"
            extra = [
                {'Sid': 'Accounts', 'Effect': 'Allow', 'Resource': pool_arn, 'Action': [
                    'cognito-idp:DescribeUserPoolClient', 'cognito-idp:ListUsers', 'cognito-idp:AdminDeleteUser',
                    'cognito-idp:AdminListGroupsForUser']},
                {'Sid': 'Booking', 'Effect': 'Allow', 'Resource': [tbl, tbl + '/index/*'], 'Action': [
                    'dynamodb:GetItem', 'dynamodb:PutItem', 'dynamodb:UpdateItem', 'dynamodb:DeleteItem',
                    'dynamodb:Query', 'dynamodb:BatchGetItem', 'dynamodb:ConditionCheckItem']},
                {'Sid': 'ClinicMail', 'Effect': 'Allow', 'Action': ['ses:SendEmail'],
                 'Resource': f"arn:aws:ses:{self.region}:{self.account}:identity/*"}]
        iam.put_role_policy(RoleName=name, PolicyName='tilltalk-web-api', PolicyDocument=json.dumps({
            'Version': '2012-10-17', 'Statement': [
                {'Sid': 'Logs', 'Effect': 'Allow', 'Action': ['logs:CreateLogStream', 'logs:PutLogEvents'],
                 'Resource': f'arn:aws:logs:{self.region}:{self.account}:log-group:/aws/lambda/{self.name}-api:*'},
                {'Sid': 'Agent', 'Effect': 'Allow', 'Action': ['bedrock-agentcore:InvokeAgentRuntime'],
                 'Resource': [rt, rt + '/*']},
                {'Sid': 'Speech', 'Effect': 'Allow', 'Action': ['transcribe:StartStreamTranscriptionWebSocket'],
                 'Resource': '*'}] + extra}))
        if fresh:
            time.sleep(12)   # chờ IAM lan truyền
        return arn

    def lambda_up(self, role_arn):
        lam = self.c('lambda')
        fn = f'{self.name}-api'
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            for f in API_FILES:
                z.write(API_SRC.parent / f, f)
        code = buf.getvalue()
        env = {'Variables': {'AGENT_RUNTIME_ARN': os.environ['AGENTCORE_RUNTIME_ARN']}}
        bk = self.booking()
        if bk:
            env['Variables'].update({'USER_POOL_ID': bk['user_pool_id'], 'USER_POOL_CLIENT_ID': bk['client_id'],
                                     'BOOKING_TABLE': bk['table'], 'MAIL_FROM': bk['mail_from'], 'SITE_URL': bk['site']})
        logs = self.c('logs')
        try:
            logs.create_log_group(logGroupName=f'/aws/lambda/{fn}')
        except logs.exceptions.ResourceAlreadyExistsException:
            pass
        logs.put_retention_policy(logGroupName=f'/aws/lambda/{fn}', retentionInDays=30)
        try:
            lam.get_function(FunctionName=fn)
            lam.update_function_code(FunctionName=fn, ZipFile=code)
            lam.get_waiter('function_updated_v2').wait(FunctionName=fn)
            lam.update_function_configuration(FunctionName=fn, Role=role_arn, Environment=env, Timeout=29, MemorySize=256)
            log('cập nhật Lambda', fn)
        except lam.exceptions.ResourceNotFoundException:
            for i in range(6):
                try:
                    lam.create_function(FunctionName=fn, Runtime='python3.13', Architectures=['arm64'], Role=role_arn,
                                        Handler='handler.handler', Code={'ZipFile': code}, Timeout=29, MemorySize=256,
                                        Environment=env, Description='TillTalk web API (phase 0)')
                    break
                except lam.exceptions.InvalidParameterValueException:
                    if i == 5:
                        raise
                    time.sleep(8)    # role chưa sẵn sàng
            log('tạo Lambda', fn)
        lam.get_waiter('function_active_v2').wait(FunctionName=fn)
        lam.get_waiter('function_updated_v2').wait(FunctionName=fn)
        return lam.get_function(FunctionName=fn)['Configuration']['FunctionArn']

    def api_up(self, fn_arn):
        gw = self.c('apigatewayv2')
        name = f'{self.name}-api'
        api = next((a for a in gw.get_apis()['Items'] if a['Name'] == name), None)
        if not api:
            api = gw.create_api(Name=name, ProtocolType='HTTP', Description='TillTalk web API')
            log('tạo HTTP API', api['ApiId'])
        api_id = api['ApiId']
        integ = next((i for i in gw.get_integrations(ApiId=api_id)['Items'] if i.get('IntegrationUri') == fn_arn), None)
        if not integ:
            integ = gw.create_integration(ApiId=api_id, IntegrationType='AWS_PROXY', IntegrationUri=fn_arn,
                                          PayloadFormatVersion='2.0', TimeoutInMillis=29000)
        target = f"integrations/{integ['IntegrationId']}"
        have = {r['RouteKey'] for r in gw.get_routes(ApiId=api_id)['Items']}
        import importlib.util
        spec = importlib.util.spec_from_file_location('booking_routes', API_SRC.parent / 'booking.py')
        os.environ.setdefault('AWS_DEFAULT_REGION', self.region)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for rk in ('POST /api/chat', 'POST /api/warm', 'GET /api/stt-url', 'POST /api/feedback', 'POST /api/event',
                   *mod.ROUTES):
            if rk not in have:
                gw.create_route(ApiId=api_id, RouteKey=rk, Target=target)
        throttle = {'ThrottlingRateLimit': 5.0, 'ThrottlingBurstLimit': 10}
        if not any(s['StageName'] == '$default' for s in gw.get_stages(ApiId=api_id)['Items']):
            gw.create_stage(ApiId=api_id, StageName='$default', AutoDeploy=True, DefaultRouteSettings=throttle)
        else:
            gw.update_stage(ApiId=api_id, StageName='$default', DefaultRouteSettings=throttle)
        lam = self.c('lambda')
        try:
            lam.add_permission(FunctionName=fn_arn, StatementId='apigw-invoke', Action='lambda:InvokeFunction',
                               Principal='apigateway.amazonaws.com',
                               SourceArn=f'arn:aws:execute-api:{self.region}:{self.account}:{api_id}/*')
        except lam.exceptions.ResourceConflictException:
            pass
        return api_id, f'{api_id}.execute-api.{self.region}.amazonaws.com'

    # ---------- chứng chỉ + CloudFront ----------
    def cert(self):
        acm = self.c('acm', 'us-east-1')
        certs = acm.list_certificates(CertificateStatuses=['PENDING_VALIDATION', 'ISSUED'])['CertificateSummaryList']
        arn = next((x['CertificateArn'] for x in certs if x['DomainName'] == self.domain), None)
        if not arn:
            arn = acm.request_certificate(DomainName=self.domain, ValidationMethod='DNS',
                                          IdempotencyToken='tilltalkweb')['CertificateArn']
            log('yêu cầu chứng chỉ', self.domain)
        for _ in range(20):
            d = acm.describe_certificate(CertificateArn=arn)['Certificate']
            rr = (d.get('DomainValidationOptions') or [{}])[0].get('ResourceRecord')
            if rr:
                return arn, d['Status'], rr
            time.sleep(3)
        return arn, d['Status'], None

    def oac(self):
        cf = self.c('cloudfront')
        name = f'{self.name}-oac'
        for o in cf.list_origin_access_controls()['OriginAccessControlList'].get('Items', []):
            if o['Name'] == name:
                return o['Id']
        return cf.create_origin_access_control(OriginAccessControlConfig={
            'Name': name, 'Description': 'TillTalk web S3', 'SigningProtocol': 'sigv4', 'SigningBehavior': 'always',
            'OriginAccessControlOriginType': 's3'})['OriginAccessControl']['Id']

    def find_dist(self):
        cf = self.c('cloudfront')
        for d in cf.list_distributions().get('DistributionList', {}).get('Items', []):
            if d.get('Comment') == self.name:
                return d
        return None

    def dist_up(self, api_domain, cert_arn, cert_status):
        cf = self.c('cloudfront')
        oac_id = self.oac()
        s3_origin, api_origin = 's3-site', 'api'
        use_domain = cert_status == 'ISSUED'
        cfg = {
            'Comment': self.name, 'Enabled': True, 'DefaultRootObject': 'index.html', 'PriceClass': 'PriceClass_200',
            'HttpVersion': 'http2and3', 'IsIPV6Enabled': True,
            'Origins': {'Quantity': 2, 'Items': [
                {'Id': s3_origin, 'DomainName': f'{self.bucket}.s3.{self.region}.amazonaws.com',
                 'OriginAccessControlId': oac_id, 'S3OriginConfig': {'OriginAccessIdentity': ''}},
                {'Id': api_origin, 'DomainName': api_domain, 'CustomOriginConfig': {
                    'HTTPPort': 80, 'HTTPSPort': 443, 'OriginProtocolPolicy': 'https-only',
                    'OriginSslProtocols': {'Quantity': 1, 'Items': ['TLSv1.2']},
                    'OriginReadTimeout': 60, 'OriginKeepaliveTimeout': 5}},
            ]},
            'DefaultCacheBehavior': {
                'TargetOriginId': s3_origin, 'ViewerProtocolPolicy': 'redirect-to-https', 'Compress': True,
                'CachePolicyId': CACHE_OPTIMIZED, 'ResponseHeadersPolicyId': SECURITY_HEADERS,
                'AllowedMethods': {'Quantity': 2, 'Items': ['GET', 'HEAD'],
                                   'CachedMethods': {'Quantity': 2, 'Items': ['GET', 'HEAD']}}},
            'CacheBehaviors': {'Quantity': 1, 'Items': [{
                'PathPattern': '/api/*', 'TargetOriginId': api_origin, 'ViewerProtocolPolicy': 'https-only',
                'Compress': True, 'CachePolicyId': CACHE_DISABLED, 'OriginRequestPolicyId': ALL_VIEWER_EXCEPT_HOST,
                'AllowedMethods': {'Quantity': 7, 'Items': ['GET', 'HEAD', 'OPTIONS', 'PUT', 'POST', 'PATCH', 'DELETE'],
                                   'CachedMethods': {'Quantity': 2, 'Items': ['GET', 'HEAD']}}}]},
            'CustomErrorResponses': {'Quantity': 0},   # không thay lỗi bằng trang chủ: lỗi /api/* phải giữ nguyên
            'Aliases': {'Quantity': 1, 'Items': [self.domain]} if use_domain else {'Quantity': 0},
            'ViewerCertificate': ({'ACMCertificateArn': cert_arn, 'SSLSupportMethod': 'sni-only',
                                   'MinimumProtocolVersion': 'TLSv1.2_2021'} if use_domain
                                  else {'CloudFrontDefaultCertificate': True}),
        }
        d = self.find_dist()
        if not d:
            cfg['CallerReference'] = str(uuid.uuid4())
            d = cf.create_distribution(DistributionConfig=cfg)['Distribution']
            log('tạo CloudFront', d['Id'], '(mất 3–10 phút để phát hành)')
        else:
            cur = cf.get_distribution_config(Id=d['Id'])
            # khi cập nhật chỉ đổi tên miền + chứng chỉ; giữ nguyên phần còn lại AWS đã điền đủ trường
            merged = cur['DistributionConfig']
            merged['Aliases'], merged['ViewerCertificate'] = cfg['Aliases'], cfg['ViewerCertificate']
            cf.update_distribution(Id=d['Id'], IfMatch=cur['ETag'], DistributionConfig=merged)
            d = cf.get_distribution(Id=d['Id'])['Distribution']
            log('cập nhật CloudFront', d['Id'], '· tên miền riêng:', 'đã gắn' if use_domain else 'chờ chứng chỉ')
        return d

    def invalidate(self, dist_id):
        self.c('cloudfront').create_invalidation(DistributionId=dist_id, InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/*']}, 'CallerReference': str(time.time())})

    def runtime_log_retention(self):
        logs = self.c('logs')
        rid = os.environ['AGENTCORE_RUNTIME_ARN'].split('/')[-1]
        for g in logs.describe_log_groups(logGroupNamePrefix=f'/aws/bedrock-agentcore/runtimes/{rid}')['logGroups']:
            logs.put_retention_policy(logGroupName=g['logGroupName'], retentionInDays=30)


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', action='store_true', help='chỉ tải lại trang web')
    a = ap.parse_args()
    import run_agent
    run_agent.load_env()
    import boto3
    region = os.environ['AWS_REGION']
    sess = boto3.Session(region_name=region)
    account = sess.client('sts').get_caller_identity()['Account']
    d = Deployer(sess, os.environ.get('TILLTALK_ENV', 'dev'), account, region,
                 os.environ.get('WEB_DOMAIN', 'tilltalk.olym3.com'))

    if a.site:
        d.upload_site()
        dist = d.find_dist()
        if dist:
            d.invalidate(dist['Id'])
        return

    d.bucket_up()
    fn_arn = d.lambda_up(d.role_up())
    api_id, api_domain = d.api_up(fn_arn)
    cert_arn, cert_status, rr = d.cert()
    dist = d.dist_up(api_domain, cert_arn, cert_status)
    d.bucket_policy(dist['ARN'])
    d.upload_site()
    d.invalidate(dist['Id'])
    d.runtime_log_retention()

    out = {'updated': time.strftime('%Y-%m-%d %H:%M:%S'), 'bucket': d.bucket, 'lambda': fn_arn, 'api_id': api_id,
           'distribution_id': dist['Id'], 'cloudfront_domain': dist['DomainName'], 'domain': d.domain,
           'certificate_arn': cert_arn, 'certificate_status': cert_status,
           'dns_records': [
               {'purpose': 'Xác thực chứng chỉ ACM (giữ nguyên, không xóa)', 'type': rr['Type'] if rr else 'CNAME',
                'name': rr['Name'] if rr else None, 'value': rr['Value'] if rr else None},
               {'purpose': 'Trỏ tên miền về CloudFront', 'type': 'CNAME', 'name': d.domain + '.',
                'value': dist['DomainName'] + '.'}]}
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    log(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
