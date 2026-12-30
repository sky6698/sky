# -*- coding: utf-8 -*-
"""哔哩音乐 —— 无名影视 TVBox py 源。


  * 首页「哔哩音乐」8 个分类：演唱会筛选 / 粤语 / 热榜 / 抖音神曲 / 经典老歌 / DJ / 网红翻唱 / 韩国女团；
  * 「演唱会超清」带三组筛选：排序 order、分类 tid（151 位歌手/乐队演唱会）、时长 duration；
  * 列表：`api.bilibili.com/x/web-interface/wbi/search/type`（search_type=video，keyword=分类 tid，选分类筛选时追加 tid）；
  * 详情：`x/web-interface/view`（aid/bvid → cid / 分 P），每 P 一集；
  * 播放：`x/player/playurl`（fnval=1 → 单文件 MP4 durl，含音视频）直链 + Referer/UA/Cookie 播头；
  * 可选 Cookie：extend 里给 cookie（或 cookie 指向的 http 地址），也认脚本同目录 bili_cookie.txt；
  * WBI 签名密钥缓存到脚本同目录 bili_wbi.txt（与现有哔哩源共用），失败自动回退随机 qv_id/w_rid（与 jar 一致）。
"""

import hashlib
import html
import json
import os
import random
import re
import string
import time
import urllib.parse
import uuid

import requests

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地单测 / 非无名运行时
    class _BaseSpider(object):
        pass


API = "https://api.bilibili.com"
SITE = "https://www.bilibili.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36")
TIMEOUT = 10
PAGE_SIZE = 20
_SEARCH_TTL = 300
_TAG_RE = re.compile(r"<[^>]+>")

# B 站 qn 对应的清晰度名称（accept_description 缺失时兜底）
_QUALITY_NAMES = {
    127: "8K", 126: "杜比视界", 125: "HDR", 120: "4K", 116: "1080P60",
    112: "1080P+", 80: "1080P", 74: "720P60", 64: "720P", 32: "480P", 16: "360P",
}

# 与潇洒订阅 csp_Bili「哔哩音乐」homeContent 一致的分类，外加关键词「MTV」（位于演唱会筛选之后）
CLASSES = [
    ("演唱会筛选", "演唱会超清"),
    # B 站搜索对大小写敏感：官网搜 mtv 与搜 MTV 结果顺序/内容不同，这里固定用小写关键词
    ("MTV", "mtv"),
    ("粤语", "粤语歌曲超清"),
    ("热榜", "2022年热们歌曲超清"),
    ("抖音神曲", "抖音神曲超清"),
    ("经典老歌", "经典老歌超清"),
    ("DJ", "DJ歌曲超清"),
    ("网红翻唱", "网红翻唱歌曲超清"),
    ("韩国女团", "韩国女团演唱会超清"),
]

ORDER_VALUES = [
    ('综合排序', '0'),
    ('最多点击', 'click'),
    ('最新发布', 'pubdate'),
    ('最多弹幕', 'dm'),
    ('最多收藏', 'stow'),
]

