"""Quản trị chức năng đặt lịch phòng khám TillTalk (chạy lại nhiều lần được).

    python scripts/manage_booking.py setup                      # bảng DynamoDB, ứng dụng Cognito, nhóm, email tiếng Việt
    python scripts/manage_booking.py seed-demo                  # 3 phòng khám THỬ NGHIỆM (Cần Thơ, Vĩnh Long, Cà Mau)
    python scripts/manage_booking.py clinic-add --file scripts/clinics.example.json
    python scripts/manage_booking.py clinic-list
    python scripts/manage_booking.py clinic-off --id demo-camau   # ẩn phòng khám (giữ dữ liệu)
    python scripts/manage_booking.py staff-add --email a@b.vn --clinic demo-cantho   # Cognito gửi mật khẩu tạm qua email
    python scripts/manage_booking.py staff-list
    python scripts/manage_booking.py admin-add --email a@b.vn   # quản trị viên: xem mọi phòng khám

Cấu hình ghi vào reports/booking.json (không chứa bí mật); scripts/deploy_web.py đọc tệp này.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / 'reports' / 'booking.json'
sys.path.insert(0, str(ROOT / 'agent'))

SITE = 'https://tilltalk.olym3.com'
CLIENT_NAME = 'tilltalk-web'
MAIL_FROM = 'TillTalk <tilltalk@olym3.com>'

VERIFY_SUBJECT = 'TillTalk – Mã xác nhận / Verification code'
VERIFY_MSG = ('Mã xác nhận TillTalk của bạn là {####}\n\n'
              'Nhập mã này trên trang TillTalk để kích hoạt tài khoản hoặc đặt lại mật khẩu. '
              'Nếu bạn không yêu cầu, hãy bỏ qua email này.\n\n'
              'Your TillTalk verification code is {####}\n\n'
              'TillTalk by SkillTutorAI – ' + SITE)
INVITE_SUBJECT = 'TillTalk – Tài khoản quản lý lịch hẹn phòng khám'
INVITE_MSG = ('Bạn được mời quản lý lịch hẹn của phòng khám trên TillTalk.\n\n'
              'Mở ' + SITE + '/clinic.html, đăng nhập bằng địa chỉ email này và mật khẩu tạm: {####}\n'
              'Lần đầu đăng nhập, bạn sẽ đặt mật khẩu mới. Mật khẩu tạm hết hạn sau 7 ngày.\n\n'
              '(Mã tài khoản: {username})\n\nTillTalk by SkillTutorAI')

POOL_UPDATE_KEYS = ('Policies', 'DeletionProtection', 'LambdaConfig', 'AutoVerifiedAttributes', 'SmsAuthenticationMessage',
                    'UserAttributeUpdateSettings', 'MfaConfiguration', 'DeviceConfiguration', 'EmailConfiguration',
                    'SmsConfiguration', 'UserPoolTags', 'AdminCreateUserConfig', 'UserPoolAddOns',
                    'AccountRecoverySetting', 'UserPoolTier', 'SmsVerificationMessage')

WEEK = {'mon': [['07:30', '11:30'], ['13:30', '17:00']], 'tue': [['07:30', '11:30'], ['13:30', '17:00']],
        'wed': [['07:30', '11:30'], ['13:30', '17:00']], 'thu': [['07:30', '11:30'], ['13:30', '17:00']],
        'fri': [['07:30', '11:30'], ['13:30', '17:00']], 'sat': [['07:30', '11:30']]}
DEMO = [
    {'id': 'demo-cantho', 'name': 'Phòng khám thử nghiệm TillTalk – Cần Thơ', 'city': 'Cần Thơ'},
    {'id': 'demo-vinhlong', 'name': 'Phòng khám thử nghiệm TillTalk – Vĩnh Long', 'city': 'Vĩnh Long'},
    {'id': 'demo-camau', 'name': 'Phòng khám thử nghiệm TillTalk – Cà Mau', 'city': 'Cà Mau'},
]


def log(*a):
    print(*a, flush=True)


def session():
    import run_agent
    run_agent.load_env()
    import boto3
    return boto3.Session(region_name=os.environ['AWS_REGION'])


def cfg():
    if not REPORT.exists():
        sys.exit('Chưa có reports/booking.json: chạy "setup" trước.')
    return json.loads(REPORT.read_text(encoding='utf-8'))


# ---------- setup ----------
def table_up(s, name):
    ddb = s.client('dynamodb')
    try:
        ddb.describe_table(TableName=name)
    except ddb.exceptions.ResourceNotFoundException:
        ddb.create_table(
            TableName=name, BillingMode='PAY_PER_REQUEST',
            AttributeDefinitions=[{'AttributeName': n, 'AttributeType': 'S'} for n in
                                  ('PK', 'SK', 'GSI1PK', 'GSI1SK', 'GSI2PK', 'GSI2SK')],
            KeySchema=[{'AttributeName': 'PK', 'KeyType': 'HASH'}, {'AttributeName': 'SK', 'KeyType': 'RANGE'}],
            GlobalSecondaryIndexes=[
                {'IndexName': g, 'KeySchema': [{'AttributeName': f'{g}PK', 'KeyType': 'HASH'},
                                               {'AttributeName': f'{g}SK', 'KeyType': 'RANGE'}],
                 'Projection': {'ProjectionType': 'KEYS_ONLY'}} for g in ('GSI1', 'GSI2')],
            SSESpecification={'Enabled': True},
            Tags=[{'Key': 'project', 'Value': 'tilltalk'}])
        log('tạo bảng', name)
        ddb.get_waiter('table_exists').wait(TableName=name)
    ttl = ddb.describe_time_to_live(TableName=name)['TimeToLiveDescription']
    if ttl.get('TimeToLiveStatus') not in ('ENABLED', 'ENABLING'):
        ddb.update_time_to_live(TableName=name, TimeToLiveSpecification={'Enabled': True, 'AttributeName': 'expiresAt'})
        log('bật TTL expiresAt')
    try:
        ddb.update_continuous_backups(TableName=name, PointInTimeRecoverySpecification={'PointInTimeRecoveryEnabled': True})
    except Exception as e:   # bảng vừa tạo có thể chưa nhận PITR ngay
        log('PITR chưa bật:', type(e).__name__)


def client_up(idp, pool):
    have = next((c for c in idp.list_user_pool_clients(UserPoolId=pool, MaxResults=60)['UserPoolClients']
                 if c['ClientName'] == CLIENT_NAME), None)
    spec = dict(ExplicitAuthFlows=['ALLOW_USER_PASSWORD_AUTH', 'ALLOW_REFRESH_TOKEN_AUTH'],
                AccessTokenValidity=60, IdTokenValidity=60, RefreshTokenValidity=30,
                TokenValidityUnits={'AccessToken': 'minutes', 'IdToken': 'minutes', 'RefreshToken': 'days'},
                PreventUserExistenceErrors='ENABLED', EnableTokenRevocation=True)
    if have:
        idp.update_user_pool_client(UserPoolId=pool, ClientId=have['ClientId'], ClientName=CLIENT_NAME, **spec)
        return have['ClientId']
    cid = idp.create_user_pool_client(UserPoolId=pool, ClientName=CLIENT_NAME, GenerateSecret=True, **spec)['UserPoolClient']['ClientId']
    log('tạo ứng dụng Cognito', CLIENT_NAME)
    return cid


def pool_up(idp, pool):
    """Email tiếng Việt và chính sách mật khẩu dễ dùng hơn (8 ký tự, có chữ số). Giữ nguyên các thiết lập khác."""
    p = idp.describe_user_pool(UserPoolId=pool)['UserPool']
    upd = {k: p[k] for k in POOL_UPDATE_KEYS if p.get(k) is not None}
    upd['Policies'] = dict(p['Policies'])
    upd['Policies']['PasswordPolicy'] = dict(p['Policies']['PasswordPolicy'], MinimumLength=8, RequireUppercase=False,
                                             RequireLowercase=False, RequireNumbers=True, RequireSymbols=False)
    upd['VerificationMessageTemplate'] = {'DefaultEmailOption': 'CONFIRM_WITH_CODE', 'EmailSubject': VERIFY_SUBJECT,
                                          'EmailMessage': VERIFY_MSG}
    if p.get('VerificationMessageTemplate', {}).get('SmsMessage'):
        upd['VerificationMessageTemplate']['SmsMessage'] = p['VerificationMessageTemplate']['SmsMessage']
    acu = dict(p.get('AdminCreateUserConfig') or {})
    acu['InviteMessageTemplate'] = dict(acu.get('InviteMessageTemplate') or {}, EmailSubject=INVITE_SUBJECT, EmailMessage=INVITE_MSG)
    upd['AdminCreateUserConfig'] = acu
    upd.pop('SmsVerificationMessage', None)
    idp.update_user_pool(UserPoolId=pool, **upd)
    log('cập nhật user pool: email tiếng Việt, mật khẩu ≥ 8 ký tự có chữ số')


def pool_create(idp, name):
    """User pool riêng cho người dùng TillTalk: đăng nhập bằng email, không bắt buộc số điện thoại, không gửi SMS."""
    for p in idp.list_user_pools(MaxResults=60)['UserPools']:
        if p['Name'] == name:
            return p['Id']
    pid = idp.create_user_pool(
        PoolName=name, UsernameAttributes=['email'], AutoVerifiedAttributes=['email'],
        UsernameConfiguration={'CaseSensitive': False}, UserPoolTier='ESSENTIALS', DeletionProtection='ACTIVE',
        MfaConfiguration='OFF', EmailConfiguration={'EmailSendingAccount': 'COGNITO_DEFAULT'},
        Policies={'PasswordPolicy': {'MinimumLength': 8, 'RequireUppercase': False, 'RequireLowercase': False,
                                     'RequireNumbers': True, 'RequireSymbols': False, 'TemporaryPasswordValidityDays': 7}},
        Schema=[{'Name': 'email', 'AttributeDataType': 'String', 'Required': True, 'Mutable': True}],
        AccountRecoverySetting={'RecoveryMechanisms': [{'Priority': 1, 'Name': 'verified_email'}]},
        VerificationMessageTemplate={'DefaultEmailOption': 'CONFIRM_WITH_CODE', 'EmailSubject': VERIFY_SUBJECT,
                                     'EmailMessage': VERIFY_MSG},
        AdminCreateUserConfig={'AllowAdminCreateUserOnly': False,
                               'InviteMessageTemplate': {'EmailSubject': INVITE_SUBJECT, 'EmailMessage': INVITE_MSG}},
        UserPoolTags={'project': 'tilltalk'})['UserPool']['Id']
    log('tạo user pool', name)
    return pid


def group_up(idp, pool, name, desc):
    try:
        idp.create_group(UserPoolId=pool, GroupName=name, Description=desc[:2048])
        log('tạo nhóm', name)
    except idp.exceptions.GroupExistsException:
        pass


def setup(a):
    s = session()
    env = os.environ.get('TILLTALK_ENV', 'dev')
    tname = f'tilltalk-{env}-booking'
    table_up(s, tname)
    idp = s.client('cognito-idp')
    pool = pool_create(idp, f'tilltalk-{env}-users')
    cid = client_up(idp, pool)
    pool_up(idp, pool)
    group_up(idp, pool, 'admin', 'Quản trị TillTalk: xem mọi phòng khám')
    out = {'user_pool_id': pool, 'client_id': cid, 'table': tname, 'mail_from': MAIL_FROM, 'site': SITE,
           'updated': time.strftime('%Y-%m-%d %H:%M:%S')}
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    log(json.dumps(out, ensure_ascii=False, indent=2))


# ---------- phòng khám ----------
def put_clinic(s, c, conf):
    need = ('id', 'name', 'city', 'hours')
    miss = [k for k in need if not c.get(k)]
    if miss:
        sys.exit(f'Phòng khám {c.get("id")} thiếu: {", ".join(miss)}')
    item = {'PK': 'CLINICS', 'SK': c['id'], 'name': c['name'], 'city': c['city'], 'address': c.get('address', ''),
            'phone': c.get('phone', ''), 'hours': c['hours'], 'slotMinutes': int(c.get('slotMinutes', 30)),
            'capacity': int(c.get('capacity', 1)), 'closedDates': c.get('closedDates', []),
            'notifyEmail': c.get('notifyEmail', ''), 'replyTo': c.get('replyTo', ''), 'demo': bool(c.get('demo', False)), 'active': c.get('active', True)}
    s.resource('dynamodb').Table(conf['table']).put_item(Item=item)
    group_up(s.client('cognito-idp'), conf['user_pool_id'], f"clinic_{c['id']}", f"Nhân viên {c['name']}")
    log('lưu phòng khám', c['id'], '(THỬ NGHIỆM)' if item['demo'] else '')


def seed_demo(a):
    s, conf = session(), cfg()
    for d in DEMO:
        put_clinic(s, dict(d, address='Địa chỉ minh họa – chỉ dùng để thử, không phải phòng khám thật', phone='',
                           hours=WEEK, slotMinutes=30, capacity=2, notifyEmail='tilltalk@olym3.com', demo=True), conf)


def clinic_add(a):
    s, conf = session(), cfg()
    data = json.loads(Path(a.file).read_text(encoding='utf-8'))
    for c in (data if isinstance(data, list) else [data]):
        put_clinic(s, c, conf)


def clinic_list(a):
    s, conf = session(), cfg()
    from boto3.dynamodb.conditions import Key
    for c in s.resource('dynamodb').Table(conf['table']).query(KeyConditionExpression=Key('PK').eq('CLINICS'))['Items']:
        log(f"{c['SK']:<18} {'bật' if c.get('active', True) else 'tắt':<4} {'thử nghiệm' if c.get('demo') else 'thật':<11}"
            f" {c['city']:<10} {c['name']}  (mỗi khung {c.get('slotMinutes')} phút, {c.get('capacity')} chỗ)")


def clinic_off(a):
    s, conf = session(), cfg()
    s.resource('dynamodb').Table(conf['table']).update_item(
        Key={'PK': 'CLINICS', 'SK': a.id}, UpdateExpression='SET active = :f', ConditionExpression='attribute_exists(PK)',
        ExpressionAttributeValues={':f': False})
    log('đã ẩn', a.id)


# ---------- nhân viên, quản trị ----------
def user_by_email(idp, pool, email):
    users = idp.list_users(UserPoolId=pool, Filter=f'email = "{email}"', Limit=5).get('Users', [])
    return next((u for u in users if u.get('UserStatus') != 'UNCONFIRMED'), users[0] if users else None)


def invite(idp, pool, email):
    u = user_by_email(idp, pool, email)
    if u:
        return u['Username'], False
    r = idp.admin_create_user(UserPoolId=pool, Username=email, DesiredDeliveryMediums=['EMAIL'],
                              UserAttributes=[{'Name': 'email', 'Value': email}, {'Name': 'email_verified', 'Value': 'true'}])
    return r['User']['Username'], True


def staff_add(a):
    s, conf = session(), cfg()
    idp = s.client('cognito-idp')
    from boto3.dynamodb.conditions import Key
    ids = {c['SK'] for c in s.resource('dynamodb').Table(conf['table']).query(
        KeyConditionExpression=Key('PK').eq('CLINICS'))['Items']}
    if a.clinic not in ids:
        sys.exit(f'Không có phòng khám {a.clinic}')
    email = a.email.strip().lower()
    un, new = invite(idp, conf['user_pool_id'], email)
    idp.admin_add_user_to_group(UserPoolId=conf['user_pool_id'], Username=un, GroupName=f'clinic_{a.clinic}')
    log('đã thêm nhân viên vào', a.clinic, '– Cognito đã gửi mật khẩu tạm qua email' if new else '(tài khoản có sẵn)')


def admin_add(a):
    s, conf = session(), cfg()
    idp = s.client('cognito-idp')
    un, new = invite(idp, conf['user_pool_id'], a.email.strip().lower())
    idp.admin_add_user_to_group(UserPoolId=conf['user_pool_id'], Username=un, GroupName='admin')
    log('đã thêm quản trị viên', '– Cognito đã gửi mật khẩu tạm qua email' if new else '(tài khoản có sẵn)')


JUDGE_CLINIC = {'id': 'demo-judges', 'name': 'TillTalk Demo Clinic (test) – Cần Thơ', 'city': 'Cần Thơ',
                'address': 'Demo address – for testing only, not a real clinic / Địa chỉ minh họa, không phải phòng khám thật',
                'phone': '', 'slotMinutes': 30, 'capacity': 3, 'notifyEmail': 'tilltalk@olym3.com', 'demo': True,
                'hours': {d: [['07:30', '11:30'], ['13:30', '17:00']] for d in ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')}}


def judge_setup(a):
    """Phòng khám thử mở mọi ngày + tài khoản nhân viên cho giám khảo (mật khẩu đặt sẵn, không gửi email)."""
    import secrets, string
    s, conf = session(), cfg()
    put_clinic(s, JUDGE_CLINIC, conf)
    idp, pool, email = s.client('cognito-idp'), conf['user_pool_id'], a.email.strip().lower()
    u = user_by_email(idp, pool, email)
    if not u:
        u = idp.admin_create_user(UserPoolId=pool, Username=email, MessageAction='SUPPRESS',
                                  UserAttributes=[{'Name': 'email', 'Value': email},
                                                  {'Name': 'email_verified', 'Value': 'true'}])['User']
    pw = a.password or ('Tt-' + ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(10)) + '7')
    idp.admin_set_user_password(UserPoolId=pool, Username=u['Username'], Password=pw, Permanent=True)
    idp.admin_add_user_to_group(UserPoolId=pool, Username=u['Username'], GroupName=f"clinic_{JUDGE_CLINIC['id']}")
    log('phòng khám:', JUDGE_CLINIC['id'], '| nhân viên:', email, '| mật khẩu:', pw)


def staff_list(a):
    s, conf = session(), cfg()
    idp = s.client('cognito-idp')
    for g in idp.list_groups(UserPoolId=conf['user_pool_id'])['Groups']:
        if g['GroupName'] == 'admin' or g['GroupName'].startswith('clinic_'):
            us = idp.list_users_in_group(UserPoolId=conf['user_pool_id'], GroupName=g['GroupName'])['Users']
            mails = [next((x['Value'] for x in u['Attributes'] if x['Name'] == 'email'), '?') for u in us]
            log(f"{g['GroupName']:<24} {len(us)} người: {', '.join(mails)}")


def main():
    for st in (sys.stdout, sys.stderr):
        if hasattr(st, 'reconfigure'):
            st.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='Quản trị đặt lịch phòng khám TillTalk')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('setup').set_defaults(f=setup)
    sub.add_parser('seed-demo').set_defaults(f=seed_demo)
    p = sub.add_parser('clinic-add'); p.add_argument('--file', required=True); p.set_defaults(f=clinic_add)
    sub.add_parser('clinic-list').set_defaults(f=clinic_list)
    p = sub.add_parser('clinic-off'); p.add_argument('--id', required=True); p.set_defaults(f=clinic_off)
    p = sub.add_parser('staff-add'); p.add_argument('--email', required=True); p.add_argument('--clinic', required=True)
    p.set_defaults(f=staff_add)
    p = sub.add_parser('admin-add'); p.add_argument('--email', required=True); p.set_defaults(f=admin_add)
    sub.add_parser('staff-list').set_defaults(f=staff_list)
    p = sub.add_parser('judge-setup'); p.add_argument('--email', required=True); p.add_argument('--password')
    p.set_defaults(f=judge_setup)
    a = ap.parse_args()
    a.f(a)


if __name__ == '__main__':
    main()
