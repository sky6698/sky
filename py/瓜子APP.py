# -*- coding: utf-8 -*-
"""
瓜子 | 秒播 —— 按无名影视 `runtime/sky/index.js` 内置新版瓜子（Om0 模块）重写的 TVBox py 源。

与旧 03_guazi.js（Qf0）的主要差异：
  - 5 个新 API 域名；请求头 `code: GZ0007 / Version: 2611020 / Packagename: … / Ver/api-ver: 3.0.6.5 / okhttp/3.12.0`
  - 客户端按响应 Date 头校准服务器时钟（serverClockOffsetMs），请求表单 time 用校准后的秒
  - 设备号按新版 GJt() 生成：phoneModel(品牌-机型) + newKey(SHA1) + oldKey(带校验的 18 字节 base64)
  - 认证存储 `/guazi/auth` 结构：{device:{phoneModel,newKey,oldKey}, tokenVer:"3065-v2", token, tokenId}
  - token 1800s，过期先 refresh(/App/Authentication/Authenticator/refresh)，失效则 signIn → signUp 重新登录
  - detail: /App/IndexPlay/playInfo → Vod/showOne(vurl_clouds) → Vurl/show 多线路
  - play: /App/Resource/VurlDetail/showOne 逐档位重试（最多 5 次），校验 URL 第 5 段时间戳
    剩余有效期 >= 120 秒才采用，否则等待 120+S*80ms 重取；不再自行探测 403

加密（AES-128-CBC / RSA PKCS#1 v1.5 / MD5 签名）全部纯 Python 实现，不依赖第三方库。
"""

import base64
import datetime
import gzip
import hashlib
import hmac
import json
import math
import os
import random
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime

try:
    from base.spider import Spider as _Spider
except Exception:
    class _Spider(object):
        pass

# ------------------------------------------------------------------ 协议常量（对齐 sky Om0）
HOSTS = [
    'https://sdapi.jgmewb4n.com',
    'https://api.p76mu6jj.com',
    'https://api.rzk2tkr9.com',
    'https://sdapi.cvnfdfgq.com',
    'https://sdapi.xp835x6v.com',
]
CODE = 'GZ0007'
VER = '3.0.6.5'
VERSION = '2611020'
PKG = 'com.a10f54a602.a81184c924.tfb7cf713a20261215'
API_UA = 'okhttp/3.12.0'
PLAY_UA = 'Lavf/57.83.100'
DEFAULT_PLAY_REF = 'http://WJiZxLXA2.com/'
SIGN_TAIL = '*&zvdvdvddbfikkkumtmdwqppp?|4Y!s!2br'
TOKEN_VER = '3065-v2'
TOKEN_TTL = 1800
PAGE_SIZE = 30
URL_MIN_TTL = 120
PLAY_RETRIES = 5
AUTH_FILE = 'guazi_app_auth.json'
LINE_BASE = '瓜子'

PUB_KEY = (
    'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDUM5+/y8sPsWkd1/RQS64X259EUwxFXFE5'
    'HlA65MqrxnPs0JqoSRojSDy5QhwvROlaD6TwRQHKMY2OAZ6SnQeUJsChTEFIR9qUkwrs3/MVU'
    'Mxjsv6JS6Oe/juclyJGTgVmDhB55EafXsD0SQYVj/QXXsxR6ewR5E2kL52yAAD4yQIDAQAB'
)
PRIV_KEY = (
    'MIICdgIBADANBgkqhkiG9w0BAQEFAASCAmAwggJcAgEAAoGAe6hKrWLi1zQmjTT1ozbE4QdFeJGN'
    'xubxld6GrFGximxfMsMB6BpJhpcTouAqywAFppiKetUBBbXwYsYU1wNr648XVmPmCMCy4rY8vdliF'
    'nbMUj086DU6Z+/oXBdWU3/b1G0DN3E9wULRSwcKZT3wj/cCI1vsCm3gj2R5SqkA9Y0CAwEAAQKBgA'
    'JH+4CxV0/zBVcLiBCHvSANm0l7HetybTh/j2p0Y1sTXro4ALwAaCTUeqdBjWiLSo9lNwDHFyq8zX90'
    '+gNxa7c5EqcWV9FmlVXr8VhfBzcZo1nXeNdXFT7tQ2yah/odtdcx+vRMSGJd1t/5k5bDd9wAvYdIDb'
    'lMAg+wiKKZ5KcdAkEA1cCakEN4NexkF5tHPRrR6XOY/XHfkqXxEhMqmNbB9U34saTJnLWIHC8IXys6'
    'Qmzz30TtzCjuOqKRRy+FMM4TdwJBAJQZFPjsGC+RqcG5UvVMiMPhnwe/bXEehShK86yJK/g/UiKrO8'
    '7h3aEu5gcJqBygTq3BBBoH2md3pr/W+hUMWBsCQQChfhTIrdDinKi6lRxrdBnn0Ohjg2cwuqK5zzU9'
    'p/N+S9x7Ck8wUI53DKm8jUJE8WAG7WLj/oCOWEh+ic6NIwTdAkEAj0X8nhx6AXsgCYRql1klbqtVmL'
    '8+95KZK7PnLWG/IfjQUy3pPGoSaZ7fdquG8bq8oyf5+dzjE/oTXcByS+6XRQJAP/5ciy1bL3NhUhsa'
    'OVy55MHXnPjdcTX0FaLi+ybXZIfIQ2P4rb19mVq1feMbCXhz+L1rG8oat5lYKFpe8k83ZA=='
)

