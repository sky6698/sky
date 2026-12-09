# coding=utf-8
# 央视/卫视/广东广电 直播源 —— 纯 Python，无需部署网关
# 参考 funwukong/china-live 的取流算法实现：
#   1) 央视/卫视：cKey(TEA 加密签名) -> bkliveinfo.ysp.cctv.cn 取 m3u8 直链
#   2) 广东广电：HMAC-SHA256 签名 -> api.itouchtv.cn 取流
# 直播直链有时效(约600s)，故通过 localProxy 在播放时实时取流并 302 跳转。
import os
import re
import io
import sys
import time
import json
import uuid
import gzip
import struct
import base64
import hashlib
import hmac
import urllib.parse
import urllib.request
from urllib.parse import urljoin, urlparse

sys.path.append('..')

try:
    from base.spider import Spider as SpiderBase
except Exception:
    class SpiderBase(object):
        def getProxyUrl(self):
            return 'http://127.0.0.1:9978/proxy?do=py&'


UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')

# ============================================================ JCE 编解码
class W(object):
    def __init__(self): self.b = bytearray()
    def _head(self, t, tag):
        if tag < 15: self.b.append((tag << 4) | t)
        else: self.b.append(t); self.b.append(tag & 0xFF)
    def string(self, s, tag):
        self._head(4, tag); self.b += struct.pack('>I', len(s)) + s.encode()
    def long(self, v, tag):
        self._head(3, tag); self.b += struct.pack('>q', v)
    def out(self):
        return bytes(self.b) + b'\0'


class R(object):
    def __init__(self, data): self.d = data; self.p = 0
    def _read(self, n):
        v = self.d[self.p:self.p + n]; self.p += n; return v
    def _tag(self):
        h = self._read(1)[0]; return h >> 4, h & 15
    def struct(self):
        m = {}
        while self.p < len(self.d):
            t, tag = self._tag()
            if t in (11, 12): break
            try: m[tag] = self._val(t)
            except Exception: break
        return m
    def _val(self, t):
        if t == 0: return 0
        if t == 1: return bool(self._read(1)[0])
        if t in (2, 3): return struct.unpack('>b', self._read(1))[0]
        if t in (4, 5): return struct.unpack('>h', self._read(2))[0]
        if t in (6, 7): return struct.unpack('>i', self._read(4))[0]
        if t == 8: return struct.unpack('>q', self._read(8))[0]
        if t == 9: return struct.unpack('>d', self._read(8))[0]
        if t == 10: return chr(self._read(1)[0])
        if t in (12, 13):
            n = struct.unpack('>i', self._read(4))[0]
            return self._read(n).decode('utf-8', 'replace')
        if t == 11:
            ln = struct.unpack('>i', self._read(4))[0]
            if ln <= 0: return {}
            return R(self._read(ln)).struct()
        if t == 14: raise ValueError('map')
        return None


def _wc(src):
    """JCE 请求包封装 (wup/trpc 风格)。"""
    body = src
    guid = b''
    b = bytearray()
    b += struct.pack('>H', 0) + b'\x00'
    b += struct.pack('>I', len(body)) + body
    b += struct.pack('>I', 0)
    return bytes(b)


def _wrap(cmd, body, reqid):
    head = W()
    head.string('', 0); head.string('', 1)
    head.string('tcp', 2); head.string('', 3)
    head.string('', 4); head.string('', 5)
    head.string('', 6); head.string('', 7)
    out = bytearray()
    out += struct.pack('>I', 0)
    inner = bytes(head.out()) + body
    out += struct.pack('>I', len(inner)) + inner
    return bytes(out)


def _unwrap(data):
    if len(data) < 90: return None
    flags = struct.unpack('>i', data[21:25])[0]
    payload = data[89:-1]
    if flags & 2:
        try: payload = gzip.decompress(payload)
        except Exception: return None
    if payload[:1] != b'&' or payload[-1:] != b'(':
        return None
    rc = R(payload[16:-1]).struct()
    return rc.get(1) or b''


