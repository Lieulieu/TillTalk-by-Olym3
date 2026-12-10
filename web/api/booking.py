"""Đặt lịch phòng khám và tài khoản người dùng cho trang TillTalk (được handler.py gọi).

Tài khoản: Amazon Cognito, user pool tilltalk-<env>-users (email là tên đăng nhập, không SMS). Đăng ký bằng email + mật khẩu, kích hoạt bằng mã 6 số Cognito gửi qua email.
Phiên đăng nhập nằm trong cookie HttpOnly, Secure, SameSite=Strict, chỉ gửi tới /api (trang web không đọc được).
Dữ liệu: một bảng DynamoDB (on-demand)
  CLINICS              / <clinicId>          phòng khám (do quản trị nhập bằng scripts/manage_booking.py)
  SLOT#<cid>#<ngày>    / <giờ>               số chỗ đã đặt của một khung giờ
  APPT#<id>            / A                   lịch hẹn; GSI1 theo người dùng, GSI2 theo phòng khám + ngày; TTL 30 ngày sau ngày hẹn
Nhân viên phòng khám thuộc nhóm Cognito clinic_<clinicId>; nhóm admin xem được mọi phòng khám.
Không ghi họ tên, số điện thoại, lý do khám hay email vào log.
"""
import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import re
import time
import uuid

import boto3
from boto3.dynamodb.conditions import Key

REGION = os.environ.get('AWS_REGION', 'ap-southeast-2')
POOL = os.environ.get('USER_POOL_ID', '')
CLIENT = os.environ.get('USER_POOL_CLIENT_ID', '')
TABLE = os.environ.get('BOOKING_TABLE', '')
MAIL_FROM = os.environ.get('MAIL_FROM', '')
SITE = os.environ.get('SITE_URL', 'https://tilltalk.olym3.com')

VN = dt.timezone(dt.timedelta(hours=7))
DAYS_AHEAD = 14            # đặt trước tối đa 14 ngày
LEAD_MIN = 60              # phải đặt trước giờ hẹn ít nhất 60 phút
MAX_ACTIVE = 3             # mỗi người tối đa 3 lịch hẹn đang chờ / đã xác nhận
KEEP_DAYS = 30             # xóa lịch hẹn 30 ngày sau ngày hẹn
REFRESH_DAYS = 30
ACTIVE = ('pending', 'confirmed')
STAFF_SET = {'pending': ('confirmed', 'declined'), 'confirmed': ('done', 'no_show', 'declined')}
WEEKDAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')

EMAIL = re.compile(r'^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,180}\.[A-Za-z]{2,24}$')
PHONE = re.compile(r'^(?:\+84|0)\d{9,10}$')
CODE = re.compile(r'^\d{6}$')
ID = re.compile(r'^[a-z0-9-]{3,40}$')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
TIME = re.compile(r'^\d{2}:\d{2}$')

log = logging.getLogger()
idp = boto3.client('cognito-idp', region_name=REGION)
_table = None
_secret = None


def table():
    global _table
    if _table is None:
        _table = boto3.resource('dynamodb', region_name=REGION).Table(TABLE)
    return _table


class Fail(Exception):
    def __init__(self, code, error):
        super().__init__(error)
        self.code, self.error = code, error


# ---------- phản hồi, cookie ----------
class Ctx:
    """Thông tin của một yêu cầu: cookie đọc vào, cookie cần đặt ra."""

    def __init__(self, event):
        self.event = event
        self.cookies = {}
        for c in event.get('cookies') or []:
            k, _, v = c.partition('=')
            self.cookies[k.strip()] = v.strip()
        self.set = []
        self._user = False

    def cookie(self, name, value, max_age):
        self.set.append(f'{name}={value}; Path=/api; Max-Age={max_age}; HttpOnly; Secure; SameSite=Strict')

    def clear(self):
        for n in ('tt_at', 'tt_rt', 'tt_u'):
            self.cookie(n, '', 0)

    def resp(self, code, body=None):
        r = {'statusCode': code,
             'headers': {'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store'},
             'body': '' if body is None else json.dumps(body, ensure_ascii=False)}
        if self.set:
            r['cookies'] = self.set
        return r