CATES = [
    ('电影', '1'), ('电视剧', '2'), ('动漫', '3'), ('综艺', '4'), ('短剧', '64'),
    ('音乐', '72'), ('AI漫剧', '74'), ('电影解说', '73'), ('体育解说', '71'), ('电竞解说', '70'),
]

TYPE_SUBS = {
    '1': [('动作片', '5'), ('悬疑片', '29'), ('喜剧片', '6'), ('爱情片', '7'), ('科幻片', '8'),
          ('恐怖片', '9'), ('剧情片', '10'), ('战争片', '11'), ('动画片', '36'), ('纪录片', '20'),
          ('灾难片', '38'), ('犯罪片', '61')],
    '2': [('国产剧', '12'), ('香港剧', '13'), ('台湾剧', '14'), ('欧美剧', '15'), ('日本剧', '16'),
          ('韩国剧', '17'), ('海外剧', '18'), ('泰国剧', '19'), ('新加坡剧', '69')],
    '3': [('中国动漫', '30'), ('日本动漫', '31'), ('欧美动漫', '33')],
    '4': [('大陆综艺', '22'), ('港台综艺', '23'), ('日韩综艺', '24'), ('欧美综艺', '25')],
}
DEFAULT_SUB = {'1': '5', '2': '12', '3': '30', '4': '22'}
EXTRA_FILTERS = {
    'area': [('全部', '0'), ('大陆', '大陆'), ('中国香港', '香港'), ('中国台湾', '台湾'),
             ('欧美', '欧美'), ('日本', '日本'), ('韩国', '韩国'), ('东南亚', '东南亚'), ('其他', '其他')],
    'year': [('全部', '0'), ('2026', '2026'), ('2025', '2025'), ('2024', '2024'), ('2023', '2023'),
             ('2022', '2022'), ('2021', '2021'), ('2020', '2020'), ('2019', '2019')],
}

# 新版 GJt() 的设备池: (brand, manufacturer, model, device, board, platform, build)
DEVICES = [
    ('Xiaomi', 'Xiaomi', 'Redmi K30', 'phoenix', 'phoenix', 'qcom', 'QKQ1.191014.001'),
    ('samsung', 'samsung', 'SM-S9180', 'dm3q', 'kalama', 'qcom', None),
    ('samsung', 'samsung', 'SM-S9280', 'e3q', 'pineapple', 'qcom', None),
    ('Xiaomi', 'Xiaomi', '2211133C', 'fuxi', 'kalama', 'qcom', None),
    ('Xiaomi', 'Xiaomi', '23127PN0CC', 'houji', 'pineapple', 'qcom', None),
    ('Xiaomi', 'Redmi', '23013RK75C', 'socrates', 'kalama', 'qcom', None),
    ('OnePlus', 'OnePlus', 'PJD110', 'OP595DL1', 'pineapple', 'qcom', None),
    ('OPPO', 'OPPO', 'PHB110', 'OP594DL1', 'kalama', 'qcom', None),
    ('vivo', 'vivo', 'V2307A', 'PD2307', 'kalama', 'qcom', None),
]
DEFAULT_BUILD = 'UP1A.231005.007'

AUTH_ERR_RE = re.compile(
    r'登录状态已失效|token.*不能为空|token 过期时间|重新打开\s*App|重新.*登录|非官方渠道'
    r'|账号.*(禁用|异常|封)|code[= ]*(401|301)', re.I)


# ------------------------------------------------------------------ 纯 Python AES-128-CBC
def _xt(a):
    a <<= 1
    return (a ^ 0x1b) & 0xff if a & 0x100 else a


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xt(a)
        b >>= 1
    return r & 0xff


def _rotl8(x, n):
    return ((x << n) | (x >> (8 - n))) & 0xff


def _build_sbox():
    box = [0] * 256
    p = q = 1
    while True:
        p = (p ^ ((p << 1) & 0xff) ^ (0x1b if p & 0x80 else 0)) & 0xff
        q ^= (q << 1) & 0xff
        q ^= (q << 2) & 0xff
        q ^= (q << 4) & 0xff
        q &= 0xff
        if q & 0x80:
            q ^= 0x09
        box[p] = (q ^ _rotl8(q, 1) ^ _rotl8(q, 2) ^ _rotl8(q, 3) ^ _rotl8(q, 4)) ^ 0x63
        if p == 1:
            break
    box[0] = 0x63
    return box


_SBOX = _build_sbox()
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i


