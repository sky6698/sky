# -*- coding: utf-8 -*-
"""
瓜子影视（py 源，秒播版 v3 协议，2026-11 实测可用）

协议要点：
  1) 设备注册换免费 token：/App/Authentication/Device/signIn（已注册）→ signUp（首次），
     new_key 为本机固定设备号，token 有效期约 30 分钟，过期自动重登
  2) 每次请求随机 16 位 key/iv：
     request_key = AES-128-CBC(body) 的大写 HEX
     keys        = RSA 公钥(PKCS#1 v1.5) 加密 {"iv":...,"key":...} 的 base64
     signature   = md5("token_id=,token=...,phone_type=1,request_key=...,app_id=1,time=...,keys=..."
                       + "*&zvdvdvddbfikkkumtmdwqppp?|4Y!s!2br") 的大写 HEX
  3) 响应 data.response_key 是密文，data.keys 用内置 RSA 私钥解开得 {key, iv}，再 AES 解出 JSON
  4) 播放直链必须带 Referer = playRef（/App/UserInfo/getUserInfo 下发）+ UA Lavf

接口：
     /App/IndexList/indexList         分类列表（area/sub/year/sort/page/pageSize/tid）
     /App/Index/findMoreVod           搜索（keywords/order_val）
     /App/IndexPlay/playInfo          详情（vod_id）
     /App/Resource/Vurl/show          分集+清晰度（vurl_cloud_id=2 / vod_d_id）
     /App/Resource/VurlDetail/showOne 播放直链（domain_type=8/vod_id/type=play/resolution/vurl_id）

每个 vurl 的 play 对象里带 480/720/1080 三档，show_type=2 为不可用档位，
所以按「清晰度」分线路，同一清晰度下按集号排序。

AES / RSA 均为纯 Python 实现，不依赖 pycryptodome，任何 py 内核可直接跑。
"""

import base64
import hashlib
import json
import math
import os
import random
import re
import ssl
import string
import time
import urllib.parse
import urllib.request
import urllib.error

try:
    from base.spider import Spider as _Spider
except Exception:
    class _Spider(object):
        pass

# ---------------------------------------------------------------- 站点参数
# 2026-11 起改用「秒播」版 App 的 v3 协议（旧 api.8utdtcq.com 只有固定游客 token，
# showOne 对任何片都回同一段 44 秒贴片，已废弃）：
#   1) 设备注册 /App/Authentication/Device/signUp（免费、不要短信）换 token
#   2) 每次请求随机 16 位 key/iv，AES-128-CBC 加密 body -> request_key（大写 HEX）
#      keys = RSA 公钥（PKCS#1 v1.5）加密 {"iv":..,"key":..} 后的 base64
#      signature = md5("token_id=,token=…,phone_type=1,request_key=…,app_id=1,time=…,keys=…"+尾巴) 大写
#   3) 响应 data.keys 用内置 RSA 私钥解开得 {key,iv}，再 AES 解 data.response_key
#   4) 播放地址要带 playRef 作 Referer（/App/UserInfo/getUserInfo 下发）

HOSTS = [
    'https://apinew.uozvr.com',
    'https://sdapi.e2wu4ht.com',
    'https://api.w32z7vtd.com',
    'https://api.6a7nnf7.com',
    'https://api.umygrx3.com',
    'https://api.rmedphk.com',
]
UA = 'okhttp/3.12.0'
PLAY_UA = 'Lavf/57.83.100'
# 旧版固定设备号绑定的免费账号已被上游降级：showOne 恒回通用试看 m3u8
# (app.wanglaoshi.xn--fiqs8s/hls/index.m3u8)，而非 vd.wmvbo.com 正片直链。
# 对齐能播的 JS 版：每台设备随机 40 位大写 hex 设备号，signIn→signUp 注册，状态落盘复用。
LEGACY_DEVICE_KEY = 'Xk7Qm2Zr9TpW4nJc8VbY'
AUTH_FILE = 'guazi_app_auth.json'
OLD_KEY = 'aLFBMWpxBrIDAD1Si/KVvm41'
VER = '3.0.4.8'
VERSION = '2606029'
PKG = 'com.v54f07a912.t4ee50f184.dbb1e7669f20260721'
CODE = 'GZ0313'
SIGN_TAIL = '*&zvdvdvddbfikkkumtmdwqppp?|4Y!s!2br'
DEFAULT_PLAY_REF = 'http://WJiZxLXA2.com/'
PUB_KEY = ('MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDUM5+/y8sPsWkd1/RQS64X259EUwxFXFE5'
           'HlA65MqrxnPs0JqoSRojSDy5QhwvROlaD6TwRQHKMY2OAZ6SnQeUJsChTEFIR9qUkwrs3/MVU'
           'Mxjsv6JS6Oe/juclyJGTgVmDhB55EafXsD0SQYVj/QXXsxR6ewR5E2kL52yAAD4yQIDAQAB')