def body(event):
    raw = event.get('body') or '{}'
    if event.get('isBase64Encoded'):
        raw = base64.b64decode(raw).decode('utf-8')
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise Fail(400, 'bad_request')
    return data


def s(data, key, n=200):
    v = data.get(key)
    return v.strip()[:n] if isinstance(v, str) else ''


# ---------- Cognito ----------
def secret():
    global _secret
    if _secret is None:
        _secret = idp.describe_user_pool_client(UserPoolId=POOL, ClientId=CLIENT)['UserPoolClient'].get('ClientSecret', '')
    return _secret


def shash(username):
    dig = hmac.new(secret().encode(), (username + CLIENT).encode(), hashlib.sha256).digest()
    return base64.b64encode(dig).decode()


def find_user(email):
    """Tìm người dùng theo email (email đã được kiểm tra định dạng, không có dấu nháy)."""
    users = idp.list_users(UserPoolId=POOL, Filter=f'email = "{email}"', Limit=5).get('Users', [])
    confirmed = [u for u in users if u.get('UserStatus') != 'UNCONFIRMED']
    return (confirmed or users or [None])[0]


def attrs(u):
    return {a['Name']: a['Value'] for a in u.get('Attributes') or u.get('UserAttributes') or []}


def email_of(data):
    e = s(data, 'email', 254).lower()
    if not EMAIL.match(e):
        raise Fail(400, 'bad_email')
    return e


def password_of(data, key='password'):
    p = data.get(key)
    if not isinstance(p, str) or not (8 <= len(p) <= 128):
        raise Fail(400, 'weak_password')
    return p


def start_session(ctx, auth, username):
    ctx.cookie('tt_at', auth['AccessToken'], int(auth.get('ExpiresIn', 3600)))
    if auth.get('RefreshToken'):
        ctx.cookie('tt_rt', auth['RefreshToken'], REFRESH_DAYS * 86400)
        ctx.cookie('tt_u', username, REFRESH_DAYS * 86400)


def password_login(ctx, email, password):
    u = find_user(email)
    if not u:
        raise Fail(401, 'bad_login')
    username = u['Username']
    try:
        r = idp.initiate_auth(ClientId=CLIENT, AuthFlow='USER_PASSWORD_AUTH',
                              AuthParameters={'USERNAME': username, 'PASSWORD': password, 'SECRET_HASH': shash(username)})
    except idp.exceptions.UserNotConfirmedException:
        raise Fail(403, 'not_confirmed')
    except idp.exceptions.PasswordResetRequiredException:
        raise Fail(403, 'reset_required')
    except (idp.exceptions.NotAuthorizedException, idp.exceptions.UserNotFoundException):
        raise Fail(401, 'bad_login')
    if r.get('ChallengeName') == 'NEW_PASSWORD_REQUIRED':
        return {'challenge': 'new_password', 'session': r['Session']}
    start_session(ctx, r['AuthenticationResult'], username)
    return None


def current_user(ctx):
    """Người dùng đang đăng nhập (dict) hoặc None. Tự gia hạn access token bằng refresh token."""
    if ctx._user is not False:
        return ctx._user
    user = None
    at = ctx.cookies.get('tt_at')
    if at:
        try:
            user = idp.get_user(AccessToken=at)
        except idp.exceptions.NotAuthorizedException:
            user = None
    if user is None and ctx.cookies.get('tt_rt') and ctx.cookies.get('tt_u'):
        un = ctx.cookies['tt_u']
        try:
            r = idp.initiate_auth(ClientId=CLIENT, AuthFlow='REFRESH_TOKEN_AUTH',
                                  AuthParameters={'REFRESH_TOKEN': ctx.cookies['tt_rt'], 'SECRET_HASH': shash(un)})
            auth = r['AuthenticationResult']
            ctx.cookie('tt_at', auth['AccessToken'], int(auth.get('ExpiresIn', 3600)))
            user = idp.get_user(AccessToken=auth['AccessToken'])
        except (idp.exceptions.NotAuthorizedException, idp.exceptions.UserNotFoundException):
            ctx.clear()
            user = None
    if user:
        a = attrs(user)
        user = {'username': user['Username'], 'sub': a.get('sub', user['Username']), 'email': a.get('email', '')}
    ctx._user = user
    return user