TID_VALUES = [
    ('全部', '演唱会超清'),
    ('A阿杜', '阿杜演唱会超清'),
    ('A阿黛尔', '阿黛尔演唱会超清'),
    ('BBeyond', 'Beyond演唱会超清'),
    ('BBy2', 'By2演唱会超清'),
    ('BBIGBANG', 'BIGBANG演唱会超清'),
    ('B布兰妮', '布兰妮演唱会超清'),
    ('B坂井泉水', '坂井泉水演唱会超清'),
    ('C陈奕迅', '陈奕迅演唱会超清'),
    ('C蔡依林', '蔡依林演唱会超清'),
    ('C初音未来', '初音未来演唱会超清'),
    ('C蔡健雅', '蔡健雅演唱会超清'),
    ('C陈小春', '陈小春演唱会超清'),
    ('C草蜢', '草蜢演唱会超清'),
    ('C陈慧娴', '陈慧娴演唱会超清'),
    ('C崔健', '崔健演唱会超清'),
    ('C仓木麻衣', '仓木麻衣演唱会超清'),
    ('D戴荃', '戴荃演唱会超清'),
    ('D动力火车', '动力火车演唱会超清'),
    ('D邓丽君', '邓丽君演唱会超清'),
    ('D丁当', '丁当演唱会超清'),
    ('D刀郎', '刀郎演唱会超清'),
    ('D邓紫棋', '邓紫棋演唱会超清'),
    ('D戴佩妮', '戴佩妮演唱会超清'),
    ('D邓丽君', '邓丽君演唱会超清'),
    ('F飞儿乐队', '飞儿乐队演唱会超清'),
    ('F费玉清', '费玉清演唱会超清'),
    ('F费翔', '费翔演唱会超清'),
    ('F方大同', '方大同演唱会超清'),
    ('F房东的猫', '房东的猫演唱会超清'),
    ('F凤飞飞', '凤飞飞演唱会超清'),
    ('F凤凰传奇', '凤凰传奇演唱会超清'),
    ('G郭采洁', '郭采洁演唱会超清'),
    ('G光良', '光良演唱会超清'),
    ('G郭静', '郭静演唱会超清'),
    ('G郭富城', '郭富城演唱会超清'),
    ('H胡彦斌', '胡彦斌演唱会超清'),
    ('H胡夏', '胡夏演唱会超清'),
    ('H韩红', '韩红演唱会超清'),
    ('H黄品源', '黄品源演唱会超清'),
    ('H黄小琥', '黄小琥演唱会超清'),
    ('H花儿乐队', '花儿乐队演唱会超清'),
    ('H黄家强', '黄家强演唱会超清'),
    ('H后街男孩', '后街男孩演唱会超清'),
    ('J经典老歌', '经典老歌演唱会超清'),
    ('J贾斯丁比伯', '贾斯丁比伯演唱会超清'),
    ('J金池', '金池演唱会超清'),
    ('J金志文', '金志文演唱会超清'),
    ('J焦迈奇', '焦迈奇演唱会超清'),
    ('K筷子兄弟', '筷子兄弟演唱会超清'),
    ('L李玟', '李玟演唱会超清'),
    ('L林忆莲', '林忆莲演唱会超清'),
    ('L李克勤', '李克勤演唱会超清'),
    ('L刘宪华', '刘宪华演唱会超清'),
    ('L李圣杰', '李圣杰演唱会超清'),
    ('L林宥嘉', '林宥嘉演唱会超清'),
    ('L梁静茹', '梁静茹演唱会超清'),
    ('L李健', '李健演唱会超清'),
    ('L林俊杰', '林俊杰演唱会超清'),
    ('L李玉刚', '李玉刚演唱会超清'),
    ('L林志炫', '林志炫演唱会超清'),
    ('L李荣浩', '李荣浩演唱会超清'),
    ('L李宇春', '李宇春演唱会超清'),
    ('L洛天依', '洛天依演唱会超清'),
    ('L林子祥', '林子祥演唱会超清'),
    ('L李宗盛', '李宗盛演唱会超清'),
    ('L黎明', '黎明演唱会超清'),
    ('L刘德华', '刘德华演唱会超清'),
    ('L罗大佑', '罗大佑演唱会超清'),
    ('L林肯公园', '林肯公园演唱会超清'),
    ('LLadyGaga', 'LadyGaga演唱会超清'),
    ('L旅行团乐队', '旅行团乐队演唱会超清'),
    ('M莫文蔚', '莫文蔚演唱会超清'),
    ('M毛不易', '毛不易演唱会超清'),
    ('M梅艳芳', '梅艳芳演唱会超清'),
    ('M迈克尔杰克逊', '迈克尔杰克逊演唱会超清'),
    ('N南拳妈妈', '南拳妈妈演唱会超清'),
    ('P朴树', '朴树演唱会超清'),
    ('Q齐秦', '齐秦演唱会超清'),
    ('Q青鸟飞鱼', '青鸟飞鱼演唱会超清'),
    ('R容祖儿', '容祖儿演唱会超清'),
    ('R任贤齐', '任贤齐演唱会超清'),
    ('S水木年华', '水木年华演唱会超清'),
    ('S孙燕姿', '孙燕姿演唱会超清'),
    ('S苏打绿', '苏打绿演唱会超清'),
    ('SSHE', 'SHE演唱会超清'),
    ('S孙楠', '孙楠演唱会超清'),
    ('T陶喆', '陶喆演唱会超清'),
    ('T谭咏麟', '谭咏麟演唱会超清'),
    ('T田馥甄', '田馥甄演唱会超清'),
    ('T谭维维', '谭维维演唱会超清'),
    ('T逃跑计划', '逃跑计划演唱会超清'),
    ('T田震', '田震演唱会超清'),
    ('T谭晶', '谭晶演唱会超清'),
    ('T屠洪刚', '屠洪刚演唱会超清'),
    ('T泰勒·斯威夫特', '泰勒·斯威夫特演唱会超清'),
    ('W王力宏', '王力宏演唱会超清'),
    ('W王杰', '王杰演唱会超清'),
    ('W吴克群', '吴克群演唱会超清'),
    ('W王心凌', '王心凌演唱会超清'),
    ('W王靖雯', '好声音王靖雯演唱会超清'),
    ('W汪峰', '汪峰演唱会超清'),
    ('W伍佰', '伍佰演唱会超清'),
    ('W王菲', '王菲演唱会超清'),
    ('W五月天', '五月天演唱会超清'),
    ('W汪苏泷', '汪苏泷演唱会超清'),
    ('X徐佳莹', '徐佳莹演唱会超清'),
    ('X弦子', '弦子演唱会超清'),
    ('X萧亚轩', '萧亚轩演唱会超清'),
    ('X许巍', '许巍演唱会超清'),
    ('X薛之谦', '薛之谦演唱会超清'),
    ('X许嵩', '许嵩演唱会超清'),
    ('X小虎队', '小虎队演唱会超清'),
    ('X萧敬腾', '萧敬腾演唱会超清'),
    ('X谢霆锋', '谢霆锋演唱会超清'),
    ('X徐小凤', '徐小凤演唱会超清'),
    ('X信乐队', '信乐队演唱会超清'),
    ('Y夜愿乐队', '夜愿乐队演唱会超清'),
    ('Y羽泉', '羽泉演唱会超清'),
    ('Y郁可唯', '郁可唯演唱会超清'),
    ('Y叶倩文', '叶倩文演唱会超清'),
    ('Y杨坤', '杨坤演唱会超清'),
    ('Y庾澄庆', '庾澄庆演唱会超清'),
    ('Y尤长靖', '尤长靖演唱会超清'),
    ('Y易烊千玺', '易烊千玺演唱会超清'),
    ('Y袁娅维', '袁娅维演唱会超清'),
    ('Y杨丞琳', '杨丞琳演唱会超清'),
    ('Y杨千嬅', '杨千嬅演唱会超清'),
    ('Y杨宗纬', '杨宗纬演唱会超清'),
    ('Z郑秀文', '郑秀文演唱会超清'),
    ('Z周杰伦', '周杰伦演唱会超清'),
    ('Z张学友', '张学友演唱会超清'),
    ('Z张信哲', '张信哲演唱会超清'),
    ('Z张宇', '张宇演唱会超清'),
    ('Z周华健', '周华健演唱会超清'),
    ('Z张韶涵', '张韶涵演唱会超清'),
    ('Z周深', '周深演唱会超清'),
    ('Z纵贯线', '纵贯线演唱会超清'),
    ('Z赵雷', '赵雷演唱会超清'),
    ('Z周传雄', '周传雄演唱会超清'),
    ('Z张国荣', '张国荣演唱会超清'),
    ('Z周慧敏', '周慧敏演唱会超清'),
    ('Z张惠妹', '张惠妹演唱会超清'),
    ('Z周笔畅', '周笔畅演唱会超清'),
    ('Z郑中基', '郑中基演唱会超清'),
    ('Z张艺兴', '张艺兴演唱会超清'),
    ('Z张震岳', '张震岳演唱会超清'),
    ('Z张雨生', '张雨生演唱会超清'),
    ('Z郑智化', '郑智化演唱会超清'),
    ('Z卓依婷', '卓依婷演唱会超清'),
    ('Z中岛美雪', '中岛美雪演唱会超清'),
]