class AES128(object):
    """AES-128-CBC + PKCS#7，与 Node crypto createCipheriv/createDecipheriv 默认填充一致"""

    def __init__(self, key, iv):
        if len(key) != 16 or len(iv) != 16:
            raise ValueError('AES-128 需要 16 字节 key/iv')
        self.iv = iv
        self.rk = self._expand(key)

    @staticmethod
    def _expand(key):
        w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
        rcon = 1
        for i in range(4, 44):
            t = list(w[i - 1])
            if i % 4 == 0:
                t = [_SBOX[x] for x in t[1:] + t[:1]]
                t[0] ^= rcon
                rcon = _xt(rcon)
            w.append([w[i - 4][j] ^ t[j] for j in range(4)])
        return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]

    def _enc_block(self, b):
        sb = _SBOX
        s = [b[i] ^ self.rk[0][i] for i in range(16)]
        for r in range(1, 10):
            t = [sb[x] for x in s]
            s = [t[4 * ((c + row) % 4) + row] for c in range(4) for row in range(4)]
            k = self.rk[r]
            for c in range(4):
                i = 4 * c
                a0, a1, a2, a3 = s[i], s[i + 1], s[i + 2], s[i + 3]
                s[i] = _xt(a0) ^ (_xt(a1) ^ a1) ^ a2 ^ a3 ^ k[i]
                s[i + 1] = a0 ^ _xt(a1) ^ (_xt(a2) ^ a2) ^ a3 ^ k[i + 1]
                s[i + 2] = a0 ^ a1 ^ _xt(a2) ^ (_xt(a3) ^ a3) ^ k[i + 2]
                s[i + 3] = (_xt(a0) ^ a0) ^ a1 ^ a2 ^ _xt(a3) ^ k[i + 3]
        t = [sb[x] for x in s]
        s = [t[4 * ((c + row) % 4) + row] for c in range(4) for row in range(4)]
        return bytes([s[i] ^ self.rk[10][i] for i in range(16)])

    def _dec_block(self, b):
        ib = _INV_SBOX
        k = self.rk[10]
        s = [b[i] ^ k[i] for i in range(16)]
        for r in range(9, 0, -1):
            t = [s[4 * ((c - row) % 4) + row] for c in range(4) for row in range(4)]
            t = [ib[x] for x in t]
            k = self.rk[r]
            t = [t[i] ^ k[i] for i in range(16)]
            for c in range(4):
                i = 4 * c
                a0, a1, a2, a3 = t[i], t[i + 1], t[i + 2], t[i + 3]
                s[i] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
                s[i + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
                s[i + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
                s[i + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
        t = [s[4 * ((c - row) % 4) + row] for c in range(4) for row in range(4)]
        t = [ib[x] for x in t]
        return bytes([t[i] ^ self.rk[0][i] for i in range(16)])

    def cbc_encrypt(self, data):
        pad = 16 - len(data) % 16
        data = data + bytes([pad]) * pad
        out, prev = [], self.iv
        for i in range(0, len(data), 16):
            prev = self._enc_block(bytes([data[i + j] ^ prev[j] for j in range(16)]))
            out.append(prev)
        return b''.join(out)

    def cbc_decrypt(self, data):
        out, prev = [], self.iv
        for i in range(0, len(data), 16):
            blk = data[i:i + 16]
            dec = self._dec_block(blk)
            out.append(bytes([dec[j] ^ prev[j] for j in range(16)]))
            prev = blk
        raw = b''.join(out)
        if raw:
            p = raw[-1]
            if 1 <= p <= 16 and raw[-p:] == bytes([p]) * p:
                raw = raw[:-p]
        return raw


# ------------------------------------------------------------------ 纯 Python RSA (PKCS#1 v1.5)
def _tlv(buf, i):
    tag = buf[i]
    i += 1
    ln = buf[i]
    i += 1
    if ln & 0x80:
        n = ln & 0x7f
        ln = int.from_bytes(buf[i:i + n], 'big')
        i += n
    return tag, buf[i:i + ln], i + ln


def _rsa_priv(der):
    def walk(buf, depth=0):
        if depth > 4:
            return None
        items, i = [], 0
        try:
            while i < len(buf):
                tag, val, i = _tlv(buf, i)
                items.append((tag, val))
        except Exception:
            return None
        ints = [v for t, v in items if t == 0x02]
        if len(ints) >= 9:
            return int.from_bytes(ints[1], 'big'), int.from_bytes(ints[3], 'big')
        for t, v in items:
            if t in (0x30, 0x04):
                r = walk(v, depth + 1)
                if r:
                    return r
        return None
    return walk(der)


def _rsa_pub(der_b64):
    der = base64.b64decode(der_b64)
    _, outer, _ = _tlv(der, 0)
    _, _, j = _tlv(outer, 0)
    _, bits, j = _tlv(outer, j)
    if bits and bits[0] == 0:
        bits = bits[1:]
    _, seq, _ = _tlv(bits, 0)
    _, nb, m = _tlv(seq, 0)
    _, eb, m = _tlv(seq, m)
    return int.from_bytes(nb, 'big'), int.from_bytes(eb, 'big')


_PUB = _rsa_pub(PUB_KEY)
_PRIV = _rsa_priv(base64.b64decode(PRIV_KEY))


def rsa_encrypt_b64(msg):
    if isinstance(msg, str):
        msg = msg.encode('utf-8')
    n, e = _PUB
    k = (n.bit_length() + 7) // 8
    ps = bytearray()
    while len(ps) < k - 3 - len(msg):
        ps.append(random.randint(1, 255))
    em = b'\x00\x02' + bytes(ps) + b'\x00' + msg
    return base64.b64encode(pow(int.from_bytes(em, 'big'), e, n).to_bytes(k, 'big')).decode()


def rsa_decrypt_b64(cipher_b64):
    if not _PRIV:
        return b''
    n, d = _PRIV
    k = (n.bit_length() + 7) // 8
    c = int.from_bytes(base64.b64decode(cipher_b64), 'big')
    em = pow(c, d, n).to_bytes(k, 'big')
    if len(em) < 11 or em[0] != 0 or em[1] != 2:
        return b''
    idx = em.find(b'\x00', 2)
    return em[idx + 1:] if idx > 0 else b''


# ------------------------------------------------------------------ 工具函数
class ApiError(Exception):
    pass


class NeedSignUp(ApiError):
    """signIn 返回 403 用户不存在，需改走 signUp"""


def _now():
    return int(time.time())


def _i32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def _hq(s):
    """JS hQ(): 32 位有符号滚动哈希"""
    t = 0
    for ch in str(s):
        t = (t * 31 + ord(ch)) & 0xFFFFFFFF
    return _i32(t)


def _i64(v):
    return (v & 0xFFFFFFFFFFFFFFFF).to_bytes(8, 'big')


def _pm0(e14):
    digest = hmac.new(b'd6fc3a4a06adbde89223bvefedc24fecde188aaa9161', e14, hashlib.sha1).digest()
    return _hq(base64.b64encode(digest).decode())


def _gen_old_key():
    e = bytearray(os.urandom(18))
    e[0:4] = (_now() & 0xFFFFFFFF).to_bytes(4, 'big')
    e[8] = 3
    e[9] = 0
    e[10:14] = _i32(_hq(base64.b64encode(os.urandom(16)).decode())).to_bytes(4, 'big', signed=True)
    e[14:18] = _pm0(bytes(e[:14])).to_bytes(4, 'big', signed=True)
    return base64.b64encode(bytes(e)).decode()


def _valid_old_key(k):
    if not re.match(r'^[A-Za-z0-9+/]{24}$', str(k or '')):
        return False
    try:
        t = base64.b64decode(k)
    except Exception:
        return False
    if len(t) != 18:
        return False
    try:
        tail = int.from_bytes(t[14:18], 'big', signed=True)
    except Exception:
        return False
    return t[8] == 3 and t[9] == 0 and tail == _pm0(t[:14])


def _gen_device():
    """对齐 JS GJt()"""
    brand, mfr, model, dev, board, plat, build = random.choice(DEVICES)
    build = build or DEFAULT_BUILD
    g = 'unknown'
    y = os.urandom(8).hex()
    parts = [dev, mfr, model, board, build, plat, model, g]
    raw = '3883756' + ''.join(str(len(p) % 10) for p in parts)
    buf = _i64(_hq(raw)) + _i64(_hq(g))
    digest = hashlib.sha1(('%s|%s|%s' % (y, g, buf.hex())).encode('utf-8')).hexdigest().upper()
    phone = re.sub(r'[ _]', '', brand + '-' + model).lower()
    return {'phoneModel': phone, 'newKey': digest, 'oldKey': _gen_old_key()}


def _res_rank(s):
    """对齐 JS Em0() / Dm0() 的分辨率数值"""
    t = str(s or '')
    if re.search(r'4k', t, re.I):
        return 2160
    if re.search(r'2k', t, re.I):
        return 1440
    m = re.search(r'\d+', t)
    return int(m.group(0)) if m else 0


def _clean_title(title):
    """对齐 JS Pn()/Xvt() 的标题清洗"""
    t = str(title if title is not None else '').strip()
    t = re.sub(r'[$#]', ' ', t)
    t = re.sub(r'[<>\u300a\u300b]', '', t)
    return re.sub(r'\s+', ' ', t).strip()


def _raw_params(text):
    """对齐 JS Ahe()：取 || 之前、按 & 拆的原始参数字典（不做 vod_d_id 映射）"""
    s = str(text or '').split('||', 1)[0]
    out = {}
    for kv in s.split('&'):
        i = kv.find('=')
        if i > 0:
            out[kv[:i]] = kv[i + 1:]
    return out


def _parse_play_id(pid):
    """解析 play id：剥标题($ 前)、|| 后档位，映射 vod_d_id → vod_id"""
    text = str(pid or '')
    if '$' in text:
        text = text.split('$', 1)[1]
    params = _raw_params(text)
    if params.get('vod_d_id') and not params.get('vod_id'):
        params['vod_id'] = params.pop('vod_d_id')
    else:
        params.pop('vod_d_id', None)
    return {k: urllib.parse.unquote(v) for k, v in params.items()}


def _url_ttl(url, now_s):
    """对齐 JS BJt()：URL 第 5 段（14 位 yyyymmddHHMMSS，+08:00）剩余有效秒数"""
    seg = str(url or '').split('/')[4] if len(str(url or '').split('/')) > 4 else ''
    if not re.match(r'^\d{14}$', seg):
        return None
    try:
        dt = datetime.datetime(
            int(seg[0:4]), int(seg[4:6]), int(seg[6:8]),
            int(seg[8:10]), int(seg[10:12]), int(seg[12:14]),
            tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
        ts_ms = dt.timestamp() * 1000.0
        return int(math.floor((ts_ms - now_s * 1000.0) / 1000.0 + 0.5))
    except Exception:
        return None


def _videos(lst):
    """对齐 JS mQ()：媒体列表映射"""
    out = []
    for t in lst or []:
        if not isinstance(t, dict) or not t.get('vod_id'):
            continue
        cont = str(t.get('vod_continu') or '0')
        if cont == '0':
            remarks = '电影'
        elif str(t.get('is_end')).lower() in ('true', '1') and t.get('vod_total'):
            remarks = '全%s集' % t.get('vod_total')
        else:
            remarks = '更新至%s集' % cont
        name = t.get('vod_name') or t.get('c_name') or t.get('target_name') or ''
        if not name:
            continue
        out.append({
            'vod_id': str(t.get('vod_id')),
            'vod_name': name,
            'vod_pic': t.get('vod_pic') or t.get('c_pic') or t.get('slide_pic') or '',
            'vod_remarks': remarks,
        })
    return out


def _auth_path():
    try:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), AUTH_FILE)
    except Exception:
        return os.path.join(os.getcwd(), AUTH_FILE)


# ------------------------------------------------------------------ 协议客户端
class Client(object):
    """对齐 sky Om0 内部状态与请求（zh/iD/IJt/CJt/vJt/bhe/EJt/PJt）"""

    def __init__(self, hosts=None):
        self.hosts = list(hosts or HOSTS) or list(HOSTS)
        self.host_index = 0
        self.host = self.hosts[0]
        self.device = None
        self.token = ''
        self.token_id = ''
        self.token_refreshed_at = 0
        self.play_ref = DEFAULT_PLAY_REF
        self.play_ref_loaded_at = 0
        self.server_clock_offset_ms = 0
        self.server_clock_known = False
        self._load_auth()

    # ------------------------------------------------ 认证存储
    def _load_auth(self):
        try:
            with open(_auth_path(), 'r', encoding='utf-8') as f:
                d = json.load(f)
        except Exception:
            d = {}
        if not isinstance(d, dict):
            return
        dev = d.get('device')
        if (isinstance(dev, dict) and dev.get('newKey') and dev.get('phoneModel')
                and _valid_old_key(dev.get('oldKey'))):
            self.device = {
                'phoneModel': str(dev.get('phoneModel')),
                'newKey': str(dev.get('newKey')),
                'oldKey': str(dev.get('oldKey')),
            }
            if d.get('tokenVer') == TOKEN_VER:
                self.token = str(d.get('token') or '')
                self.token_id = str(d.get('tokenId') or '')
                try:
                    self.token_refreshed_at = float(d.get('tokenRefreshedAt') or 0)
                except (TypeError, ValueError):
                    self.token_refreshed_at = 0

    def _save_auth(self):
        try:
            with open(_auth_path(), 'w', encoding='utf-8') as f:
                json.dump({
                    'device': self.device,
                    'tokenVer': TOKEN_VER,
                    'token': self.token,
                    'tokenId': self.token_id,
                    'tokenRefreshedAt': self.token_refreshed_at,
                    'updatedAt': int(time.time() * 1000),
                }, f)
        except Exception:
            pass

    # ------------------------------------------------ 请求构造
    def _khe(self):
        off = self.server_clock_offset_ms if self.server_clock_known else 0
        return int(math.floor((time.time() * 1000.0 + off) / 1000.0))

    def _form(self, payload):
        """对齐 JS CJt()"""
        k = os.urandom(8).hex()
        iv = os.urandom(8).hex()
        body = json.dumps(payload or {}, ensure_ascii=False, separators=(',', ':'))
        request_key = AES128(k.encode('utf-8'), iv.encode('utf-8')).cbc_encrypt(
            body.encode('utf-8')).hex().upper()
        keys = rsa_encrypt_b64(json.dumps({'key': k, 'iv': iv}, separators=(',', ':')))
        t = str(self._khe())
        phone_model = (self.device or {}).get('phoneModel') or ''
        form = {
            'token': self.token or '',
            'token_id': '',
            'phone_type': '1',
            'time': t,
            'phone_model': phone_model,
            'keys': keys,
            'request_key': request_key,
            'signature': '',
            'app_id': '1',
            'ad_version': '1',
        }
        raw = ('token_id=%s,token=%s,phone_type=%s,request_key=%s,app_id=%s,time=%s,keys=%s%s'
               % (form['token_id'], form['token'], form['phone_type'], form['request_key'],
                  form['app_id'], form['time'], form['keys'], SIGN_TAIL))
        form['signature'] = hashlib.md5(raw.encode('utf-8')).hexdigest().upper()
        return form

    def _api(self, path, payload):
        """对齐 JS vJt() + IJt()：单次请求 + 解响应 + 校准时钟"""
        form = self._form(payload)
        data = urllib.parse.urlencode(form).encode('utf-8')
        host = self.host.rstrip('/')
        u = urllib.parse.urlparse(host)
        req = urllib.request.Request(host + path, data=data, method='POST')
        # 直接赋 dict 以保留头名原样大小写（add_header 会 capitalize）
        req.headers = {
            'code': CODE,
            'lang': 'zh_cn',
            'Cache-Control': 'no-cache',
            'Version': VERSION,
            'PackageName': PKG,
            'Ver': VER,
            'api-ver': VER,
            'Referer': host,
            'Content-Type': 'application/x-www-form-urlencoded',
            'Host': u.netloc,
            'Connection': 'Keep-Alive',
            'Accept-Encoding': 'gzip',
            'User-Agent': API_UA,
        }
        ctx = ssl._create_unverified_context()
        try:
            resp = urllib.request.urlopen(req, timeout=15, context=ctx)
        except urllib.error.HTTPError as e:
            body = ''
            try:
                body = e.read().decode('utf-8', 'replace')[:120]
            except Exception:
                pass
            if e.code == 200:
                js = self._parse_body(e.headers, body)
                return self._parse(path, js)
            raise ApiError('HTTP %s: %s' % (e.code, body))
        with resp:
            date_hdr = resp.headers.get('Date')
            if date_hdr:
                try:
                    srv_ms = parsedate_to_datetime(date_hdr).timestamp() * 1000.0
                    self.server_clock_offset_ms = srv_ms - time.time() * 1000.0
                    self.server_clock_known = True
                except Exception:
                    pass
            raw = resp.read()
            if (resp.headers.get('Content-Encoding') or '').lower() == 'gzip':
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            text = raw.decode('utf-8', 'replace')
        try:
            js = json.loads(text)
        except Exception:
            raise ApiError('非 JSON 响应: %s' % text[:120])
        return self._parse(path, js)

    @staticmethod
    def _parse_body(headers, text):
        try:
            return json.loads(text)
        except Exception:
            return {}

    def _parse(self, path, js):
        """对齐 JS IJt() 业务码处理 + NJt() 响应解密"""
        if not isinstance(js, dict):
            raise ApiError('响应非 JSON 对象')
        msg = str(js.get('msg') or '')
        if 'code' in js:
            try:
                code = int(js.get('code'))
            except (TypeError, ValueError):
                code = -1
            if code != 200:
                if path.endswith('/signIn') and code == 403 and '用户不存在，请以设备号注册' in msg:
                    raise NeedSignUp(msg)
                if '签名错误' in msg:
                    raise ApiError('瓜子签名错误：%s' % path)
                raise ApiError('瓜子业务错误 code=%s: %s' % (code, msg))
        if '签名错误' in msg:
            raise ApiError('瓜子签名错误：%s' % path)
        u = js.get('data')
        if not isinstance(u, dict) or not u.get('keys') or not u.get('response_key'):
            raise ApiError('瓜子接口无数据：%s' % path)
        kv = json.loads(rsa_decrypt_b64(str(u['keys'])).decode('utf-8'))
        plain = AES128(str(kv['key']).encode('utf-8'), str(kv['iv']).encode('utf-8')).cbc_decrypt(
            bytes.fromhex(str(u['response_key'])))
        try:
            return json.loads(plain.decode('utf-8', 'replace'))
        except Exception:
            raise ApiError('瓜子接口返回解密失败：%s' % path)

    # ------------------------------------------------ 认证流程
    @staticmethod
    def _is_auth_err(e):
        return bool(AUTH_ERR_RE.search(str(e)))

    @staticmethod
    def _is_sign_err(e):
        return '签名错误' in str(e)

    def _call(self, path, payload):
        """对齐 JS iD()：按 host 轮替（每个 2 次），签名错误首轮且已知时钟可再试"""
        last = None
        start = self.host_index
        n = len(self.hosts)
        body = payload
        if path == '/App/IndexPlay/playInfo':
            body = {
                'token_id': self.token_id,
                'vod_id': (payload or {}).get('vod_id', ''),
                'mobile_time': self._khe(),
                'token': self.token,
            }
        for k in range(n):
            idx = (start + k) % n
            self.host_index = idx
            self.host = self.hosts[idx]
            for attempt in range(2):
                try:
                    return self._api(path, body)
                except NeedSignUp:
                    raise
                except Exception as e:
                    last = e
                    if self._is_sign_err(e) and attempt == 0 and self.server_clock_known:
                        continue
                    if self._is_auth_err(e):
                        raise
                    break
        raise ApiError('瓜子接口请求失败：%s' % (last,))

    def refresh(self):
        """对齐 JS EJt()：最多 2 次调 refresh 接口"""
        last = None
        for _ in range(2):
            try:
                d = self._call('/App/Authentication/Authenticator/refresh', {}) or {}
                tok = str(d.get('token') or '')
                if not tok:
                    raise ApiError('瓜子刷新接口未返回 token')
                self.token = tok
                self.token_id = str(d.get('app_user_id') or self.token_id)
                self._save_auth()
                self.token_refreshed_at = _now()
                return
            except Exception as e:
                if self._is_auth_err(e):
                    raise
                last = e
        raise last or ApiError('瓜子 token 刷新失败')

    def ensure_auth(self, force=False):
        """对齐 JS bhe()：载入/生成设备 -> refresh -> signIn/signUp"""
        if not force and self.token and self.token_refreshed_at \
                and (_now() - self.token_refreshed_at) < TOKEN_TTL:
            return self.token
        if not self.device:
            self._load_auth()
            if not self.device:
                self.device = _gen_device()
                self._save_auth()
        if self.token:
            try:
                self.refresh()
                return self.token
            except Exception as e:
                if not self._is_auth_err(e):
                    raise
                self.token = ''
                self.token_id = ''
                self.token_refreshed_at = 0
                self.play_ref_loaded_at = 0
        if not self.token:
            payload = {'new_key': self.device['newKey'], 'old_key': self.device['oldKey']}
            try:
                d = self._call('/App/Authentication/Device/signIn', payload) or {}
            except NeedSignUp:
                d = self._call('/App/Authentication/Device/signUp', payload) or {}
            tok = str(d.get('token') or '')
            if not tok:
                raise ApiError('瓜子设备登录未返回 token')
            self.token = tok
            self.token_id = str(d.get('app_user_id') or '')
            self.token_refreshed_at = _now()
            self._save_auth()
        return self.token

    def request(self, path, payload):
        """对齐 JS zh()：认证错误时强制重登后重试一次"""
        old = self.ensure_auth()
        try:
            return self._call(path, payload)
        except Exception as e:
            if not self._is_auth_err(e):
                raise
            if old == self.token:
                try:
                    self.ensure_auth(True)
                except Exception:
                    pass
            return self._call(path, payload)

    # ------------------------------------------------ 播放头
    def play_headers(self):
        """对齐 JS PJt()：playRef 缓存 300 秒"""
        if (_now() - self.play_ref_loaded_at) >= 300:
            d = None
            try:
                d = self.request('/App/UserInfo/getUserInfo', {}) or {}
            except Exception:
                d = None
            ref = str((d or {}).get('playRef') or '').strip()
            self.play_ref = ref if re.match(r'^https?://', ref, re.I) else DEFAULT_PLAY_REF
            self.play_ref_loaded_at = _now()
        return {'User-Agent': PLAY_UA, 'Referer': self.play_ref}


# ------------------------------------------------------------------ TVBox 源
class Spider(_Spider):
    HOST_NAME = '瓜子 | 秒播'

    def getName(self):
        return '瓜子 | 秒播'

    def init(self, extend=''):
        self.extend = extend or ''
        hosts = None
        try:
            cfg = json.loads(self.extend)
            raw = cfg.get('hosts') or cfg.get('url') or cfg.get('urls')
            if isinstance(raw, str):
                raw = [x for x in re.split(r'[\s,，|]+', raw) if x]
            if isinstance(raw, (list, tuple)) and raw:
                hosts = [x if re.match(r'^https?://', str(x)) else 'https://' + str(x) for x in raw]
        except Exception:
            pass
        self.client = Client(hosts)
        return {}

    def _c(self):
        if not hasattr(self, 'client'):
            self.client = Client()
        return self.client

    def log(self, msg):
        try:
            print('[瓜子]', msg)
        except Exception:
            pass

    def _filters_for(self, tid):
        fs = []
        tid = str(tid)
        if tid in TYPE_SUBS:
            fs.append({'key': 'sub', 'name': '类型',
                       'value': [{'n': n, 'v': v} for n, v in TYPE_SUBS[tid]]})
        for key, name in (('area', '地区'), ('year', '年份')):
            fs.append({'key': key, 'name': name,
                       'value': [{'n': n, 'v': v} for n, v in EXTRA_FILTERS[key]]})
        return fs

    # ------------------------------------------------ 首页 / 分类 / 搜索
    def homeContent(self, filter):
        return {
            'class': [{'type_name': n, 'type_id': i} for n, i in CATES],
            'filters': {i: self._filters_for(i) for _, i in CATES},
            'list': self.homeVideoContent().get('list', []),
        }

    def homeVideoContent(self):
        """对齐 sky home()：bannerInfo 广告 + /App/IndexList/index 全部板块"""
        c = self._c()
        out = []
        try:
            d = c.request('/App/IndexList/index', {'ns': '', 'nt': str(_now()), 'pid': '1'}) or {}
            for block in d.get('list') or []:
                if isinstance(block, dict):
                    out.extend(_videos(block.get('list')))
        except Exception as e:
            self.log('首页 index 失败 %s' % e)
        try:
            b = c.request('/App/Ad/bannerInfo', {'pid': '1'}) or {}
            ads = _videos(b.get('list'))
            if ads:
                out = ads + out
        except Exception:
            pass
        return {'list': out}

    def categoryContent(self, tid, pg, filter, extend):
        c = self._c()
        tid = str(tid)
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        ext = extend or {}
        sub = str(ext.get('sub') or ext.get('class') or DEFAULT_SUB.get(tid, ''))
        d = c.request('/App/IndexList/indexList', {
            'area': str(ext.get('area') or '0'),
            'sub': sub,
            'year': str(ext.get('year') or '0'),
            'pageSize': str(PAGE_SIZE),
            'sort': str(ext.get('sort') or 'd_id'),
            'page': str(page),
            'tid': tid,
        }) or {}
        lst = _videos(d.get('list'))
        return {
            'list': lst,
            'page': page,
            'pagecount': page + 1 if len(lst) >= PAGE_SIZE else max(1, page),
            'limit': PAGE_SIZE,
            'total': 0,
        }

    def searchContent(self, key, quick, pg=1):
        c = self._c()
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page > 1:
            return {'list': [], 'page': page, 'pagecount': 1, 'total': 0}
        d = c.request('/App/Index/findMoreVod', {
            'keywords': str(key or '').strip(), 'ns': '', 'nt': str(_now()), 'order_val': '1',
        }) or {}
        lst = _videos(d.get('list'))
        return {'list': lst, 'page': 1, 'pagecount': 1, 'total': len(lst)}

    # ------------------------------------------------ 详情
    def _detail_one(self, did):
        """对齐 sky _Jt()：playInfo -> Vod/showOne -> 各云 Vurl/show 生成多线路"""
        c = self._c()
        o = (c.request('/App/IndexPlay/playInfo', {'vod_id': did}) or {}).get('vodInfo') or {}
        if not o.get('vod_name'):
            self.log('详情获取失败 vod_id=%s' % did)
            return None
        clouds = []
        try:
            m = c.request('/App/Resource/Vod/showOne', {'d_id': did}) or {}
            for x in m.get('vurl_clouds') or []:
                if isinstance(x, dict) and x.get('id'):
                    clouds.append(str(x.get('id')))
        except Exception:
            pass
        seen = set()
        cloud_list = []
        for cid in ['2'] + clouds:
            if cid not in seen:
                seen.add(cid)
                cloud_list.append(cid)
        lines = []
        for cid in cloud_list:
            try:
                g = c.request('/App/Resource/Vurl/show', {
                    'vurl_cloud_id': cid, 'vod_d_id': did}) or {}
                y = g.get('list') or []
                eps = []
                for idx, item in enumerate(y):
                    if not isinstance(item, dict):
                        continue
                    plays = item.get('play')
                    if not isinstance(plays, dict):
                        continue
                    title = (o.get('vod_name') if len(y) == 1
                             else (str(item.get('title') or '').strip() or str(idx + 1)))
                    avail = []
                    for res, p in plays.items():
                        if not isinstance(p, dict):
                            continue
                        if str(p.get('show_type') or '') == '2':
                            continue
                        param = str(p.get('param') or '').strip()
                        if not _raw_params(param).get('vurl_id'):
                            continue
                        avail.append((str(res), param))
                    if not avail:
                        continue
                    avail.sort(key=lambda kv: _res_rank(kv[0]), reverse=True)
                    param0 = avail[0][1]
                    rp = _raw_params(param0)
                    if not rp.get('vod_id') and not rp.get('vod_d_id'):
                        param0 = param0 + '&vod_id=' + did
                    tiers = '@'.join(r for r, _ in avail)
                    eps.append('%s$%s||%s' % (_clean_title(title), param0, tiers))
                if eps:
                    lines.append(('%s%d' % (LINE_BASE, len(lines) + 1), eps))
            except Exception as e:
                self.log('线路 cloud=%s 失败 %s' % (cid, e))
        if not lines:
            return None
        content = str(o.get('vod_use_content') or '')
        return {
            'vod_id': did,
            'vod_name': o.get('vod_name') or '',
            'vod_pic': o.get('vod_pic') or '',
            'vod_year': str(o.get('vod_year') or ''),
            'vod_area': o.get('vod_area') or '',
            'vod_actor': o.get('vod_actor') or '',
            'vod_director': o.get('vod_director') or '',
            'vod_content': re.sub(r'<[^>]+>', '', content),
            'vod_remarks': str(o.get('new_continue') or ''),
            'vod_play_from': '$$$'.join(n for n, _ in lines),
            'vod_play_url': '$$$'.join('#'.join(e) for _, e in lines),
        }

    def detailContent(self, ids):
        out = []
        for raw in ids or []:
            did = str(raw).split('|')[0].split('/')[0].split('@')[0].strip()
            if not did:
                continue
            try:
                d = self._detail_one(did)
            except Exception as e:
                self.log('详情异常 id=%s %s' % (did, e))
                d = None
            if d:
                out.append(d)
        return {'list': out}

    # ------------------------------------------------ 播放
    def playerContent(self, flag, id, vipFlags):
        """对齐 sky play()：档位降序逐个 showOne，最多 5 次，URL 剩余有效期 >= 120s 才返回"""
        c = self._c()
        raw = str(id or '')
        u = _parse_play_id(raw)
        try:
            hdr = c.play_headers()
        except Exception:
            hdr = {'User-Agent': PLAY_UA, 'Referer': DEFAULT_PLAY_REF}
        if not u.get('vurl_id'):
            self.log('播放参数错误：缺少 vurl_id')
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': hdr}
        did = u.get('vod_id') or ''
        tiers = []
        if '||' in raw:
            tiers = [t for t in raw.split('||', 1)[1].split('@') if t]
        if u.get('resolution'):
            tiers.append(u['resolution'])
        seen = set()
        tiers = [t for t in tiers if not (t in seen or seen.add(t))]
        tiers.sort(key=_res_rank, reverse=True)
        if not tiers:
            tiers = ['1080', '720', '480']
        tried = False
        try:
            c.ensure_auth()
            for A in tiers:
                payload = {
                    'domain_type': u.get('domain_type') or '8',
                    'vod_id': did,
                    'type': 'play',
                    'resolution': A,
                    'vurl_id': u.get('vurl_id'),
                }
                for S in range(PLAY_RETRIES):
                    d = c.request('/App/Resource/VurlDetail/showOne', payload) or {}
                    url = str(d.get('url') or d.get('play_url') or d.get('m3u8_url') or '').strip()
                    if not re.match(r'^https?://', url, re.I):
                        break
                    ttl = _url_ttl(url, c._khe())
                    if ttl is None or ttl >= URL_MIN_TTL:
                        out = {'parse': 0, 'playUrl': '', 'url': url, 'header': hdr}
                        if '.m3u8' in url.lower():
                            out['format'] = 'application/vnd.apple.mpegurl'
                        return out
                    tried = True
                    if S + 1 < PLAY_RETRIES:
                        time.sleep((120 + S * 80) / 1000.0)
        except Exception as e:
            self.log('播放异常 %s' % e)
        self.log('播放地址已过期或有效期不足' if tried else '播放地址为空')
        return {'parse': 0, 'playUrl': '', 'url': '', 'header': hdr}

    def isVideoFormat(self, url):
        return any(x in str(url or '').lower() for x in ('.m3u8', '.mp4', '.flv', '.mkv'))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [200, 'text/plain', '']