def jce_timeshift_url(pid, sid, start, end, stream='fhd'):
    w = W()
    w.string(pid, 0); w.string(sid, 1)
    w.long(start, 2); w.long(end, 3)
    w.string(stream, 4)
    body = w.out()
    CMD = 25312
    reqid = int(time.time() * 1000) & 0x7fffffff
    packet = _wrap(CMD, body, reqid)
    req = urllib.request.Request('https://jacc.ysp.cctv.cn', data=packet, method='POST')
    req.add_header('Content-Type', 'application/octet-stream')
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read()
    rb = _unwrap(raw)
    if not rb: raise RuntimeError('bad response')
    m = R(rb).struct()
    err = m.get(0, 0)
    if err != 0: raise RuntimeError(m.get(1, 'errCode=%s' % err))
    url = m.get(2, '')
    if not url: raise RuntimeError('empty m3u8')
    if 'liverecord.video.cloud.cctv.com' in url:
        raise RuntimeError('dead cdn host')
    return url


# ============================================================ cKey + bkliveinfo
_CK_PLATFORM = 4330403
_CK_APPVER = 'V8.22.1035.3031'
_CK_TEA = bytes.fromhex('59b2f7cf725ef43c34fdd7c123411ed3')
_CK_GTEA = bytes.fromhex('110DBEC10C23E7D2E56A1CAD6914EF1B')
_CK_XOR = bytes([0x84, 0x2e, 0xed, 0x08, 0xf0, 0x66, 0xe6, 0xea,
                 0x48, 0xb4, 0xca, 0xa9, 0x91, 0xed, 0x6f, 0xf3])
_CK_GXOR = bytes([0xb3, 0xc9, 0x53, 0xa0, 0x69, 0x13, 0xad, 0x4d])


def _u32(v): return v & 0xFFFFFFFF


def _tea_blk(blk, key):
    y, z = struct.unpack('>2I', blk)
    k = struct.unpack('>4I', key)
    s = 0
    for _ in range(16):
        s = _u32(s + 0x9e3779b9)
        y = _u32(y + _u32(_u32(_u32(z << 4) + k[0]) ^ _u32(z + s) ^ _u32((z >> 5) + k[1])))
        z = _u32(z + _u32(_u32(_u32(y << 4) + k[2]) ^ _u32(y + s) ^ _u32((y >> 5) + k[3])))
    return struct.pack('>2I', y, z)


def _cksum(buf):
    v = 0
    for b in buf: v = (0x83 * v + b) & 0x7fffffff
    return v


def _tea_pkt(data, key):
    pad = (8 - ((len(data) + 10) % 8)) % 8
    plain = bytes([(os.urandom(1)[0] & 0xf8) | pad]) + os.urandom(pad) + os.urandom(2) + data + bytes(7)
    out, pp, pc = b'', bytes(8), bytes(8)
    for off in range(0, len(plain), 8):
        mixed = bytes(a ^ b for a, b in zip(plain[off:off + 8], pc))
        enc = _tea_blk(mixed, key)
        cipher = bytes(a ^ b for a, b in zip(enc, pp))
        out += cipher
        pp, pc = mixed, cipher
    return out


def _lp(s):
    d = s.encode() if isinstance(s, str) else s
    return struct.pack('>H', len(d)) + d


def _ck_guard(ts, guid):
    def tail(v):
        t = str(v); return t[-5:] if len(t) >= 5 else ''
    body = struct.pack('>I', ts) + _lp(tail(guid)) + _lp(tail('null')) + _lp(tail('null')) + _lp('-1')
    plain = _lp(body)
    enc = _tea_pkt(plain, _CK_GTEA) + struct.pack('>I', _cksum(plain))
    enc = bytes(a ^ _CK_GXOR[i & 7] for i, a in enumerate(enc))
    return enc.hex().upper()