BODY_KEY = 'MIICdgIBADANBgkqhkiG9w0BAQEFAASCAmAwggJcAgEAAoGAe6hKrWLi1zQmjTT1ozbE4QdFeJGNxubxld6GrFGximxfMsMB6BpJhpcTouAqywAFppiKetUBBbXwYsYU1wNr648XVmPmCMCy4rY8vdliFnbMUj086DU6Z+/oXBdWU3/b1G0DN3E9wULRSwcKZT3wj/cCI1vsCm3gj2R5SqkA9Y0CAwEAAQKBgAJH+4CxV0/zBVcLiBCHvSANm0l7HetybTh/j2p0Y1sTXro4ALwAaCTUeqdBjWiLSo9lNwDHFyq8zX90+gNxa7c5EqcWV9FmlVXr8VhfBzcZo1nXeNdXFT7tQ2yah/odtdcx+vRMSGJd1t/5k5bDd9wAvYdIDblMAg+wiKKZ5KcdAkEA1cCakEN4NexkF5tHPRrR6XOY/XHfkqXxEhMqmNbB9U34saTJnLWIHC8IXys6Qmzz30TtzCjuOqKRRy+FMM4TdwJBAJQZFPjsGC+RqcG5UvVMiMPhnwe/bXEehShK86yJK/g/UiKrO87h3aEu5gcJqBygTq3BBBoH2md3pr/W+hUMWBsCQQChfhTIrdDinKi6lRxrdBnn0Ohjg2cwuqK5zzU9p/N+S9x7Ck8wUI53DKm8jUJE8WAG7WLj/oCOWEh+ic6NIwTdAkEAj0X8nhx6AXsgCYRql1klbqtVmL8+95KZK7PnLWG/IfjQUy3pPGoSaZ7fdquG8bq8oyf5+dzjE/oTXcByS+6XRQJAP/5ciy1bL3NhUhsaOVy55MHXnPjdcTX0FaLi+ybXZIfIQ2P4rb19mVq1feMbCXhz+L1rG8oat5lYKFpe8k83ZA=='


def headers(host, device_id):
    return {
        'User-Agent': UA,
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        'Ver': VER, 'Version': VERSION, 'api-ver': VER,
        'PackageName': PKG, 'code': CODE, 'deviceId': device_id,
        'lang': 'zh_cn', 'Cache-Control': 'no-cache', 'Referer': host,
    }


def rnd16(n=16):
    pool = string.ascii_uppercase + string.ascii_lowercase + '0123456789'
    return ''.join(random.choice(pool) for _ in range(n))


def _new_device_key():
    """对齐 JS 版 crypto.randomBytes(20).toString('hex').toUpperCase()"""
    return ''.join(random.choice('0123456789ABCDEF') for _ in range(40))


def _auth_path():
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base = os.getcwd()
    return os.path.join(base, AUTH_FILE)