DURATION_VALUES = [
    ('全部', '0'),
    ('60分钟以上', '4'),
    ('30~60分钟', '3'),
    ('10~30分钟', '2'),
    ('10分钟以下', '1'),
]

def _mk_filter(key, name, pairs):
    return {'key': key, 'name': name,
            'value': [{'n': n, 'v': v} for n, v in pairs]}

FILTERS = {}
for _name, _tid in CLASSES:
    _items = [_mk_filter('order', '排序', ORDER_VALUES)]
    if _tid == '演唱会超清':
        _items.append(_mk_filter('tid', '分类', TID_VALUES))
    _items.append(_mk_filter('duration', '时长', DURATION_VALUES))
    FILTERS[_tid] = _items


_MIXIN_KEY_ENC_TAB = (
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
)
_WBI = {"key": "", "ts": 0.0}
_WBI_TTL = 12 * 3600


# ---------------------------------------------------------------- 工具

def _clean(s):
    s = _TAG_RE.sub("", str(s or ""))
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _fix_pic(url):
    u = str(url or "").strip()
    if not u:
        return ""
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("http://"):
        return "https://" + u[7:]
    return u


def _fmt_dur(sec):
    """秒 → m:ss / h:mm:ss"""
    try:
        sec = int(sec)
    except Exception:
        return ""
    if sec <= 0:
        return ""
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    if h:
        return "%d:%02d:%02d" % (h, m, s)
    return "%d:%02d" % (m, s)


def _fmt_dur_text(text):
    """"791:10" / "03:08" 这类字符串 → 规整的 m:ss / h:mm:ss"""
    parts = str(text or "").strip().split(":")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return "%d:%02d" % (int(parts[0]), int(parts[1]))
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return "%d:%02d:%02d" % (int(parts[0]), int(parts[1]), int(parts[2]))
    return str(text or "").strip()


def _fmt_count(n):
    try:
        n = int(n)
    except Exception:
        return ""
    if n >= 100000000:
        return "%.1f亿" % (n / 100000000.0)
    if n >= 10000:
        return "%.1f万" % (n / 10000.0)
    return str(n)


def _rand32():
    return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(32))


def _local_path(name):
    try:
        d = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        d = os.getcwd()
    return os.path.join(d, name)


# ---------------------------------------------------------------- WBI 签名

def _wbi_mixin(img_key, sub_key):
    raw = str(img_key or "") + str(sub_key or "")
    try:
        return "".join(raw[i] for i in _MIXIN_KEY_ENC_TAB)[:32]
    except Exception:
        return ""


def _wbi_load():
    try:
        p = _local_path("bili_wbi.txt")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                txt = f.read().strip()
            if re.fullmatch(r"[0-9A-Fa-f]{32}", txt):
                return txt
    except Exception:
        pass
    return ""


def _wbi_save(key):
    try:
        if key and len(key) == 32:
            with open(_local_path("bili_wbi.txt"), "w", encoding="utf-8") as f:
                f.write(key)
    except Exception:
        pass


def _wbi_sign(params, mixin_key):
    p = {}
    for k, v in (params or {}).items():
        p[str(k)] = str(v)
    p["wts"] = str(int(time.time()))
    clean = {}
    for k in sorted(p.keys()):
        s = p[k]
        for ch in "!'()*":
            s = s.replace(ch, "")
        clean[k] = s
    query = urllib.parse.urlencode(clean)
    clean["w_rid"] = hashlib.md5((query + mixin_key).encode("utf-8")).hexdigest()
    return clean


# ---------------------------------------------------------------- Cookie