def need_user(ctx):
    u = current_user(ctx)
    if not u:
        raise Fail(401, 'login_required')
    return u


def groups(u):
    if 'groups' not in u:
        gs = idp.admin_list_groups_for_user(UserPoolId=POOL, Username=u['username'], Limit=50).get('Groups', [])
        u['groups'] = {g['GroupName'] for g in gs}
    return u['groups']


def staff_clinics(u):
    g = groups(u)
    if 'admin' in g:
        return [c['id'] for c in clinics(include_inactive=True)], True
    return sorted(x[len('clinic_'):] for x in g if x.startswith('clinic_')), False


# ---------- tài khoản ----------
def signup(ctx, data):
    email, password = email_of(data), password_of(data)
    if data.get('consent') is not True:
        raise Fail(400, 'consent_required')
    old = find_user(email)
    if old and old.get('UserStatus') != 'UNCONFIRMED':
        raise Fail(409, 'exists')
    if old:                                   # đăng ký lại khi chưa kích hoạt: bỏ bản cũ, mật khẩu mới có hiệu lực
        idp.admin_delete_user(UserPoolId=POOL, Username=old['Username'])
    try:                                      # pool dùng email làm tên đăng nhập
        idp.sign_up(ClientId=CLIENT, SecretHash=shash(email), Username=email, Password=password,
                    UserAttributes=[{'Name': 'email', 'Value': email}])
    except idp.exceptions.InvalidPasswordException:
        raise Fail(400, 'weak_password')
    except idp.exceptions.CodeDeliveryFailureException:
        raise Fail(502, 'mail_failed')
    except idp.exceptions.LimitExceededException:
        raise Fail(429, 'too_many')
    return ctx.resp(200, {'next': 'confirm'})


def confirm(ctx, data):
    email, code = email_of(data), s(data, 'code', 6)
    if not CODE.match(code):
        raise Fail(400, 'bad_code')
    u = find_user(email)
    if not u:
        raise Fail(400, 'bad_code')
    try:
        idp.confirm_sign_up(ClientId=CLIENT, SecretHash=shash(u['Username']), Username=u['Username'], ConfirmationCode=code)
    except idp.exceptions.CodeMismatchException:
        raise Fail(400, 'bad_code')
    except idp.exceptions.ExpiredCodeException:
        raise Fail(400, 'expired_code')
    except idp.exceptions.AliasExistsException:
        raise Fail(409, 'exists')
    except idp.exceptions.NotAuthorizedException:
        pass                                   # đã kích hoạt trước đó
    except idp.exceptions.LimitExceededException:
        raise Fail(429, 'too_many')
    if isinstance(data.get('password'), str):
        try:
            password_login(ctx, email, data['password'])
        except Fail:
            return ctx.resp(200, {'next': 'login'})
        return ctx.resp(200, {'ok': True})
    return ctx.resp(200, {'next': 'login'})


def resend(ctx, data):
    email = email_of(data)
    u = find_user(email)
    if u and u.get('UserStatus') == 'UNCONFIRMED':
        try:
            idp.resend_confirmation_code(ClientId=CLIENT, SecretHash=shash(u['Username']), Username=u['Username'])
        except idp.exceptions.LimitExceededException:
            raise Fail(429, 'too_many')
    return ctx.resp(204)