def _ckey(channel_id):
    ts = int(time.time())
    guid = os.urandom(16).hex()
    guard = _ck_guard(ts, guid)
    uid = os.urandom(4).hex().upper()
    body = (bytes.fromhex('0000004200000004000004d2') + struct.pack('>I', _CK_PLATFORM)
            + struct.pack('>I', 0) + struct.pack('>I', ts) + _lp('dcgh')
            + _lp('_zj1A5Gh6QYcxWjIUGos2w==') + _lp(_CK_APPVER) + _lp(str(channel_id))
            + _lp(guid) + struct.pack('>I', 1) + struct.pack('>I', 1) + _lp(uid) + _lp('nil')
            + _lp('57eab0c4-2c58-44c6-8ae9-dd2757525dc5') + _lp('nil') + _lp('v0.1.000')
            + _lp('com.cctv.yangshipin.app.iphone') + _lp(str(_CK_PLATFORM))
            + _lp('ex_json_bus') + _lp('ex_json_vs') + _lp(guard))
    pkt = bytearray(struct.pack('>H', len(body)) + body)
    pkt[18:22] = struct.pack('>I', _cksum(bytes(pkt)))
    pkt = bytes(pkt)
    enc = _tea_pkt(pkt, _CK_TEA) + struct.pack('>I', _cksum(pkt))
    enc = bytes(a ^ _CK_XOR[i & 15] for i, a in enumerate(enc))
    b64 = base64.b64encode(enc).decode().replace('+', '_').replace('/', '-').rstrip('=')
    return {'cKey': '--01' + b64, 'guid': guid, 'ts': ts,
            'flowId': '%s_%d' % (uuid.uuid4().hex.upper(), _CK_PLATFORM)}


_BK_H264 = base64.b64encode(b'H(30:1080,60:1080|30:1080,60:1080)').decode()