def _sanitize_cookie(text):
    if not text:
        return ""
    try:
        t = str(text).replace("\ufeff", "").strip()
        t = re.sub(r"^\s*(cookie|Cookie|COOKIE)\s*:\s*", "", t)
        t = t.strip().strip('"').strip("'").strip()
        t = t.replace("\r", "\n").replace("\n", "; ")
        parts = []
        seen = set()
        for it in t.split(";"):
            it = it.strip()
            if "=" not in it:
                continue
            k, v = it.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v:
                continue
            if k.lower() in ("path", "domain", "expires", "max-age", "secure", "httponly", "samesite"):
                continue
            if k in seen:
                continue
            seen.add(k)
            parts.append("%s=%s" % (k, v))
        return "; ".join(parts)
    except Exception:
        return ""


def _cookie_from_text(text):
    s = str(text or "").strip()
    if not s:
        return ""
    if s[:1] in "{[" or s[:1] == '"':
        try:
            j = json.loads(s)
            if isinstance(j, dict):
                for k in ("cookie", "Cookie", "cookies", "data"):
                    v = j.get(k)
                    if isinstance(v, str) and v.strip():
                        return _sanitize_cookie(v)
                return ""
            if isinstance(j, str):
                return _sanitize_cookie(j)
        except Exception:
            pass
    m = re.search(r"(?:^|\s|-)cookie\s*[:=]\s*(.+)$", s, flags=re.I | re.S)
    if m and "=" in m.group(1):
        s = m.group(1).strip()
    s = s.strip().strip('"').strip("'").strip()
    if s.endswith("-H") or s.endswith("\\"):
        pass
    return _sanitize_cookie(s)


# ---------------------------------------------------------------- HTTP 客户端

