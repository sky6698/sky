# -*- coding: utf-8 -*-
"""央视直播 · 标准 TVBox py 直播源（homeContent dict + liveContent M3U 双接口）

数据源：公开直播源站（每天自动检测更新的 m3u），不依赖已失效的央视频私有签名
通道（bkliveinfo 现在只给 403 域、JCE 时移返回空 URL，2026-12 实测全挂）。

接口：
  homeContent / categoryContent / homeVideoContent / detailContent / searchContent
      -> 标准 dict 频道列表（当点播源打开也能出列表）
  liveContent(url) -> M3U 文本（wmys / TVBox 直播入口）
  localProxy(param) -> 代理转发 m3u8（分片补绝对地址）+ ts 分片，带 UA

频道 URL 指向 getProxyUrl() 代理地址（TVBox 约定端口 9978，各壳宿主会自动
替换成实际端口），播放时由 localProxy 实时取源站直链，绕开时效/跨域/UA 限制。
"""
import os
import re
import io
import sys
import time
import json
import hashlib
import urllib.request
import urllib.parse

try:
    from base.spider import Spider as SpiderBase
except Exception:
    class SpiderBase(object):
        def getProxyUrl(self):
            return 'http://127.0.0.1:9978/proxy?do=py&'

        def init(self, extend=''):
            pass

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')

# 源站（按优先级）：每天自动检测，只收能拉到分片的有效地址
SOURCES = [
    'http://91zhibo.net/iptv/live.m3u',      # HTTP 握手快(~1s)，358 频道 IPv4 直链
    'https://91zhibo.net/iptv/live.m3u',     # HTTPS 兜底(~10s，部分网络禁 HTTP 时用)
    'https://91zhibo.net/iptv/all.m3u',
    'https://raw.githubusercontent.com/fanmingming/live/main/tv/m3u/ipv6.m3u',
]
EPG = 'http://epg.112114.eu.org/?ch={name}&date={date}'
CACHE_TTL = 1800  # 30 分钟
_TEMP = os.environ.get('TEMP', os.environ.get('TMP', '.'))
CACHE_FILE = os.path.join(_TEMP, 'tvbox_live_m3u_cache.json')


def _http_get(url, headers=None, timeout=12):
    h = {'User-Agent': UA, 'Accept': '*/*'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        return data, r.geturl()


def _parse_m3u(text, src_url):
    """解析 m3u：返回 [{name, group, logo, urls:[...]}]，同名合并多线路。"""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    groups = []
    seen = {}
    cur = None
    for ln in lines:
        if ln.startswith('#EXTINF'):
            name = ''
            m = re.search(r',([^,]*)$', ln)
            if m:
                name = m.group(1).strip()
            if not name:
                m = re.search(r'tvg-name="([^"]*)"', ln)
                name = m.group(1).strip() if m else ''
            group = ''
            m = re.search(r'group-title="([^"]*)"', ln)
            if m:
                group = m.group(1).strip()
            logo = ''
            m = re.search(r'tvg-logo="([^"]*)"', ln)
            if m:
                logo = m.group(1).strip()
            tvg = ''
            m = re.search(r'tvg-id="([^"]*)"', ln)
            if m:
                tvg = m.group(1).strip()
            cur = {'name': name or '未命名', 'group': group or '其它',
                   'logo': logo, 'tvg': tvg, 'urls': []}
        elif cur is not None and ln.startswith(('http://', 'https://')):
            cur['urls'].append(ln)
            key = (cur['name'], cur['group'])
            if key not in seen:
                seen[key] = cur
                groups.append(cur)
            else:
                for u in cur['urls']:
                    if u not in seen[key]['urls']:
                        seen[key]['urls'].append(u)
            cur = None
    return groups


def _load_cache():
    try:
        with io.open(CACHE_FILE, encoding='utf-8') as f:
            d = json.load(f)
        if time.time() - d.get('ts', 0) < CACHE_TTL and d.get('groups'):
            return d['groups']
    except Exception:
        pass
    return None


def _save_cache(groups):
    try:
        with io.open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'ts': time.time(), 'groups': groups}, f, ensure_ascii=False)
    except Exception:
        pass


def _fetch_groups(force=False):
    if not force:
        c = _load_cache()
        if c:
            return c
    groups = []
    for src in SOURCES:
        try:
            data, _ = _http_get(src, timeout=15)
            txt = data.decode('utf-8', 'replace')
            groups = _parse_m3u(txt, src)
            if len(groups) >= 30:
                _save_cache(groups)
                return groups
        except Exception:
            continue
    c = _load_cache()
    return c or groups


def _cid(name, group, idx):
    raw = '%s|%s|%d' % (group, name, idx)
    return hashlib.md5(raw.encode('utf-8')).hexdigest()[:12]


def _find(channels, cid):
    for g in channels:
        for ch in g['channel']:
            if ch['vod_id'] == cid:
                return ch, g
    return None, None


def _all_channels():
    """按 group-title 聚合：同类频道归入同一分类，每条 URL 作为一个频道(多线路)。"""
    groups = _fetch_groups()
    by_group = {}
    order = []
    for g in groups:
        gname = g.get('group') or '其它'
        if gname not in by_group:
            by_group[gname] = []
            order.append(gname)
        for idx, u in enumerate(g.get('urls') or []):
            by_group[gname].append({
                'vod_id': _cid(g['name'], gname, idx),
                'vod_name': g['name'] if idx == 0 else '%s(线路%d)' % (g['name'], idx + 1),
                'vod_pic': g.get('logo') or '',
                'vod_remarks': gname,
                'type_name': gname,
                'url': u,
            })
    return [{'name': gn, 'channel': by_group[gn]} for gn in order if by_group[gn]]