def _load_auth():
    try:
        with open(_auth_path(), 'r', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_auth(spider):
    try:
        with open(_auth_path(), 'w', encoding='utf-8') as f:
            json.dump({'device_key': spider._device_key, 'token': spider._token,
                       'token_id': spider._token_id, 'token_ts': spider._token_ts}, f)
    except Exception:
        pass


CATES = [('电影', '1'), ('电视剧', '2'), ('综艺', '3'), ('动漫', '4'), ('短剧', '64')]


# 分类默认二级子类（服务端 sub 参数）
DEFAULT_SUB = {'1': '5', '2': '12', '4': '30', '3': '22', '64': ''}

# 对齐能播的 JS 版（03_guazi.js）：show 接口档位从高到低，play id 带完整 param
RES_ORDER = ('3840', '2160', '1080', '720', '480', '360', '240')


def _clean_title(title):
    """对齐 JS 版 Xvt()：标题里的 $ 换空格、去掉尖括号、压缩空白。"""
    return re.sub(r'\s+', ' ', str(title or '').replace('$', ' ').replace('<', '').replace('>', '')).strip()


def _parse_play_id(pid):
    """解析 play id。

    TVBox/壳子会把「集名$播放地址」拆开，只把 $ 之后的播放地址交给 playerContent，
    所以这里必须同时认「标题$完整param||档位」（直调）与「完整param||档位」（壳子实调），
    以及旧版「vurl_id|分辨率|vod_id」。
    """
    text = str(pid or '')
    if '$' in text:
        body, _, tail = text.split('$', 1)[1].partition('||')
    else:
        body, _, tail = text.partition('||')
    if '=' in body and '&' in body:
        params = {}
        for kv in body.split('&'):
            if '=' not in kv:
                continue
            k, v = kv.split('=', 1)
            if k:
                params[k] = urllib.parse.unquote(v)
        if params.get('vod_d_id') and not params.get('vod_id'):
            params['vod_id'] = params.pop('vod_d_id')
        else:
            params.pop('vod_d_id', None)
        tiers = tail.split('@') if tail else []
        return params, tiers
    parts = body.split('|')
    return ({'vurl_id': parts[0],
             'resolution': parts[1] if len(parts) > 1 else '1080',
             'vod_id': parts[2] if len(parts) > 2 else ''}, [])

FILTERS = {
    'area': [('全部', '0'), ('大陆', '大陆'), ('香港', '香港'), ('台湾', '台湾'),
             ('欧美', '俄罗斯,加拿大,德国,意大利,法国,欧美,美国,英国,西班牙'),
             ('日本', '日本'), ('韩国', '韩国'), ('东南亚', '印度,新加坡,泰国,马来西亚'), ('其他', '其他')],
    'year': [('全部', '0'), ('2026', '2026'), ('2025', '2025'), ('2024', '2024'), ('2023', '2023'),
             ('2022', '2022'), ('2021', '2021'), ('2020', '2020'), ('2019', '2019'),
             ('10-15年', '2015,2014,2013,2012,2011,2010'), ('00年代', '2000,2001,2002,2003,2004,2005'),
             ('90年代', '1990,1991,1992,1993,1994,1995'), ('更早', '2')],
}

# ---------------------------------------------------------------- AES-128-CBC（纯 Python）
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
        x = q ^ _rotl8(q, 1) ^ _rotl8(q, 2) ^ _rotl8(q, 3) ^ _rotl8(q, 4)
        box[p] = x ^ 0x63
        if p == 1:
            break
    box[0] = 0x63
    return box


_SBOX = _build_sbox()
_INV = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV[_v] = _i


class AES128(object):
    """AES-128，ECB 块操作 + CBC 封装（与 CryptoJS.AES/CBC/Pkcs7 一致）"""

    def __init__(self, key, iv=None):
        if len(key) != 16:
            raise ValueError('key must be 16 bytes')
        self.iv = iv
        self.rk = self._expand(key)

    @staticmethod
    def _expand(key):
        w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
        rcon = 1
        for i in range(4, 44):
            t = list(w[i - 1])
            if i % 4 == 0:
                t = t[1:] + t[:1]
                t = [_SBOX[x] for x in t]
                t[0] ^= rcon
                rcon = _xt(rcon)
            w.append([w[i - 4][j] ^ t[j] for j in range(4)])
        return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]

    def enc_block(self, b):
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
        k = self.rk[10]
        return bytes([s[i] ^ k[i] for i in range(16)])

    def dec_block(self, b):
        ib = _INV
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
        k = self.rk[0]
        return bytes([t[i] ^ k[i] for i in range(16)])

    def cbc_encrypt(self, data):
        p = 16 - len(data) % 16
        data = data + bytes([p]) * p
        out, prev = [], self.iv
        for i in range(0, len(data), 16):
            blk = bytes([data[i + j] ^ prev[j] for j in range(16)])
            prev = self.enc_block(blk)
            out.append(prev)
        return b''.join(out)

    def cbc_decrypt(self, data):
        out, prev = [], self.iv
        for i in range(0, len(data), 16):
            blk = data[i:i + 16]
            dec = self.dec_block(blk)
            out.append(bytes([dec[j] ^ prev[j] for j in range(16)]))
            prev = blk
        raw = b''.join(out)
        if raw:
            p = raw[-1]
            if 1 <= p <= 16 and raw[-p:] == bytes([p]) * p:
                raw = raw[:-p]
        return raw