class _Client(object):
    def __init__(self, cookie=""):
        self.cookie = _sanitize_cookie(cookie)
        self.sess = requests.Session()
        try:
            self.sess.trust_env = False
            self.sess.verify = False
        except Exception:
            pass
        self._ensure_buvid()

    def _headers(self, extra=None, referer=None):
        h = {
            "User-Agent": UA,
            "Referer": referer or (SITE + "/"),
            "Origin": SITE,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        if self.cookie:
            h["Cookie"] = self.cookie.encode("ascii", "ignore").decode("ascii")
        if extra:
            h.update(extra)
        return h

    def _set_cookie_pairs(self, pairs):
        cur = []
        seen = {}
        for it in (self.cookie or "").split(";"):
            if "=" not in it:
                continue
            k, v = it.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k:
                continue
            if k not in seen:
                cur.append(k)
                seen[k] = True
        vals = {}
        for it in (self.cookie or "").split(";"):
            if "=" in it:
                k, v = it.split("=", 1)
                vals[k.strip()] = v.strip()
        for k, v in (pairs or {}).items():
            if k and v:
                if k not in vals:
                    cur.append(k)
                vals[k] = v
        self.cookie = "; ".join("%s=%s" % (k, vals[k]) for k in cur if k in vals)

    def _ensure_buvid(self):
        ck = self.cookie or ""
        if "buvid3=" in ck and "buvid4=" in ck:
            return
        pairs = {}
        try:
            r = self.sess.get(API + "/x/frontend/finger/spi",
                              headers=self._headers(), timeout=min(6, TIMEOUT))
            if r.status_code == 200:
                d = (r.json() or {}).get("data") or {}
                if d.get("b_3"):
                    pairs["buvid3"] = str(d.get("b_3"))
                if d.get("b_4"):
                    pairs["buvid4"] = str(d.get("b_4"))
        except Exception:
            pass
        if "buvid3=" not in (self.cookie or "") and "buvid3" not in pairs:
            pairs["buvid3"] = str(uuid.uuid4()).replace("-", "").upper() + "infoc"
        if "buvid4=" not in (self.cookie or "") and "buvid4" not in pairs:
            pairs["buvid4"] = str(uuid.uuid4()).replace("-", "").upper()
        if pairs:
            self._set_cookie_pairs(pairs)

    def _refresh_buvid(self):
        items = []
        for it in (self.cookie or "").split(";"):
            if "=" in it and not re.match(r"\s*buvid[34]\s*=", it):
                items.append(it.strip())
        self.cookie = "; ".join(x for x in items if x)
        self._ensure_buvid()

    def get_json(self, url, params=None, headers=None, timeout=None, refresh_on_block=True):
        if not url.startswith("http"):
            url = API + url
        last = {"code": -1, "message": "request failed"}
        for attempt in range(2):
            try:
                r = self.sess.get(url, params=params, headers=self._headers(headers),
                                  timeout=timeout or TIMEOUT)
                if r.status_code in (412, 403):
                    if refresh_on_block and attempt == 0:
                        self._refresh_buvid()
                        time.sleep(0.3)
                        continue
                    return {"code": -int(r.status_code), "message": "http %s" % r.status_code}
                try:
                    return r.json()
                except Exception:
                    last = {"code": -1, "message": "http %s non-json" % r.status_code}
                    return last
            except Exception as exc:
                last = {"code": -2, "message": str(exc)[:100]}
                if attempt == 0:
                    time.sleep(0.2)
        return last


# ---------------------------------------------------------------- Spider

class Spider(_BaseSpider):
    HOST_NAME = "哔哩音乐"

    def getName(self):
        return self.HOST_NAME

    def init(self, extend=""):
        self.extend = extend or ""
        self.site_name = "哔哩音乐"
        cookie = ""
        ext = self.extend
        cfg = None
        if isinstance(ext, str):
            s = ext.strip()
            if s:
                try:
                    cfg = json.loads(s)
                except Exception:
                    cfg = None
                if cfg is None and ("cookie=" in s.lower() or "sessdata=" in s.lower()):
                    cookie = _cookie_from_text(s)
        elif isinstance(ext, dict):
            cfg = ext
        if isinstance(cfg, dict):
            n = cfg.get("n") or cfg.get("name")
            if n:
                self.site_name = str(n)
            raw = cfg.get("cookie") or cfg.get("Cookie") or ""
            if isinstance(raw, str) and raw.strip():
                raw = raw.strip()
                if raw.lower().startswith("http://") or raw.lower().startswith("https://"):
                    cookie = self._fetch_cookie_url(raw)
                else:
                    cookie = _cookie_from_text(raw)
        if not cookie:
            cookie = self._local_cookie()
        self.client = _Client(cookie)
        return {}

    def _local_cookie(self):
        # 1) 环境变量
        for k in ("BILI_COOKIE", "bilibili_cookie", "BILIBILI_COOKIE"):
            v = os.environ.get(k)
            if v and "=" in v:
                return _cookie_from_text(v)
        # 2) 脚本同目录 bili_cookie.txt
        try:
            p = _local_path("bili_cookie.txt")
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read().strip()
                if txt:
                    return _cookie_from_text(txt)
        except Exception:
            pass
        return ""

    def _fetch_cookie_url(self, url):
        for verify in (False, True):
            try:
                r = self._raw_get(url, verify=verify)
                if r is not None and r.status_code == 200:
                    return _cookie_from_text(r.text)
            except Exception:
                continue
        return ""

    def _raw_get(self, url, verify=False):
        s = requests.Session()
        try:
            s.trust_env = False
            s.verify = verify
        except Exception:
            pass
        return s.get(url, headers={"User-Agent": UA, "Accept": "application/json, text/plain, */*"},
                     timeout=min(8, TIMEOUT))

    def _c(self):
        if not hasattr(self, "client") or self.client is None:
            self.client = _Client(self._local_cookie())
        return self.client

    def log(self, msg):
        try:
            print("[哔哩音乐]", msg)
        except Exception:
            pass

    # ------------------------------------------------------------ WBI key

    def _mixin_key(self):
        now = time.time()
        if _WBI["key"] and now - _WBI["ts"] < _WBI_TTL:
            return _WBI["key"]
        disk = _wbi_load()
        if disk:
            _WBI["key"] = disk
            _WBI["ts"] = now
            return disk
        j = self._c().get_json(API + "/x/web-interface/nav")
        wbi = ((j or {}).get("data") or {}).get("wbi_img") or {}
        img = str(wbi.get("img_url") or "").rstrip("/").split("/")[-1].split(".")[0]
        sub = str(wbi.get("sub_url") or "").rstrip("/").split("/")[-1].split(".")[0]
        key = _wbi_mixin(img, sub)
        if len(key) == 32:
            _WBI["key"] = key
            _WBI["ts"] = now
            _wbi_save(key)
            return key
        return disk or ""

    # ------------------------------------------------------------ 搜索 / 列表

    def _search(self, keyword, order, duration, page):
        keyword = str(keyword or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        order = order or "totalrank"
        duration = str(duration or "0").strip() or "0"
        try:
            page = max(1, int(page or 1))
        except Exception:
            page = 1
        ck = (keyword, order, duration, page)
        cache = getattr(self, "_search_cache", None)
        if cache is None:
            cache = self._search_cache = {}
        hit = cache.get(ck)
        if hit and time.time() - hit[0] < _SEARCH_TTL:
            return hit[1]
        key = self._mixin_key()
        base = {
            "search_type": "video",
            "keyword": keyword,
            "order": order,
            "duration": duration,
            "page": page,
            "web_location": "1430654",
        }
        j = {}
        data = {}
        # 2026-12 起 B 站搜索接口对匿名请求有较高概率触发风控：
        #   wbi 接口 -> HTTP 200 但 code=0 且 data 里只有 v_voucher（没有 result）
        #   老接口 /x/web-interface/search/type -> HTTP 412 request was banned
        # 风控按单次请求随机生效（紧接着重试常常就能过），所以每轮都换新的 qv_id/wts，
        # 交替尝试 wbi 签名 / jar 同款随机 qv_id+w_rid / 老接口，直到拿到 result。
        modes = ["wbi", "rand", "plain"] if key else ["rand", "plain"]
        deadline = time.time() + 6.0
        tries = 0
        while time.time() < deadline and tries < 12:
            mode = modes[tries % len(modes)]
            tries += 1
            try:
                params = dict(base)
                if mode == "plain":
                    url = API + "/x/web-interface/search/type"
                else:
                    url = API + "/x/web-interface/wbi/search/type"
                    if mode == "wbi":
                        params = _wbi_sign(params, key)
                    else:
                        params["w_rid"] = _rand32()
                    params["qv_id"] = _rand32()
                jj = self._c().get_json(url, params=params, refresh_on_block=False)
            except Exception:
                jj = {}
            if isinstance(jj, dict):
                dd = (jj.get("data") or {}) if jj.get("code") == 0 else {}
                if dd.get("result"):
                    j, data = jj, dd
                    break
                if not j:
                    j, data = jj, dd
            time.sleep(0.1)
        items = data.get("result") or []
        if not items:
            # 兜底 1：搜索综合接口 all/v2 的 video 分组（同样受风控，多试几次）
            for _ in range(3):
                try:
                    pa = {"keyword": keyword, "page": page, "web_location": "1430654"}
                    if key:
                        pa = _wbi_sign(pa, key)
                    pa["qv_id"] = _rand32()
                    ja = self._c().get_json(API + "/x/web-interface/wbi/search/all/v2",
                                            params=pa, refresh_on_block=False)
                    da = ja.get("data") or {}
                    for g in (da.get("result") or []):
                        if isinstance(g, dict) and g.get("result_type") == "video":
                            vids = [x for x in (g.get("data") or []) if isinstance(x, dict)]
                            if vids:
                                data = {"result": vids, "numResults": da.get("numResults"),
                                        "numPages": da.get("numPages")}
                            break
                    items = data.get("result") or []
                except Exception:
                    pass
                if items:
                    break
                time.sleep(0.15)
        html_total = 0
        if not items and page == 1:
            # 兜底 2：搜索页 SSR 首屏卡片（不走搜索接口，基本不被风控拦；只有第 1 页约 42 条）
            items, html_total = self._search_html(keyword, order, duration)
        out = []
        for it in items:
            if not isinstance(it, dict):
                continue
            aid = str(it.get("aid") or it.get("id") or it.get("bvid") or "").strip()
            if not (aid.isdigit() or aid.lower().startswith("bv")):
                continue
            title = _clean(it.get("title")) or ("av" + aid)
            pic = _fix_pic(it.get("pic") or it.get("cover") or it.get("user_cover"))
            dur = _fmt_dur_text(it.get("duration"))
            author = _clean(it.get("author") or it.get("uname"))
            remarks = dur
            if author:
                remarks = (remarks + " · " + author) if remarks else author
            out.append({
                "vod_id": aid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
                "vod_actor": author,
            })
        total = 0
        pages = 0
        try:
            total = int(data.get("numResults") or 0)
        except Exception:
            total = 0
        try:
            pages = int(data.get("numPages") or 0)
        except Exception:
            pages = 0
        if html_total:
            total, pages = html_total, max(1, (html_total + PAGE_SIZE - 1) // PAGE_SIZE)
        if pages <= 0:
            pages = max(page, (total + PAGE_SIZE - 1) // PAGE_SIZE if total else page)
        result = {"list": out, "page": page, "pagecount": pages,
                  "limit": PAGE_SIZE, "total": total}
        if out:
            cache[ck] = (time.time(), result)
            if len(cache) > 200:
                for kk, _ in sorted(cache.items(), key=lambda kv: kv[1][0])[:50]:
                    cache.pop(kk, None)
        return result

    def _search_html(self, keyword, order, duration):
        """抓 search.bilibili.com 首屏 SSR 卡片（仅第 1 页，约 42 条）。
        返回 (items, total)；item 字段与接口 result 兼容（只有 bvid/标题/封面/时长/UP主）。"""
        try:
            params = {"keyword": keyword}
            if order and order != "totalrank":
                params["order"] = order
            if duration and str(duration) != "0":
                params["duration"] = str(duration)
            r = self._c().sess.get(
                "https://search.bilibili.com/all", params=params,
                headers=self._c()._headers({"Accept": "text/html,application/xhtml+xml"}),
                timeout=TIMEOUT)
            if r.status_code != 200 or "bili-video-card" not in r.text:
                return [], 0
            text = r.text
            starts = [mt.start() for mt in re.finditer(r'<div class="bili-video-card"', text)]
            cards = []
            for i, st in enumerate(starts):
                seg = text[st:(starts[i + 1] if i + 1 < len(starts) else st + 6000)]
                mb = re.search(r'//www\.bilibili\.com/video/(BV[0-9A-Za-z]{10})', seg)
                if not mb:
                    continue
                mt = re.search(r'<h3[^>]*title="([^"]*)"', seg)
                mi = re.search(r'<img src="(//[^"]+)"', seg)
                md = re.search(r'bili-video-card__stats__duration[^>]*>([^<]+)<', seg)
                ma = re.search(r'bili-video-card__info--author[^>]*>([^<]+)<', seg)
                cards.append({
                    "bvid": mb.group(1),
                    "title": _clean(mt.group(1)) if mt else "",
                    "pic": (mi.group(1).split("@")[0] if mi else ""),
                    "duration": (md.group(1).strip() if md else ""),
                    "author": _clean(ma.group(1)) if ma else "",
                })
            if not cards:
                return [], 0
            return cards[:PAGE_SIZE], len(cards)
        except Exception:
            return [], 0

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "").strip()
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        ext = extend or {}
        if not isinstance(ext, dict):
            ext = {}
        order = str(ext.get("order") or "").strip()
        if order in ("", "0", "综合排序"):
            order = "totalrank"
        duration = str(ext.get("duration") or "0").strip() or "0"
        ftid = str(ext.get("tid") or ext.get("class") or "").strip()
        keyword = tid
        if ftid and ftid != tid:
            keyword = tid + " " + ftid
        return self._search(keyword, order, duration, page)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        return self._search(str(key or "").strip(), "totalrank", "0", page)

    # ------------------------------------------------------------ 首页

    def homeContent(self, filter):
        fs = {}
        for _, tid in CLASSES:
            fs[tid] = FILTERS.get(tid) or []
        return {
            "class": [{"type_name": n, "type_id": i} for n, i in CLASSES],
            "filters": fs,
        }

    def homeVideoContent(self):
        """与 csp_Bili.homeVideoContent 一致：B 站综合热门（x/web-interface/popular，ps=20）。"""
        j = self._c().get_json(API + "/x/web-interface/popular", params={"ps": 20})
        data = j.get("data") or {}
        out = []
        for it in data.get("list") or []:
            if not isinstance(it, dict):
                continue
            aid = str(it.get("aid") or "").strip()
            if not aid.isdigit():
                continue
            dur = _fmt_dur(it.get("duration"))
            owner = _clean((it.get("owner") or {}).get("name"))
            remarks = dur
            if owner:
                remarks = (remarks + " · " + owner) if remarks else owner
            out.append({
                "vod_id": aid,
                "vod_name": _clean(it.get("title")) or ("av" + aid),
                "vod_pic": _fix_pic(it.get("pic")),
                "vod_remarks": remarks,
                "vod_actor": owner,
            })
        if out:
            return {"list": out}
        # 兜底：热门接口异常时用音乐关键词搜索顶首页
        try:
            return self._search("音乐现场", "totalrank", "0", 1)
        except Exception:
            return {"list": []}

    # ------------------------------------------------------------ 详情

    def detailContent(self, ids):
        if not isinstance(ids, (list, tuple)):
            ids = [ids]
        raw = str(ids[0] if ids else "").strip()
        if not raw:
            return {"list": []}
        params = {"bvid": raw} if raw.lower().startswith("bv") else {"aid": raw}
        j = self._c().get_json(API + "/x/web-interface/view", params=params)
        d = j.get("data") or {}
        if not d or not d.get("aid"):
            self.log("详情失败 id=%s code=%s %s" % (raw, j.get("code"), j.get("message")))
            return {"list": []}
        aid = str(d.get("aid"))
        bvid = str(d.get("bvid") or "")
        pages = d.get("pages")
        if not isinstance(pages, list) or not pages:
            pages = [{"cid": d.get("cid"), "part": "正片", "duration": d.get("duration")}]
        eps = []
        used = {}
        multi = len(pages) > 1
        for idx, p in enumerate(pages):
            if not isinstance(p, dict):
                continue
            cid = str(p.get("cid") or "").strip()
            if not cid.isdigit():
                continue
            part = _clean(p.get("part")) or "正片"
            if multi and not re.match(r"^(P\d+|第)", part):
                part = "P%d %s" % (idx + 1, part)
            part = part.replace("$", " ").replace("#", " ")
            if part in used:
                used[part] += 1
                part = "%s(%d)" % (part, used[part])
            else:
                used[part] = 1
            eps.append("%s$%s|%s|%s" % (part, aid, cid, bvid))
        if not eps:
            cid = str(d.get("cid") or "").strip()
            if cid.isdigit():
                eps = ["正片$%s|%s|%s" % (aid, cid, bvid)]
        if not eps:
            return {"list": []}
        # 清晰度线路：取第一条分P的 accept_quality/accept_description（匿名通常 720P/360P，带 Cookie 可更多）
        first_cid = ""
        for p in pages:
            if isinstance(p, dict) and str(p.get("cid") or "").strip().isdigit():
                first_cid = str(p.get("cid")).strip()
                break
        if not first_cid:
            first_cid = str(d.get("cid") or "").strip()
        qualities = self._quality_list(aid, first_cid, bvid) if first_cid.isdigit() else []
        if len(qualities) > 1:
            play_from = []
            play_urls = []
            for qn, qname in qualities:
                play_from.append(qname)
                q_eps = []
                for e in eps:
                    name, pid = e.split("$", 1)
                    q_eps.append("%s$%s|%d" % (name, pid, qn))
                play_urls.append("#".join(q_eps))
            vod_from = "$$$".join(play_from)
            vod_url = "$$$".join(play_urls)
        else:
            vod_from = "B站"
            vod_url = "#".join(eps)
        owner = _clean((d.get("owner") or {}).get("name"))
        stat = d.get("stat") or {}
        desc = html.unescape(str(d.get("desc") or "")).strip()
        info = []
        if owner:
            info.append("UP主：" + owner)
        if stat:
            bits = []
            if stat.get("view") is not None:
                bits.append("播放 " + _fmt_count(stat.get("view")))
            if stat.get("danmaku") is not None:
                bits.append("弹幕 " + _fmt_count(stat.get("danmaku")))
            if stat.get("favorite") is not None:
                bits.append("收藏 " + _fmt_count(stat.get("favorite")))
            if bits:
                info.append("  ".join(bits))
        content = "\n".join([x for x in [desc] + info if x])
        year = ""
        try:
            if d.get("pubdate"):
                year = time.strftime("%Y", time.localtime(int(d.get("pubdate"))))
        except Exception:
            year = ""
        item = {
            "vod_id": aid,
            "vod_name": _clean(d.get("title")) or ("av" + aid),
            "vod_pic": _fix_pic(d.get("pic")),
            "vod_actor": owner,
            "vod_type": _clean(d.get("tname")),
            "vod_year": year,
            "vod_remarks": _fmt_dur(d.get("duration")),
            "vod_content": content,
            "vod_play_from": vod_from,
            "vod_play_url": vod_url,
        }
        return {"list": [item]}

    # ------------------------------------------------------------ 播放

    def _quality_list(self, aid, cid, bvid):
        """可用清晰度 [(qn, 名称)]，按接口返回顺序（高→低）；失败返回 []。"""
        base = {"cid": cid, "qn": 127, "fnver": 0, "fnval": 1, "fourk": 1, "otype": "json"}
        if bvid:
            base["bvid"] = bvid
        elif aid:
            base["avid"] = aid
        else:
            return []
        key = self._mixin_key()
        for path, signed in (("/x/player/wbi/playurl", True), ("/x/player/playurl", False)):
            try:
                params = dict(base)
                if signed:
                    if not key:
                        continue
                    params = _wbi_sign(params, key)
                j = self._c().get_json(API + path, params=params)
            except Exception:
                continue
            d = j.get("data") or {}
            raws = d.get("accept_quality") or []
            descs = d.get("accept_description") or []
            out = []
            seen = set()
            for i, q in enumerate(raws):
                try:
                    qn = int(q)
                except Exception:
                    continue
                if qn in seen:
                    continue
                name = ""
                if i < len(descs):
                    name = _clean(descs[i])
                mt = re.search(r"(\d{3,4}[PpKk]|HDR|杜比视界|杜比全景声)", name or "")
                if mt:
                    name = mt.group(1).upper()
                elif not name:
                    name = _QUALITY_NAMES.get(qn) or ("q" + str(qn))
                else:
                    name = _QUALITY_NAMES.get(qn) or name
                seen.add(qn)
                out.append((qn, name))
            if out:
                return out
        return []

    def _play_url(self, aid, cid, bvid, prefer_qn=0):
        base = {"cid": cid, "fnver": 0, "fnval": 1, "fourk": 1, "otype": "json"}
        if bvid:
            base["bvid"] = bvid
        elif aid:
            base["avid"] = aid
        if not (aid or bvid) or not cid:
            return "", "缺少 aid/cid"
        key = self._mixin_key()
        last_msg = ""
        # 1) wbi 正规签名接口；2) 无签名 /x/player/playurl（实测匿名同样可用）
        tries = []
        if key:
            tries.append((API + "/x/player/wbi/playurl", True))
        tries.append((API + "/x/player/playurl", False))
        tries_q = []
        try:
            if int(prefer_qn) > 0:
                tries_q.append((int(prefer_qn), 1))
        except Exception:
            pass
        for item in ((127, 1), (127, 0), (80, 1), (64, 1), (32, 1), (16, 1)):
            if item not in tries_q:
                tries_q.append(item)
        for qn, fnval in tries_q:
            for url, signed in tries:
                params = dict(base)
                params["qn"] = qn
                params["fnval"] = fnval
                if signed:
                    params = _wbi_sign(params, key or self._mixin_key())
                j = self._c().get_json(url, params=params)
                code = j.get("code")
                if code != 0:
                    last_msg = "code=%s %s" % (code, j.get("message"))
                    if code in (-404, -10403, 62002, 62004):
                        break
                    continue
                d = j.get("data") or {}
                for seg in d.get("durl") or []:
                    u = str((seg or {}).get("url") or "").strip()
                    if u.startswith("http://") or u.startswith("https://"):
                        return u, ""
                if d.get("dash"):
                    # 只有 DASH 时取其中最高码率视频直链（mp4 分片，部分内核可播）
                    vs = [v for v in (d.get("dash") or {}).get("video") or [] if isinstance(v, dict)]
                    vs.sort(key=lambda v: int(v.get("bandwidth") or 0), reverse=True)
                    if vs:
                        u = str(vs[0].get("baseUrl") or vs[0].get("base_url") or "").strip()
                        if u.startswith("http"):
                            return u, ""
                last_msg = "空 durl/dash qn=%s" % qn
        return "", last_msg or "取流失败"

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        header = {"User-Agent": UA, "Referer": SITE + "/"}
        c = self._c()
        if c.cookie:
            header["Cookie"] = c.cookie
        if raw.startswith("http://") or raw.startswith("https://"):
            return {"parse": 0, "playUrl": "", "url": raw, "header": header}
        parts = raw.split("|")
        aid = cid = bvid = ""
        qn = 0
        if len(parts) >= 3:
            aid, cid, bvid = parts[0], parts[1], parts[2]
            if len(parts) >= 4 and str(parts[3]).strip().isdigit():
                qn = int(str(parts[3]).strip())
        elif len(parts) == 2:
            aid, cid = parts[0], parts[1]
        elif len(parts) == 1 and parts[0].isdigit():
            aid = parts[0]
        if not cid.isdigit():
            # 只给了 aid：现查一次 cid
            if aid.isdigit():
                j = c.get_json(API + "/x/web-interface/view", params={"aid": aid})
                d = j.get("data") or {}
                cid = str(d.get("cid") or "")
                bvid = str(d.get("bvid") or bvid)
            if not cid.isdigit():
                self.log("播放 id 无效: %s" % raw[:60])
                return {"parse": 0, "playUrl": "", "url": "", "header": header}
        url, err = self._play_url(aid, cid, bvid, qn)
        if url:
            referer = "https://www.bilibili.com/video/%s/" % (bvid or ("av" + aid))
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": {"User-Agent": UA, "Referer": referer, "Cookie": c.cookie} if c.cookie else {"User-Agent": UA, "Referer": referer}}
        self.log("取流失败 aid=%s cid=%s %s" % (aid, cid, err))
        return {"parse": 0, "playUrl": "", "url": "", "header": header,
                "message": "B站取流失败(%s)" % (err or "未知")}

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False
