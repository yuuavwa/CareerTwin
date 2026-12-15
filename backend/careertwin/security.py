import hashlib
import hmac
import secrets
import time
from datetime import datetime, timezone


def password_hash(password):
    if len(password) < 12:
        raise ValueError('管理员密码至少 12 位')
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
    return f'scrypt${salt}${digest}'


def verify_password(password, stored):
    try:
        _,salt,digest = stored.split('$')
        actual = hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
        return hmac.compare_digest(actual,digest)
    except (ValueError,TypeError):
        return False


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(store, password):
    rows = store.rows('SELECT password_hash FROM admins WHERE id=1')
    # Also do password work when uninitialized, to reduce trivial timing differences.
    stored = rows[0]['password_hash'] if rows else 'scrypt$'+'00'*16+'$'+'00'*64
    if not verify_password(password,stored) or not rows:
        raise PermissionError('用户名或密码不正确，或管理员尚未初始化')
    token = secrets.token_urlsafe(32)
    with store.connect() as db:
        db.execute('DELETE FROM admin_sessions WHERE expires<?',(time.time(),))
        db.execute('INSERT INTO admin_sessions VALUES(?,?)',(token_hash(token),time.time()+8*3600))
    return token


def authenticated(store, token):
    return bool(token and store.rows('SELECT 1 FROM admin_sessions WHERE token_hash=? AND expires>?',(token_hash(token),time.time())))


def rate_limit(store, key, maximum=20, period=60):
    window = int(time.time())//period*period
    with store.write_lock, store.connect() as db:
        db.execute('DELETE FROM rate_limits WHERE window<?',(int(time.time())-600,))
        row = db.execute('SELECT window,count FROM rate_limits WHERE key=?',(key,)).fetchone()
        count = row['count']+1 if row and row['window']==window else 1
        if count>maximum:
            raise PermissionError('请求过于频繁，请稍后重试')
        db.execute('INSERT OR REPLACE INTO rate_limits VALUES(?,?,?)',(key,window,count))


def reserve_budget(store, settings, tokens):
    day = datetime.now(timezone.utc).date().isoformat()
    with store.write_lock, store.connect() as db:
        db.execute('INSERT OR IGNORE INTO usage(day) VALUES(?)',(day,))
        usage = db.execute('SELECT * FROM usage WHERE day=?',(day,)).fetchone()
        if usage['calls']>=settings.daily_calls or usage['tokens']+tokens>settings.daily_tokens:
            raise PermissionError('今日模型调用预算已用完')
        # Reserve conservatively before request, including failed requests; no overspend race.
        db.execute('UPDATE usage SET calls=calls+1,tokens=tokens+? WHERE day=?',(tokens,day))