def login(ctx, data):
    ch = password_login(ctx, email_of(data), password_of(data))
    return ctx.resp(200, ch or {'ok': True})


def new_password(ctx, data):
    """Nhân viên đăng nhập lần đầu bằng mật khẩu tạm: đặt mật khẩu mới."""
    email, password, sess = email_of(data), password_of(data), s(data, 'session', 4096)
    u = find_user(email)
    if not u or not sess:
        raise Fail(400, 'bad_request')
    try:
        r = idp.respond_to_auth_challenge(ClientId=CLIENT, ChallengeName='NEW_PASSWORD_REQUIRED', Session=sess,
                                          ChallengeResponses={'USERNAME': u['Username'], 'NEW_PASSWORD': password,
                                                              'SECRET_HASH': shash(u['Username'])})
    except idp.exceptions.InvalidPasswordException:
        raise Fail(400, 'weak_password')
    except (idp.exceptions.NotAuthorizedException, idp.exceptions.CodeMismatchException):
        raise Fail(401, 'session_expired')
    start_session(ctx, r['AuthenticationResult'], u['Username'])
    return ctx.resp(200, {'ok': True})


def forgot(ctx, data):
    email = email_of(data)
    u = find_user(email)
    if u and u.get('UserStatus') != 'UNCONFIRMED':
        try:
            idp.forgot_password(ClientId=CLIENT, SecretHash=shash(u['Username']), Username=u['Username'])
        except idp.exceptions.LimitExceededException:
            raise Fail(429, 'too_many')
        except (idp.exceptions.InvalidParameterException, idp.exceptions.NotAuthorizedException):
            pass
    return ctx.resp(204)                      # luôn trả 204: không để lộ email nào đã có tài khoản


def reset(ctx, data):
    email, password, code = email_of(data), password_of(data), s(data, 'code', 6)
    if not CODE.match(code):
        raise Fail(400, 'bad_code')
    u = find_user(email)
    if not u:
        raise Fail(400, 'bad_code')
    try:
        idp.confirm_forgot_password(ClientId=CLIENT, SecretHash=shash(u['Username']), Username=u['Username'],
                                    ConfirmationCode=code, Password=password)
    except idp.exceptions.CodeMismatchException:
        raise Fail(400, 'bad_code')
    except idp.exceptions.ExpiredCodeException:
        raise Fail(400, 'expired_code')
    except idp.exceptions.InvalidPasswordException:
        raise Fail(400, 'weak_password')
    except idp.exceptions.LimitExceededException:
        raise Fail(429, 'too_many')
    password_login(ctx, email, password)
    return ctx.resp(200, {'ok': True})


def logout(ctx, data):
    rt = ctx.cookies.get('tt_rt')
    if rt:
        try:
            idp.revoke_token(Token=rt, ClientId=CLIENT, ClientSecret=secret())
        except Exception:   # token đã hết hạn hoặc đã thu hồi
            pass
    ctx.clear()
    return ctx.resp(204)


def me(ctx, data):
    u = current_user(ctx)
    if not u:
        return ctx.resp(200, {'user': None})
    ids, admin = staff_clinics(u)
    return ctx.resp(200, {'user': {'email': u['email'], 'staff': ids, 'admin': admin}})


def delete_account(ctx, data):
    u = need_user(ctx)
    for a in my_items(u):
        if a['status'] in ACTIVE and not is_past(a['date'], a['time']):
            release(a, 'cancelled', by='user')
        table().delete_item(Key={'PK': a['PK'], 'SK': 'A'})
    idp.admin_delete_user(UserPoolId=POOL, Username=u['username'])
    ctx.clear()
    log.info(json.dumps({'route': 'account_delete'}))
    return ctx.resp(204)


# ---------- phòng khám, khung giờ ----------
def now_vn():
    return dt.datetime.now(VN)