# ---------------------------------------------------------------- RSA 私钥解密（PKCS#1 v1.5）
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
    """从 PKCS#8 / PKCS#1 私钥 DER 里取 (n, d)"""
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
        if len(ints) >= 9:                       # PKCS#1 RSAPrivateKey
            return (int.from_bytes(ints[1], 'big'), int.from_bytes(ints[3], 'big'))
        for t, v in items:
            if t == 0x30:
                r = walk(v, depth + 1)
            elif t == 0x04:
                r = walk(v, depth + 1)
            else:
                r = None
            if r:
                return r
        return None
    return walk(der)


_PRIV = _rsa_priv(base64.b64decode(BODY_KEY))


def rsa_decrypt_b64(cipher_b64):
    """用内置私钥做 PKCS#1 v1.5 解密，返回明文字节"""
    if not _PRIV:
        return b''
    n, d = _PRIV
    k = (n.bit_length() + 7) // 8
    c = int.from_bytes(base64.b64decode(cipher_b64), 'big')
    em = pow(c, d, n).to_bytes(k, 'big')
    if not em or em[0] != 0 or em[1] != 2:
        return b''
    idx = em.find(b'\x00', 2)
    return em[idx + 1:] if idx > 0 else b''


def _rsa_pub(der_b64):
    """SPKI 公钥 -> (n, e)"""
    der = base64.b64decode(der_b64)
    _, outer, _ = _tlv(der, 0)              # SEQUENCE
    _, _, j = _tlv(outer, 0)                # AlgorithmIdentifier
    _, bits, j = _tlv(outer, j)             # BIT STRING
    if bits and bits[0] == 0:
        bits = bits[1:]
    _, seq, _ = _tlv(bits, 0)               # RSAPublicKey
    _, nb, m = _tlv(seq, 0)
    _, eb, m = _tlv(seq, m)
    return int.from_bytes(nb, 'big'), int.from_bytes(eb, 'big')


_PUB = _rsa_pub(PUB_KEY)


def rsa_encrypt_b64(msg):
    """PKCS#1 v1.5 公钥加密"""
    if isinstance(msg, str):
        msg = msg.encode('utf-8')
    n, e = _PUB
    k = (n.bit_length() + 7) // 8
    ps = bytearray()
    while len(ps) < k - 3 - len(msg):
        b = random.randint(1, 255)
        ps.append(b)
    em = b'\x00\x02' + bytes(ps) + b'\x00' + msg
    return base64.b64encode(pow(int.from_bytes(em, 'big'), e, n).to_bytes(k, 'big')).decode()