def bk_playurls(channel_id, live_pid, defn='fhd'):
    t = _ckey(channel_id)
    q = urllib.parse.urlencode({
        'atime': '120', 'livepid': live_pid, 'cnlid': channel_id,
        'appVer': _CK_APPVER, 'app_version': '300090', 'caplv': '1', 'cmd': '2',
        'defn': defn, 'device': 'iPhone', 'encryptVer': '4.2', 'getpreviewinfo': '0',
        'hevclv': '0', 'lang': 'zh-Hans_CN', 'livequeue': '0', 'logintype': '1',
        'nettype': '1', 'newnettype': '1', 'newplatform': str(_CK_PLATFORM),
        'platform': str(_CK_PLATFORM), 'sdtfrom': 'v3021', 'spacode': '23',
        'spaudio': '1', 'spdemuxer': '6', 'spdrm': '2', 'spdynamicrange': '1',
        'spflv': '1', 'spflvaudio': '1', 'sphdrfps': '60', 'sphttps': '1',
        'spvcode': _BK_H264, 'spvideo': '4', 'stream': '1', 'system': '1',
        'sysver': 'ios18.2.1', 'uhd_flag': '0', 'cKey': t['cKey'], 'guid': t['guid'],
        'fntick': str(t['ts']), 'flowid': t['flowId'], 'playbacktime': '0',
    })
    req = urllib.request.Request('https://bkliveinfo.ysp.cctv.cn/?' + q,
                                 headers={'User-Agent': 'qqlive', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=15) as r:
        p = json.loads(r.read().decode('utf-8', 'replace'))
    if int(p.get('iretcode', -1)) != 0:
        raise RuntimeError('iretcode=%s %s' % (p.get('iretcode'), p.get('errinfo', '')))
    urls = []
    if p.get('playurl'): urls.append(p['playurl'])
    bu = p.get('backurl_list') or p.get('backurlList') or p.get('backurl')
    if isinstance(bu, list):
        for it in bu:
            urls.append(it if isinstance(it, str) else (it.get('url') or it.get('playurl') or ''))
    elif isinstance(bu, str):
        urls += [x for x in re.split(r'[;,]', bu) if x.strip()]
    urls = [u for u in dict.fromkeys(urls) if u and '.cctv.' in u]
    if not urls: raise RuntimeError('no playurl')
    urls.sort(key=lambda u: (0 if 'bklive-' in u else 1, u))
    return urls


# ============================================================ 广东广电
_GD_KEY = '04039368653554864194910691389924'
_GD_SECRET = b'qmiHeB9bKgowHqxRv0prc2cPN2EwXL1HOYu3DPiYCcaYxyxdFIyT5mAfBmr0UKPO'
_GD_API = 'https://api.itouchtv.cn/liveservice'
_GD_CATALOG = _GD_API + '/v7/tvCategoryList?pageSize=100&pageNumber=1'
_GD_PLAY = _GD_API + '/v2/tvChannelPlayUrl'
_GD_NODE = 'https://tcdn-api.itouchtv.cn/getParam'
_GD_UA = ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36')


def _gd_headers(url):
    ts = str(int(time.time() * 1000))
    msg = 'GET\n' + url + '\n' + ts + '\n'
    sig = base64.b64encode(hmac.new(_GD_SECRET, msg.encode(), hashlib.sha256).digest()).decode()
    return {
        'User-Agent': _GD_UA, 'Referer': 'https://android.itouchtv.cn/',
        'X-ITOUCHTV-Ca-Key': _GD_KEY, 'X-ITOUCHTV-Ca-Signature': sig,
        'X-ITOUCHTV-Ca-Timestamp': ts, 'X-ITOUCHTV-CLIENT': 'NEWS_APP',
        'X-ITOUCHTV-APP-VERSION': '7.0.0',
    }


def _gd_get(url, timeout=12):
    req = urllib.request.Request(url, headers=_gd_headers(url))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def _gd_playurl(channel_id):
    res = _gd_get(_GD_NODE)
    node = res.get('node') if isinstance(res, dict) else ''
    if not isinstance(node, str) or not node: raise RuntimeError('node error')
    url = _GD_PLAY + '?' + urllib.parse.urlencode({'channelId': channel_id, 'node': node})
    res = _gd_get(url)
    stream = res.get('videoUrl') if isinstance(res, dict) else ''
    if not isinstance(stream, str) or not stream.startswith('http'):
        raise RuntimeError('playurl empty')
    return stream


# ============================================================ 频道表
# (slug, 名称, cnlid, livepid, 画质)
CHANNELS = [
    ('cctv1', 'CCTV-1 综合', '2024078201', '600001859', 'fhd'),
    ('cctv2', 'CCTV-2 财经', '2024075401', '600001800', 'fhd'),
    ('cctv3', 'CCTV-3 综艺', '2024068501', '600001801', 'fhd'),
    ('cctv4', 'CCTV-4 中文国际', '2029797101', '600001814', 'fhd'),
    ('cctv5', 'CCTV-5 体育', '2024078401', '600001818', 'fhd'),
    ('cctv5p', 'CCTV-5+ 体育赛事', '2024078001', '600001817', 'fhd'),
    ('cctv6', 'CCTV-6 电影', '2013693901', '600108442', 'fhd'),
    ('cctv7', 'CCTV-7 国防军事', '2024072001', '600004092', 'fhd'),
    ('cctv8', 'CCTV-8 电视剧', '2029793001', '600001803', 'fhd'),
    ('cctv9', 'CCTV-9 纪录', '2024078601', '600004078', 'fhd'),
    ('cctv10', 'CCTV-10 科教', '2024078701', '600001805', 'fhd'),
    ('cctv11', 'CCTV-11 戏曲', '2027248701', '600001806', 'fhd'),
    ('cctv12', 'CCTV-12 社会与法', '2027248801', '600001807', 'fhd'),
    ('cctv13', 'CCTV-13 新闻', '2029797201', '600001811', 'fhd'),
    ('cctv14', 'CCTV-14 少儿', '2027248901', '600001809', 'fhd'),
    ('cctv15', 'CCTV-15 音乐', '2027249001', '600001815', 'fhd'),
    ('cctv16', 'CCTV-16 奥林匹克', '2027249101', '600098637', 'fhd'),
    ('cctv164k', 'CCTV-16 4K', '2027249301', '600099502', 'fhd'),
    ('cctv17', 'CCTV-17 农业农村', '2027249401', '600001810', 'fhd'),
    ('cctv4k', 'CCTV-4K 超高清', '2029810301', '600002264', 'fhd'),
    ('cctv8k', 'CCTV-8K 超高清', '2026774101', '600156816', 'fhd'),
    ('cgtn', 'CGTN 英语', '2024181701', '600014550', 'fhd'),
    ('cgtnfr', 'CGTN 法语', '2024181801', '600084704', 'fhd'),
    ('cgtnru', 'CGTN 俄语', '2024181901', '600084758', 'fhd'),
    ('cgtnar', 'CGTN 阿拉伯语', '2024182001', '600084782', 'fhd'),
    ('cgtnes', 'CGTN 西班牙语', '2024182101', '600084744', 'fhd'),
    ('cgtndoc', 'CGTN 纪录', '2024182301', '600084781', 'fhd'),
    ('cctvfyjc', 'CCTV 风云剧场', '2025637103', '600099658', 'shd'),
    ('cctvdyjc', 'CCTV 第一剧场', '2026874203', '600099655', 'shd'),
    ('cctvhjjc', 'CCTV 怀旧剧场', '2026874303', '600099620', 'shd'),
    ('bjws', '北京卫视', '2024052703', '600002309', 'fhd'),
    ('jsws', '江苏卫视', '2024171103', '600002521', 'fhd'),
    ('dfws', '东方卫视', '2024054503', '600002483', 'fhd'),
    ('zjws', '浙江卫视', '2024054703', '600002520', 'fhd'),
    ('hnws', '湖南卫视', '2024054803', '600002475', 'fhd'),
    ('hbws', '湖北卫视', '2024171203', '600002508', 'fhd'),
    ('gdws', '广东卫视', '2024060903', '600002485', 'fhd'),
    ('gxws', '广西卫视', '2024060703', '600002509', 'fhd'),
    ('hljws', '黑龙江卫视', '2029797003', '600002498', 'fhd'),
    ('hainanws', '海南卫视', '2024055603', '600002506', 'fhd'),
    ('cqws', '重庆卫视', '2024061103', '600002531', 'fhd'),
    ('szws', '深圳卫视', '2024061303', '600002481', 'fhd'),
    ('scws', '四川卫视', '2024061403', '600002516', 'fhd'),
    ('henanws', '河南卫视', '2029797303', '600002525', 'fhd'),
    ('dnws', '福建东南卫视', '2024061503', '600002484', 'fhd'),
    ('gzws', '贵州卫视', '2024061603', '600002490', 'fhd'),
    ('jxws', '江西卫视', '2024061703', '600002503', 'fhd'),
    ('lnws', '辽宁卫视', '2024171303', '600002505', 'fhd'),
    ('ahws', '安徽卫视', '2024171403', '600002532', 'fhd'),
    ('hebws', '河北卫视', '2024171503', '600002493', 'fhd'),
    ('sdws', '山东卫视', '2029787903', '600002513', 'fhd'),
    ('tjws', '天津卫视', '2019927003', '600152137', 'fhd'),
    ('jlws', '吉林卫视', '2025561503', '600190405', 'fhd'),
    ('saxws', '陕西卫视', '2029795103', '600190400', 'fhd'),
    ('nxws', '宁夏卫视', '2025608503', '600190737', 'fhd'),
    ('nmgws', '内蒙古卫视', '2025561203', '600190401', 'fhd'),
    ('ynws', '云南卫视', '2025561303', '600190402', 'fhd'),
    ('shanxiws', '山西卫视', '2025560803', '600190407', 'fhd'),
    ('qhws', '青海卫视', '2025559103', '600190406', 'fhd'),
    ('xizangws', '西藏卫视', '2025558003', '600190403', 'fhd'),
    ('xjws', '新疆卫视', '2019927403', '600152138', 'fhd'),
    ('cetv1', 'CETV-1 中国教育', '2022823801', '600171827', 'fhd'),
]
CH_MAP = {c[0]: {'slug': c[0], 'name': c[1], 'cnlid': c[2], 'pid': c[3], 'defn': c[4]} for c in CHANNELS}

_LOGO = 'https://live.fanmingming.cn/tv/'


def _logo(slug):
    # 央视用 CCTV1 风格，卫视用中文名
    m = CH_MAP.get(slug)
    if not m: return ''
    name = m['name']
    if slug.startswith('cctv'):
        name = slug.upper().replace('164K', '16').replace('4K', '4K').replace('8K', '8K')
        name = re.sub(r'P$', '+', name)
        name = 'CCTV' + name[4:].upper()
    return _LOGO + urllib.parse.quote(name + '.png')


# 简单内存缓存: slug -> (ts, url)
_URL_CACHE = {}
_CACHE_TTL = 300


def _get_ctv_url(slug):
    m = CH_MAP.get(slug)
    if not m: raise RuntimeError('频道不存在')
    now = time.time()
    hit = _URL_CACHE.get(slug)
    if hit and now - hit[0] < _CACHE_TTL:
        return hit[1]
    errs = []
    for defn in (m['defn'], 'shd', 'fhd'):
        try:
            urls = bk_playurls(m['cnlid'], m['pid'], defn)
            if urls:
                _URL_CACHE[slug] = (now, urls[0])
                return urls[0]
        except Exception as e:
            errs.append(str(e)[:60])
    # bkliveinfo 全失败再走 JCE
    try:
        t = int(time.time())
        url = jce_timeshift_url(m['pid'], m['cnlid'], t - 300, t, 'fhd')
        _URL_CACHE[slug] = (now, url)
        return url
    except Exception as e:
        errs.append('jce:' + str(e)[:60])
    raise RuntimeError('; '.join(errs[:3]) or '取流失败')


class Spider(SpiderBase):

    def getName(self):
        return '央视直播'

    def init(self, extend=''):
        return None

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return ''

    # ---------- 分组 ----------
    def _groups(self):
        """[(组名, [(id, 名称, cnlid, livepid, defn)])]。"""
        g_cctv, g_ws, g_cgtn, g_vip = [], [], [], []
        for slug, name, cnlid, pid, defn in CHANNELS:
            item = (slug, name, cnlid, pid, defn)
            if slug.startswith('cgtn'):
                g_cgtn.append(item)
            elif slug in ('cctvfyjc', 'cctvdyjc', 'cctvhjjc'):
                g_vip.append(item)
            elif slug.endswith('ws') or slug in ('dnws', 'cetv1') or '卫视' in name or '教育' in name:
                g_ws.append(item)
            else:
                g_cctv.append(item)
        groups = [
            ('央视', g_cctv), ('卫视', g_ws), ('CGTN', g_cgtn), ('付费剧场', g_vip),
        ]
        # 广东广电：动态目录，id 用 gd_<cid>
        try:
            res = _gd_get(_GD_CATALOG, timeout=8)
            cats = res.get('categoryTvChannelResps') if isinstance(res, dict) else None
            gd, seen = [], set()
            if isinstance(cats, list):
                for cat in cats:
                    for row in (cat.get('tvChannelEntityList') or []):
                        # tvType 1/2 = 电视台；其它(3=电台)过滤掉
                        if row.get('tvType') not in (1, 2):
                            continue
                        cid = str(row.get('tvChannelPk') or '').lstrip('0')
                        nm = str(row.get('channelName') or '').strip()
                        if not cid or not nm or cid in seen:
                            continue
                        if '电台' in nm:
                            continue
                        seen.add(cid)
                        gd.append(('gd_' + cid, nm, '', '', 'fhd'))
            if gd:
                groups.append(('广东广电', gd))
        except Exception:
            pass
        return groups

    # ---------- 直播接口：返回 M3U 文本 ----------
    def liveContent(self, url=''):
        lines = ['#EXTM3U']
        base = self.getProxyUrl() or 'http://127.0.0.1:9978/proxy?do=py&'
        if not base.endswith(('?', '&')):
            base += '&'
        for group_name, items in self._groups():
            lines.append('')
            lines.append('#  ' + group_name)
            for cid, name, cnlid, pid, defn in items:
                lines.append('#EXTINF:-1 tvg-id="%s" tvg-name="%s" group-title="%s",%s' % (
                    name, name, group_name, name))
                lines.append(base + 'fun=cctv&id=' + urllib.parse.quote(cid))
        return '\n'.join(lines)

    # ---------- localProxy：实时取流 + 修正分片路径 ----------
    def localProxy(self, params=None):
        params = params or {}
        try:
            fun = params.get('fun')
            if fun != 'cctv':
                return self._error('未知请求')
            cid = str(params.get('id') or '')
            if not cid:
                return self._error('缺少频道ID')
            playseek = params.get('playseek')
            url = None
            if playseek and '-' in str(playseek):
                url = self._playback(cid, str(playseek))
            if not url:
                url = self._live(cid)
            if not url:
                return self._error('获取播放地址失败')
            fixed = self._fetch_fix(url)
            if not fixed:
                return self._error('获取m3u8失败')
            return [200, 'application/vnd.apple.mpegurl', fixed]
        except Exception as e:
            return self._error('内部错误: ' + str(e)[:80])

    def proxy(self, params=None):
        return self.localProxy(params)

    def _find_ch(self, cid):
        for group_name, items in self._groups():
            for item in items:
                if item[0] == cid:
                    return item
        return None

    def _live(self, cid):
        """实时取 m3u8 直链。"""
        if cid.startswith('gd_'):
            return _gd_playurl(cid[3:])
        ch = self._find_ch(cid)
        if not ch:
            return None
        return _get_ctv_url(cid)

    def _playback(self, cid, playseek):
        """回看：playseek=起-止 (yyyyMMddHHmmss)。"""
        try:
            a, b = playseek.split('-', 1)
            s = time.mktime(time.strptime(a, '%Y%m%d%H%M%S'))
            e = time.mktime(time.strptime(b, '%Y%m%d%H%M%S'))
        except Exception:
            return None
        if cid.startswith('gd_'):
            return None
        ch = self._find_ch(cid)
        if not ch:
            return None
        cnlid, pid, defn = ch[2], ch[3], ch[4]
        try:
            return jce_timeshift_url(pid, cnlid, int(s), int(e), defn or 'fhd')
        except Exception:
            return None

    def _fetch_fix(self, play_url):
        """拉 m3u8 并把 .ts 相对路径补成绝对 URL。"""
        try:
            req = urllib.request.Request(play_url, headers={
                'User-Agent': 'qqlive', 'Accept': '*/*',
                'Referer': 'https://live.cctv.cn/',
            })
            with urllib.request.urlopen(req, timeout=15) as r:
                content = r.read().decode('utf-8', 'replace')
                final = r.geturl()
            if '#EXTM3U' not in content:
                return None
            parsed = urlparse(final)
            base = '%s://%s%s/' % (parsed.scheme, parsed.netloc,
                                   parsed.path[:parsed.path.rfind('/') + 1] if '/' in parsed.path else '')
            out = []
            for line in content.splitlines():
                st = line.strip()
                if st and not st.startswith('#') and ('.ts' in st or '.m3u8' in st):
                    out.append(st if st.startswith(('http://', 'https://')) else urljoin(base, st))
                else:
                    out.append(line)
            return '\n'.join(out)
        except Exception:
            return None

    def _error(self, msg):
        body = ('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA-SEQUENCE:0\n'
                '#EXT-X-TARGETDURATION:10\n#EXTINF:10.0,\nerror.ts\n'
                '#EXT-X-ENDLIST\n# ' + msg)
        return [500, 'application/vnd.apple.mpegurl', body]

    # ---------- 点播式接口(兼容，也返回列表) ----------
    def homeContent(self, filter=None):
        return {'class': [{'type_id': nm, 'type_name': nm} for nm, _ in self._groups()], 'list': []}

    def homeVideoContent(self):
        rows = []
        for nm, items in self._groups():
            for cid, cname, cnlid, pid, defn in items:
                rows.append(self._to_vod(cid, cname, nm))
        return {'list': rows}

    def categoryContent(self, tid, pg='1', filter=None, extend=None):
        rows = []
        for nm, items in self._groups():
            if nm == str(tid):
                for cid, cname, cnlid, pid, defn in items:
                    rows.append(self._to_vod(cid, cname, nm))
                break
        return {'page': 1, 'pagecount': 1, 'limit': len(rows) or 1, 'total': len(rows), 'list': rows}

    def detailContent(self, ids):
        cid = str(ids[0]) if ids else ''
        nm = '直播'
        for g, items in self._groups():
            for it in items:
                if it[0] == cid:
                    nm = it[1]
        return {'list': [self._to_vod(cid, nm, '直播')]}

    def searchContent(self, key='', quick=False, pg='1'):
        k = str(key or '').strip().lower()
        rows = []
        for g, items in self._groups():
            for cid, cname, cnlid, pid, defn in items:
                if not k or k in cname.lower() or k in cid.lower():
                    rows.append(self._to_vod(cid, cname, g))
        return {'list': rows, 'page': 1}

    def _to_vod(self, cid, name, group):
        return {
            'vod_id': cid, 'vod_name': name, 'vod_pic': '',
            'type_name': group, 'vod_remarks': '直播',
            'vod_content': name + ' 高清直播',
            'vod_play_from': '直播', 'vod_play_url': name + '$' + cid,
        }

    def playerContent(self, flag=None, id='', vipFlags=None):
        cid = str(id or '')
        url = self._live(cid)
        if url:
            return {'parse': 0, 'playUrl': '', 'url': url,
                    'header': {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}}
        return {'parse': 1, 'playUrl': '', 'url': '', 'header': {}}

    def action(self, action):
        return ''