def is_past(date, time_):
    t = dt.datetime.strptime(f'{date} {time_}', '%Y-%m-%d %H:%M').replace(tzinfo=VN)
    return t < now_vn()


def clinics(include_inactive=False):
    items = table().query(KeyConditionExpression=Key('PK').eq('CLINICS'))['Items']
    out = []
    for c in items:
        if not include_inactive and not c.get('active', True):
            continue
        out.append({'id': c['SK'], 'name': c['name'], 'city': c.get('city', ''), 'address': c.get('address', ''),
                    'phone': c.get('phone', ''), 'demo': bool(c.get('demo')), 'hours': c.get('hours', {}),
                    'slotMinutes': int(c.get('slotMinutes', 30)), 'capacity': int(c.get('capacity', 1)),
                    'closed': list(c.get('closedDates', [])), 'notifyEmail': c.get('notifyEmail', ''), 'replyTo': c.get('replyTo', ''),
                    'active': c.get('active', True)})
    return sorted(out, key=lambda c: (c['city'], c['name']))


def clinic(cid):
    if not ID.match(cid or ''):
        raise Fail(400, 'bad_clinic')
    c = next((x for x in clinics() if x['id'] == cid), None)
    if not c:
        raise Fail(404, 'bad_clinic')
    return c


def public(c):
    return {k: c[k] for k in ('id', 'name', 'city', 'address', 'phone', 'demo')}


def day_times(c, date):
    """Các khung giờ của phòng khám trong một ngày (chuỗi HH:MM), rỗng nếu nghỉ."""
    d = dt.date.fromisoformat(date)
    if date in c['closed']:
        return []
    step = c['slotMinutes']
    out = []
    for start, end in c['hours'].get(WEEKDAYS[d.weekday()], []):
        t = dt.datetime.combine(d, dt.time.fromisoformat(start))
        stop = dt.datetime.combine(d, dt.time.fromisoformat(end))
        while t + dt.timedelta(minutes=step) <= stop:
            out.append(t.strftime('%H:%M'))
            t += dt.timedelta(minutes=step)
    return out


def check_date(date):
    if not DATE.match(date or ''):
        raise Fail(400, 'bad_date')
    try:
        d = dt.date.fromisoformat(date)
    except ValueError:
        raise Fail(400, 'bad_date')
    today = now_vn().date()
    if not today <= d <= today + dt.timedelta(days=DAYS_AHEAD):
        raise Fail(400, 'bad_date')
    return d


def open_days(c):
    """Các ngày còn ít nhất một khung giờ đặt được (sau mốc bây giờ + 60 phút)."""
    limit = now_vn() + dt.timedelta(minutes=LEAD_MIN)
    out = []
    for i in range(DAYS_AHEAD + 1):
        d = (now_vn().date() + dt.timedelta(days=i)).isoformat()
        if any(dt.datetime.strptime(f'{d} {x}', '%Y-%m-%d %H:%M').replace(tzinfo=VN) >= limit for x in day_times(c, d)):
            out.append(d)
    return out


def list_clinics(ctx, q):
    return ctx.resp(200, {'clinics': [dict(public(c), days=open_days(c)) for c in clinics()],
                          'daysAhead': DAYS_AHEAD})


def slots(ctx, q):
    c = clinic(q.get('clinic'))
    date = q.get('date') or ''
    check_date(date)
    used = {i['SK']: int(i.get('n', 0)) for i in
            table().query(KeyConditionExpression=Key('PK').eq(f"SLOT#{c['id']}#{date}"))['Items']}
    limit = now_vn() + dt.timedelta(minutes=LEAD_MIN)
    out = []
    for t in day_times(c, date):
        when = dt.datetime.strptime(f'{date} {t}', '%Y-%m-%d %H:%M').replace(tzinfo=VN)
        left = c['capacity'] - used.get(t, 0)
        out.append({'time': t, 'left': max(left, 0) if when >= limit else 0})
    return ctx.resp(200, {'clinic': public(c), 'date': date, 'slots': out})