# ---------------------------------------------------------------- Spider
class Spider(_Spider):
    HOST_NAME = '瓜子影视'

    def getName(self):
        return '瓜子影视'

    # 类级默认值：内核不调 init 时也不会 AttributeError
    _host_idx = 0
    _host = HOSTS[0]
    _device_id = '864150601234'
    _device_key = ''
    _token = ''
    _token_id = ''
    _token_ts = 0
    _play_ref = DEFAULT_PLAY_REF
    _play_ref_loaded = False

    def init(self, extend=''):
        self.extend = extend or ''
        self._cache = {}
        self._host_idx = 0
        self._host = HOSTS[0]
        self._device_id = str(864150060000 + random.randint(0, 9999))
        auth = _load_auth()
        self._device_key = str(auth.get('device_key') or '') or _new_device_key()
        self._token = str(auth.get('token') or '')
        self._token_id = str(auth.get('token_id') or '')
        try:
            self._token_ts = float(auth.get('token_ts') or 0)
        except (TypeError, ValueError):
            self._token_ts = 0
        self._play_ref = DEFAULT_PLAY_REF
        self._play_ref_loaded = False
        try:
            self._ensure()
        except Exception:
            pass

    def log(self, msg):
        try:
            print('[瓜子]', msg)
        except Exception:
            pass

    # ------------------------------------------------------------ 网络
    def _http(self, url, body):
        req = urllib.request.Request(url, data=body.encode('utf-8'), method='POST')
        # 直接赋值绕过 urllib 的 header capitalize（服务端按原样校验）
        req.headers = headers(self._host, self._device_id)
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            return r.read().decode('utf-8', 'replace')

    def _sign(self, req_key, t, keys, token):
        raw = ('token_id=,token=%s,phone_type=1,request_key=%s,app_id=1,time=%s,keys=%s%s'
               % (token, req_key, t, keys, SIGN_TAIL))
        return hashlib.md5(raw.encode('utf-8')).hexdigest().upper()

    def _raw(self, path, payload, token='', tries=None):
        """按域名轮询发一次请求，返回解密后的 dict"""
        last = ''
        tries = tries or len(HOSTS)
        for _ in range(tries):
            host = HOSTS[self._host_idx % len(HOSTS)]
            self._host = host
            try:
                k, iv = rnd16(), rnd16()
                body_json = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
                req_key = AES128(k.encode(), iv.encode()).cbc_encrypt(
                    body_json.encode('utf-8')).hex().upper()
                keys = rsa_encrypt_b64(json.dumps({'iv': iv, 'key': k}, separators=(',', ':')))
                t = str(int(time.time()))
                form = {'token_id': '', 'token': token, 'phone_type': '1',
                        'request_key': req_key, 'app_id': '1', 'time': t, 'keys': keys,
                        'phone_model': 'xiaomi-22081212c', 'ad_version': '1'}
                form['signature'] = self._sign(req_key, t, keys, token)
                txt = self._http(host + path, urllib.parse.urlencode(form))
                js = json.loads(txt)
                if 'code' in js and str(js.get('code')) != '200':
                    last = 'code=%s %s' % (js.get('code'), str(js.get('msg'))[:60])
                    self._host_idx += 1
                    continue
                data = js.get('data') or {}
                if not data.get('response_key'):
                    return data
                kv = json.loads(rsa_decrypt_b64(data.get('keys') or '').decode('utf-8'))
                return json.loads(AES128(kv['key'].encode(), kv['iv'].encode())
                                  .cbc_decrypt(bytes.fromhex(data['response_key']))
                                  .decode('utf-8', 'replace'))
            except Exception as e:
                last = '%s: %s' % (type(e).__name__, str(e)[:60])
                self._host_idx += 1
                time.sleep(0.4)
        if last:
            self.log('瓜子 %s 失败 %s' % (path, last))
        return {}

    def _login(self):
        """signIn→signUp 注册/登录（对齐 JS 版 $q / VVt，单域名快速切换）"""
        for name, payload in (
                ('signIn', {'new_key': self._device_key, 'old_key': OLD_KEY}),
                ('signUp', {'new_key': self._device_key, 'old_key': OLD_KEY,
                            'phone_type': 1, 'code': ''})):
            d = self._raw('/App/Authentication/Device/%s' % name, payload, '', tries=1)
            tok = str(d.get('token') or '')
            if tok:
                self._token = tok
                self._token_id = str(d.get('app_user_id') or '')
                self._token_ts = time.time()
                _save_auth(self)
                return tok
        return ''

    def _refresh(self):
        """对齐 JS 版 jVt/Kf0：token 过期先 refresh，失败再重新登录"""
        if not self._token:
            return ''
        d = self._raw('/App/Authentication/Authenticator/refresh',
                      {'token_id': self._token_id, 'token': self._token}, self._token, tries=1)
        tok = str(d.get('token') or '')
        if tok:
            self._token = tok
            self._token_id = str(d.get('app_user_id') or self._token_id)
            self._token_ts = time.time()
            _save_auth(self)
            return tok
        return ''

    def _ensure(self):
        """设备注册/登录，拿免费 token（30 分钟有效）；刷新失败换域名重登"""
        if self._token and time.time() - self._token_ts < 1500:
            return self._token
        if self._token and self._refresh():
            return self._token
        self._token = ''
        self._token_id = ''
        for _ in range(min(3, len(HOSTS))):
            if self._login():
                return self._token
            self._host_idx += 1
            self._host = HOSTS[self._host_idx % len(HOSTS)]
        self.log('瓜子 设备登录失败')
        return ''

    def _post(self, path, payload):
        self._ensure()
        d = self._raw(path, payload, self._token)
        if not d:
            self._token = ''
            self._ensure()
            d = self._raw(path, payload, self._token)
        return d or {}

    # ------------------------------------------------------------ 数据转换
    @staticmethod
    def _videos(lst):
        out = []
        for v in lst or []:
            cont = str(v.get('vod_continu') or '0')
            out.append({
                'vod_id': str(v.get('vod_id')),
                'vod_name': v.get('vod_name') or '',
                'vod_pic': v.get('vod_pic') or '',
                'vod_remarks': ('更新至%s集' % cont) if cont not in ('0', '') else '电影',
                'vod_year': str(v.get('vod_year') or ''),
                'vod_area': v.get('vod_area') or '',
            })
        return out

    def _filters(self):
        return [{'key': k, 'name': {'area': '地区', 'year': '年份'}[k],
                 'value': [{'n': n, 'v': v} for n, v in vals]} for k, vals in
                (('area', FILTERS['area']), ('year', FILTERS['year']))]

    # ------------------------------------------------------------ 首页 / 分类
    def homeContent(self, filter):
        classes = [{'type_name': n, 'type_id': i} for n, i in CATES]
        return {'class': classes, 'filters': {i: self._filters() for _, i in CATES},
                'list': self.homeVideoContent().get('list', [])}

    def homeVideoContent(self):
        data = self._post('/App/IndexList/indexList',
                          {'area': '0', 'sub': '5', 'year': '0', 'pageSize': '30',
                           'sort': 'd_id', 'page': 1, 'tid': '1'})
        return {'list': self._videos(data.get('list'))}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid)
        ext = extend or {}
        try:
            page = int(pg)
        except Exception:
            page = 1
        sub = str(ext.get('sub') or DEFAULT_SUB.get(tid, ''))
        data = self._post('/App/IndexList/indexList', {
            'area': str(ext.get('area') or '0'),
            'sub': sub,
            'year': str(ext.get('year') or '0'),
            'pageSize': '30',
            'sort': str(ext.get('sort') or 'd_id'),
            'page': page,
            'tid': tid,
        })
        lst = data.get('list') or []
        total = int(data.get('total') or 0)
        return {'list': self._videos(lst), 'page': page,
                'pagecount': max(1, int(math.ceil(total / 30.0))) if total else page + 1,
                'limit': 30, 'total': total}

    def searchContent(self, key, quick, pg=1):
        data = self._post('/App/Index/findMoreVod',
                          {'keywords': key, 'ns': '', 'nt': str(int(time.time())),
                           'order_val': '1'})
        return {'list': self._videos(data.get('list')), 'page': 1, 'pagecount': 1}

    # ------------------------------------------------------------ 详情
    def detailContent(self, ids):
        did = str(ids[0]).split('/')[0].split('@')[0]
        self._ensure()
        info = (self._post('/App/IndexPlay/playInfo',
                           {'token_id': self._token_id, 'vod_id': did,
                            'mobile_time': str(int(time.time())),
                            'token': self._token}) or {}).get('vodInfo') or {}
        vurl = self._post('/App/Resource/Vurl/show',
                          {'vurl_cloud_id': '2', 'vod_d_id': did}) or {}
        items = vurl.get('list') or []

        # 按清晰度聚合：同一清晰度 -> 一条线路，内含全部集。
        # play id 与能播的 JS 版一致：标题$完整param&_client_ts=纳秒||该集可用档位@…
        # 只抽 vurl_id 会让 showOne 报「403 vurl_id 不能为空」（标题$前缀被当成 id）。
        lines = {}
        ts = str(time.time_ns())
        for it in items:
            title = _clean_title(str(it.get('title') or '').strip() or '正片')
            plays = it.get('play') or {}
            avail = []
            for res in RES_ORDER:
                p = plays.get(res) or {}
                if str(p.get('show_type') or '') == '2':   # 该档位不可用（需会员/下架）
                    continue
                param = str(p.get('param') or '').strip()
                if not param:
                    continue
                avail.append((res, param))
            for res, param in avail:
                # 去掉上游自带的旧 _client_ts，换成播放时刻的时间戳
                param = re.sub(r'&_client_ts=[^&]*', '', param)
                pid = '%s$%s&_client_ts=%s||%s' % (title, param, ts, '@'.join(r for r, _ in avail))
                lines.setdefault(res, []).append(pid)

        order = sorted(lines.keys(), key=lambda x: -int(x) if str(x).isdigit() else 0)
        remarks = str(info.get('vod_use_content') or info.get('vod_blurb') or '')
        tag = ''
        first = (items[0].get('pay_type') if items else '') or ''
        if str(first) == '1':
            tag = '·VIP' if str(items[0].get('pay_unlocked') or '0') != '1' else ''
        base_remark = ('更新至%s集' % info.get('vod_continu')) if str(info.get('vod_continu') or '0') != '0' else '电影'
        return {'list': [{
            'vod_id': did,
            'vod_name': info.get('vod_name') or '',
            'vod_pic': info.get('vod_pic') or '',
            'vod_year': str(info.get('vod_year') or ''),
            'vod_area': info.get('vod_area') or '',
            'vod_director': info.get('vod_director') or '',
            'vod_actor': info.get('vod_actor') or '',
            'vod_remarks': base_remark + tag,
            'vod_content': re.sub(r'<[^>]+>', '', remarks),
            'vod_play_from': '$$$'.join(['%sP' % r for r in order]) or '瓜子',
            'vod_play_url': '$$$'.join(['#'.join(lines[r]) for r in order]) or '',
        }]}

    # ------------------------------------------------------------ 播放
    def _get_play_ref(self):
        """播放直链要带 playRef 作 Referer，否则 403（对齐 JS 版 JVt，只拉一次）"""
        if getattr(self, '_play_ref_loaded', False):
            return self._play_ref or DEFAULT_PLAY_REF
        self._play_ref_loaded = True
        try:
            d = self._post('/App/UserInfo/getUserInfo', {})
            ref = str(d.get('playRef') or '').strip()
            if ref.startswith('http'):
                self._play_ref = ref
        except Exception:
            pass
        return self._play_ref or DEFAULT_PLAY_REF

    def _play_header(self):
        return {'User-Agent': PLAY_UA, 'Referer': self._get_play_ref()}

    def _probe(self, url, hdr):
        """探测直链：返回 HTTP 状态码，0 表示网络异常（此时仍把地址交给播放器）"""
        try:
            req = urllib.request.Request(url, headers=hdr, method='GET')
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return 0

    def _reset_auth(self):
        """参考 App：直链 403 时换设备号重新注册并刷新 token"""
        self._token = ''
        self._token_id = ''
        self._token_ts = 0
        self._device_key = _new_device_key()
        for _ in range(min(3, len(HOSTS))):
            if self._login():
                break
            self._host_idx += 1
            self._host = HOSTS[self._host_idx % len(HOSTS)]
        if self._token:
            self._refresh()

    def playerContent(self, flag, id, vipFlags):
        """对齐能播的 JS 版 play()：showOne 直接透传 Vurl/show 下发的完整 param。"""
        url = ''
        hdr = self._play_header()
        res = {}
        try:
            params, tiers = _parse_play_id(id)
            if not params.get('vurl_id'):
                self.log('瓜子 播放参数错误：缺少 vurl_id')
                return {'parse': 0, 'playUrl': '', 'url': '', 'header': hdr}
            self._ensure()
            # 档位优先级：param 自带 > 线路 flag（如 1080P）> || 档位列表最高档
            if not params.get('resolution'):
                flag_res = re.sub(r'[^0-9]', '', str(flag or ''))
                tier_res = [str(x) for x in tiers if str(x).isdigit()]
                params['resolution'] = flag_res or (max(tier_res, key=int) if tier_res else '1080')
            for attempt in (0, 1):
                payload = dict(params)
                payload.pop('_client_ts', None)
                payload['_client_ts'] = str(time.time_ns())
                payload['mobile_time'] = str(int(time.time()))
                payload['rand'] = str(abs(random.randint(0, 2147483647)))
                payload.setdefault('type', 'play')
                d = self._post('/App/Resource/VurlDetail/showOne', payload) or {}
                u = str(d.get('url') or '').strip()
                if not u:
                    self.log('瓜子 无直链 state=%s vip=%s' % (d.get('state'), d.get('vip')))
                    break
                code = self._probe(u, hdr)
                if code == 403 and attempt == 0:
                    self.log('瓜子 直链 403，换设备重新登录重试')
                    self._reset_auth()
                    hdr = self._play_header()
                    continue
                # 对齐 JS 版：重登后仍 403 也把地址交给播放器（探测头/出口与播放器可能不同）
                if code == 403:
                    self.log('瓜子 直链探测 403，仍交给播放器尝试')
                url = u
                break
        except Exception as e:
            self.log('瓜子 播放异常 %s' % e)
        out = {'parse': 0, 'playUrl': '', 'url': url, 'header': hdr}
        if '.m3u8' in url.lower():
            out['format'] = 'application/vnd.apple.mpegurl'
        return out

    def isVideoFormat(self, url):
        return any(x in (url or '').lower() for x in ('.m3u8', '.mp4', '.flv', '.mkv'))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [200, 'text/plain', '']