class Spider(SpiderBase):
    def init(self, extend=''):
        self._channels = None

    def getName(self):
        return '央视直播'

    def _data(self):
        if not self._channels:
            self._channels = _all_channels()
        return self._channels

    # ---------- 点播式接口（dict，打开源即可看到频道） ----------
    def homeContent(self, filter=None):
        groups = self._data()
        cls = [{'type_id': g['name'], 'type_name': g['name']} for g in groups]
        rows = []
        for g in groups[:1]:
            for ch in g['channel'][:60]:
                rows.append(self._to_vod(ch))
        return {'class': cls, 'list': rows}

    def homeVideoContent(self):
        rows = []
        for g in self._data():
            for ch in g['channel']:
                rows.append(self._to_vod(ch))
        return {'list': rows}

    def categoryContent(self, tid, pg='1', filter=None, extend=None):
        rows = []
        for g in self._data():
            if g['name'] == str(tid):
                rows = [self._to_vod(ch) for ch in g['channel']]
                break
        return {'page': 1, 'pagecount': 1, 'limit': len(rows) or 1,
                'total': len(rows), 'list': rows}

    def detailContent(self, ids):
        cid = str(ids[0]) if ids else ''
        ch, grp = _find(self._data(), cid)
        name = ch['vod_name'] if ch else '直播'
        vod = self._to_vod(ch) if ch else {
            'vod_id': cid, 'vod_name': name, 'vod_pic': '',
            'vod_remarks': '直播', 'vod_play_from': '直播',
            'vod_play_url': name + '$' + cid,
        }
        return {'list': [vod]}

    def searchContent(self, key='', quick=False, pg='1'):
        k = str(key or '').strip().lower()
        rows = []
        for g in self._data():
            for ch in g['channel']:
                if not k or k in ch['vod_name'].lower():
                    rows.append(self._to_vod(ch))
        return {'list': rows[:200], 'page': 1}

    def _to_vod(self, ch):
        return {
            'vod_id': ch['vod_id'], 'vod_name': ch['vod_name'],
            'vod_pic': ch.get('vod_pic') or '',
            'type_name': ch.get('type_name') or '直播',
            'vod_remarks': ch.get('vod_remarks') or '直播',
            'vod_content': ch['vod_name'] + ' 高清直播',
            'vod_play_from': '直播',
            'vod_play_url': ch['vod_name'] + '$' + ch['vod_id'],
        }

    def playerContent(self, flag=None, id='', vipFlags=None):
        cid = str(id or '')
        ch, _ = _find(self._data(), cid)
        if not ch:
            return {'parse': 1, 'playUrl': '', 'url': '', 'header': {}}
        proxy = self.getProxyUrl()
        if not proxy.endswith(('?', '&')):
            proxy += '&'
        url = proxy + urllib.parse.urlencode({'fun': 'play', 'id': cid})
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': UA, 'Referer': 'https://live.cctv.cn/'}}

    # ---------- 直播接口（M3U 文本，wmys/TVBox 直播入口） ----------
    def liveContent(self, url=''):
        base = self.getProxyUrl() or 'http://127.0.0.1:9978/proxy?do=py&'
        if not base.endswith(('?', '&')):
            base += '&'
        lines = ['#EXTM3U']
        for g in self._data():
            lines.append('')
            lines.append('#  %s' % g['name'])
            for ch in g['channel']:
                nm = ch['vod_name']
                logo = ch.get('vod_pic') or ''
                lines.append('#EXTINF:-1 tvg-id="%s" tvg-name="%s" tvg-logo="%s" group-title="%s",%s'
                             % (ch['vod_id'], nm, logo, g['name'], nm))
                lines.append(base + urllib.parse.urlencode({'fun': 'play', 'id': ch['vod_id']}))
        return '\n'.join(lines) + '\n'

    def localProxy(self, param=None):
        p = {}
        for k, v in (param or {}).items():
            if isinstance(v, (list, tuple)):
                v = v[0] if v else ''
            p[str(k)] = '' if v is None else str(v)
        fun = p.get('fun', 'play')
        if fun == 'url':  # 直接给源站直链
            u = p.get('u', '')
            if u.startswith(('http://', 'https://')):
                return [302, 'text/plain', '', {'Location': u}]
            return self._err('bad url')
        cid = p.get('id', '')
        ch, _ = _find(self._data(), cid)
        if not ch:
            return self._err('未知频道 ' + cid)
        raw = ch.get('url') or ''
        if not raw:
            return self._err('频道无地址')
        try:
            data, final = _http_get(raw, timeout=12)
            txt = data.decode('utf-8', 'replace')
            if '#EXTM3U' in txt:
                base = final[:final.rfind('/') + 1] if '/' in final else final
                out = []
                for line in txt.splitlines():
                    st = line.strip()
                    if st and not st.startswith('#') and not st.startswith(('http://', 'https://')):
                        out.append(urllib.parse.urljoin(base, st))
                    else:
                        out.append(line)
                return [200, 'application/vnd.apple.mpegurl; charset=utf-8', '\n'.join(out)]
            return [200, 'video/mp2t', data]
        except Exception as e:
            return self._err('%s: %s' % (type(e).__name__, str(e)[:80]))

    def _err(self, msg):
        body = ('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA-SEQUENCE:0\n'
                '#EXT-X-TARGETDURATION:10\n#EXTINF:10.0,\nerror.ts\n'
                '#EXT-X-ENDLIST\n# ' + msg)
        return [500, 'application/vnd.apple.mpegurl', body]

    def action(self, action):
        return ''

    def destroy(self):
        pass