# ---------- lịch hẹn ----------
def view(a, names=None):
    names = names or {}
    return {'id': a['PK'][5:], 'clinicId': a['clinicId'], 'clinic': names.get(a['clinicId'], a.get('clinicName', '')),
            'date': a['date'], 'time': a['time'], 'status': a['status'], 'name': a.get('name', ''),
            'phone': a.get('phone', ''), 'reason': a.get('reason', ''), 'note': a.get('note', ''),
            'demo': bool(a.get('demo')), 'createdAt': int(a.get('createdAt', 0))}


def my_items(u):
    r = table().query(IndexName='GSI1', KeyConditionExpression=Key('GSI1PK').eq(f"USER#{u['sub']}"))
    keys = [{'PK': i['PK'], 'SK': 'A'} for i in r['Items']]
    if not keys:
        return []
    got = boto3.resource('dynamodb', region_name=REGION).batch_get_item(
        RequestItems={TABLE: {'Keys': keys[:100]}})['Responses'][TABLE]
    return sorted(got, key=lambda a: (a['date'], a['time']))


def create(ctx, data):
    u = need_user(ctx)
    c = clinic(s(data, 'clinicId', 40))
    date, time_ = s(data, 'date', 10), s(data, 'time', 5)
    check_date(date)
    if not TIME.match(time_) or time_ not in day_times(c, date):
        raise Fail(400, 'bad_time')
    when = dt.datetime.strptime(f'{date} {time_}', '%Y-%m-%d %H:%M').replace(tzinfo=VN)
    if when < now_vn() + dt.timedelta(minutes=LEAD_MIN):
        raise Fail(400, 'bad_time')
    name = re.sub(r'\s+', ' ', s(data, 'name', 80))
    phone = re.sub(r'[\s.-]', '', s(data, 'phone', 20))
    reason = s(data, 'reason', 300)
    if len(name) < 2:
        raise Fail(400, 'bad_name')
    if not PHONE.match(phone):
        raise Fail(400, 'bad_phone')
    if data.get('consent') is not True:
        raise Fail(400, 'consent_required')
    mine = [a for a in my_items(u) if a['status'] in ACTIVE and not is_past(a['date'], a['time'])]
    if len(mine) >= MAX_ACTIVE:
        raise Fail(409, 'too_many_active')
    if any(a['clinicId'] == c['id'] and a['date'] == date for a in mine):
        raise Fail(409, 'same_day')
    aid = uuid.uuid4().hex[:16]
    expires = int(dt.datetime.combine(dt.date.fromisoformat(date) + dt.timedelta(days=KEEP_DAYS), dt.time()).timestamp())
    item = {'PK': f'APPT#{aid}', 'SK': 'A', 'type': 'appt', 'clinicId': c['id'], 'clinicName': c['name'],
            'demo': c['demo'], 'date': date, 'time': time_, 'status': 'pending', 'name': name, 'phone': phone,
            'reason': reason, 'sub': u['sub'], 'createdAt': int(time.time()), 'expiresAt': expires,
            'GSI1PK': f"USER#{u['sub']}", 'GSI1SK': f'{date}T{time_}#{aid}',
            'GSI2PK': f"CLINIC#{c['id']}#{date}", 'GSI2SK': f'{time_}#{aid}'}
    client = table().meta.client
    try:
        client.transact_write_items(TransactItems=[
            {'Update': {'TableName': TABLE, 'Key': {'PK': f"SLOT#{c['id']}#{date}", 'SK': time_},
                        'UpdateExpression': 'ADD n :one SET expiresAt = :e',
                        'ConditionExpression': 'attribute_not_exists(n) OR n < :cap',
                        'ExpressionAttributeValues': {':one': 1, ':cap': c['capacity'], ':e': expires}}},
            {'Put': {'TableName': TABLE, 'Item': item, 'ConditionExpression': 'attribute_not_exists(PK)'}}])
    except client.exceptions.TransactionCanceledException:
        raise Fail(409, 'slot_full')
    notify_clinic(c, date, time_)
    log.info(json.dumps({'route': 'appt_create', 'clinic': c['id'], 'demo': c['demo']}))
    return ctx.resp(200, {'appointment': view(item)})


def mine(ctx, q):
    u = need_user(ctx)
    return ctx.resp(200, {'appointments': [view(a) for a in my_items(u)]})


def release(a, status, by, note=''):
    """Đổi trạng thái sang hủy/từ chối và trả lại chỗ cho khung giờ (một giao dịch)."""
    client = table().meta.client
    client.transact_write_items(TransactItems=[
        {'Update': {'TableName': TABLE, 'Key': {'PK': a['PK'], 'SK': 'A'},
                    'UpdateExpression': 'SET #s = :s, updatedAt = :t, updatedBy = :b, note = :n',
                    'ConditionExpression': '#s = :old',
                    'ExpressionAttributeNames': {'#s': 'status'},
                    'ExpressionAttributeValues': {':s': status, ':t': int(time.time()), ':b': by, ':n': note,
                                                  ':old': a['status']}}},
        {'Update': {'TableName': TABLE, 'Key': {'PK': f"SLOT#{a['clinicId']}#{a['date']}", 'SK': a['time']},
                    'UpdateExpression': 'ADD n :m', 'ConditionExpression': 'n > :z',
                    'ExpressionAttributeValues': {':m': -1, ':z': 0}}}])


def get_appt(aid):
    if not re.match(r'^[a-f0-9]{16}$', aid or ''):
        raise Fail(404, 'not_found')
    a = table().get_item(Key={'PK': f'APPT#{aid}', 'SK': 'A'}).get('Item')
    if not a:
        raise Fail(404, 'not_found')
    return a


def cancel(ctx, data):
    u = need_user(ctx)
    a = get_appt(s(data, 'id', 40))
    if a.get('sub') != u['sub']:
        raise Fail(404, 'not_found')
    if a['status'] not in ACTIVE or is_past(a['date'], a['time']):
        raise Fail(409, 'cannot_cancel')
    try:
        release(a, 'cancelled', by='user')
    except table().meta.client.exceptions.TransactionCanceledException:
        raise Fail(409, 'cannot_cancel')
    log.info(json.dumps({'route': 'appt_cancel', 'clinic': a['clinicId']}))
    a['status'] = 'cancelled'
    return ctx.resp(200, {'appointment': view(a)})


# ---------- nhân viên phòng khám ----------
def staff_check(ctx, cid):
    u = need_user(ctx)
    ids, admin = staff_clinics(u)
    if not (admin or cid in ids):
        raise Fail(403, 'forbidden')
    return u


def staff_info(ctx, q):
    u = need_user(ctx)
    ids, admin = staff_clinics(u)
    if not ids and not admin:
        raise Fail(403, 'forbidden')
    cs = [c for c in clinics(include_inactive=True) if c['id'] in ids]
    return ctx.resp(200, {'email': u['email'], 'admin': admin, 'clinics': [public(c) for c in cs]})


def staff_list(ctx, q):
    cid, date = q.get('clinic') or '', q.get('date') or ''
    if not ID.match(cid) or not DATE.match(date):
        raise Fail(400, 'bad_request')
    staff_check(ctx, cid)
    r = table().query(IndexName='GSI2', KeyConditionExpression=Key('GSI2PK').eq(f'CLINIC#{cid}#{date}'))
    keys = [{'PK': i['PK'], 'SK': 'A'} for i in r['Items']]
    items = []
    if keys:
        items = boto3.resource('dynamodb', region_name=REGION).batch_get_item(
            RequestItems={TABLE: {'Keys': keys[:100]}})['Responses'][TABLE]
    items.sort(key=lambda a: (a['time'], a.get('createdAt', 0)))
    return ctx.resp(200, {'appointments': [view(a) for a in items]})


def staff_status(ctx, data):
    a = get_appt(s(data, 'id', 40))
    u = staff_check(ctx, a['clinicId'])
    new = s(data, 'status', 20)
    note = s(data, 'note', 200)
    if new not in STAFF_SET.get(a['status'], ()):
        raise Fail(409, 'bad_status')
    by = 'staff:' + u['sub'][:8]
    try:
        if new == 'declined':
            release(a, 'declined', by=by, note=note)
        else:
            table().update_item(Key={'PK': a['PK'], 'SK': 'A'},
                                UpdateExpression='SET #s = :s, updatedAt = :t, updatedBy = :b, note = :n',
                                ConditionExpression='#s = :old', ExpressionAttributeNames={'#s': 'status'},
                                ExpressionAttributeValues={':s': new, ':t': int(time.time()), ':b': by, ':n': note,
                                                           ':old': a['status']})
    except (table().meta.client.exceptions.TransactionCanceledException,
            table().meta.client.exceptions.ConditionalCheckFailedException):
        raise Fail(409, 'bad_status')
    log.info(json.dumps({'route': 'appt_status', 'clinic': a['clinicId'], 'status': new}))
    a['status'], a['note'] = new, note
    return ctx.resp(200, {'appointment': view(a)})


# ---------- email báo phòng khám (không kèm thông tin người bệnh) ----------
def notify_clinic(c, date, time_):
    to = c.get('notifyEmail')
    if not (to and MAIL_FROM):
        return
    d = dt.date.fromisoformat(date).strftime('%d/%m/%Y')
    text = (f'{c["name"]} vừa có một yêu cầu đặt lịch mới lúc {time_} ngày {d}.\n\n'
            f'Mở trang quản lý để xem và xác nhận: {SITE}/clinic.html\n\n'
            'Email này không chứa thông tin người bệnh. – TillTalk by SkillTutorAI')
    try:
        boto3.client('sesv2', region_name=REGION).send_email(
            FromEmailAddress=MAIL_FROM, Destination={'ToAddresses': [to]},
            ReplyToAddresses=[c['replyTo']] if c.get('replyTo') else [],
            Content={'Simple': {'Subject': {'Data': f'[TillTalk] Lịch hẹn mới {time_} {d}', 'Charset': 'UTF-8'},
                                'Body': {'Text': {'Data': text, 'Charset': 'UTF-8'}}}})
    except Exception as e:   # SES còn ở chế độ thử hoặc lỗi mạng: không chặn việc đặt lịch
        log.warning('notify failed: %s', type(e).__name__)


# ---------- định tuyến ----------
POST = {'/api/auth/signup': signup, '/api/auth/confirm': confirm, '/api/auth/resend': resend,
        '/api/auth/login': login, '/api/auth/new-password': new_password, '/api/auth/forgot': forgot,
        '/api/auth/reset': reset, '/api/auth/logout': logout, '/api/account/delete': delete_account,
        '/api/appointments': create, '/api/appointments/cancel': cancel, '/api/clinic/status': staff_status}
GET = {'/api/me': me, '/api/clinics': list_clinics, '/api/slots': slots, '/api/appointments': mine,
       '/api/clinic/info': staff_info, '/api/clinic/appointments': staff_list}
ROUTES = [f'POST {p}' for p in POST] + [f'GET {p}' for p in GET]


def handle(event):
    method, _, path = event.get('routeKey', '').partition(' ')
    ctx = Ctx(event)
    try:
        if method == 'POST' and path in POST:
            return POST[path](ctx, body(event))
        if method == 'GET' and path in GET:
            return GET[path](ctx, event.get('queryStringParameters') or {})
        return ctx.resp(404, {'error': 'not_found'})
    except Fail as f:
        return ctx.resp(f.code, {'error': f.error})
    except json.JSONDecodeError:
        return ctx.resp(400, {'error': 'bad_request'})
