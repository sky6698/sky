# -*- coding: utf-8 -*-
from __future__ import annotations
import base64
import binascii
import bisect
import gzip
import hashlib
import hmac
import json
import lzma
import os
import random
import re
import struct
import threading
import time
import tempfile
import uuid
import zlib
from collections.abc import Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urlparse
import urllib.request
import requests
try:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
except ImportError:
    hashes = None
    Cipher = algorithms = modes = None
try:
    from Crypto.Cipher import AES as CryptoAES
except ImportError:
    CryptoAES = None
from base.spider import Spider

# FongMi/TVBox 的 Chaquopy 环境未必带 cryptography，多数壳只带 pycryptodome。
# 统一入口，避免调用点直接依赖某一个库。
if Cipher is not None:
    AES_BACKEND = "cryptography"
elif CryptoAES is not None:
    AES_BACKEND = "pycryptodome"
else:
    AES_BACKEND = "none"

# ===== V51-PATCH-BEGIN (v51 高清链路, from 红果短剧.py v51) =====

SITE_ORIGIN = "https://hongguoduanju.com"
WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
V5_PRELOAD_UA = "okhttp/4.12.0"
V5_SINGLE_UA = "com.phoenix.read/73932 (Linux; U; Android 12; zh_CN_#Hans; PGT-AN10; Build/V417IR;tt-ok/3.12.13.20)"
V5_TAB_UA_739 = "com.phoenix.read/73932 (Linux; U; Android 16; zh_CN; 25053RT47C; Build/BP2A.250605.031.A3; Cronet/TTNetVersion:04657795 2026-01-23 QuicVersion:c67e9834 2025-09-08)"

_V51_STATE = {"dev": None, "at": 0.0, "fails": 0}

def _v51_dev():
    """动态匿名设备注册（sha512+AES 加密 body），2 小时缓存。返回注册设备 dict。"""
    import uuid, tempfile as _tf
    now = int(time.time() * 1000)
    st = _V51_STATE
    if st["dev"] and st["dev"].get("reg") == 1 and now - st["dev"].get("t", 0) < 7200000:
        return st["dev"]
    path = os.path.join(_tf.gettempdir(), "hg_v51_device.json")
    if not st["dev"] and os.path.exists(path):
        try:
            o = json.load(io.open(path, encoding="utf-8"))
            if o.get("reg") == 1 and o.get("did") and o.get("iid") and now - o.get("t", 0) < 7200000:
                st["dev"] = o
                return o
        except Exception:
            pass
    dev = {"did": "", "iid": "", "cdid": str(uuid.uuid4()),
           "openudid": os.urandom(8).hex(),
           "pNonce": base64.urlsafe_b64encode(os.urandom(18)).decode("ascii").rstrip("="),
           "pStart": now, "t": now, "reg": 0}
    req_obj = {
        "magic_tag": "ss_app_log",
        "header": {
            "display_name": "红果免费短剧", "update_version_code": 73932, "manifest_version_code": 73932,
            "app_version_minor": "7.3.9.32", "aid": 8662, "channel": "update_64", "package": "com.phoenix.read",
            "app_version": "7.3.9.32", "version_code": 73932, "sdk_version": "3.7.0-rc.34-fanqie-xiaoshuo",
            "sdk_target_version": 29, "git_hash": "3a88f4e", "os": "Android", "os_version": "16", "os_api": 36,
            "device_model": "25053RT47C", "device_brand": "Redmi", "device_manufacturer": "Redmi",
            "cpu_abi": "arm64-v8a", "release_build": "b5e187f", "density_dpi": 520, "display_density": "mdpi",
            "resolution": "1280x2772", "language": "zh", "timezone": 8, "access": "wifi", "not_request_sender": 0,
            "carrier": "CHINA MOBILE", "mcc_mnc": "46000", "rom": "eng.root.20231116.160340",
            "rom_version": "W528JS release-keys", "cdid": dev["cdid"],
            "sig_hash": "56a962410c494bbaf0b58dba20cae56f", "openudid": dev["openudid"],
            "clientudid": str(uuid.uuid4()), "ipv6_list": [], "region": "CN", "tz_name": "Asia/Shanghai",
            "tz_offset": 28800, "sim_region": "cn", "sim_serial_number": [], "oaid_may_support": False,
            "req_id": str(uuid.uuid4()), "device_platform": "android",
            "custom": {"account_region_src": "fallback", "host_bit": 64, "account_region": "cn", "dragon_device_type": "phone"},
            "pre_installed_channel": "", "apk_first_install_time": now, "is_system_app": 0,
            "sdk_flavor": "china", "guest_mode": 0,
        },
        "_gen_time": now,
    }
    enc = _tt_encrypt_gzip(json.dumps(req_obj, separators=(",", ":")))
    stub = hashlib.md5(enc).hexdigest().upper()
    reg_q = "/service/2/device_register/?tt_data=a&cronet_version=8d40f833_2026-03-03&ttnet_version=4.2.243.31-douyin&use_store_region_cookie=1"
    hdrs = {
        "User-Agent": "com.phoenix.read/73932 (Linux; U; Android 16; zh_CN; 25053RT47C; Build/BP2A.250605.031.A3)",
        "Accept": "application/json", "Content-Type": "application/octet-stream;tt-data=a",
        "log-encode-type": "gzip", "x-ss-dp": "8662", "x-ss-req-ticket": str(now),
        "x-vc-bdturing-sdk-version": "4.0.3.cn", "lc": "101", "sdk-version": "2",
        "passport-sdk-version": "5051452", "x-neptune": "-8|50:51:59:30:40:47:49:39", "x-ss-stub": stub,
    }
    for host in ("https://log5-applog-lf.fqnovel.com", "https://is.snssdk.com"):
        try:
            r = _v51_http().post(host + reg_q, headers=hdrs, data=enc, timeout=6, verify=False)
            if r.status_code == 200 and r.text.startswith("{"):
                j = r.json()
                did = str(j.get("device_id_str") or j.get("device_id") or "")
                iid = str(j.get("install_id_str") or j.get("install_id") or "")
                if did and did != "0" and iid and iid != "0":
                    dev["did"], dev["iid"], dev["reg"] = did, iid, 1
                    break
        except Exception:
            continue
    if dev["reg"] == 1:
        st["dev"] = dev
        try:
            with io.open(path, "w", encoding="utf-8") as f:
                json.dump(dev, f)
        except Exception:
            pass
    return dev

_V51_HTTP = None
def _v51_http():
    """v51 专用会话：禁用环境代理（本机代理会把取流打成 200/0B）。"""
    global _V51_HTTP
    if _V51_HTTP is None:
        s = requests.Session()
        s.trust_env = False
        s.verify = False
        _V51_HTTP = s
    return _V51_HTTP

def _v51_extract_model(body_text, vid):
    """兼容 preload/player/video_tab 各种响应结构，挖出 video_model dict。"""
    try:
        root = json.loads(body_text)
    except Exception:
        return None
    code = root.get("code", root.get("Code", 0))
    if isinstance(code, int) and code != 0:
        return None
    data = root.get("data")
    if not isinstance(data, dict):
        return None
    entries = data.get("video_model_data") or data.get("1004") or data
    entry = entries.get(vid) if isinstance(entries, dict) else None
    if not isinstance(entry, dict) and ("video_model" in data or "video_list" in data):
        entry = data
    if not isinstance(entry, dict) and isinstance(entries, dict):
        for v in entries.values():
            if isinstance(v, dict) and ("video_model" in v or "video_list" in v):
                entry = v
                break
    if not isinstance(entry, dict):
        return None
    raw = entry.get("video_model", entry)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return None
    return dict(raw) if isinstance(raw, dict) else None

def _v51_preload(vid):
    """v0.16.36 currentApp profile: 74732 + video_model/v1/ 扁平 payload + field21=369。成功返回 video_model dict，失败 None。"""
    dev = _v51_dev()
    if dev.get("reg") != 1:
        return None
    now_ms = int(time.time() * 1000)
    pairs = [
        ("aid", "8662"), ("app_name", "novelread"), ("version_code", "74732"),
        ("version_name", "7.4.7.32"), ("update_version_code", "74732"),
        ("manifest_version_code", "74732"), ("os", "android"), ("ssmix", "a"),
        ("channel", "update_64"), ("device_platform", "android"),
        ("device_type", "25053RT47C"), ("device_brand", "Redmi"),
        ("os_version", "16"), ("os_api", "36"), ("ac", "wifi"),
        ("language", "zh"), ("host_abi", "arm64-v8a"),
        ("iid", dev["iid"]), ("cdid", dev["cdid"]), ("device_id", dev["did"]),
        ("_rticket", str(now_ms)),
    ]
    # 0.16.36 MobilePlayback: 单集扁平 payload, device_level=4 / source=4 / platform=1024。
    # 批量 preload 接口即使同设备可播也可能回空体, 故改用 video_model/v1/。
    payload = json.dumps({
        "video_id": vid, "video_id_type": 0, "device_level": 4,
        "need_all_video_definition": True, "need_mp4_align": False,
        "use_os_player": False, "video_platform": 1024,
        "source": 4, "from_video_id": "",
    }, separators=(",", ":")).encode("utf-8")
    gz = gzip.compress(payload)
    for base in (
        "https://reading.snssdk.com/novel/player/video_model/v1/",
        "https://api5-normal-sinfonlineb.fqnovel.com/novel/player/video_model/v1/",
    ):
        try:
            url, sh = _v5_sign_playback(base, pairs, gz, now_ms, dev["pNonce"], dev["pStart"], field21=369)
            hdrs = {"User-Agent": V5_PRELOAD_UA, "Accept": "application/json", "Content-Encoding": "gzip"}
            hdrs.update(sh)
            r = _v51_http().post(url, headers=hdrs, data=gz, timeout=8)
            if r.status_code == 200 and r.content:
                model = _v51_extract_model(r.text, vid)
                if model:
                    try:
                        _play_log("v51 v5-model ok %s (%d bytes)" % (vid, len(r.content)))
                    except Exception:
                        pass
                    return model
        except Exception:
            continue
    return None


# ===== 创作者合集(1003) 分集(1001) 取流（对齐 hongguo-android 0.9.4 requestAlbumChild）=====
def _album_child_model(data, vid, single=False):
    """从合集取流响应 data 里严格抠出本分集的 video_model；结构不符返回 None。"""
    if not isinstance(data, dict):
        return None
    group = data.get("1001")
    if isinstance(group, dict):
        row = group.get(vid)
        if not isinstance(row, dict):
            return None
    elif ("1004" in data) or ("1" in data):
        return None
    elif isinstance(data.get("video_model_data"), dict):
        row = data["video_model_data"].get(vid)
        if not isinstance(row, dict):
            return None
    elif single and vid not in data and isinstance(data.get("video_model"), (str, dict)):
        row = data
    else:
        row = data.get(vid)
        if not isinstance(row, dict):
            return None
    if row.get("disable_play") or row.get("is_private"):
        return None
    raw = row.get("video_model")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return None
    if not isinstance(raw, dict):
        return None
    if not (isinstance(raw.get("video_list"), (list, tuple)) and raw["video_list"]):
        return None
    return raw


def _v51_album(vid):
    """合集分集取流：74732 签名 + 官方三路线体（PRELOAD→PLAYER→SINGLE）。失败返回 None。"""
    vid = str(vid or "").split("@")[0].strip()
    if not vid.isdigit():
        return None
    dev = _v51_dev()
    if dev.get("reg") != 1:
        return None
    now_ms = int(time.time() * 1000)
    pairs = [
        ("aid", "8662"), ("app_name", "novelread"), ("version_code", "74732"),
        ("version_name", "7.4.7.32"), ("update_version_code", "74732"),
        ("manifest_version_code", "74732"), ("os", "android"), ("ssmix", "a"),
        ("channel", "update_64"), ("device_platform", "android"),
        ("device_type", "25053RT47C"), ("device_brand", "Redmi"),
        ("os_version", "16"), ("os_api", "36"), ("ac", "wifi"),
        ("language", "zh"), ("host_abi", "arm64-v8a"),
        ("iid", dev["iid"]), ("cdid", dev["cdid"]), ("device_id", dev["did"]),
        ("_rticket", str(now_ms)),
    ]
    pre_payload = {
        "biz_param": {
            "detail_page_version": 0, "device_level": 2, "disable_digg_stat": False,
            "disable_video_relate_book": False, "need_all_video_definition": True,
            "need_mp4_align": False, "use_os_player": False, "use_server_dns": False,
            "video_platform": 1024,
        },
        "mixed_video_id_map": {"1001": [vid]}, "dr_scene": "preload",
    }
    player_payload = {
        "biz_param": {
            "detail_page_version": 0, "device_level": 1, "disable_digg_stat": False,
            "disable_video_relate_book": False, "need_all_video_definition": True,
            "need_mp4_align": False, "use_os_player": False, "use_server_dns": False,
            "video_platform": 1024, "caller_scene": "player",
        },
        "mixed_video_id_map": {"1001": [vid]}, "dr_scene": "player",
    }
    single_payload = {
        "biz_param": {
            "detail_page_version": 0, "device_level": 3, "need_all_video_definition": True,
            "need_mp4_align": False, "use_os_player": False, "use_server_dns": False,
            "video_platform": 3, "disable_digg_stat": False, "source": 9,
            "from_video_id": "",
        },
        "video_id": vid, "content_type": 1001,
    }
    routes = (
        ("PRELOAD", "https://reading.snssdk.com/novel/player/multi_video_model/preload/v1", pre_payload, False),
        ("PLAYER", "https://api5-normal-sinfonlinea.fqnovel.com/novel/player/multi_video_model/player/v1", player_payload, False),
        ("SINGLE", "https://api5-normal-sinfonlinea.fqnovel.com/novel/player/video_model/v1/", single_payload, True),
    )
    for name, base, payload, single in routes:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        gz = gzip.compress(raw)
        try:
            url, sh = _v5_sign_playback(base, pairs, gz, now_ms, dev["pNonce"], dev["pStart"], field21=369)
            hdrs = {"User-Agent": V5_PRELOAD_UA, "Accept": "application/json",
                    "Content-Encoding": "gzip"}
            hdrs.update(sh)
            r = _v51_http().post(url, headers=hdrs, data=gz, timeout=10)
            if r.status_code != 200 or not r.content:
                continue
            j = r.json()
            if str(j.get("code", j.get("Code", -1))) != "0":
                continue
            model = _album_child_model(j.get("data") or {}, vid, single)
            if model:
                try:
                    _play_log("album v5 %s ok %s (%d bytes, %d tiers)"
                              % (vid, name, len(r.content), len(model.get("video_list") or [])))
                except Exception:
                    pass
                return model
        except Exception:
            continue
    return None

# ===== 官方 App 动态策略 + 多节点竞速（对齐 hongguo-drama 10.2.9）=====
# 10.2.9 起取流由「Ed25519 签名的取源策略包」驱动：入口开关/顺序/地址/字段/
# 签名族(v5|player|none)/field21 可远程热更新；多节点竞速每轮实时读取生效策略，
# 在 3 个候选(路线×边缘节点)间错峰抢答，首个有效 video_model 胜出。
_P1029_EDGE_HOSTS = (
    "api5-normal-sinfonlineb.fqnovel.com",
    "api5-normal-sinfonlinea.fqnovel.com",
    "api5-normal-sinfonlinec.fqnovel.com",
    "api5-normal-hl.fqnovel.com",
    "api5-normal-lf.fqnovel.com",
    "api5-normal-lq.fqnovel.com",
    "api5-normal.fqnovel.com",
    "api3-normal-hl.fqnovel.com",
    "api3-normal-lq.fqnovel.com",
    "api3-normal-lf.fqnovel.com",
    "api3-normal-sinfonlinea.fqnovel.com",
    "api3-normal.fqnovel.com",
    "api-hl.fqnovel.com",
)
_P1029_PRELOAD_HOSTS = (
    "reading.snssdk.com",
    "api5-normal-sinfonlineb.fqnovel.com",
    "api5-normal-hl.fqnovel.com",
    "api5-normal-lf.fqnovel.com",
    "api5-normal-lq.fqnovel.com",
)
_P1029_ROUTE_IDS = ("video_tab", "preload_current", "player_b", "player_a", "model_0", "model_1", "legacy")
_P1029_AUTH_MODES = ("v5", "player", "none")
_P1029_SAFE_SUFFIXES = ("fqnovel.com", "snssdk.com")
_P1029_PROTECTED_QUERY = ("iid", "cdid", "device_id", "ts", "_rticket")
_P1029_ROUTE_DEFAULTS = (
    {"id": "video_tab", "order": 5, "auth": "player"},
    {"id": "preload_current", "order": 10, "auth": "v5"},
    {"id": "player_b", "order": 30, "auth": "v5"},
    {"id": "player_a", "order": 40, "auth": "v5"},
    {"id": "model_0", "order": 50, "auth": "v5"},
    {"id": "model_1", "order": 60, "auth": "v5"},
    {"id": "legacy", "order": 70, "auth": "player"},
)
_P1029_DEFAULT_URLS = {
    "video_tab": "https://api5-normal-sinfonlineb.fqnovel.com/reading/bookapi/video_tab/multi_video_model/v1/",
    "preload_current": "https://reading.snssdk.com/novel/player/multi_video_model/preload/v1",
    "player_b": "https://api5-normal-sinfonlineb.fqnovel.com/novel/player/multi_video_model/player/v1",
    "player_a": "https://api5-normal-sinfonlinea.fqnovel.com/novel/player/multi_video_model/player/v1",
    "model_0": "https://api5-normal-sinfonlinea.fqnovel.com/novel/player/video_model/v1/",
    "model_1": "https://api5-normal-sinfonlinec.fqnovel.com/novel/player/video_model/v1/",
    "legacy": "https://api5-normal-sinfonlineb.fqnovel.com/novel/player/multi_video_model/v1/",
}
_P1029_PACK_KEYS = {
    "primary-2026-11": "MCowBQYDK2VwAyEAjuRI96E/T54X9FP806UEfoS1cwnWPsvPAnePBFSWA6M=",
    "standby-2026-11": "MCowBQYDK2VwAyEA+WpDTdstYLrCl9EdDwtSV1PrwojElbPnOZk1LoXwnEU=",
}
_P1029_PACK_MIRRORS = (
    "https://raw.githubusercontent.com/jackotom/hongguo-drama/main/source-packs/hongguo-playback.pack.json",
    "https://cdn.jsdelivr.net/gh/jackotom/hongguo-drama@main/source-packs/hongguo-playback.pack.json",
    "https://fastly.jsdelivr.net/gh/jackotom/hongguo-drama@main/source-packs/hongguo-playback.pack.json",
)
_P1029_BUILTIN_PACK = {"format": 2, "keyId": "primary-2026-11", "payload": "eyJmb3JtYXQiOjIsImlkIjoiaG9uZ2d1by1wbGF5YmFjayIsImlzc3VlZEF0IjoiMjAyNi0xMS0yNVQwMjozMDowMC4wMDBaIiwia2V5SWQiOiJwcmltYXJ5LTIwMjYtMTEiLCJwb2xpY3kiOnsicm91dGVzIjpbeyJhdXRoIjoidjUiLCJib2R5Ijp7ImJpel9wYXJhbS5kZXZpY2VfbGV2ZWwiOjIsImJpel9wYXJhbS52aWRlb19wbGF0Zm9ybSI6MTAyNH0sImVuYWJsZWQiOnRydWUsImlkIjoicHJlbG9hZF9jdXJyZW50Iiwib3JkZXIiOjEwLCJ1cmwiOiJodHRwczovL3JlYWRpbmcuc25zc2RrLmNvbS9ub3ZlbC9wbGF5ZXIvbXVsdGlfdmlkZW9fbW9kZWwvcHJlbG9hZC92MSIsInZhbHVlcyI6eyJtYW5pZmVzdF92ZXJzaW9uX2NvZGUiOiI3NDUzMiIsInVwZGF0ZV92ZXJzaW9uX2NvZGUiOiI3NDUzMiIsInZlcnNpb25fY29kZSI6Ijc0NTMyIiwidmVyc2lvbl9uYW1lIjoiNy40LjUuMzIifX0seyJhdXRoIjoidjUiLCJlbmFibGVkIjp0cnVlLCJpZCI6InZpZGVvX3RhYiIsIm9yZGVyIjoyMCwidXJsIjoiaHR0cHM6Ly9hcGk1LW5vcm1hbC1zaW5mb25saW5lYi5mcW5vdmVsLmNvbS9yZWFkaW5nL2Jvb2thcGkvdmlkZW9fdGFiL211bHRpX3ZpZGVvX21vZGVsL3YxLyIsInZhbHVlcyI6eyJ1cGRhdGVfdmVyc2lvbl9jb2RlIjoiNzQzMzIiLCJ2ZXJzaW9uX2NvZGUiOiI3NDMzMiIsInZlcnNpb25fbmFtZSI6IjcuNC4zLjMyIn19LHsiYXV0aCI6InY1IiwiZW5hYmxlZCI6dHJ1ZSwiaWQiOiJwbGF5ZXJfYiIsIm9yZGVyIjozMCwidXJsIjoiaHR0cHM6Ly9hcGk1LW5vcm1hbC1zaW5mb25saW5lYi5mcW5vdmVsLmNvbS9ub3ZlbC9wbGF5ZXIvbXVsdGlfdmlkZW9fbW9kZWwvcGxheWVyL3YxIiwidmFsdWVzIjp7InVwZGF0ZV92ZXJzaW9uX2NvZGUiOiI3NDMzMiIsInZlcnNpb25fY29kZSI6Ijc0MzMyIiwidmVyc2lvbl9uYW1lIjoiNy40LjMuMzIifX0seyJhdXRoIjoidjUiLCJlbmFibGVkIjp0cnVlLCJpZCI6InBsYXllcl9hIiwib3JkZXIiOjQwLCJ1cmwiOiJodHRwczovL2FwaTUtbm9ybWFsLXNpbmZvbmxpbmVhLmZxbm92ZWwuY29tL25vdmVsL3BsYXllci9tdWx0aV92aWRlb19tb2RlbC9wbGF5ZXIvdjEifSx7ImF1dGgiOiJ2NSIsImVuYWJsZWQiOnRydWUsImlkIjoibW9kZWxfMCIsIm9yZGVyIjo1MCwidXJsIjoiaHR0cHM6Ly9hcGk1LW5vcm1hbC1zaW5mb25saW5lYS5mcW5vdmVsLmNvbS9ub3ZlbC9wbGF5ZXIvdmlkZW9fbW9kZWwvdjEvIn0seyJhdXRoIjoidjUiLCJlbmFibGVkIjp0cnVlLCJpZCI6Im1vZGVsXzEiLCJvcmRlciI6NjAsInVybCI6Imh0dHBzOi8vYXBpNS1ub3JtYWwtc2luZm9ubGluZWMuZnFub3ZlbC5jb20vbm92ZWwvcGxheWVyL3ZpZGVvX21vZGVsL3YxLyJ9LHsiYXV0aCI6InBsYXllciIsImVuYWJsZWQiOnRydWUsImlkIjoibGVnYWN5Iiwib3JkZXIiOjcwLCJ1cmwiOiJodHRwczovL2FwaTUtbm9ybWFsLXNpbmZvbmxpbmViLmZxbm92ZWwuY29tL25vdmVsL3BsYXllci9tdWx0aV92aWRlb19tb2RlbC92MS8ifV19LCJyZXZpc2lvbiI6MX0=", "signature": "ELFXMMMVOGIgZbBg8WQn4q9mpPTW3o8yL9rSdicnIvfdBBZdVFNUwREoTivGA1IBjk1u7XzN4U2N8fDcANR0DA=="}
_P1029_CHECK_GAP = 6 * 3600.0
_P1029_PACK_MAX = 256 * 1024
_P1029_STATE = {"ready": False, "policy": {"revision": 0, "routes": []}, "source": "none",
                "last_check": 0.0, "suppress": 0, "mtime": 0.0}
_P1029_LOCK = threading.RLock()
_P1029_RACE = {"revision": -1, "route_cooldown": {}, "cache": {}, "winner": "", "winner_hits": 0,
               "hosts": {}, "last_host": ""}
_P1029_REFRESHING = [False]


def _p1029_log(line):
    for _fn in ("_hgv5_log", "_play_log"):
        _f = globals().get(_fn)
        if callable(_f):
            try:
                _f(line)
                return
            except Exception:
                pass


def _p1029_base_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def _p1029_cache_path():
    return os.path.join(_p1029_base_dir(), "hongguo_source_pack.json")


def _p1029_parse_iso(text):
    try:
        import datetime
        s = str(text or "").strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def _p1029_ed25519_verify(pub_b64, msg, sig):
    """纯 Python Ed25519 验签（RFC 8032），不依赖 cryptography/nacl。"""
    try:
        raw_pub = base64.b64decode(pub_b64)
        if len(raw_pub) < 32 or len(sig) != 64:
            return False
        pub = raw_pub[-32:]
        p = 2 ** 255 - 19
        order = 2 ** 252 + 27742317777372353535851937790883648493
        d_const = (-121665 * pow(121666, p - 2, p)) % p

        def _add(P, Q):
            X1, Y1, Z1, T1 = P
            X2, Y2, Z2, T2 = Q
            a = ((Y1 - X1) * (Y2 - X2)) % p
            b = ((Y1 + X1) * (Y2 + X2)) % p
            c = (2 * T1 * T2 * d_const) % p
            dd = (2 * Z1 * Z2) % p
            e = (b - a) % p
            f = (dd - c) % p
            g = (dd + c) % p
            h = (b + a) % p
            return ((e * f) % p, (g * h) % p, (f * g) % p, (e * h) % p)

        def _mul(P, n):
            Q = (0, 1, 1, 0)
            while n > 0:
                if n & 1:
                    Q = _add(Q, P)
                P = _add(P, P)
                n >>= 1
            return Q

        def _decode(s):
            if len(s) != 32:
                return None
            y = int.from_bytes(s, "little") & ((1 << 255) - 1)
            if y >= p:
                return None
            sign = s[31] >> 7
            y2 = (y * y) % p
            u = (y2 - 1) % p
            v = (d_const * y2 + 1) % p
            x = (u * pow(v, 3, p) * pow((u * pow(v, 7, p)) % p, (p - 5) // 8, p)) % p
            if (v * x * x - u) % p != 0:
                x = (x * pow(2, (p - 1) // 4, p)) % p
            if (v * x * x - u) % p != 0:
                return None
            if x == 0 and sign:
                return None
            if (x & 1) != sign:
                x = p - x
            return (x, y, 1, (x * y) % p)

        R = _decode(sig[:32])
        A = _decode(pub)
        if R is None or A is None:
            return False
        S = int.from_bytes(sig[32:], "little")
        if S >= order:
            return False
        h = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % order
        B = _decode(bytes.fromhex("5866666666666666666666666666666666666666666666666666666666666666"))
        if B is None:
            return False
        lhs = _mul(B, S)
        rhs = _add(R, _mul(A, h))
        return ((lhs[0] * rhs[2] - rhs[0] * lhs[2]) % p == 0
                and (lhs[1] * rhs[2] - rhs[1] * lhs[2]) % p == 0)
    except Exception:
        return False


def _p1029_canonical(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _p1029_safe_url(value):
    u = urlparse(str(value or ""))
    if u.scheme != "https" or u.username or u.password or u.query or u.fragment:
        raise ValueError("动态取源地址不合法")
    try:
        port = u.port
    except Exception:
        port = 1
    if port not in (None, 443):
        raise ValueError("动态取源地址端口不合法")
    host = (u.hostname or "").lower()
    if not any(host == s or host.endswith("." + s) for s in _P1029_SAFE_SUFFIXES):
        raise ValueError("动态取源地址不是受支持的红果官方 HTTPS 域名")
    return "https://" + host + (u.path or "/")


def _p1029_safe_map(value, label, is_query):
    if value is None:
        return {}
    if not isinstance(value, dict) or isinstance(value, (list, tuple)):
        raise ValueError("%s必须为对象" % label)
    if len(value) > 40:
        raise ValueError("%s字段过多" % label)
    out = {}
    for key, raw in value.items():
        if not isinstance(key, str) or not re.match(r"^[A-Za-z0-9_.-]{1,80}$", key):
            raise ValueError("%s字段名无效" % label)
        if any(part in ("__proto__", "prototype", "constructor") for part in key.split(".")):
            raise ValueError("%s字段名无效" % label)
        if is_query and key in _P1029_PROTECTED_QUERY:
            raise ValueError("不允许动态覆盖身份或时间字段 %s" % key)
        if not isinstance(raw, (str, int, float, bool)):
            raise ValueError("%s字段值类型无效" % label)
        if isinstance(raw, str):
            if len(raw) > 256 or ("\r" in raw) or ("\n" in raw) or ("\x00" in raw):
                raise ValueError("%s字段值无效" % label)
        if is_query:
            if isinstance(raw, bool):
                out[key] = "true" if raw else "false"
            elif isinstance(raw, float) and raw.is_integer():
                out[key] = str(int(raw))
            else:
                out[key] = str(raw)
        else:
            out[key] = raw
    return out


def _p1029_normalize_policy(data):
    if not isinstance(data, dict):
        raise ValueError("动态取源策略格式无效")
    rev = data.get("revision")
    if isinstance(rev, bool):
        raise ValueError("动态取源策略版本无效")
    try:
        rev = int(rev)
    except Exception:
        raise ValueError("动态取源策略版本无效")
    if rev < 1 or rev > 1000000000:
        raise ValueError("动态取源策略版本无效")
    routes = data.get("routes")
    if routes is None:
        routes = []
    if not isinstance(routes, (list, tuple)) or len(routes) > len(_P1029_ROUTE_IDS):
        raise ValueError("动态取源入口数量过多")
    seen = set()
    normalized = []
    for route in routes:
        if not isinstance(route, dict) or route.get("id") not in _P1029_ROUTE_IDS:
            raise ValueError("动态取源入口不支持")
        rid = route.get("id")
        if rid in seen:
            raise ValueError("动态取源入口重复")
        seen.add(rid)
        order = route.get("order", 100)
        if isinstance(order, bool):
            raise ValueError("动态取源入口顺序无效")
        try:
            order = int(order)
        except Exception:
            raise ValueError("动态取源入口顺序无效")
        if order < 0 or order > 1000:
            raise ValueError("动态取源入口顺序无效")
        auth = str(route.get("auth") or "v5")
        if auth not in _P1029_AUTH_MODES:
            raise ValueError("动态取源签名方式不支持")
        item = {"id": rid, "enabled": route.get("enabled", True) is not False,
                "order": order, "auth": auth}
        if route.get("url"):
            item["url"] = _p1029_safe_url(route.get("url"))
        if route.get("values") is not None:
            item["values"] = _p1029_safe_map(route.get("values"), "查询字段", True)
        if route.get("body") is not None:
            item["body"] = _p1029_safe_map(route.get("body"), "请求正文字段", False)
        if route.get("headers") is not None:
            raw_headers = _p1029_safe_map(route.get("headers"), "请求头", False)
            headers = {}
            for key, val in raw_headers.items():
                low = key.lower()
                if low not in ("user-agent", "accept"):
                    raise ValueError("不允许动态修改请求头 %s" % key)
                headers[low] = str(val)
            item["headers"] = headers
        if route.get("field21") is not None:
            try:
                f21 = int(route.get("field21"))
            except Exception:
                f21 = 0
            item["field21"] = max(0, min(1000000, f21))
        normalized.append(item)
    return {"revision": rev, "routes": normalized}


def _p1029_validate_pack(envelope):
    if not isinstance(envelope, dict) or envelope.get("format") != 2:
        raise ValueError("取源更新包格式无效")
    key_id = envelope.get("keyId")
    if not isinstance(key_id, str) or key_id not in _P1029_PACK_KEYS:
        raise ValueError("取源更新包使用了未知签名密钥")
    payload_b64 = envelope.get("payload")
    sig_b64 = envelope.get("signature")
    if not isinstance(payload_b64, str) or not isinstance(sig_b64, str) or not payload_b64 or not sig_b64:
        raise ValueError("取源更新包缺少签名")
    if len(payload_b64) > _P1029_PACK_MAX * 2 or len(sig_b64) > 256:
        raise ValueError("取源更新包过大")
    raw = base64.b64decode(payload_b64)
    if not raw or len(raw) > _P1029_PACK_MAX:
        raise ValueError("取源更新包过大")
    sig = base64.b64decode(sig_b64)
    if not _p1029_ed25519_verify(_P1029_PACK_KEYS[key_id], raw, sig):
        raise ValueError("取源更新包签名校验失败")
    try:
        text = raw.decode("utf-8")
        payload = json.loads(text)
    except Exception:
        raise ValueError("取源更新包内容不是有效 JSON")
    if _p1029_canonical(payload) != text:
        raise ValueError("取源更新包不是规范 JSON")
    if payload.get("keyId") != key_id:
        raise ValueError("取源更新包签名密钥标识不一致")
    if payload.get("format") != 2 or payload.get("id") != "hongguo-playback":
        raise ValueError("取源更新包类型无效")
    revision = payload.get("revision")
    if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1 or revision > 1000000000:
        raise ValueError("取源更新包版本无效")
    issued = _p1029_parse_iso(payload.get("issuedAt"))
    if issued is None:
        raise ValueError("取源更新包发布时间无效")
    expires = None
    if payload.get("expiresAt") is not None:
        expires = _p1029_parse_iso(payload.get("expiresAt"))
        if expires is None or expires <= time.time():
            raise ValueError("取源更新包已过期")
    policy = _p1029_normalize_policy({"revision": revision,
                                      "routes": (payload.get("policy") or {}).get("routes")})
    return {"revision": revision, "policy": policy, "keyId": key_id}


def _p1029_write_cache(envelope):
    try:
        path = _p1029_cache_path()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"activeEnvelope": envelope, "lastCheckAt": _P1029_STATE.get("last_check", 0) * 1000,
                       "suppressAutoThroughRevision": _P1029_STATE.get("suppress", 0)}, f)
        os.replace(tmp, path)
        try:
            _P1029_STATE["mtime"] = os.path.getmtime(path)
        except Exception:
            pass
    except Exception:
        pass


def _p1029_refresh_worker():
    try:
        sess = requests.Session()
        sess.trust_env = False
        sess.verify = False
        current_rev = _P1029_STATE["policy"]["revision"]
        for url in _P1029_PACK_MIRRORS:
            try:
                r = sess.get(url, headers={"Accept": "application/json", "Accept-Encoding": "identity",
                                           "User-Agent": "hongguo-drama-source-pack/2"},
                             timeout=4)
                if r.status_code != 200 or not r.content or len(r.content) > _P1029_PACK_MAX:
                    continue
                env = json.loads(r.content.decode("utf-8"))
                parsed = _p1029_validate_pack(env)
                with _P1029_LOCK:
                    if parsed["revision"] > current_rev and parsed["revision"] > _P1029_STATE["suppress"]:
                        _P1029_STATE["policy"] = parsed["policy"]
                        _P1029_STATE["source"] = "remote"
                        _P1029_STATE["last_check"] = time.time()
                        _p1029_write_cache(env)
                        _p1029_log("source-pack updated rev=%d (remote)" % parsed["revision"])
                    else:
                        _P1029_STATE["last_check"] = time.time()
                return
            except Exception:
                continue
        with _P1029_LOCK:
            _P1029_STATE["last_check"] = time.time()
    finally:
        _P1029_REFRESHING[0] = False


def _p1029_maybe_refresh():
    if _P1029_REFRESHING[0]:
        return
    if time.time() - float(_P1029_STATE.get("last_check") or 0) < _P1029_CHECK_GAP:
        return
    if os.environ.get("HG_SOURCE_PACK_OFFLINE"):
        return
    _P1029_REFRESHING[0] = True
    try:
        threading.Thread(target=_p1029_refresh_worker, daemon=True, name="hg-source-pack").start()
    except Exception:
        _P1029_REFRESHING[0] = False


def _p1029_reload_cache():
    """策略文件被外部更新（热更新）时实时重读；返回新策略或 None。"""
    path = _p1029_cache_path()
    try:
        mtime = os.path.getmtime(path)
    except Exception:
        return None
    if mtime == _P1029_STATE.get("mtime"):
        return None
    _P1029_STATE["mtime"] = mtime
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        env = saved.get("activeEnvelope") if isinstance(saved, dict) else None
        if not env:
            return None
        parsed = _p1029_validate_pack(env)
        if parsed["revision"] > _P1029_STATE["policy"]["revision"] and parsed["revision"] > _P1029_STATE["suppress"]:
            return parsed
    except Exception:
        return None
    return None


def _p1029_ensure_policy():
    with _P1029_LOCK:
        if not _P1029_STATE.get("ready"):
            builtin = None
            cached = None
            try:
                builtin = _p1029_validate_pack(_P1029_BUILTIN_PACK)
            except Exception as exc:
                _p1029_log("source-pack builtin invalid: %s" % str(exc)[:60])
            path = _p1029_cache_path()
            try:
                if os.path.exists(path):
                    with open(path, encoding="utf-8") as f:
                        saved = json.load(f)
                    if isinstance(saved, dict):
                        _P1029_STATE["last_check"] = float(saved.get("lastCheckAt") or 0) / 1000.0
                        _P1029_STATE["suppress"] = int(saved.get("suppressAutoThroughRevision") or 0)
                        if saved.get("activeEnvelope"):
                            cached = _p1029_validate_pack(saved["activeEnvelope"])
                    try:
                        _P1029_STATE["mtime"] = os.path.getmtime(path)
                    except Exception:
                        pass
            except Exception:
                cached = None
            active = builtin
            if cached and (not builtin or cached["revision"] > builtin["revision"]):
                active = cached
            if active:
                _P1029_STATE["policy"] = active["policy"]
                _P1029_STATE["source"] = "embedded" if active is builtin else "saved"
            elif builtin is None and _p1029_raw_builtin_policy():
                _P1029_STATE["policy"] = _p1029_raw_builtin_policy()
            _P1029_STATE["ready"] = True
            _p1029_maybe_refresh()
            return _P1029_STATE["policy"]
        # 已在运行：检查本地策略文件是否被热替换
        newp = _p1029_reload_cache()
        if newp:
            _P1029_STATE["policy"] = newp["policy"]
            _P1029_STATE["source"] = "hot"
            _p1029_log("source-pack hot reload rev=%d" % newp["revision"])
        _p1029_maybe_refresh()
        return _P1029_STATE["policy"]


def _p1029_raw_builtin_policy():
    """极端兜底：内置包验签库异常时，退化为内置包明文策略（仍不信任任何外部输入）。"""
    try:
        raw = base64.b64decode(_P1029_BUILTIN_PACK.get("payload") or "")
        obj = json.loads(raw.decode("utf-8"))
        return _p1029_normalize_policy({"revision": obj.get("revision"),
                                        "routes": (obj.get("policy") or {}).get("routes")})
    except Exception:
        return None


def _p1029_effective_routes():
    """按实时生效策略合并默认入口：enabled/order/url/values/body/headers/field21。"""
    pol = _p1029_ensure_policy()
    overrides = {r["id"]: r for r in (pol.get("routes") or [])}
    merged = []
    for default in _P1029_ROUTE_DEFAULTS:
        rid = default["id"]
        item = dict(default)
        ov = overrides.get(rid)
        if ov is not None:
            if ov.get("enabled") is False:
                continue
            for key in ("order", "auth", "url", "values", "body", "headers", "field21"):
                if key in ov:
                    item[key] = ov[key]
        merged.append(item)
    merged.sort(key=lambda r: int(r.get("order", 100)))
    seen = set()
    out = []
    for item in merged:
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        out.append(item)
    return out, int(pol.get("revision") or 0)


def _p1029_sync_revision(revision):
    with _P1029_LOCK:
        if _P1029_RACE.get("revision") == revision:
            return
        _P1029_RACE["revision"] = revision
        _P1029_RACE["route_cooldown"] = {}
        _P1029_RACE["cache"] = {}
        _P1029_RACE["winner"] = ""
        _P1029_RACE["winner_hits"] = 0


def _p1029_host_order(kind):
    pool = list(_P1029_PRELOAD_HOSTS if kind in ("preload_current", "preload") else _P1029_EDGE_HOSTS)
    stats = _P1029_RACE["hosts"]
    now = time.time()
    healthy = []
    cooling = []
    for host in pool:
        st = stats.get(host) or {"ok": 0, "fails": 0, "consec": 0, "ewma": 0.0, "cool": 0.0}
        if st["cool"] > now:
            cooling.append((host, st))
        else:
            healthy.append((host, st))
    last = _P1029_RACE.get("last_host") or ""
    healthy.sort(key=lambda it: (0 if it[0] == last else 1,
                                 it[1]["ewma"] if it[1]["ewma"] else 1e18,
                                 pool.index(it[0])))
    cooling.sort(key=lambda it: it[1]["cool"])
    return [h for h, _ in healthy] + [h for h, _ in cooling]


def _p1029_plan(routes, prefer_batch=False):
    kinds = [r["id"] for r in routes]
    route_by_id = {r["id"]: r for r in routes}
    now = time.time()
    cooldown = _P1029_RACE["route_cooldown"]
    winner = _P1029_RACE.get("winner") or ""
    base = ([winner] + [k for k in kinds if k != winner]) if winner in kinds else list(kinds)
    healthy = [k for k in base if cooldown.get(k, 0.0) <= now]
    cooling = [k for k in base if cooldown.get(k, 0.0) > now]
    plan = []
    used_pairs = set()
    used_hosts = set()

    def _push(kind):
        route = route_by_id.get(kind) or {}
        policy_host = ""
        if route.get("url"):
            try:
                policy_host = (urlparse(route["url"]).hostname or "").lower()
            except Exception:
                policy_host = ""
        base_hosts = _p1029_host_order(kind)
        hosts = ([policy_host] + [h for h in base_hosts if h != policy_host]) if policy_host else base_hosts
        chosen = None
        for h in hosts:
            if h not in used_hosts and ("%s:%s" % (kind, h)) not in used_pairs:
                chosen = h
                break
        if not chosen:
            for h in hosts:
                if ("%s:%s" % (kind, h)) not in used_pairs:
                    chosen = h
                    break
        if not chosen:
            chosen = hosts[0] if hosts else None
        if not chosen or ("%s:%s" % (kind, chosen)) in used_pairs:
            return False
        used_hosts.add(chosen)
        used_pairs.add("%s:%s" % (kind, chosen))
        plan.append((kind, chosen))
        return True

    for kind in healthy:
        if len(plan) >= 3:
            break
        _push(kind)
    if healthy:
        guard = 0
        while len(plan) < 3 and guard < 6:
            kind = healthy[guard % len(healthy)]
            guard += 1
            if not _push(kind):
                break
    for kind in cooling:
        if len(plan) >= 3:
            break
        _push(kind)
    return plan


def _p1029_apply_body(base, extra):
    out = json.loads(json.dumps(base))
    for path, val in (extra or {}).items():
        parts = str(path).split(".")
        tgt = out
        for part in parts[:-1]:
            if not isinstance(tgt.get(part), dict):
                tgt[part] = {}
            tgt = tgt[part]
        tgt[parts[-1]] = val
    return out


def _p1029_encode_query(pairs):
    def _enc(v):
        return urllib.parse.quote(str(v if v is not None else ""), safe="-_.~*")
    return "&".join("%s=%s" % (_enc(k), _enc(v)) for k, v in pairs)


def _p1029_ua(ver):
    return ("com.phoenix.read/%s (Linux; U; Android 16; zh_CN; 25053RT47C; "
            "Build/BP2A.250605.031.A3; Cronet/TTNetVersion:04657795 2026-01-23 "
            "QuicVersion:c67e9834 2025-09-08)" % ver)


def _p1029_player_ladon(ts, license_id, aid, rand4):
    fn = globals().get("_dm_ladon_encrypt") or globals().get("_ladon_encrypt")
    if not callable(fn):
        raise RuntimeError("ladon signer missing")
    return fn(ts, license_id, aid, rand4)


def _p1029_player_argus(query, stub, ts, aid, license_id, device_id, rand_field):
    fn = globals().get("_dm_argus_sign")
    if callable(fn):
        return fn(query, stub, ts, aid, license_id, device_id, "", rand_field)
    fn = globals().get("_argus_sign")
    if callable(fn):
        return fn(query, stub, ts, aid, device_id, "", rand_field)
    raise RuntimeError("argus signer missing")


def _p1029_base_request(kind, dev, vid, ct, route):
    """复刻 hongguo-drama 10.2.9 buildRaceRequest：返回 (values, body_dict或None, method, ua)。"""
    did, iid, cdid = str(dev.get("did") or ""), str(dev.get("iid") or ""), str(dev.get("cdid") or "")
    if kind == "preload_current":
        values = {"aid": "8662", "app_name": "novelread", "version_code": "74532",
                  "version_name": "7.4.5.32", "update_version_code": "74532",
                  "manifest_version_code": "74532", "os": "android", "ssmix": "a",
                  "channel": "update_64", "device_platform": "android",
                  "device_type": "25053RT47C", "device_brand": "Redmi", "os_version": "16",
                  "os_api": "36", "ac": "wifi", "language": "zh", "host_abi": "arm64-v8a",
                  "iid": iid, "cdid": cdid, "device_id": did}
        body = {"biz_param": {"detail_page_version": 0, "device_level": 2, "disable_digg_stat": False,
                              "disable_video_relate_book": False, "need_all_video_definition": True,
                              "need_mp4_align": False, "use_os_player": False,
                              "use_server_dns": False, "video_platform": 1024},
                "mixed_video_id_map": {ct: [vid]}, "dr_scene": "preload"}
        return values, body, "POST", _p1029_ua("74532")
    if kind == "video_tab":
        values = {"aid": "8662", "app_name": "novelread", "version_code": "74332",
                  "version_name": "7.4.3.32", "manifest_version_code": "74332",
                  "channel": "vivo_8662_64",
                  "device_platform": "android", "device_type": "PGT-AN10", "os_version": "12",
                  "update_version_code": "74332", "iid": iid, "cdid": cdid, "device_id": did,
                  "video_id": str(vid), "video_id_type": "0", "device_level": "1",
                  "need_all_video_definition": "1", "need_mp4_align": "0", "use_os_player": "0",
                  "video_platform": "1024", "source": "0", "from_video_id": ""}
        return values, None, "GET", _p1029_ua("74332")
    if kind in ("model_0", "model_1"):
        values = {"aid": "8662", "app_name": "novelread", "version_code": "74332",
                  "version_name": "7.4.3.32", "manifest_version_code": "74332",
                  "channel": "vivo_8662_64",
                  "device_platform": "android", "device_type": "PGT-AN10", "os_version": "12",
                  "update_version_code": "74332", "iid": iid, "cdid": cdid, "device_id": did}
        try:
            ct_num = int(ct)
        except Exception:
            ct_num = 1004
        body = {"biz_param": {"detail_page_version": 0, "device_level": 3, "disable_digg_stat": False,
                              "from_video_id": "", "need_all_video_definition": True,
                              "need_mp4_align": False, "source": 9, "use_os_player": False,
                              "use_server_dns": False, "video_platform": 3},
                "content_type": ct_num, "video_id": str(vid)}
        return values, body, "POST", _p1029_ua("74332")
    if kind == "legacy":
        values = {"ac": "wifi", "channel": "update_64", "aid": "8662", "app_name": "novelread",
                  "version_code": "74332", "version_name": "7.4.3.32", "device_platform": "android",
                  "os": "android", "ssmix": "a", "device_type": "25053RT47C",
                  "device_brand": "Redmi", "language": "zh", "os_api": "36", "os_version": "16",
                  "manifest_version_code": "74332", "resolution": "1280*2772", "dpi": "520",
                  "update_version_code": "74332", "host_abi": "arm64-v8a",
                  "dragon_device_type": "phone", "pv_player": "74332", "compliance_status": "0",
                  "need_personal_recommend": "1", "player_so_load": "1",
                  "is_android_pad_screen": "0", "iid": iid, "cdid": cdid, "device_id": did}
        body = {"biz_param": {"detail_page_version": 0, "device_level": 1, "disable_digg_stat": False,
                              "disable_video_relate_book": False, "need_all_video_definition": True,
                              "need_mp4_align": False, "use_os_player": False,
                              "use_server_dns": False, "video_platform": 1024},
                "mixed_video_id_map": {ct: [vid]}, "dr_scene": "player"}
        return values, body, "POST", _p1029_ua("74332")
    # player_b / player_a 及其它归一员
    values = {"aid": "8662", "app_name": "novelread", "version_code": "74332",
              "version_name": "7.4.3.32", "manifest_version_code": "74332",
                  "channel": "vivo_8662_64",
              "device_platform": "android", "device_type": "PGT-AN10", "os_version": "12",
              "update_version_code": "74332", "iid": iid, "cdid": cdid, "device_id": did}
    body = {"biz_param": {"detail_page_version": 0, "device_level": 1, "disable_digg_stat": False,
                          "disable_video_relate_book": False, "need_all_video_definition": True,
                          "need_mp4_align": False, "use_os_player": False,
                          "use_server_dns": False, "video_platform": 1024},
            "mixed_video_id_map": {ct: [vid]}, "dr_scene": "player"}
    return values, body, "POST", _p1029_ua("74332")


def _p1029_make_request(kind, host, dev, vid, ct, route, revision):
    values, body, method, default_ua = _p1029_base_request(kind, dev, vid, ct, route)
    overlay = route.get("values") or {}
    for k, v in overlay.items():
        values[str(k)] = str(v)
    if body is not None:
        body = _p1029_apply_body(body, route.get("body"))
        try:
            raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            body_bytes = gzip.compress(raw)
        except Exception:
            raise
    else:
        body_bytes = None
    auth = str(route.get("auth") or "v5")
    if kind == "video_tab" and int(revision or 0) <= 1 and auth == "v5":
        auth = "player"
    default_url = route.get("url") or _P1029_DEFAULT_URLS.get(kind)
    if not default_url:
        raise ValueError("no url for route %s" % kind)
    u = urlparse(default_url)
    base_url = "https://" + str(host) + (u.path or "/")
    rh = route.get("headers") or {}
    ua = str(rh.get("user-agent") or default_ua)
    now_ms = int(time.time() * 1000)
    if auth == "v5":
        if "/?" in base_url or "?" in base_url:
            base_url = base_url.split("?", 1)[0]
        pairs = list(values.items())
        pairs.append(("_rticket", str(now_ms)))
        pnonce = str(dev.get("pNonce") or "")
        pstart = int(dev.get("pStart") or now_ms)
        field21 = route.get("field21") if "field21" in route else 369
        url, signed_headers = _v5_sign_playback(base_url, pairs, body_bytes, now_ms,
                                               pnonce, pstart, field21=int(field21))
        headers = {"User-Agent": ua, "Accept": str(rh.get("accept") or "application/json")}
        headers.update(signed_headers)
        if body_bytes is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["Content-Encoding"] = "gzip"
        return {"method": method, "url": url, "headers": headers, "body": body_bytes}
    ts = now_ms // 1000
    if auth == "player":
        pairs = list(values.items()) + [("ts", str(ts)), ("_rticket", str(now_ms))]
        query = _p1029_encode_query(pairs)
        url = base_url + ("&" if "?" in base_url else "?") + query
        stub = hashlib.md5(body_bytes).hexdigest() if body_bytes else ""
        hdrs = _p1029_player_sign(query, body_bytes, stub, ts, now_ms, str(dev.get("did") or ""))
        headers = {"User-Agent": ua,
                   "Accept": str(rh.get("accept") or "application/json; charset=utf-8,application/x-protobuf"),
                   "x-ss-req-ticket": hdrs["x-ss-req-ticket"], "sdk-version": "2",
                   "x-xs-from-web": "0", "passport-sdk-version": "5051452", "x-ss-dp": "8662",
                   "x-khronos": hdrs["x-khronos"], "x-ladon": hdrs["x-ladon"], "x-argus": hdrs["x-argus"]}
        if stub:
            headers["x-ss-stub"] = hdrs.get("x-ss-stub") or stub
        if body_bytes is not None:
            headers["Content-Type"] = "application/json; charset=UTF-8"
            headers["Content-Encoding"] = "gzip"
        return {"method": method, "url": url, "headers": headers, "body": body_bytes}
    pairs = list(values.items()) + [("ts", str(ts)), ("_rticket", str(now_ms))]
    query = _p1029_encode_query(pairs)
    url = base_url + ("&" if "?" in base_url else "?") + query
    headers = {"User-Agent": ua, "Accept": str(rh.get("accept") or "application/json")}
    if body_bytes is not None:
        headers["Content-Type"] = "application/json; charset=UTF-8"
        headers["Content-Encoding"] = "gzip"
    return {"method": method, "url": url, "headers": headers, "body": body_bytes}


def _p1029_player_sign(query, body_bytes, stub, ts, now_ms, device_id):
    """等价 hongguo-drama 10.2.9 playback-signature.js signPlayer。"""
    headers = {
        "x-ss-req-ticket": str(ts * 1000),
        "x-khronos": str(ts),
        "x-ladon": _p1029_player_ladon(ts, 1611921764, 8662,
                                       bytes(random.getrandbits(8) for _ in range(4))),
        "x-argus": _p1029_player_argus(query, stub, ts, 8662, 1611921764, device_id,
                                       random.randint(1, 0x7FFFFFFF)),
    }
    if stub:
        headers["x-ss-stub"] = stub
    return headers


class _P1029Error(Exception):
    def __init__(self, code, status=0, business_code=0):
        Exception.__init__(self, code)
        self.code = code
        self.status = status
        self.business_code = business_code


def _p1029_extract(entries, vid):
    """从 data[ct]/data.video_model_data/data 里取本 vid 的 video_model，并收集同批兄弟。"""
    model = None
    siblings = {}
    row = entries.get(vid) if isinstance(entries, dict) else None
    if isinstance(row, dict):
        raw = row.get("video_model")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except Exception:
                raw = None
        if isinstance(raw, dict) and isinstance(raw.get("video_list"), (list, tuple, dict)) and raw.get("video_list"):
            model = raw
    for k, v in (entries.items() if isinstance(entries, dict) else ()):
        if str(k) == str(vid) or not isinstance(v, dict) or not str(k).isdigit():
            continue
        sv = v.get("video_model")
        if isinstance(sv, str):
            try:
                sv = json.loads(sv)
            except Exception:
                sv = None
        if isinstance(sv, dict) and isinstance(sv.get("video_list"), (list, tuple, dict)) and sv.get("video_list"):
            siblings[str(k)] = sv
    return model, siblings


def _p1029_candidate(kind, host, dev, vid, ct, route, revision):
    req = _p1029_make_request(kind, host, dev, vid, ct, route, revision)
    started = time.time()
    sess = _v51_http()
    try:
        if req["method"] == "GET":
            r = sess.get(req["url"], headers=req["headers"], timeout=6)
        else:
            r = sess.post(req["url"], headers=req["headers"], data=req["body"], timeout=6)
    except Exception as exc:
        raise _P1029Error("NETWORK", status=0)
    if r.status_code != 200:
        raise _P1029Error("HTTP_%s" % r.status_code, status=int(r.status_code))
    if not r.content:
        raise _P1029Error("EMPTY_RESPONSE", status=200)
    try:
        payload = r.json()
    except Exception:
        raise _P1029Error("INVALID_RESPONSE", status=200)
    if not isinstance(payload, dict):
        raise _P1029Error("INVALID_RESPONSE", status=200)
    try:
        code = int(payload.get("code", payload.get("Code", 0)))
    except Exception:
        code = -1
    if code != 0:
        raise _P1029Error("BUSINESS_REJECTED", status=200, business_code=code)
    data = payload.get("data")
    if not isinstance(data, dict):
        raise _P1029Error("MISSING_MODEL", status=200)
    entries = None
    for cand in (data.get(str(ct)), data.get("video_model_data"), data):
        if isinstance(cand, dict) and str(vid) in cand:
            entries = cand
            break
    if entries is None:
        if isinstance(data.get(str(vid)), dict):
            entries = data
        else:
            raise _P1029Error("MISSING_MODEL", status=200)
    model, siblings = _p1029_extract(entries, str(vid))
    if not model:
        raise _P1029Error("MISSING_MODEL", status=200)
    return {"model": model, "siblings": siblings, "elapsed": max(0.001, time.time() - started),
            "kind": kind, "host": host}


def _p1029_cache_put(ct, vid, model):
    cache = _P1029_RACE["cache"]
    if len(cache) >= 96:
        for key in list(cache.keys())[:16]:
            cache.pop(key, None)
    cache["%s|%s" % (ct, vid)] = (time.time() + 120.0, dict(model))


def _p1029_race_model(vid, ct="1004", budget=8.0):
    """多节点竞速取 video_model：实时读取签名策略包 → 3 波错峰 → 首个有效模型胜出。"""
    import queue as _queue
    vid = str(vid or "").split("@")[0].strip()
    ct = str(ct or "1004")
    if not vid.isdigit():
        raise _P1029Error("INVALID_OPTIONS")
    dev = _v51_dev()
    if dev.get("reg") != 1 or not dev.get("did"):
        raise _P1029Error("DEVICE_UNREGISTERED")
    routes, revision = _p1029_effective_routes()
    _p1029_sync_revision(revision)
    cached = _P1029_RACE["cache"].get("%s|%s" % (ct, vid))
    if cached and cached[0] > time.time():
        return dict(cached[1])
    plan = _p1029_plan(routes)
    if not plan:
        raise _P1029Error("NO_COMPATIBLE_SOURCE")
    route_by_id = {r["id"]: r for r in routes}
    q = _queue.Queue()

    def _worker(idx, kind, host):
        try:
            res = _p1029_candidate(kind, host, dev, vid, ct, route_by_id[kind], revision)
            q.put((idx, True, res))
        except Exception as exc:
            q.put((idx, False, exc))

    hedges = (0.0, 0.38, 0.95)
    t0 = time.time()
    launched = [0]
    failed = [0]
    last_err = [None]

    def _launch(i):
        kind, host = plan[i]
        threading.Thread(target=_worker, args=(i, kind, host), daemon=True,
                         name="hg-race-%d" % i).start()
        launched[0] = i + 1

    _launch(0)
    while True:
        now_t = time.time()
        wait = 0.2
        if launched[0] < len(plan):
            due = t0 + (hedges[launched[0]] if launched[0] < len(hedges)
                        else hedges[-1] + 0.4 * (launched[0] - len(hedges) + 1))
            if now_t >= due:
                _launch(launched[0])
                continue
            wait = min(due - now_t, 0.2)
        if failed[0] >= len(plan) or (now_t - t0) >= budget:
            break
        try:
            idx, ok, res = q.get(timeout=wait)
        except Exception:
            continue
        kind, host = plan[idx]
        if ok:
            stats = _P1029_RACE["hosts"].setdefault(
                res["host"], {"ok": 0, "fails": 0, "consec": 0, "ewma": 0.0, "cool": 0.0})
            stats["ok"] += 1
            stats["consec"] = 0
            stats["cool"] = 0.0
            stats["ewma"] = (stats["ewma"] * 0.65 + res["elapsed"] * 0.35) if stats["ewma"] else res["elapsed"]
            _P1029_RACE["last_host"] = res["host"]
            _P1029_RACE["route_cooldown"].pop(res["kind"], None)
            if _P1029_RACE.get("winner") == res["kind"]:
                _P1029_RACE["winner_hits"] = int(_P1029_RACE.get("winner_hits") or 0) + 1
            else:
                _P1029_RACE["winner"] = res["kind"]
                _P1029_RACE["winner_hits"] = 1
            _p1029_cache_put(ct, vid, res["model"])
            for svid, smodel in (res.get("siblings") or {}).items():
                _p1029_cache_put(ct, svid, smodel)
            _p1029_log("race %s ct=%s ok %s@%s %d tiers %.2fs rev=%d"
                       % (vid, ct, res["kind"], res["host"].split(".")[0],
                          len(res["model"].get("video_list") or []), res["elapsed"], revision))
            return res["model"]
        failed[0] += 1
        last_err[0] = res
        code = getattr(res, "code", "")
        income = getattr(res, "business_code", 0)
        status = int(getattr(res, "status", 0) or 0)
        if code in ("EMPTY_RESPONSE", "MISSING_MODEL", "BUSINESS_REJECTED", "INVALID_RESPONSE"):
            _P1029_RACE["route_cooldown"][kind] = time.time() + 600.0
        host_level = (code in ("NETWORK",) or status >= 500 or status == 408 or
                      (code == "EMPTY_RESPONSE" and kind == "video_tab"))
        if host_level:
            st = _P1029_RACE["hosts"].setdefault(
                host, {"ok": 0, "fails": 0, "consec": 0, "ewma": 0.0, "cool": 0.0})
            st["fails"] += 1
            st["consec"] += 1
            backoff = min(60.0, 15.0 * (2 ** min(3, max(0, st["consec"] - 1))))
            st["cool"] = time.time() + backoff
            if _P1029_RACE.get("last_host") == host:
                _P1029_RACE["last_host"] = ""
        if launched[0] < len(plan):
            _launch(launched[0])
    if isinstance(last_err[0], Exception):
        raise last_err[0]
    raise _P1029Error("EMPTY_RESPONSE", status=200)


def _p1029_reset():
    with _P1029_LOCK:
        _P1029_RACE.update({"revision": -1, "route_cooldown": {}, "cache": {}, "winner": "",
                            "winner_hits": 0, "hosts": {}, "last_host": ""})

# ===== 官方 App 动态策略 + 多节点竞速 结束 =====
KDF_SALT = bytes.fromhex(
    "4dd4c2e6b83162090e52b3c7a6733ba41cb2462b829ab58a196b39db57177524"
    "f49baf7f08e8d68d26a72e37c1a95a2f1f05a51892aef2949732b62a38aadd58"
)

# ========================== SM3 纯 Python 实现 ==========================

def _rol32(x, n):
    n &= 31
    return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF


def _ror32(x, n):
    n &= 31
    return ((x >> n) | (x << (32 - n))) & 0xFFFFFFFF


def _sm3(data: bytes) -> bytes:
    iv = [
        0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
        0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E,
    ]
    bit_len = len(data) * 8
    msg = bytearray(data)
    msg.append(0x80)
    while (len(msg) % 64) != 56:
        msg.append(0)
    msg.extend(struct.pack(">Q", bit_len))

    for off in range(0, len(msg), 64):
        w = list(struct.unpack(">16I", msg[off:off + 64]))
        for j in range(16, 68):
            x = w[j - 16] ^ w[j - 9] ^ _rol32(w[j - 3], 15)
            p1 = x ^ _rol32(x, 15) ^ _rol32(x, 23)
            w.append((p1 ^ _rol32(w[j - 13], 7) ^ w[j - 6]) & 0xFFFFFFFF)
        w1 = [(w[j] ^ w[j + 4]) & 0xFFFFFFFF for j in range(64)]

        a, b, c, d, e, f, g, h = iv
        for j in range(64):
            t_j = 0x79CC4519 if j < 16 else 0x7A879D8A
            ss1 = _rol32((_rol32(a, 12) + e + _rol32(t_j, j % 32)) & 0xFFFFFFFF, 7)
            ss2 = ss1 ^ _rol32(a, 12)
            if j < 16:
                ff = a ^ b ^ c
                gg = e ^ f ^ g
            else:
                ff = (a & b) | (a & c) | (b & c)
                gg = (e & f) | ((~e & 0xFFFFFFFF) & g)
            tt1 = (ff + d + ss2 + w1[j]) & 0xFFFFFFFF
            tt2 = (gg + h + ss1 + w[j]) & 0xFFFFFFFF
            d = c
            c = _rol32(b, 9)
            b = a
            a = tt1
            h = g
            g = _rol32(f, 19)
            f = e
            e = (tt2 ^ _rol32(tt2, 9) ^ _rol32(tt2, 17)) & 0xFFFFFFFF
        iv = [
            iv[0] ^ a, iv[1] ^ b, iv[2] ^ c, iv[3] ^ d,
            iv[4] ^ e, iv[5] ^ f, iv[6] ^ g, iv[7] ^ h,
        ]
    return struct.pack(">8I", *iv)


# ========================== v5 签名器（Medusa / Helios / Khronos） ==========================

V5_MAGIC = bytes.fromhex("2d4b4fca49750d433fb5ae2c226dcc56")
V5_LICENSE = "646637794"
V5_SIGNKEY = bytes.fromhex("b23c2a470a20d105dc3f8c4438f8272ed46d6c89ffdcdedd5108698d26e9489d")
V5_SBOX = bytes.fromhex(
    "53290fe9e51f316f90f74a7e034d367784ab49237cd0135cdc632c322fd3be0e2624a417ecd9151a7ff64f60730a87f9445ec6ada2f865d22b696c4188f24c0df37b75510b939f6bc2fe6883e68bc8c722181ba0bdb08c9871b50c9a16b46eea8eed20ba4b8a14e0fcf1468dbbef05a93e5a9d7dcf06898635c1fd99f5de287a80c594daaab19b6279fbd75070cb52eb2555c456e39e7839853874e2f0013ac0b64742d8ca10e4b79c955de8b843ce4ed464a6a72ed508091c92e7b3eedd1e1dd12afac321618fa3d65f9167c982f43d66a53c6a1997585b346dbf9672ff37cdbc073b2dae11453304df00815476b2a13fccdb30b957a8acafe127400248591238922563e36406d37a24100b7902a028044e218453c2a399199c9d13dc40c55ba67e502273850ebdc1a2e2188b8f2d9e3cb909b8c46a2a9f4a6dd93007eafa65b7b3a881aa908cc74f0ad76bbbb58617c37012ca05a469fd44e62eecf1e4272ce860c0ae5eadf99b20d8f0234174006f3f110d7657d01645d4eff8f71471cbfe1cb2f52648727bf3c9de55153e031b4d61757db63dbf7782eeafe9018a8891362fb14759ac32bab03b349aeb5a377c5156be4c8dfbe13a684bda39cf836697c894545fe0f2491acea9fc6252f4ff1e0fe72bd2df6e67a7f635e5bcc6d1a5dd951d89960887a18eb40c785cdb1f80ed42299333ab98cdd67f316cd54346585dccd759fb722789b08807cc0fda293f7e5e1819bb0353517020b31d3d00374952bea2c421e862040a9ec892a05b266b7a0d0cc316f483b81af39715657ffe32ad8de0c13077646035236ee5363e5f900e9a7cf850a81cd9960b6df73317226f99eaa6fff15cec34acb98246639b918ab2851466a7cdfc4ad1b52c2ae95a58d3734e47ddd5b7560193f644ef9c408b7dee39b4d6aabf4de761e3252d4c7ba3843187745d55e6a5db05d42b45caed43c0c5d0b64bfa9d94a4a9d8f2f0e1a108dcfd288fd2bc1fc7bd675412138169cb09249875ba3b68cfb11180afae104fc9789571c6dfce02413886796ae21e3c488cc21b9f423a066c2eabf98e2fdeeb5776e4f5d09a515ba58cbbab3e37b09fd4f6d9244df80512e84cd7956be301cf64f1429d58577cc241f3a2c655144f81aaf95a4e108da894b38970561ae9002619fbbac91fa922ed202bfc62cb08e0de2a7f3631435f8b47c8a3c563b4db4071ce74c46da6fa696a9e282d1e825d663b93bfd56c48dce1884bb10fccea063929f746443fd830a4232e53da21a1f2d1bdfebc3a02c10a1b8ad31d04fd616590d272ac737e98eb33af60528716bee78ec0ee8699031177277d9cff32542c67caf5f44591681335ae0e178f3409a7803db83892dde5b9b7f0c750e24aef077badd678a09b850b84ec1597e4963cb5e675df1c0d6fb618496ecd76c35c798325590c2fb27a5e"
)
V5_HASHTABLE = [
    x & 0xFFFFFFFF for x in [
        -340373585, 128638146, -818837569, -535742209, 1829502207, 1513137086, -1273309640, 873991864,
        -231478417, -1314552628, -859632185, 1204935505, -715762722, 1890078625, 1464286226, -143719800,
        738688778, -636630320, -71798932, -37433600, 1753874957, -428423514, -1932119157, 440175886,
        -857165717, 1792077067, -1605228777, -596530045, 579197809, -709567066, 1936688720, 1700802668,
        1635574438, -467451522, 172024131, 1414414386, -1998587094, 1902910176, 1279687304, 95566771,
        -506415002, -1163666248, -1372359469, -1019733424, 386070363, -26369176, -256585912, 1309670328,
        1923797261, 650459709, -222502666, -1269467775, 1243971549, -1942912350, -1425327226, 1029569300,
        1326462516, -746892585, 1146027798, -351652911, 1822977902, 2640807, 137919738, 1605596550,
    ]
]


def _v5_varint(out: bytearray, n: int):
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)


def _v5_zigzag(n: int) -> int:
    return (-n * 2 - 1) if n < 0 else (n * 2)


def _v5_proto(fields) -> bytes:
    out = bytearray()
    for item in fields:
        tag = item[0]
        val = item[1]
        typ = item[2] if len(item) > 2 else "string"
        if typ == "sint":
            _v5_varint(out, tag << 3)
            _v5_varint(out, _v5_zigzag(int(val)))
        elif typ == "float":
            _v5_varint(out, (tag << 3) | 5)
            out.extend(struct.pack("<f", float(val)))
        else:
            b = val.encode("utf-8") if isinstance(val, str) else bytes(val)
            if len(b) > 0:
                _v5_varint(out, (tag << 3) | 2)
                _v5_varint(out, len(b))
                out.extend(b)
    return bytes(out)


def _v5_get_iv(initial: int, data: bytes) -> int:
    val = initial & 0xFFFFFFFF
    for i, b in enumerate(data):
        if (i & 1) == 0:
            val = ((val >> 4) ^ val ^ ((val << 6) & 0xFFFFFFFF) ^ b) & 0xFFFFFFFF
        else:
            val = (~((val >> 7) ^ val ^ (b | ((val << 12) & 0xFFFFFFFF)))) & 0xFFFFFFFF
    return val


def _v5_iv(query_hash: bytes, body_hash: bytes, ts: int) -> int:
    return _v5_get_iv(_v5_get_iv(_v5_get_iv(0x20230928, query_hash), body_hash), struct.pack("<I", ts & 0xFFFFFFFF))


def _v5_sum_md5(data: bytes) -> int:
    check = 0x20220420
    for i in range(12):
        temp = ((check >> (3 if (i & 1) == 0 else 5)) ^ check) & 0xFFFFFFFF
        if (i & 1) == 0:
            check = (data[i] ^ ((check << 7) & 0xFFFFFFFF)) & 0xFFFFFFFF
        else:
            check = (~(data[i] | ((check << 11) & 0xFFFFFFFF))) & 0xFFFFFFFF
        check = (check ^ temp) & 0xFFFFFFFF
    return ((check | 4) ^ 0x01000000) & 0xFFFFFFFF


def _v5_hash_f13(query_hash: bytes, body_md5: bytes, ts: int) -> bytes:
    iv = _v5_iv(query_hash, body_md5, ts)
    if (iv & 15) != 12:
        raise ValueError("Unsupported hash branch")
    iv_v1 = 0x9D4A97C2
    count = (iv_v1 + ts) & 0xFFFFFFFF
    tt = [_ror32(V5_HASHTABLE[i], (count + 1) & 255) for i in range(64)]
    shift = (count + 2) & 7
    pad = bytes((((b | (b << 8)) >> shift) & 255) for b in (0xFA, 0x45, 0x61, 0xD7))
    data = query_hash + body_md5 + struct.pack("<I", ts & 0xFFFFFFFF) + pad + bytes.fromhex("00000000000001a0")
    di = list(struct.unpack(">16I", data))
    for i in range(112):
        x, y = di[i + 1], di[i + 14]
        v = (
            di[i] + di[i + 9]
            + (_rol32(x, 14) ^ _rol32(x, 25) ^ (x >> 3))
            + (_rol32(y, 13) ^ _rol32(y, 15) ^ (y >> 10))
        ) & 0xFFFFFFFF
        di.append(v)
    initial_src = [0x7ABA4FC8, 0x67166507, 0x6403FA00, 0x340F512F, 984304912, 3005047866, 2874125293, 2152413264]
    initial = [_ror32(x, count) for x in initial_src]
    d = list(initial)
    for r in range(96):
        base = (iv_v1 + r) & 0xFFFFFFFF
        n1 = (((d[4] ^ d[0]) & d[1]) ^ d[4]) & 0xFFFFFFFF
        n2 = (_rol32(d[1], 26) ^ _rol32(d[1], 21) ^ _rol32(d[1], 7)) & 0xFFFFFFFF
        n4 = (di[base & 127] + n1 + n2 + tt[base & 63] + d[6]) & 0xFFFFFFFF
        n5 = (_rol32(d[3], 30) ^ _rol32(d[3], 19) ^ _rol32(d[3], 10)) & 0xFFFFFFFF
        n6 = ((d[3] & d[5]) | ((d[3] | d[5]) & d[2])) & 0xFFFFFFFF
        old = d[7]
        d.pop(7)
        d.insert(0, old)
        d[7] = (n5 + n6 + n4) & 0xFFFFFFFF
        d[0] = (old + n4) & 0xFFFFFFFF
    ret = b"".join(struct.pack(">I", (d[q] + initial[q]) & 0xFFFFFFFF) for q in range(8))
    folded = bytes(ret[f] ^ ret[f + 16] for f in range(16))
    return folded + struct.pack("<I", (_v5_sum_md5(folded) | 0x20) & 0xFFFFFFFF)


def _v5_xmxor(data: bytes, key: bytes) -> bytes:
    n = len(data)
    enc = bytearray(n)
    for i in range(n):
        at = (i * 4) & 28
        d0, d1, v = key[at], key[at + 1], data[i]
        d2 = ((((v << 4) | (v >> 4)) & 255) + d0) & 0xFFFFFFFF
        d2 = ((~d2) ^ d1) & 0xFFFFFFFF
        d2 = ((((d2 & 255) << 3) | ((d2 & 255) >> 5)) & 255)
        d2 = ((d2 + d1) & 255) ^ d0
        enc[n - i - 1] = (~d2) & 255
    last = enc[n - 1] ^ enc[n - 2]
    first = enc[0]
    enc[0] = ((~last) + first) & 255
    enc[1] = ((enc[0] ^ enc[n - 1] ^ 254) + enc[1]) & 255
    enc[2] = (enc[2] + (((last - first) & 255) ^ ((((enc[1] << 3) | (enc[1] >> 5)) & 255)) ^ 2)) & 255
    for i in range(n - 4):
        temp = ((((enc[i + 2] << 3) | (enc[i + 2] >> 5)) & 255) ^ enc[i + 1] ^ (i + 3)) & 0xFFFFFFFF
        enc[i + 3] = ((~temp) + enc[i + 3]) & 255
    enc[n - 1] ^= enc[n - 2]
    enc[0] = ((enc[0] ^ enc[1]) + sum(enc[1:])) & 255
    return bytes(enc)


def _v5_aes_encrypt(key_bytes: bytes, ts: int, source: bytes, iv_bytes: bytes) -> bytes:
    word = ts & 3
    sbox = V5_SBOX[word * 256:(word + 1) * 256]
    con = ([2, 0, 3, 1], [1, 3, 2, 0], [3, 2, 1, 0], [2, 3, 1, 0])[word]
    order = (
        [0, 9, 14, 15, 4, 13, 2, 7, 8, 1, 6, 3, 12, 5, 10, 11],
        [0, 9, 14, 11, 4, 13, 2, 3, 8, 1, 6, 15, 12, 5, 10, 7],
        [0, 9, 14, 3, 4, 13, 2, 15, 8, 1, 6, 11, 12, 5, 10, 7],
        [0, 9, 14, 15, 4, 13, 2, 3, 8, 1, 6, 11, 12, 5, 10, 7],
    )[word]
    initial = (0xBBB5DE72, 0xD4638D5B, 0x92A5F73B, 0x89F8A1C9)[word]
    le_init = struct.pack("<I", initial)
    expanded = bytearray(48)
    for i in range(16):
        expanded[i] = le_init[i & 3] ^ key_bytes[i]
    rounds = 8
    for i in range(4, 12):
        at = 4 * (i - 1)
        a, b, c, d = expanded[at], expanded[at + 1], expanded[at + 2], expanded[at + 3]
        if (i & 3) == 0:
            # Match JS signed 32-bit right shift for initial
            signed_init = initial - 0x100000000 if initial >= 0x80000000 else initial
            t = ((signed_init >> (rounds & 24)) ^ sbox[b]) & 255
            b, c, d, a = sbox[c], sbox[d], sbox[a], t
        rounds += 2
        expanded[at + 4] = a ^ expanded[at - 12]
        expanded[at + 5] = b ^ expanded[at - 11]
        expanded[at + 6] = c ^ expanded[at - 10]
        expanded[at + 7] = d ^ expanded[at - 9]
    keys = [expanded[k * 4:k * 4 + 4] for k in range(12)]

    def xt(x):
        return ((x << 1) ^ (0x1B if (x & 128) else 0)) & 255

    def block(val: bytes) -> bytes:
        rows = [list(val[r * 4:r * 4 + 4]) for r in range(4)]

        def add_con(off):
            for ri in range(4):
                for rj in range(4):
                    rows[ri][rj] ^= keys[off + ri][con[rj]]

        add_con(0)
        for rnd in (1, 2):
            for ri in range(4):
                for rj in range(4):
                    rows[ri][rj] = sbox[rows[ri][rj]]
            before = [r[:] for r in rows]
            for ri in range(4):
                rows[ri] = before[con[ri]][:]
            flat = [rows[ri][rj] for ri in range(4) for rj in range(4)]
            for fi in range(16):
                rows[fi // 4][fi % 4] = flat[order[fi]]
            if rnd == 1:
                for ri in range(4):
                    old = rows[ri][:]
                    for rj in range(4):
                        rows[ri][rj] = old[con[rj]]
                for ci in range(4):
                    tt = rows[0][ci] ^ rows[1][ci] ^ rows[2][ci] ^ rows[3][ci]
                    u = rows[0][ci]
                    rows[0][ci] ^= tt ^ xt(rows[0][ci] ^ rows[1][ci])
                    rows[1][ci] ^= tt ^ xt(rows[1][ci] ^ rows[2][ci])
                    rows[2][ci] ^= tt ^ xt(rows[2][ci] ^ rows[3][ci])
                    rows[3][ci] ^= tt ^ xt(rows[3][ci] ^ u)
            add_con(rnd * 4)
        for ri in range(4):
            for rj in range(4):
                rows[ri][rj] ^= keys[4 + ri][rj]
        return bytes(rows[ri][rj] for ri in range(4) for rj in range(4))

    pt = bytearray(32)
    wire = (6, 5, 3, 4, 2, 7, 1, 0)
    compact = (1, 7, 3, 6, 2, 0, 4, 5)
    for i in range(31):
        for j in range(8):
            pt[i] |= (((source[i * 8 + j] >> wire[j]) & 1) << compact[j])
    pt[31] = 1
    first = block(bytes(pt[i] ^ iv_bytes[i] for i in range(16)))
    key = first + block(bytes(pt[16 + i] ^ first[i] for i in range(16)))
    out = bytearray(source)
    for i in range(31):
        for j in range(8):
            at2 = i * 8 + j
            out[at2] = (out[at2] & (~(1 << wire[j]) & 255)) | (((key[i] >> compact[j]) & 1) << wire[j])
    return bytes([key[31]]) + bytes(out)


def _v5_medusa(query_str: str, body_bytes, ts: int, who: dict, p_nonce: str, p_start: int, field21: int = 369) -> str:
    # 对齐 hongguoTV-kotlin v0.16.36 Signer.medusaV5 / V5Constants:
    # 设备信封扩展到 36 字段(到 field38), flags=ByteArray(8) 全零,
    # counter block=305/4/694367/1621072674, deviceToken 前置 'A'。
    # 0.16.36 issue#179: field21=369(zigzag 738); 旧 312 + 4480... flags 对新注册设备回 200/0B。
    query = _sm3(query_str.encode("utf-8"))
    body_md5 = hashlib.md5(body_bytes).digest() if body_bytes is not None else bytes(16)
    f13 = _v5_hash_f13(query, body_md5, ts)
    flags = bytes(8)  # 0.16.36: ByteArray(8), 旧 4480000000000000 会让新设备回 200/0B
    version = who["version_name"]
    # device token: 24 字符 base64url nonce 前置 'A' 补足 25 位
    _pn = p_nonce or ""
    device_token = _pn if (len(_pn) == 25 and _pn.startswith("A")) else ("A" + (_pn + "A" * 24)[:24])
    brand = who.get("device_brand") or "HONOR"
    dtype = who.get("device_type") or "25053RT47C"
    os_ver = who.get("os_version") or "16"
    env_launch = random.randint(100, 120)
    env_pid = random.randint(10001, 12001)
    dev_info = _v5_proto([
        (1, 1, "sint"), (2, 2, "sint"), (3, "8662"), (4, who["device_id"]),
        (5, device_token), (6, "!noperm!"),
        (7, -888888, "sint"), (8, -888888, "sint"), (9, 3, "sint"), (10, -888888, "sint"),
        (11, "!notset!"), (12, "Asia/Shanghai,8"), (13, "zh_CN"), (14, 4, "sint"),
        (16, 0.0, "float"), (17, 0.0, "float"), (18, 0.0, "float"),
        (19, 0.0, "float"), (20, 0.0, "float"), (21, 0.0, "float"),
        (22, os_ver), (23, 41, "sint"), (24, 36, "sint"),
        (25, p_start, "sint"), (26, p_start, "sint"), (27, p_start, "sint"),
        (28, int(time.time() * 1000), "sint"), (29, -1, "sint"),
        (30, dtype), (31, brand), (32, dtype), (33, dtype),
        (34, brand), (35, brand), (36, brand), (38, 31, "sint"),
    ])
    env = _v5_proto([
        (1, env_launch, "sint"), (2, 247235599, "sint"), (3, 247235596, "sint"),
        (5, 7, "sint"), (6, "v04.10.03.04-bugfix"), (7, env_pid, "sint"),
        (8, who["channel"]), (12, dev_info),
        (13, _v5_proto([(1, ts, "sint"), (2, -2, "sint"), (4, 200, "sint")])),
        (14, version),
    ])
    message = _v5_proto([
        (1, V5_MAGIC), (2, 5, "sint"), (3, random.getrandbits(32), "sint"),
        (4, "8662"), (5, who["device_id"]), (6, V5_LICENSE),
        (7, version), (8, "v04.10.03-ml-android"), (9, 0x040A0300, "sint"),
        (10, flags), (12, ts, "sint"), (13, f13), (14, query[:6]),
        (15, _v5_proto([(1, 305, "sint"), (2, 4, "sint"), (3, 694367, "sint"), (5, 1621072674, "sint")])),
        (16, device_token), (17, ts, "sint"), (20, "none"), (21, field21, "sint"), (23, env),
        (24, '{"cmr":16777216,"cmr2":16777216,"un_h":11,"vpn":0,"kd":0,"dyn":"","do":1,"tk":true}'),
    ])
    nonce = random.getrandbits(32)
    h = _sm3(V5_SIGNKEY + struct.pack("<I", nonce) + V5_SIGNKEY)
    high = (nonce >> 16) & 255
    seed = struct.pack("<I", (~(((high << 11) | (nonce >> 24)) ^ (high >> 5) ^ high)) & 0xFFFFFFFF)
    transformed = bytearray((flags + _v5_xmxor(message, h))[::-1])
    for i in range(len(transformed)):
        transformed[i] ^= seed[(~i) & 3]
    check = (0x18000001 | ((query[0] & 63) << 14) | ((f13[0] & 63) << 8)) & 0xFFFFFFFF
    packed = bytes([0xCA]) + struct.pack("<I", random.getrandbits(32)) + struct.pack("<I", check) + bytes(transformed) + bytes([(nonce >> 16) & 255, (nonce >> 24) & 255])
    encrypted = _v5_aes_encrypt(hashlib.md5(V5_SIGNKEY[:16]).digest(), ts, packed, hashlib.md5(V5_SIGNKEY[16:32]).digest())
    prefix = bytearray(struct.pack("<I", 5) + V5_MAGIC)
    ts_le = struct.pack("<I", ts & 0xFFFFFFFF)
    for i in range(len(prefix)):
        prefix[i] ^= ts_le[i & 3]
    return base64.b64encode(bytes(prefix) + bytes([nonce & 255, (nonce >> 8) & 255, 0, 1]) + encrypted).decode("ascii")


def _v5_helios(ts: int) -> str:
    rnd = random.getrandbits(32)
    rnd_b = struct.pack("<I", rnd)
    ascii_b = hashlib.md5(rnd_b + b"8662").hexdigest().encode("ascii")
    words = [struct.unpack("<Q", ascii_b[i * 8:i * 8 + 8])[0] for i in range(4)]
    table = [words[0]]
    b0, b8 = words.pop(0), words.pop(0)
    mask64 = 0xFFFFFFFFFFFFFFFF

    def ror64(v, n):
        return ((v >> n) | (v << (64 - n))) & mask64

    for j in range(34):
        x8 = ((ror64(b8, 8) + b0) & mask64) ^ j
        words.append(x8)
        x8 = (x8 ^ ror64(b0, 61)) & mask64
        table.append(x8)
        b0 = x8
        b8 = words.pop(0)
    text = f"{ts}-{V5_LICENSE}-8662".encode("utf-8")
    pad = 16 - (len(text) % 16)
    data = text + bytes([pad] * pad)
    out = bytearray(rnd_b)
    for at in range(0, len(data), 16):
        a, b = struct.unpack("<QQ", data[at:at + 16])
        for k in range(34):
            b = table[k] ^ ((a + ror64(b, 8)) & mask64)
            a = b ^ ror64(a, 61)
        out.extend(struct.pack("<QQ", a, b))
    return base64.b64encode(bytes(out)).decode("ascii")


def _v5_encode_query(pairs) -> str:
    return "&".join(
        urllib.parse.quote(str(k), safe=".-_*~") + "=" + urllib.parse.quote(str(v), safe=".-_*~")
        for k, v in pairs
    )


def _v5_sign_playback(base_url: str, pairs: list, body_bytes, now_ms: int, p_nonce: str, p_start: int, field21: int = 369):
    ts = now_ms // 1000
    body_md5 = hashlib.md5(body_bytes).digest() if body_bytes is not None else bytes(16)
    chosen_q = None
    for offset in range(1024):
        ticket = str(now_ms + offset)
        cur = [(k, ticket if k == "_rticket" else v) for k, v in pairs]
        q = _v5_encode_query(cur)
        if (_v5_iv(_sm3(q.encode("utf-8")), body_md5, ts) & 15) == 12:
            chosen_q = q
            break
    if chosen_q is None:
        raise RuntimeError("v5 sign branch not found")
    who = {k: v for k, v in pairs}
    headers = {
        "x-khronos": str(ts),
        "x-helios": _v5_helios(ts),
        "x-medusa": _v5_medusa(chosen_q, body_bytes, ts, who, p_nonce, p_start, field21=field21),
    }
    if body_bytes is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
        headers["x-ss-stub"] = body_md5.hex().upper()
    return f"{base_url}?{chosen_q}", headers


# ========================== spade_a 密钥推导（libttmplayer.so:0xc7120） ==========================


def _tt_encrypt_gzip(json_str: str) -> bytes:
    gz = gzip.compress(json_str.encode("utf-8"))
    rnd = os.urandom(32)
    h1 = hashlib.sha512(rnd).digest()
    h2 = hashlib.sha512(h1 + KDF_SALT).digest()
    body = hashlib.sha512(gz).digest() + gz
    pad = 16 - (len(body) % 16)
    padded = body + bytes([pad] * pad)
    enc = _aes_cbc_encrypt(h2[:16], h2[16:32], padded)
    return bytes.fromhex("746305100000") + rnd + enc




# ===== V51-PATCH-END =====

def _aes_ctr_decrypt(key: bytes, counter: bytes, data: bytes) -> bytes:
    if not data:
        return b""
    if AES_BACKEND == "cryptography":
        decryptor = Cipher(algorithms.AES(key), modes.CTR(counter)).decryptor()
        return decryptor.update(data) + decryptor.finalize()
    if AES_BACKEND == "pycryptodome":
        cipher = CryptoAES.new(
            key, CryptoAES.MODE_CTR, nonce=b"", initial_value=counter
        )
        return cipher.decrypt(data)
    raise HongguoPluginError("缺少 AES 实现：需要 cryptography 或 pycryptodome")

def _aes_cbc_decrypt(key: bytes, iv: bytes, data: bytes) -> bytes:
    if not data:
        return b""
    if AES_BACKEND == "cryptography":
        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        return decryptor.update(data) + decryptor.finalize()
    if AES_BACKEND == "pycryptodome":
        return CryptoAES.new(key, CryptoAES.MODE_CBC, iv).decrypt(data)
    raise HongguoPluginError("缺少 AES 实现：需要 cryptography 或 pycryptodome")



# ============ V5 签名内嵌（自 _v5sign.py / _v5_consts.py，tokenize 加 _hgv5_ 前缀避免冲突）============
_hgv5_HASH_TABLE = [
    -340373585, 128638146, -818837569, -535742209, 1829502207, 1513137086, -1273309640, 873991864,
    -231478417, -1314552628, -859632185, 1204935505, -715762722, 1890078625, 1464286226, -143719800,
    738688778, -636630320, -71798932, -37433600, 1753874957, -428423514, -1932119157, 440175886,
    -857165717, 1792077067, -1605228777, -596530045, 579197809, -709567066, 1936688720, 1700802668,
    1635574438, -467451522, 172024131, 1414414386, -1998587094, 1902910176, 1279687304, 95566771,
    -506415002, -1163666248, -1372359469, -1019733424, 386070363, -26369176, -256585912, 1309670328,
    1923797261, 650459709, -222502666, -1269467775, 1243971549, -1942912350, -1425327226, 1029569300,
    1326462516, -746892585, 1146027798, -351652911, 1822977902, 2640807, 137919738, 1605596550,
]
_hgv5_V5_MAGIC = bytes.fromhex('2d4b4fca49750d433fb5ae2c226dcc56')
_hgv5_V5_SIGN_KEY = bytes.fromhex('b23c2a470a20d105dc3f8c4438f8272ed46d6c89ffdcdedd5108698d26e9489d')
_hgv5_V5_SBOX = bytes.fromhex('53290fe9e51f316f90f74a7e034d367784ab49237cd0135cdc632c322fd3be0e2624a417ecd9151a7ff64f60730a87f9445ec6ada2f865d22b696c4188f24c0df37b75510b939f6bc2fe6883e68bc8c722181ba0bdb08c9871b50c9a16b46eea8eed20ba4b8a14e0fcf1468dbbef05a93e5a9d7dcf06898635c1fd99f5de287a80c594daaab19b6279fbd75070cb52eb2555c456e39e7839853874e2f0013ac0b64742d8ca10e4b79c955de8b843ce4ed464a6a72ed508091c92e7b3eedd1e1dd12afac321618fa3d65f9167c982f43d66a53c6a1997585b346dbf9672ff37cdbc073b2dae11453304df00815476b2a13fccdb30b957a8acafe127400248591238922563e36406d37a24100b7902a028044e218453c2a399199c9d13dc40c55ba67e502273850ebdc1a2e2188b8f2d9e3cb909b8c46a2a9f4a6dd93007eafa65b7b3a881aa908cc74f0ad76bbbb58617c37012ca05a469fd44e62eecf1e4272ce860c0ae5eadf99b20d8f0234174006f3f110d7657d01645d4eff8f71471cbfe1cb2f52648727bf3c9de55153e031b4d61757db63dbf7782eeafe9018a8891362fb14759ac32bab03b349aeb5a377c5156be4c8dfbe13a684bda39cf836697c894545fe0f2491acea9fc6252f4ff1e0fe72bd2df6e67a7f635e5bcc6d1a5dd951d89960887a18eb40c785cdb1f80ed42299333ab98cdd67f316cd54346585dccd759fb722789b08807cc0fda293f7e5e1819bb0353517020b31d3d00374952bea2c421e862040a9ec892a05b266b7a0d0cc316f483b81af39715657ffe32ad8de0c13077646035236ee5363e5f900e9a7cf850a81cd9960b6df73317226f99eaa6fff15cec34acb98246639b918ab2851466a7cdfc4ad1b52c2ae95a58d3734e47ddd5b7560193f644ef9c408b7dee39b4d6aabf4de761e3252d4c7ba3843187745d55e6a5db05d42b45caed43c0c5d0b64bfa9d94a4a9d8f2f0e1a108dcfd288fd2bc1fc7bd675412138169cb09249875ba3b68cfb11180afae104fc9789571c6dfce02413886796ae21e3c488cc21b9f423a066c2eabf98e2fdeeb5776e4f5d09a515ba58cbbab3e37b09fd4f6d9244df80512e84cd7956be301cf64f1429d58577cc241f3a2c655144f81aaf95a4e108da894b38970561ae9002619fbbac91fa922ed202bfc62cb08e0de2a7f3631435f8b47c8a3c563b4db4071ce74c46da6fa696a9e282d1e825d663b93bfd56c48dce1884bb10fccea063929f746443fd830a4232e53da21a1f2d1bdfebc3a02c10a1b8ad31d04fd616590d272ac737e98eb33af60528716bee78ec0ee8699031177277d9cff32542c67caf5f44591681335ae0e178f3409a7803db83892dde5b9b7f0c750e24aef077badd678a09b850b84ec1597e4963cb5e675df1c0d6fb618496ecd76c35c798325590c2fb27a5e')
_hgv5_V5_LICENSE = '646637794'

# -*- coding: utf-8 -*-
"""MedusaV5 / Helios / Khronos 签名 —— hongguoTV v0.16.5 Signer.kt + AesV3.kt 的 Python 移植。

仅实现 mobileV5=true 的取流签名路径（其他分支见 _player_sign.py）。
所有 32 位运算严格模拟 Java/Kotlin Int 语义（有符号、ushr 无符号右移）。
"""
import hashlib
import struct
import time


_hgv5_M32 = 0xFFFFFFFF
_hgv5_M64 = 0xFFFFFFFFFFFFFFFF


def _hgv5_i32(x):
    """转 32 位有符号"""
    x &= _hgv5_M32
    return x - 0x100000000 if x >= 0x80000000 else x


def _hgv5_u32(x):
    return x & _hgv5_M32


def _hgv5_i64(x):
    x &= _hgv5_M64
    return x - 0x10000000000000000 if x >= 0x8000000000000000 else x


def _hgv5_ushr(x, n):
    """Java Int.ushr：无符号右移，结果仍按有符号 32 位解释"""
    return _hgv5_i32(_hgv5_u32(x) >> (n & 31))


def _hgv5_rol(v, n):
    v = _hgv5_u32(v)
    n &= 31
    return _hgv5_i32(((v << n) | (v >> (32 - n))) & _hgv5_M32) if n else _hgv5_i32(v)


def _hgv5_ror(v, n):
    v = _hgv5_u32(v)
    n &= 31
    return _hgv5_i32(((v >> n) | (v << (32 - n))) & _hgv5_M32) if n else _hgv5_i32(v)


def _hgv5_u8(b):
    return b & 255


def _hgv5_le32(n):
    return struct.pack("<I", _hgv5_u32(n))


def _hgv5_be32(n):
    return struct.pack(">I", _hgv5_u32(n))


def _hgv5_le64(n):
    return struct.pack("<Q", n & _hgv5_M64)


def _hgv5_i32be(b, at):
    return _hgv5_i32(struct.unpack_from(">I", b, at)[0])


def _hgv5_xor_bytes(a, b):
    return bytes(_hgv5_u8(x) ^ _hgv5_u8(b[i % len(b)]) for i, x in enumerate(a))


def _hgv5_digest_md5(b):
    return hashlib.md5(b).digest()


def _hgv5_hx(s):
    return bytes.fromhex(s)


def _hgv5_sm3(data):
    h = hashlib.new("sm3")
    h.update(data)
    return h.digest()


def _hgv5_varint(value):
    out = bytearray()
    n = u64_ = value & 0xFFFFFFFFFFFFFFFF
    while n > 127:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def _hgv5_proto(fields):
    """fields: list of (tag, value, type); type in {sint,float,string}"""
    out = bytearray()
    for fld in fields:
        tag, value = fld[0], fld[1]
        typ = fld[2] if len(fld) > 2 else "string"
        if typ == "sint":
            n = int(value)
            out += _hgv5_varint(tag << 3)
            out += _hgv5_varint((-n * 2 - 1) if n < 0 else (n * 2))
        elif typ == "float":
            out += _hgv5_varint((tag << 3) | 5)
            out += struct.pack("<f", float(value))
        else:
            raw = value if isinstance(value, bytes) else str(value).encode("utf-8")
            if raw:
                out += _hgv5_varint((tag << 3) | 2)
                out += _hgv5_varint(len(raw))
                out += raw
    return bytes(out)


def _hgv5_get_iv(initial, data):
    value = _hgv5_i32(initial)
    for idx in range(len(data)):
        d = _hgv5_u8(data[idx])
        if idx & 1 == 0:
            value = _hgv5_i32(_hgv5_ushr(value, 4) ^ value ^ _hgv5_i32(_hgv5_u32(value) << 6) ^ d)
        else:
            value = _hgv5_i32(~(_hgv5_ushr(value, 7) ^ value ^ (d | _hgv5_i32(_hgv5_u32(value) << 12))) )
    return value


def _hgv5_iv_of(query, body, ts):
    # getIv(getIv(getIv(0x20230928, query), body), le32(ts))
    v = _hgv5_get_iv(0x20230928, query)
    v = _hgv5_get_iv(v, body)
    v = _hgv5_get_iv(v, _hgv5_le32(ts))
    return v


def _hgv5_branch(query, body, ts, mobile_v5=True):
    qb = _hgv5_sm3(query.encode("utf-8"))
    bb = _hgv5_digest_md5(body) if body is not None else bytes(16)
    r = _hgv5_u32(_hgv5_iv_of(qb, bb, ts)) & 15
    if mobile_v5:
        return 0 if r == 12 else 1
    return r % 3


def _hgv5_sum_md5(data):
    check = _hgv5_i32(0x20220420)
    for i in range(12):
        temp = _hgv5_ushr(check, 3 if i & 1 == 0 else 5) ^ check
        if i & 1 == 0:
            check = _hgv5_i32(_hgv5_u8(data[i]) ^ _hgv5_i32(_hgv5_u32(check) << 7))
        else:
            check = _hgv5_i32(~(_hgv5_u8(data[i]) | _hgv5_i32(_hgv5_u32(check) << 11)))
        check = _hgv5_i32(check ^ temp)
    return _hgv5_i32(_hgv5_i32(_hgv5_u32(check) | 4) ^ 0x1000000)


def _hgv5_hash_f13(query, body, ts):
    """query/body 已是 sm3/md5 后的 32/16 字节。返回 20 字节。"""
    ivv = _hgv5_iv_of(query, body, ts)
    assert (_hgv5_u32(ivv) & 15) == 12, "branch not 12: %d" % (_hgv5_u32(ivv) & 15)
    iv_v1 = _hgv5_i32(0x9d4a97c2)
    count = _hgv5_i32(iv_v1 + ts)
    tt = [_hgv5_ror(x, _hgv5_u32(count + 1) & 255) for x in _hgv5_HASH_TABLE]
    shift = _hgv5_u32(count + 2) & 7
    pad = bytes([_hgv5_ushr((it | (it << 8)), shift) & 255 for it in (0xfa, 0x45, 0x61, 0xd7)])
    data = query + body + _hgv5_le32(ts) + pad + _hgv5_hx("00000000000001a0")
    di = [_hgv5_i32be(data, p) for p in range(0, len(data) - 3, 4)]
    for i in range(112):
        x = di[i + 1]
        y = di[i + 14]
        val = _hgv5_i32(di[i] + di[i + 9] + (_hgv5_rol(x, 14) ^ _hgv5_rol(x, 25) ^ _hgv5_ushr(x, 3))
                  + (_hgv5_rol(y, 13) ^ _hgv5_rol(y, 15) ^ _hgv5_ushr(y, 10)))
        di.append(val)
    initial = [_hgv5_ror(x, _hgv5_u32(count)) for x in (
        0x7aba4fc8, 0x67166507, 0x6403fa00, 0x340f512f,
        984304912, _hgv5_i32(3005047866), _hgv5_i32(2874125293), _hgv5_i32(2152413264))]
    chosen = [96, 1, 3, 4, 0, 6, 5, 2, 0, 7, 7]
    d = list(initial)
    for i in range(chosen[0]):
        base = _hgv5_i32(iv_v1 + i)
        n1 = _hgv5_i32((d[chosen[3]] ^ d[chosen[4]]) & d[chosen[1]]) ^ d[chosen[3]]
        n2 = _hgv5_rol(d[chosen[1]], 26) ^ _hgv5_rol(d[chosen[1]], 21) ^ _hgv5_rol(d[chosen[1]], 7)
        n4 = _hgv5_i32(di[_hgv5_u32(base) & 127] + n1 + n2 + tt[_hgv5_u32(base) & 63] + d[chosen[5]])
        n5 = _hgv5_rol(d[chosen[2]], 30) ^ _hgv5_rol(d[chosen[2]], 19) ^ _hgv5_rol(d[chosen[2]], 10)
        n6 = (d[chosen[2]] & d[chosen[6]]) | ((d[chosen[2]] | d[chosen[6]]) & d[chosen[7]])
        old = d[chosen[9]]
        d.insert(0, d.pop(7))
        d[chosen[10]] = _hgv5_i32(n5 + n6 + n4)
        d[chosen[8]] = _hgv5_i32(old + n4)
    ret = b"".join(_hgv5_be32(_hgv5_i32(d[i] + initial[i])) for i in range(8))
    folded = _hgv5_xor_bytes(ret[:16], ret[16:32])
    return folded + _hgv5_le32(_hgv5_i32(_hgv5_u32(_hgv5_sum_md5(folded)) | 0x20))


def _hgv5_xmxor(data, key):
    encoded = [0] * len(data)
    for i in range(len(data)):
        at = (i * 4) & 28
        d0, d1, v = _hgv5_u8(key[at]), _hgv5_u8(key[at + 1]), _hgv5_u8(data[i])
        d2 = ((((v << 4) | (v >> 4)) & 255) + d0) & _hgv5_M32
        d2 = (~d2) ^ d1
        d2 = ((((d2 & 255) << 3) | ((d2 & 255) >> 5)) & 255)
        d2 = (d2 + d1) & 255
        d2 = (d2 ^ d0) & 255
        encoded[len(data) - i - 1] = (~d2) & 255
    last = encoded[-1] ^ encoded[-2]
    first = encoded[0]
    encoded[0] = ((~last) + first) & 255
    encoded[1] = ((encoded[0] ^ encoded[-1] ^ 254) + encoded[1]) & 255
    encoded[2] = (encoded[2] + ((last - first) ^ ((((encoded[1] << 3) | (encoded[1] >> 5)) & 255)) ^ 2)) & 255
    for i in range(len(encoded) - 4):
        temp = ((((encoded[i + 2] << 3) | (encoded[i + 2] >> 5)) & 255) ^ encoded[i + 1] ^ (i + 3))
        encoded[i + 3] = ((~temp) + encoded[i + 3]) & 255
    encoded[-1] = encoded[-1] ^ encoded[-2]
    encoded[0] = ((encoded[0] ^ encoded[1]) + sum(encoded[1:])) & 255
    return bytes(x & 255 for x in encoded)


class _hgv5_AesV3:
    V5_CON = [
        [[2, 0, 3, 1], [1, 3, 2, 0], [3, 2, 1, 0], [2, 3, 1, 0]],
    ]
    V5_ORDER = [
        [0, 9, 14, 15, 4, 13, 2, 7, 8, 1, 6, 3, 12, 5, 10, 11],
        [0, 9, 14, 11, 4, 13, 2, 3, 8, 1, 6, 15, 12, 5, 10, 7],
        [0, 9, 14, 3, 4, 13, 2, 15, 8, 1, 6, 11, 12, 5, 10, 7],
        [0, 9, 14, 15, 4, 13, 2, 3, 8, 1, 6, 11, 12, 5, 10, 7],
    ]
    V5_INITIAL = [0xbbb5de72, 0xd4638d5b, 0x92a5f73b, 0x89f8a1c9]

    def __init__(self, key, timestamp, v5=True):
        self.v5 = v5
        word = _hgv5_u32(timestamp) & 3
        self.word = word
        self.box = [_hgv5_u8(x) for x in _hgv5_V5_SBOX[word * 256:(word + 1) * 256]]
        self.con = self.V5_CON[0][word]
        self.order = self.V5_ORDER[word]
        initial = _hgv5_i32(self.V5_INITIAL[word])
        exp = bytearray(_hgv5_xor_bytes(_hgv5_le32(initial) + _hgv5_le32(initial) + _hgv5_le32(initial) + _hgv5_le32(initial), key))
        exp += bytes(32)
        exp = [_hgv5_u8(x) for x in exp]
        rounds = 8
        for idx in range(4, 12):
            at = 4 * (idx - 1)
            a, b, c, d = exp[at], exp[at + 1], exp[at + 2], exp[at + 3]
            if idx & 3 == 0:
                t = (_hgv5_ushr(initial, rounds & 24) ^ self.box[b]) & 255
                b, c, d, a = self.box[c], self.box[d], self.box[a], t
            rounds += 2
            exp[at + 4] = a ^ exp[at - 12]
            exp[at + 5] = b ^ exp[at - 11]
            exp[at + 6] = c ^ exp[at - 10]
            exp[at + 7] = d ^ exp[at - 9]
        self.keys = [exp[k * 4:k * 4 + 4] for k in range(12)]

    def block(self, value):
        rows = [[_hgv5_u8(value[i * 4 + j]) for j in range(4)] for i in range(4)]
        def add_con(offset):
            for i in range(4):
                for j in range(4):
                    rows[i][j] ^= self.keys[offset + i][self.con[j]]
        add_con(0)
        for rnd in (1, 2):
            for i in range(4):
                for j in range(4):
                    rows[i][j] = self.box[rows[i][j]]
            before = [row[:] for row in rows]
            for i in range(4):
                rows[i] = before[self.con[i]][:]
            flat = [x for row in rows for x in row]
            for k in range(16):
                rows[k // 4][k % 4] = flat[self.order[k]]
            if rnd == 1:
                for i in range(4):
                    old = rows[i][:]
                    rows[i] = [old[self.con[t]] for t in range(4)]
                def xt(x):
                    return (((x << 1) ^ (0x1b if x & 128 else 0)) & 255)
                for i in range(4):
                    t = rows[0][i] ^ rows[1][i] ^ rows[2][i] ^ rows[3][i]
                    u = rows[0][i]
                    rows[0][i] ^= t ^ xt(rows[0][i] ^ rows[1][i])
                    rows[1][i] ^= t ^ xt(rows[1][i] ^ rows[2][i])
                    rows[2][i] ^= t ^ xt(rows[2][i] ^ rows[3][i])
                    rows[3][i] ^= t ^ xt(rows[3][i] ^ u)
            add_con(rnd * 4)
        for i in range(4):
            for j in range(4):
                rows[i][j] ^= self.keys[4 + i][j]
        return bytes(x & 255 for row in rows for x in row)

    def encrypt(self, source, iv):
        assert len(source) >= 248
        plaintext = bytearray(32)
        wire = [6, 5, 3, 4, 2, 7, 1, 0]
        compact = [1, 7, 3, 6, 2, 0, 4, 5]
        for i in range(31):
            for j in range(8):
                plaintext[i] |= ((_hgv5_u8(source[i * 8 + j]) >> wire[j]) & 1) << compact[j]
        plaintext[31] = 1
        first = self.block(_hgv5_xor_bytes(bytes(plaintext[:16]), iv))
        key = first + self.block(_hgv5_xor_bytes(bytes(plaintext[16:32]), first))
        out = bytearray(source)
        for i in range(31):
            for j in range(8):
                at = i * 8 + j
                out[at] = ((_hgv5_u8(out[at]) & ((1 << wire[j]) ^ _hgv5_M32)) |
                           (((_hgv5_u8(key[i]) >> compact[j]) & 1) << wire[j])) & 255
        return bytes([key[-1]]) + bytes(out)


def _hgv5_medusa_v5(url, body, ts, device, process_nonce, process_started, rand_fn=None):
    """url 完整(含query)。body 为 gzip 后字节。device 含 device_id/version_name/channel/os_version/device_type。"""
    import random as _rnd
    if rand_fn is None:
        rand_fn = lambda: _rnd.random()
    def rand():
        return _hgv5_i32(int(rand_fn() * 4294967296.0))

    query = _hgv5_sm3(url.split("?", 1)[1].encode("utf-8")) if "?" in url else _hgv5_sm3(b"")
    body_md5 = _hgv5_digest_md5(body) if body is not None else bytes(16)
    f13 = _hgv5_hash_f13(query, body_md5, ts)
    flags = bytes(8)
    version = device["version_name"]
    device_info = _hgv5_proto([
        (1, 1, "sint"), (2, 2, "sint"), (3, "8662"), (4, device["device_id"]),
        (5, process_nonce), (6, "!noperm!"), (12, "Asia/Shanghai,8"), (13, "zh_CN"),
        (22, device["os_version"]), (25, process_started, "sint"),
        (30, device["device_type"]), (31, "HONOR"), (32, device["device_type"]), (34, "HONOR"),
    ])
    env = _hgv5_proto([(6, "v04.10.03.04-bugfix"), (8, device["channel"]), (12, device_info), (14, version)])
    message = _hgv5_proto([
        (1, _hgv5_V5_MAGIC), (2, 5, "sint"), (3, _hgv5_u32(rand()), "sint"), (4, "8662"),
        (5, device["device_id"]), (6, _hgv5_V5_LICENSE), (7, version),
        (8, "v04.10.03-ml-android"), (9, 0x040a0300, "sint"), (10, flags),
        (12, ts, "sint"), (13, f13), (14, query[:6]),
        (15, _hgv5_proto([(1, 1, "sint"), (2, 1, "sint"), (3, 1, "sint"), (5, 1, "sint")])),
        (17, ts, "sint"), (20, "none"), (21, 377, "sint"), (23, env),
        (24, '{"cmr":16777216,"cmr2":16777216,"un_h":11,"vpn":0,"kd":0,"dyn":"","do":1,"tk":true}'),
    ])
    nonce = rand()
    key = _hgv5_V5_SIGN_KEY
    hash_ = _hgv5_sm3(key + _hgv5_le32(nonce) + key)
    high = (_hgv5_ushr(nonce, 16)) & 255
    seed = _hgv5_le32(_hgv5_i32(~(_hgv5_i32(((_hgv5_i32(high << 11) | _hgv5_ushr(nonce, 24)) ^ _hgv5_ushr(high, 5) ^ high)))))
    transformed = bytearray((flags + _hgv5_xmxor(message, hash_))[::-1])
    for i in range(len(transformed)):
        transformed[i] = _hgv5_u8(transformed[i]) ^ _hgv5_u8(seed[(~i) & 3])
    check = 0x18000001 | ((query[0] & 63) << 14) | ((f13[0] & 63) << 8)
    packed = (bytes([0xca]) + _hgv5_le32(rand()) + _hgv5_le32(check) + bytes(transformed)
              + bytes([_hgv5_u8(_hgv5_ushr(nonce, 16)), _hgv5_u8(_hgv5_ushr(nonce, 24))]))
    encrypted = _hgv5_AesV3(_hgv5_digest_md5(key[:16]), ts, v5=True).encrypt(
        packed, _hgv5_digest_md5(key[16:32]))
    prefix = bytearray(_hgv5_le32(5) + _hgv5_V5_MAGIC)
    for i in range(len(prefix)):
        prefix[i] ^= _hgv5_u8(_hgv5_le32(ts)[i & 3])
    import base64
    return base64.b64encode(bytes(prefix + bytes([_hgv5_u8(nonce), _hgv5_u8(_hgv5_ushr(nonce, 8)), 0, 1]) + encrypted)).decode()


def _hgv5__ror64(x, n):
    x &= _hgv5_M64
    n &= 63
    return ((x >> n) | (x << (64 - n))) & _hgv5_M64 if n else x


def _hgv5_helios_v5(ts, license_=_hgv5_V5_LICENSE, random_val=None):
    """对应 Signer.kt helios()：MD5→34轮ARX→license 646637794。"""
    import random as _rnd
    if random_val is None:
        random_val = _hgv5_i32(int(_rnd.random() * 4294967296.0))
    ascii_ = _hgv5_digest_md5(_hgv5_le32(random_val) + b"8662").hex().encode()
    # i64(at, little=true)
    words = [struct.unpack_from("<q", ascii_, k * 8)[0] for k in range(4)]
    table = [words[0]]
    b0 = words[0]
    b8 = words[1]
    queue = [words[2], words[3]]
    for i in range(34):
        x8 = _hgv5_i64(((_hgv5__ror64(b8 & _hgv5_M64, 8) + (b0 & _hgv5_M64)) & _hgv5_M64) ^ (i & _hgv5_M64))
        queue.append(x8)
        x8 = _hgv5_i64((x8 & _hgv5_M64) ^ _hgv5__ror64(b0 & _hgv5_M64, 61))
        table.append(x8)
        b0 = x8
        b8 = queue.pop(0)
    text = ("%d-%s-8662" % (ts, license_)).encode("utf-8")
    padding = 16 - len(text) % 16
    data = text + bytes([padding]) * padding
    output = _hgv5_le32(random_val)
    for at in range(0, len(data), 16):
        a = struct.unpack_from("<q", data, at)[0]
        b = struct.unpack_from("<q", data, at + 8)[0]
        for i in range(34):
            b = _hgv5_i64(table[i] ^ ((a & _hgv5_M64) + _hgv5__ror64(b & _hgv5_M64, 8)))
            a = _hgv5_i64((b & _hgv5_M64) ^ _hgv5__ror64(a & _hgv5_M64, 61))
        output += _hgv5_le64(a & _hgv5_M64) + _hgv5_le64(b & _hgv5_M64)
    import base64
    return base64.b64encode(output).decode()


def _hgv5_sign_playback_v5(base, values, body, now_ms, device, process_nonce, process_started,
                     rand_fn=None, ticket_max=1024):
    """返回 (url, headers)。headers 仅 khronos/helios/medusa + ss-stub/content-type。"""
    ts = _hgv5_i32(_hgv5_u32(now_ms // 1000))
    for offset in range(ticket_max):
        ticket = now_ms + offset
        vals = dict(values)
        vals["_rticket"] = str(ticket)
        query = _hgv5_encode(vals)
        if _hgv5_branch(query, body, ts, True) != 0:
            continue
        url = base + "?" + query
        qsm3 = _hgv5_sm3(query.encode("utf-8"))
        bmd5 = _hgv5_digest_md5(body) if body is not None else bytes(16)
        f13 = _hgv5_hash_f13(qsm3, bmd5, ts)
        med = _hgv5_medusa_v5(url, body, ts, device, process_nonce, process_started, rand_fn)
        headers = {
            "x-khronos": str(ts),
            "x-helios": _hgv5_helios_v5(ts),
            "x-medusa": med,
        }
        if body is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["x-ss-stub"] = _hgv5_digest_md5(body).hex().upper()
        return url, headers, query, f13
    raise RuntimeError("无法生成播放签名")


def _hgv5_encode(values):
    """与 Kotlin Signer.encode 一致：URLEncoder(UTF-8) 后 +=>%20, %7E>~。"""
    from urllib.parse import quote
    def enc(s):
        # quote(safe='') 默认把空格编成 %20，与 Java URLEncoder 后 replace('+','%20') 等价
        return quote(str(s), safe="").replace("%7E", "~").replace("%7e", "~")
    return "&".join("%s=%s" % (enc(k), enc(v)) for k, v in values.items())
# ============ V5 签名内嵌结束 ============



# v0.16.5 MobilePlayback V5 取流签名（抓包验证的合法设备身份，勿换成随机设备——服务端会拒）。
# 2026-11-16: medusaV5 message 字段6=license(非signKey) 修复后真网 6/6 成功（19KB / 5档）。
_HGV5_DEVICE = {
        "device_id": "164306932248411", "iid": "164306932252507",
        "cdid": "2e6c0bea-a371-494d-ab17-5e7ae7b70021", "version_name": "7.4.3.32",
        "channel": "vivo_8662_64", "os_version": "12", "device_type": "PGT-AN10",
    }

_HGV5_V5_UA = "com.phoenix.read/73932 (Linux; U; Android 12; zh_CN_#Hans; PGT-AN10; Build/V417IR;tt-ok/3.12.13.20)"
_HGV5_BASE = "https://api5-normal-sinfonlinea.fqnovel.com/novel/player/multi_video_model/player/v1"


def _hgv5_gzip(raw: bytes) -> bytes:
    """Java GZIPOutputStream 等价字节流（mtime=0, OS=255），保证 x-ss-stub 对齐。"""
    co = zlib.compressobj(6, zlib.DEFLATED, -15)
    de = co.compress(raw) + co.flush()
    crc = zlib.crc32(raw) & 0xffffffff
    return bytes([0x1f, 0x8b, 0x08, 0, 0, 0, 0, 0, 0, 255]) + de + struct.pack("<II", crc, len(raw) & 0xffffffff)


def _video_model_v5(video_id: str, config: Mapping[str, Any], ct_hint: int = 0) -> dict[str, Any]:
    """用 v0.16.5 MedusaV5 签名直连取流。成功返回 video_model，失败抛异常由上层兜底。"""
    bare = _text(video_id).split("@")[0].strip()
    if not bare:
        raise HongguoPluginError("v5 取流: 缺少 vid")
    content_type = _hg_content_type(bare, ct_hint)
    now = int(time.time() * 1000)
    values = {
        "aid": "8662", "app_name": "novelread", "version_code": "74332",
        "version_name": "7.4.3.32", "channel": "vivo_8662_64",
        "device_platform": "android", "device_type": "PGT-AN10",
        "os_version": "12", "update_version_code": "74332",
        "iid": _HGV5_DEVICE["iid"], "cdid": _HGV5_DEVICE["cdid"],
        "device_id": _HGV5_DEVICE["device_id"], "_rticket": str(now),
    }
    payload = {
        "biz_param": {
            "detail_page_version": 0, "device_level": 3,
            "disable_digg_stat": False, "disable_video_relate_book": False,
            "need_all_video_definition": True, "need_mp4_align": False,
            "use_os_player": False, "use_server_dns": False, "video_platform": 1024,
        },
        "mixed_video_id_map": {str(content_type): [bare]},
        "dr_scene": "player",
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body = _hgv5_gzip(raw)
    process_nonce = base64.urlsafe_b64encode(os.urandom(18)).decode("ascii").rstrip("=")
    url, headers, query, f13 = _hgv5_sign_playback_v5(
        _HGV5_BASE, values, body, now, dict(_HGV5_DEVICE), process_nonce, now)
    headers["User-Agent"] = _HGV5_V5_UA
    headers["Accept"] = "application/json"
    headers["Content-Encoding"] = "gzip"
    resp = _http().post(url, headers=headers, data=body, timeout=20)
    if resp.status_code != 200 or not resp.content:
        raise _VideoModelEmpty("v5 取流 HTTP %s / %d 字节" % (resp.status_code, len(resp.content or b"")))
    model = _model_from_response(resp, bare)
    if not model:
        raise _VideoModelEmpty("v5 取流 model 为空")
    _play_log("v5 signed %s ok (ct=%d, %d bytes)" % (bare, content_type, len(resp.content)))
    return model


# ---------------------------------------------------------------- v0.16.11 GET video_tab 兜底
# 2026-11-21: 官方 hongguoTV-kotlin v0.16.11 在 v5 主接口(POST player/v1)回空时,
# 兜底走 GET /reading/bookapi/video_tab/multi_video_model/v1/ 严格模式。真网实测:
#   POST player/v1 (device_level=3/1) -> 恒 HTTP 200 + 0 字节(上游已封);
#   GET  video_tab                    -> code=0 / 22KB / video_list 5 档 h265_hvc1(75s 正片)。
# 这条路径用同一套 V5 签名底座(body=None),无需改 Signer,故直接复用 _hgv5_sign_playback_v5。
_V5_TAB_HOSTS = (
    "api5-normal-sinfonlineb.fqnovel.com",  # PlayRetryPlan.host(0) 首选
    "api5-normal-hl.fqnovel.com",
    "api5-normal-lf.fqnovel.com",
)
_V5_TAB_PATH = "/reading/bookapi/video_tab/multi_video_model/v1/"


def _video_model_v5_tab(video_id: str, ct_hint: int = 0) -> dict[str, Any]:
    """GET video_tab 严格兜底: 精确 vid 行 + code=0 + video_list 非空, 失败抛异常交给上层。"""
    bare = _text(video_id).split("@")[0].strip()
    if not bare:
        raise HongguoPluginError("v5 tab 取流: 缺少 vid")
    now = int(time.time() * 1000)
    values = {
        "aid": "8662", "app_name": "novelread",
        "version_code": "73932", "version_name": "7.3.9.32",
        "channel": "vivo_8662_64", "device_platform": "android",
        "device_type": "PGT-AN10", "os_version": "12",
        "manifest_version_code": "73932", "update_version_code": "73932",
        "pv_player": "73932",
        "iid": _HGV5_DEVICE["iid"], "cdid": _HGV5_DEVICE["cdid"],
        "device_id": _HGV5_DEVICE["device_id"],
        # tab 接口 extra 参数(v0.16.11 tabVideoModel 原样)
        "video_id": bare, "video_id_type": "0", "device_level": "1",
        "need_all_video_definition": "1", "need_mp4_align": "0",
        "use_os_player": "0", "video_platform": "1024", "source": "0",
        "from_video_id": "",
    }
    last = ""
    for host in _V5_TAB_HOSTS:
        base = "https://" + host + _V5_TAB_PATH
        process_nonce = base64.urlsafe_b64encode(os.urandom(18)).decode("ascii").rstrip("=")
        try:
            url, headers, query, f13 = _hgv5_sign_playback_v5(
                base, values, None, now, dict(_HGV5_DEVICE), process_nonce, now)
        except Exception as exc:  # noqa: BLE001
            last = "签名失败: %s" % str(exc)[:60]
            continue
        headers["User-Agent"] = _HGV5_V5_UA
        headers["Accept"] = "application/json; charset=utf-8,application/x-protobuf"
        try:
            resp = _http().get(url, headers=headers, timeout=20)
        except Exception as exc:  # noqa: BLE001
            last = "网络异常(%s): %s" % (host.split(".")[2], str(exc)[:60])
            continue
        if resp.status_code != 200 or not resp.content:
            last = "%s HTTP %s/%dB" % (host.split(".")[2], resp.status_code,
                                        len(resp.content or b""))
            _play_log("v5 tab %s 空: %s" % (bare, last))
            continue
        # strict: code 必须为 0, 且必须精确命中 bare 这一行, video_list 非空
        try:
            payload = _json_response(resp)
            if not isinstance(payload, Mapping):
                raise ValueError("响应非对象")
            code = payload.get("code", payload.get("Code", -1))
            if code != 0:
                raise ValueError("code=%s" % code)
            data = payload.get("data") or {}
            if not isinstance(data, Mapping):
                raise ValueError("data 非对象")
            rows = data.get("video_model_data") or data
            row = rows.get(bare) if isinstance(rows, Mapping) else None
            raw_model = row.get("video_model") if isinstance(row, Mapping) else None
            if isinstance(raw_model, str):
                raw_model = json.loads(raw_model)
            if not isinstance(raw_model, Mapping):
                raise ValueError("video_model 缺失")
            if not (isinstance(raw_model.get("video_list"), (list, tuple))
                    and raw_model["video_list"]):
                raise ValueError("video_list 为空")
            model = dict(raw_model)
        except Exception as exc:  # noqa: BLE001
            last = "%s 结构异常: %s" % (host.split(".")[2], str(exc)[:60])
            _play_log("v5 tab %s reject: %s" % (bare, last))
            continue
        _play_log("v5 tab %s ok (%s, %dB, %d档)"
                  % (bare, host.split(".")[2], len(resp.content), len(model["video_list"])))
        return model
    raise _VideoModelEmpty("v5 tab 取流失败(%s)" % (last or "unknown"))


SITE = "https://hongguoduanju.com"
EPISODE_PREFIX = "hg-episode-v1:"
# 五档清晰度（显示名, 接口 definition 档位），按用户要求从高到低排列。
# 选集 id 编码为 "第N集$hg-episode-v1:<vid>@<档位>"，播放时按档位就近降级。
QUALITY_TIERS = (("超清", "1080"), ("高清", "720"), ("标准", "540"), ("流畅", "480"), ("极速", "360"))
# 取流端点(实测 2026-10-13, 游客设备/无 cookie 无 token 即可用):
#   POST /novel/player/multi_video_model/player/v1  body={"video_id":"<vid>",
#        "biz_param":{"need_all_video_definition":true}}
#   -> code=0, data.video_model.video_list 返回 5 档:
#      360p(360x640) / 480p / 540p / 720p / 1080p(1080x1920), HEVC + CENC(AES-CTR)
#   全 76 集均可取, 不区分免费/会员集。
# 关键点: need_all_video_definition 必须放进 biz_param, 放顶层只回单档(720p)。
# ★ 2026-11-10 晚: `multi_video_model/v1/` 这条老路径已整体下线 ——
#   无论什么设备号/版本号, 恒定回 HTTP 200 + 0 字节(实测 0/5);
#   换成新版 `multi_video_model/player/v1` 后立刻恢复(实测 3/5、4/4、3/4,
#   且同一个 vid 可以连续取流, 不再有"一个设备号一次"的额度)。
#   依据: 开源客户端 hongguo-player v1.2.26(Go) 用的就是这条新路径。
# 2026-11-11 更正: 旧注释"query 里不能带 iid"是 x-argus 还在用占位值时的误判。
# 真签名打通后实测: query 带 iid 完全正常(官方 App 自己就带)。回空与 iid 无关。
VIDEO_URL = "https://api5-normal-sinfonlineb.fqnovel.com/novel/player/multi_video_model/player/v1"
# 回空是偶发的(约 1/5), 换台机器重打一次就好 —— 一律用新路径, 老路径别碰。
VIDEO_HOSTS = (
    "api5-normal-sinfonlineb.fqnovel.com",
    "api5-normal-sinfonlinea.fqnovel.com",
    "api5-normal-sinfonlinec.fqnovel.com",
    "api3-normal-sinfonlinea.fqnovel.com",
    "api.fqnovel.com",
)
VIDEO_PATH = "/novel/player/multi_video_model/player/v1"
API_HOST = "https://api5-normal-sinfonlineb.fqnovel.com"
UA = "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
APP_UA = "com.phoenix.read/71332 (Linux; U; Android 16; zh_CN; 25053RT47C; Build/BP2A.250605.031.A3; Cronet/TTNetVersion:04657795 2026-01-23 QuicVersion:c67e9834 2025-09-08)"
MEDIA_UA = "com.phoenix.read/71332"

# ---------------------------------------------------------------- 官网公开直链
# 红果官网(www.hongguoduanju.com)播放页 /player/<series_id>/<vid> 的 SSR 里,
# 给搜索引擎的 <video src="/video/public/<vid>/360p.mp4"> 是一条公开直链:
#   无签名 / 无 DRM / 无需登录, video/mp4 + Accept-Ranges: bytes, 可拖动
# 官网 player.js 中写死只有 360p 一档; 1080P/720P 走受保护流, 需真机签名+登录态,
# 纯 Python 签名调 multi_video_model 会被上游拒(恒返 code=110001), 故以此为首选。
PUBLIC_SITE = "https://hongguoduanju.com"
PUBLIC_QUALITY = "360p"
PLAY_LINE = "红果┃短剧"
# 取流接口探测不到档位时的兜底线: 官网 public 直链其实是 10 秒试看片段,
# 线路名直接写清楚, 免得用户以为是正片却"点开就结束"。
PLAY_LINE_PREVIEW = "红果┃试看360p"

# ---------------------------------------------------------------- 官网完整公开兜底片源
# 2026-11-23: 上游把 App 取流全链路(v5 POST / video_tab / 直连 / 签名服务)统一改成
# HTTP 200 + 0 字节(占位签名表现) —— 这是当前"只有10秒"的真正根因。
# 依据 jackotom/hongguo-drama v8.0(2026-11-23 发的空响应修复)与能播的 hgplayer v1.2.29:
# 官网网页播放器有个公开兜底接口, 返回**完整 360p H.264** MP4 直链(非 SEO 页 10 秒预览)。
_WEBFB_ORIGIN = "https://hongguoduanju.com"   # 必须无 www(www 会 301)
_WEBFB_PATH = "/api/video/protected/fallback-play-info"
_WEBFB_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
_WEBFB_CDN_RE = re.compile(r"(^|\.)(?:qznovelvod|fqnovelvod|douyinvod)\.com$", re.I)
_HTTP_WEBFB = None
_WEBFB_CACHE: dict[str, tuple] = {}   # vid -> (url, expire_ts)
_WEBFB_TTL = 120


def _http_webfb():
    """官网兜底接口专用连接池: 不走环境代理(对齐开源实现 proxy:false + 官网真实DNS)。"""
    global _HTTP_WEBFB
    if _HTTP_WEBFB is None:
        sess = requests.Session()
        try:
            sess.trust_env = False
        except Exception:
            pass
        _HTTP_WEBFB = sess
    return _HTTP_WEBFB


def _web_fallback_url(vid: str) -> str:
    """官网完整公开兜底片源。成功返回可直接播放的完整 360p MP4 直链, 失败返回 ''。

    与 /video/public/<vid>/360p.mp4(SEO 10 秒试看)不同, 这条返回整集正片。
    只对"当前公开分集"可用, 其它 vid 会回 public_fallback_unavailable —— 属正常。
    """
    bare = _text(vid).split("@")[0].strip()
    if not bare.isdigit():
        return ""
    now = time.time()
    cached = _WEBFB_CACHE.get(bare)
    if cached and cached[1] > now + 5:
        return cached[0]
    try:
        resp = _http_webfb().post(
            _WEBFB_ORIGIN + _WEBFB_PATH,
            data=json.dumps({"item_id": bare}),
            headers={"User-Agent": _WEBFB_UA, "Accept": "application/json",
                     "Content-Type": "application/json", "Referer": _WEBFB_ORIGIN + "/"},
            timeout=8, allow_redirects=False)
        if resp.status_code != 200 or not resp.content:
            return ""
        payload = resp.json()
        if not isinstance(payload, Mapping):
            return ""
        base_resp = payload.get("base_resp")
        code = (base_resp.get("StatusCode") if isinstance(base_resp, Mapping) else None)
        if code is None:
            code = payload.get("code", -1)
        try:
            code = int(code)
        except (TypeError, ValueError):
            code = -1
        if code != 0:
            return ""
        raw_url = _text(payload.get("main_url"))
        if not raw_url.startswith("https://"):
            return ""
        parsed = urlparse(raw_url)
        if not _WEBFB_CDN_RE.search(parsed.hostname or ""):
            return ""
        try:
            expire = int(payload.get("url_expire") or 0)
        except (TypeError, ValueError):
            expire = 0
        if expire and expire <= now + 5:
            return ""
        _WEBFB_CACHE[bare] = (raw_url, now + _WEBFB_TTL)
        _play_log("web fallback %s ok (%dB, expire=%s)"
                  % (bare, len(resp.content), expire))
        return raw_url
    except Exception as exc:  # noqa: BLE001
        _play_log("web fallback %s fail: %s" % (bare, str(exc)[:60]))
        return ""


# ---------------------------------------------------------------- 账号登录
# 红果官网自身挂着番茄小说 passport 网关, 扫码登录流程:
#   get_qrcode 拿 token+二维码 -> 用「红果短剧」App 扫码并确认
#   -> check_qrconnect 轮询到 confirmed -> 跟随 redirect_url 收割 sessionid 等 cookie。
# 登录态落盘(hongguo_account.json)后注入 App 接口(cookie + x-tt-token),
# 用于解锁 >360p 的受保护流; 未登录时自动只用官网 360p 公开直链。
#
# aid/SDK 对齐官网前端实际用的 513755 / 3.4.10(参照 hongguoTV 的 WebLogin):
#   旧值 2503/3.0.16 也能出码, 但 qrcode_index_url 落到通用的 reading.snssdk.com
#   sdk-next 页, 手机扫完可能跳不到红果绑定流程; 513755 直接给
#   reading_offline/novelread/page/scan-code.html, 与红果 App 一致。
PASSPORT_AID = "513755"
PASSPORT_SDK = "3.4.10"
LOGIN_TID = "hg_login"
LOGIN_QR = "hg_login:qr"
LOGIN_APP = "hg_login:app"
LOGIN_LOGOUT = "hg_login:logout"
LOGIN_TITLE = "登录"
ACCOUNT_NAME = "hongguo_account.json"
_QR_TTL_FALLBACK = 240          # 服务端 expire_time 缺失时的二维码有效期兜底(秒)
_QR_POLL_ROUNDS = 6             # 进详情页时同步轮询次数
_QR_POLL_INTERVAL = 1.2         # 每次轮询间隔(秒)
QR_DIALOG_ID = "hg_login_qr"    # 原生扫码小窗的 dialog id

# ---------------------------------------------------------------- 账号云数据
# 观看记录 / 收藏 / 预约三类数据都在 api5-normal-sinfonlinea.fqnovel.com,
# 签名与取流同一套(x-argus/x-ladon/x-ss-stub), 额外只多一个 Cookie 头。
# 已实测: 不带 Cookie 时 code=0 + 空列表(匿名), 带登录 Cookie 才回真实数据。
ACC_HOST = "https://api5-normal-sinfonlinea.fqnovel.com"
ACC_HOSTS = (
    "https://api5-normal-sinfonlinea.fqnovel.com",
    "https://api5-normal-sinfonlineb.fqnovel.com",
)
MINE_TID = "hg_mine"            # 我的(账号 / 登录入口)
HIST_TID = "hg_hist"            # 观看记录
FAV_TID = "hg_fav"              # 我的收藏
RESV_TID = "hg_resv"            # 我的预约
_ACC_CACHE: dict[str, tuple] = {}
_ACC_CACHE_TTL = 45             # 账号列表缓存(秒): 云数据变化慢, 少打上游
_ACC_LOCK = threading.RLock()
# 真正代表"已登录"的 cookie; passport_csrf_token 之类匿名 cookie 不算
_SESSION_COOKIE_KEYS = ("sessionid", "sessionid_ss", "sid_tt", "sid_guard", "sid_ucp_v1")


_HTTP = None


def _http():
    """模块级连接池: 复用 TLS 连接, 连续翻页/取流明显更快"""
    global _HTTP
    if _HTTP is None:
        _HTTP = requests.Session()
        try:
            _HTTP.headers.update({"User-Agent": UA})
            adapter = _HTTP.adapters.get("https://")
            if adapter is not None:
                adapter.pool_maxsize = 16
        except Exception:
            pass
    return _HTTP


_HTTP_STATIC = None


def _http_static():
    """不带浏览器 UA 的连接池, 专抓官网 SSR。

    ★ 官网 CDN 按 UA 分流: 浏览器 UA 走 SSR 回源(0.9~1.1s, 响应体 180~227KB 抖动),
    非浏览器 UA 直接吃静态缓存(稳定 0.18~0.32s, 恒定 184KB)。
    两版 loaderData 的正文数据完全一致, 只有 req.userAgent / uuid / 时间戳 /
    libraConfig 开关这类元信息不同 —— 首页 homeSections 的 36 条、顺序、sid 全部相同。
    所以抓 SSR 时故意不发浏览器 UA, 首页从 0.94s 稳定到 0.2s。
    """
    global _HTTP_STATIC
    if _HTTP_STATIC is None:
        sess = requests.Session()
        try:
            sess.trust_env = False
            # 只摘掉 UA, 保留 Accept-Encoding(gzip/br) 等默认头, 否则响应体不压缩更慢
            sess.headers.pop("User-Agent", None)
            adapter = sess.adapters.get("https://")
            if adapter is not None:
                adapter.pool_maxsize = 16
        except Exception:
            pass
        _HTTP_STATIC = sess
    return _HTTP_STATIC


def _public_media_url(video_id: str) -> str:
    vid = _text(video_id).split("@")[0].strip()
    return "%s/video/public/%s/%s.mp4" % (PUBLIC_SITE, vid, PUBLIC_QUALITY) if vid.isdigit() else ""


def _public_ok(url: str) -> bool:
    """轻量 HEAD 校验公开直链是否存在(个别 vid 可能没有公开文件)"""
    if not url:
        return False
    try:
        r = _http().head(url, headers={"User-Agent": UA, "Referer": PUBLIC_SITE + "/"},
                         timeout=2.5, allow_redirects=False)
        return r.status_code in (200, 206)
    except Exception:
        return False




class _HongguoLogin:
    """扫码登录状态机 + 凭证落盘(线程安全)。模块级单例见 _LOGIN。

    二维码内容就是服务端下发的 qrcode_index_url(含 token, uc_sdk=scan-auth),
    手机用「红果短剧」App 扫它 -> APP 内点确认 -> 本端轮询到 confirmed,
    再跟随 redirect_url 收割 sessionid 等 cookie 落盘。
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._make_lock = threading.Lock()   # 并发补码只放一个线程去请求
        self._fail_at = 0.0                  # 上次取码失败时刻(节流用)
        self._fail_msg = ""
        self._sess = None
        self.token = ""
        self.qr_b64 = ""
        self.qr_bytes = b""
        self.qr_url = ""
        self.prompt_text = ""
        self.created = 0.0
        self.expire = 0
        self.cookies = {}
        self.user = {}
        self._loaded = False
        self._checked_at = 0.0
        self.last_raw = {}
        self.scanned_at = 0.0        # 首次检测到「已扫码待确认」的时刻
        self._poll_lock = threading.Lock()
        self._poll_at = 0.0          # 上一次真正问服务端的时间(节流用)

    # ---------------------------------------------------------- 落盘

    def _path(self):
        try:
            base = os.path.dirname(os.path.abspath(__file__))
        except Exception:
            base = ""
        if not base or not os.path.isdir(base):
            base = os.getcwd()
        return os.path.join(base, ACCOUNT_NAME)

    def load(self):
        """读登录凭证。

        首次读盘后 `_loaded` 就置真；但如果此刻还没有凭证，
        之后仍会每 3 秒重看一次文件 —— 扫码登录完成时会直接写盘，
        这样源不用重启就能拿到登录态（进程内模块只加载一次，不能只读一次）。
        """
        with self._lock:
            now = time.time()
            if self._loaded and self.cookies:
                return
            if self._loaded and (now - self._checked_at) < 3.0:
                return
            self._loaded = True
            self._checked_at = now
            try:
                with open(self._path(), encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, Mapping):
                    self.cookies = dict(data.get("cookies") or {})
                    self.user = dict(data.get("user") or {})
            except Exception:
                pass

    def save(self):
        with self._lock:
            try:
                tmp = self._path() + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump({"cookies": self.cookies, "user": self.user,
                               "saved_at": int(time.time())}, fh,
                              ensure_ascii=False, indent=1)
                os.replace(tmp, self._path())
            except Exception:
                pass

    def logout(self):
        with self._lock:
            self.cookies = {}
            self.user = {}
            self.token = ""
            self.qr_b64 = ""
            self.qr_bytes = b""
            self._sess = None
            try:
                os.remove(self._path())
            except OSError:
                pass
        # 账号云数据(记录/收藏/预约)全部失效，别把上一个号的数据留在缓存里
        try:
            _acc_cache_clear()
        except Exception:
            pass

    # ---------------------------------------------------------- 凭证

    def logged_in(self):
        self.load()
        with self._lock:
            if any(self.cookies.get(k) for k in _SESSION_COOKIE_KEYS):
                return True
            # 兜底: 个别账号只下发 uid_tt, 拿不到 sessionid 系列, 有用户资料也算登录态
            return bool(self.cookies) and bool(self.user.get("uid"))

    def cookie_header(self):
        self.load()
        with self._lock:
            if not self.cookies:
                return ""
            return "; ".join("%s=%s" % (k, v) for k, v in self.cookies.items())

    def app_token(self):
        """App 接口用的 x-tt-token; web 登录态下退化为 sid_tt/sessionid。"""
        self.load()
        with self._lock:
            for key in ("x-tt-token", "sid_tt", "sessionid_ss", "sessionid"):
                value = self.cookies.get(key)
                if value:
                    return str(value)
            return ""

    def display(self):
        self.load()
        with self._lock:
            return dict(self.user or {})

    # ---------------------------------------------------------- passport

    def _session(self):
        if self._sess is None:
            sess = requests.Session()
            sess.headers.update({"User-Agent": UA, "Referer": SITE + "/"})
            # 官网是境内直连站点, 别让本机 http_proxy 劫持扫码/轮询这类回环敏感请求
            try:
                sess.trust_env = False
            except Exception:
                pass
            self._sess = sess
        return self._sess

    @staticmethod
    def _params(extra=None):
        p = {"aid": PASSPORT_AID, "language": "zh", "account_sdk_source": "web",
             "passport_jssdk_version": PASSPORT_SDK, "passport_jssdk_type": "normal",
             "is_from_ttaccountsdk": "1"}
        if extra:
            p.update(extra)
        return p

    def _csrf(self):
        """官网 passport 要求把 csrf cookie 同时放进 x-tt-passport-csrf-token 头。"""
        try:
            jar = self._session().cookies
            for key in ("passport_csrf_token", "passport_csrf_token_default"):
                value = jar.get(key)
                if value:
                    return str(value)
        except Exception:
            pass
        return ""

    def _pg(self, path, extra=None, timeout=20, allow_redirects=False):
        headers = {}
        csrf = self._csrf()
        if csrf:
            headers["x-tt-passport-csrf-token"] = csrf
        return self._session().get(SITE + path, params=self._params(extra),
                                   headers=headers or None, timeout=timeout,
                                   allow_redirects=allow_redirects)

    def new_qrcode(self, force=False):
        """生成二维码; 未过期且未确认的 token 直接复用, 免得重进详情页把二维码刷掉。"""
        with self._lock:
            fresh = (time.time() - self.created) < (self.expire or _QR_TTL_FALLBACK)
            if not force and self.token and self.qr_bytes and fresh:
                return True
        resp = self._pg("/passport/web/get_qrcode/",
                        {"next": SITE + "/", "need_logo": "true"}, timeout=20)
        try:
            payload = resp.json() or {}
        except Exception as exc:
            raise HongguoPluginError("二维码接口返回非 JSON(HTTP %s)" % resp.status_code) from exc
        data = payload.get("data") or {}
        if payload.get("message") not in (None, "", "success") or data.get("error_code") \
                or not data.get("token"):
            raise HongguoPluginError(
                "二维码获取失败: %s" % (data.get("description") or data.get("error_code")
                                     or payload.get("message") or "未知原因"))
        raw = b""
        encoded = str(data.get("qrcode") or "")
        # 服务端两种格式都出现过: 裸 base64 / data:image/png;base64,xxx
        if "base64," in encoded:
            encoded = encoded.split("base64,", 1)[1]
        try:
            raw = base64.b64decode(encoded)
        except Exception:
            raw = b""
        prompt = ""
        try:
            copy = json.loads(data.get("copywriting") or "{}")
            prompt = str(copy.get("desc") or "")
            # 去掉服务端富文本标记: [color=red]..[/] 之类
            prompt = re.sub(r"\[[^\[\]]{0,24}\]", "", prompt).strip()
        except Exception:
            prompt = ""
        with self._lock:
            self.token = str(data.get("token"))
            self.qr_b64 = base64.b64encode(raw).decode("ascii") if raw else ""
            self.qr_bytes = raw or self.qr_bytes
            self.qr_url = str(data.get("qrcode_index_url") or "")
            # ★ 这个码是 passport 的「身份验证」码，用**红果短剧 App**扫（老版 App/第三方壳会报"未识别"）；
            #   服务端 prompt 写的是"请使用抖音 APP 扫码验证"，实测红果 App 能扫，故不采用服务端文案。
            self.prompt_text = "请用「红果短剧」App 扫一扫，然后在手机上确认登录"
            self.created = time.time()
            # ★ 换新码必须清掉「已扫码」的标记：旧实现从不重置 scanned_at，
            #   一旦某次检测到 scanned，awaiting_confirm() 会在 240 秒内一直为真，
            #   于是 qr_fresh() 恒真、png_now() 拒绝补码 —— 过期废码被锁死在页面上。
            self.scanned_at = 0.0
            # expire_time 是**绝对时间戳**(秒)，不是时长；实测有效期只有 ~55 秒，
            # 所以这里统一折算成剩余秒数，UI 据此决定何时刷新。
            try:
                expire_at = int(data.get("expire_time") or 0)
            except Exception:
                expire_at = 0
            if expire_at > 1_000_000_000:
                self.expire = max(expire_at - int(time.time()), 0)
            else:
                self.expire = expire_at if 0 < expire_at <= 600 else 0
        return True

    def check(self):
        """轮询一次扫码状态; confirmed 时收割 cookie 并落盘。

        官方 status 是数字串(3=已确认, 5=过期/拒绝), 也有文字形式, 这里统一归一化成
        new / scanned / confirmed / expired 四态给 UI 用。
        """
        with self._lock:
            token = self.token
        if not token:
            return {"status": "none"}
        try:
            resp = self._pg("/passport/web/check_qrconnect/",
                            {"next": SITE + "/", "token": token}, timeout=15)
            payload = resp.json() or {}
            data = payload.get("data") or {}
            # 留着原始返回: "手机点了确认但本端没反应"这类问题只能看服务端到底说了什么
            self.last_raw = {"http": resp.status_code, "payload": payload}
        except Exception as exc:
            self.last_raw = {"error": repr(exc)[:160]}
            return {"status": "error", "message": str(exc)[:60]}
        if data.get("error_code"):
            self._drop_qr(token)
            return {"status": "expired", "error_code": data.get("error_code")}
        state = str(data.get("status") or "new").strip().lower()
        redirect = str(data.get("redirect_url") or "")
        if state in ("5", "4", "expired", "cancel", "canceled", "refuse", "refused"):
            self._drop_qr(token)
            return {"status": "expired"}
        if state in ("3", "confirmed", "complete", "success") or redirect:
            self._harvest(redirect)
            if self.logged_in():
                return {"status": "confirmed", "user": self.display()}
            return {"status": "error", "message": "手机已确认, 但没换到登录态, 请重新扫码"}
        if state in ("1", "2", "scanned", "scan", "waiting_confirm", "confirm"):
            if not self.scanned_at:
                self.scanned_at = time.time()
            return {"status": "scanned"}
        return {"status": "new"}

    def awaiting_confirm(self, window=240.0):
        """已经扫过了、只在等手机点确认。

        ★ 这时候**绝不能换码**：换 token 会让手机上那个"确认"作废，
        用户看起来就是"我点了确认，电视端没反应"。二维码本身只有 ~53 秒，
        而扫码+确认经常超过它，所以必须给这段等待单独延长。
        """
        if not self.scanned_at:
            return False
        if self.logged_in():
            return False
        return (time.time() - self.scanned_at) < window

    def _drop_qr(self, token):
        """只废掉 token，**保留最后一帧图**。

        旧实现连 qr_bytes 一起清空，于是「过期 → 清图」和「宿主来拉图」之间
        就出现空窗，端点回 404 "no qrcode"，宿主直接把这段字渲染出来了。
        png_now() 会按 token/有效期判断要不要补新码，旧图留着只作兜底显示。
        """
        with self._lock:
            if self.token == token:
                self.token = ""
                self.qr_b64 = ""

    def _harvest(self, redirect_url):
        """跟随 redirect 收割 cookie(与取二维码同一个 session), 再取用户资料。"""
        sess = self._session()
        if redirect_url:
            try:
                target = redirect_url
                if target.startswith("/"):
                    target = SITE + target
                if target.startswith(("https://", "http://")):
                    sess.get(target, timeout=20, allow_redirects=True)
            except Exception:
                pass
        try:
            cookies = {k: v for k, v in sess.cookies.get_dict().items() if v}
        except Exception:
            cookies = {}
        if cookies:
            with self._lock:
                self.cookies = dict(cookies)
        # 换了账号 -> 记录/收藏/预约缓存必须清空
        try:
            _acc_cache_clear()
        except Exception:
            pass
        profile = self._fetch_profile()
        with self._lock:
            if profile:
                self.user = profile
            self.token = ""
            self.qr_bytes = b""
            self.qr_b64 = ""
        self.save()

    def _fetch_profile(self):
        """优先用 App 账号接口(带登录 Cookie)取 uid/昵称, 失败退回官网 account/info。"""
        try:
            info = _acc_profile() or {}
        except Exception:
            info = {}
        if info.get("uid") or info.get("name"):
            return info
        try:
            resp = self._pg("/passport/account/info/v2/", {"next": SITE + "/"}, timeout=15)
            data = (resp.json() or {}).get("data") or {}
            name = data.get("name") or data.get("screen_name") or data.get("nickname")
            if name:
                return {"uid": str(data.get("user_id") or data.get("uid") or ""),
                        "name": str(name),
                        "avatar": str(data.get("avatar_url") or data.get("avatar") or "")}
        except Exception:
            pass
        return {}

    # ---------------------------------------------------------- 二维码图片

    def qr_bytes_now(self):
        with self._lock:
            return self.qr_bytes or b""

    def qr_fresh(self):
        if self.awaiting_confirm():
            # 已扫码等确认: 图还能用就继续用, 只靠"换不换码"这一个开关保护这次确认
            with self._lock:
                return bool(self.qr_bytes) and bool(self.token)
        with self._lock:
            return bool(self.qr_bytes) and bool(self.token) and \
                (time.time() - self.created) < (self.expire or _QR_TTL_FALLBACK)

    def png_now(self, make=True, force=False):
        """取当前二维码 PNG；手头没有(或已过期)就**现场补一张**。

        ★ 这是当初「点扫码登录跳网页显示 no qrcode」的根因：
        宿主加载列表封面 / 详情页海报时就会来拉 `/login/qr.png`，
        而那时从没走过 `new_qrcode()`（第一次进「我的」尤为典型），
        旧实现直接回 404 文本，宿主把 "no qrcode" 当图片渲染到网页里。
        现在改为按需补码，并且失败也回一张占位图，绝不再吐纯文本。

        force=True 用于自助页面倒计时快到点时强制换新码（旧码马上就废，换掉更划算）。
        """
        if not force and self.qr_fresh():
            return self.qr_bytes_now(), ""
        if not make:
            return self.qr_bytes_now(), ""
        # 已扫待确认: 就算调用方要求换码也不换, 否则手机上的"确认"会对着一个失效 token
        if self.awaiting_confirm() and self.qr_bytes_now():
            return self.qr_bytes_now(), ""
        with self._make_lock:
            if not force and self.qr_fresh():           # 双检: 并发请求只让一个去要码
                return self.qr_bytes_now(), ""
            now = time.time()
            if self._fail_msg and (now - self._fail_at) < 4.0:
                return self.qr_bytes_now(), self._fail_msg   # 刚失败过, 别把宿主拖死
            try:
                self.new_qrcode(force=True)
            except Exception as exc:
                self._fail_at = time.time()
                self._fail_msg = str(exc)[:120]
                return self.qr_bytes_now(), self._fail_msg
            if self.qr_fresh():
                self._fail_msg = ""
                return self.qr_bytes_now(), ""
            self._fail_at = time.time()
            self._fail_msg = "二维码接口没返回图片"
            return self.qr_bytes_now(), self._fail_msg

    def poll_once(self, min_interval=1.2):
        """给 HTTP 端点用的节流轮询。

        ★ 这是「手机确认了但本端还在倒计时」的根因：
        `/login/state` 以前只回本地快照（token 剩余秒数），**从不问服务端**。
        网页里没有人调用 check()，于是 status 永远停在 new，
        手机点了确认也不会变——因为根本没人在等那个确认。
        现在状态端点自己也轮询，多标签页并发时只放一个出去。
        """
        now = time.time()
        with self._poll_lock:
            if now - self._poll_at < min_interval:
                return None
            self._poll_at = now
        try:
            return self.check()
        except Exception as exc:
            return {"status": "error", "message": str(exc)[:80]}

    def debug_state(self):
        """诊断快照: /login/state 用, 方便在宿主进程里确认二维码到底有没有生成。

        顺带**真的去问一次服务端**（poll_once 节流），否则网页永远发现不了"手机已确认"。
        """
        self.load()
        status = "new"
        message = ""
        if self.token and not self.logged_in():
            result = self.poll_once()
            if result:
                status = str(result.get("status") or "new")
                message = str(result.get("message") or "") or str(result.get("error_code") or "")
            elif self.scanned_at:
                status = "scanned"          # 节流命中: 沿用"已扫过"的事实, 别把提示打回 new
        with self._lock:
            left = 0
            if self.token:
                left = int((self.expire or _QR_TTL_FALLBACK) - (time.time() - self.created))
            return {
                "logged": self.logged_in(),
                "user": self.user.get("name") or "",
                "token": (self.token[:8] + "…") if self.token else "",
                "qr_bytes": len(self.qr_bytes),
                "left": max(left, 0),
                "cookies": len(self.cookies),
                "status": status if not self.logged_in() else "confirmed",
                "message": message,
                "scanned": bool(self.scanned_at),
                "last_error": self._fail_msg,
                "last_raw": self.last_raw,
            }


_LOGIN = _HongguoLogin()


# ---------------------------------------------------------------- 宿主原生 UI
# 无名影视 bridge 的 /hook/ui 协议（汽水音乐扫码登录用的同一条通道）：
#   POST dialog{id,dialog,title,texts,images[纯base64 PNG],buttons} -> 原生小窗
#   POST dismiss{dialog} 关窗, POST toast{msg} 轻提示
# 扫码登录借此弹窗：二维码直接显示在电视上，手机扫完自动关窗并提示。
def _bridge_port() -> int:
    try:
        import base.spider as _bs
        return int(getattr(_bs, "PROXY_PORT", 0) or 0)
    except Exception:
        return 0


def _ui_send(event, timeout=3.0) -> bool:
    port = _bridge_port()
    if not port:
        return False
    try:
        data = json.dumps(event, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            "http://127.0.0.1:%d/hook/ui" % port, data=data,
            headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return getattr(response, "status", 200) == 200
    except Exception:
        return False


def _ui_toast(message) -> bool:
    try:
        return _ui_send({"kind": "toast", "msg": str(message)})
    except Exception:
        return False


def _ui_show_qr(image, note=""):
    texts = ["用手机「红果短剧」App 扫一扫（老版/第三方壳会报\"未识别\"）",
             "扫完在手机上点「确认登录」，本窗口会自动关闭",
             "登录后可同步观看记录、收藏与预约"]
    if note:
        texts.insert(0, note)
    return _ui_send({
        "kind": "dialog", "id": QR_DIALOG_ID, "dialog": QR_DIALOG_ID,
        "title": "扫码登录红果短剧", "texts": texts,
        "images": [image], "buttons": [],
    })


def _ui_qr_window(force=True) -> bool:
    """弹原生扫码小窗；手机确认后自动关窗 + Toast。宿主不支持时返回 False。

    这个码的有效期只有 ~55 秒（服务端 expire_time 是绝对时间戳），
    过期后自动换新码重新弹窗，最多刷新 5 轮，免得用户还没掏出手机就失效。
    """
    if _LOGIN.logged_in():
        user = _LOGIN.display()
        _ui_toast("已登录" + ((" · " + user.get("name", "")) if user.get("name") else ""))
        return True
    try:
        _LOGIN.new_qrcode(force=force)
    except Exception as exc:
        _ui_toast("二维码获取失败: %s" % str(exc)[:60])
        return False
    image = _LOGIN.qr_b64
    if not image:
        return False
    if not _ui_show_qr(image):
        return False

    def watcher():
        refreshes = 0
        while True:
            time.sleep(2.0)
            try:
                state = str((_LOGIN.check() or {}).get("status"))
            except Exception:
                state = ""
            if _LOGIN.logged_in():
                _acc_cache_clear()
                _ui_send({"kind": "dismiss", "dialog": QR_DIALOG_ID})
                user = _LOGIN.display()
                _ui_toast("红果登录成功" + ((" · " + user.get("name", "")) if user.get("name") else ""))
                return
            if state in ("expired", "none"):
                refreshes += 1
                if refreshes > 5:
                    _ui_send({"kind": "dismiss", "dialog": QR_DIALOG_ID})
                    _ui_toast("二维码多次过期，请重新点「扫码登录」")
                    return
                try:
                    _LOGIN.new_qrcode(force=True)
                    fresh = _LOGIN.qr_b64
                except Exception:
                    fresh = ""
                if not fresh:
                    _ui_send({"kind": "dismiss", "dialog": QR_DIALOG_ID})
                    _ui_toast("二维码刷新失败，请重新点「扫码登录」")
                    return
                _ui_show_qr(fresh, "二维码已刷新为最新，请重新扫这一张")

    threading.Thread(target=watcher, name="hg-login-qr", daemon=True).start()
    return True





_HTML_FETCH_ATTEMPTS = 3

_HTML_FETCH_BACKOFF_SECONDS = 1.5

_RANGE_FETCH_ATTEMPTS = 3

_RANGE_FETCH_BACKOFF_SECONDS = 0.8

class HongguoPluginError(RuntimeError):
    pass

def _text(value: Any) -> str:
    return str(value or "").strip()

def _first(*values: Any) -> str:
    for value in values:
        if isinstance(value, (list, tuple)):
            result = _first(*value)
        elif isinstance(value, Mapping):
            result = _first(
                value.get("url"),
                value.get("uri"),
                value.get("src"),
                value.get("download_url"),
                value.get("main_url"),
                value.get("backup_url"),
                value.get("backup_url_1"),
                value.get("play_addr"),
                value.get("url_list"),
            )
        else:
            result = _text(value)
        if result:
            return result
    return ""

def _json_response(response: requests.Response) -> Any:
    response.raise_for_status()
    try:
        return response.json()
    except ValueError as exc:
        raise HongguoPluginError("上游响应不是 JSON") from exc



def _decode_media_url(text: str) -> str:
    """把媒体地址规范化：部分条目的 main_url 是 **base64 编码的 URL**。

    实测有的剧返回 `aHR0cHM6Ly92OTUtYmpiLXJlYWRpbmctdmlkZW8ucXpub3ZlbHZvZC5jb20v…`，
    直接丢给 requests 就是 `Invalid URL` → 本机串流回 502 → 播放器跳集/换线路。
    这里统一解码，解不出 http(s) 就原样返回。
    """
    value = _text(text).strip()
    if not value or value.startswith("http://") or value.startswith("https://"):
        return value
    if len(value) < 16:
        return value
    padded = value + "=" * (-len(value) % 4)
    for decoder in (base64.b64decode, base64.urlsafe_b64decode):
        try:
            decoded = decoder(padded).decode("utf-8", "ignore").strip()
        except Exception:
            continue
        if decoded.startswith("http://") or decoded.startswith("https://"):
            return decoded
    return value

def _media_url(item: Mapping[str, Any]) -> str:
    """取可用的媒体地址（顺带解 base64，跳过解不出来的候选）。"""
    for key in ("main_url", "backup_url", "backup_url_1", "play_addr", "url"):
        raw = _text(item.get(key)).strip()
        if not raw:
            continue
        fixed = _decode_media_url(raw)
        if fixed.startswith("http://") or fixed.startswith("https://"):
            return fixed
    return _first(item.get("main_url"), item.get("backup_url"),
                  item.get("backup_url_1"), item.get("play_addr"), item.get("url"))

def _media_alts(item: Mapping[str, Any]) -> list:
    """同一档的备用节点地址（main 403 时用来自动换 CDN，不用重新取流）。"""
    out = []

    def push(raw):
        fixed = _decode_media_url(_text(raw))
        if fixed.startswith(("http://", "https://")) and fixed not in out:
            out.append(fixed)

    for key in ("backup_url", "backup_url_1", "backup_url_2", "back_url"):
        push(item.get(key))
    addr = item.get("play_addr")
    if isinstance(addr, Mapping):
        for key in ("backup_url", "backup_url_1", "backup_url_2"):
            push(addr.get(key))
        for raw in (addr.get("url_list") or []):
            push(raw)
    return out


def _spade_value(item: Mapping[str, Any]) -> str:
    encrypt_info = item.get("encrypt_info")
    if not isinstance(encrypt_info, Mapping):
        encrypt_info = {}
    return _first(item.get("spade_a"), encrypt_info.get("spade_a"))

def _spade_direct(text: str) -> bytes | None:
    """对齐 node 的 T20()：把一段文本当密钥本体读。

    十六进制优先，其次 base64；只有长度落在 16/24/32（AES-128/192/256）才认。
    """
    value = (text or "").strip()
    if not value:
        return None
    if len(value) % 2 == 0 and all(char in "0123456789abcdefABCDEF" for char in value):
        try:
            raw = binascii.unhexlify(value)
        except (ValueError, binascii.Error):
            raw = b""
        if len(raw) in (16, 24, 32):
            return raw
    try:
        raw = _b64(value + "=" * (-len(value) % 4))
    except Exception:  # noqa: BLE001 - base64 失败就当不是密钥
        return None
    return raw if len(raw) in (16, 24, 32) else None


def _yqt(value: int) -> int:
    """node 的 Yqt()：'0'-'9' -> 0-9，'a'-'z' -> 10-35，其它 -1。"""
    if 48 <= value <= 57:
        return value - 48
    if 97 <= value <= 122:
        return value - 97 + 10
    return -1


def _spade_payload(spade: str) -> str:
    """对齐 node 的 qqt()：解出 spade_a 里包裹的「payload + type」。

    布局：三字节异或出偏移 c，type_len = c-48，data_len = len-c+47；
    真正的内容在原始串的 [1, 1+data_len) 段，先按 zqt(..., t=null, n=0)
    做交替种子异或还原，再用首字符解码出 payload 的截取长度。
    """
    raw = _b64((spade or "").strip() + "=" * (-len(spade or "") % 4))
    if len(raw) < 5:
        return ""
    magic = (raw[0] ^ raw[1] ^ raw[2]) & 0xFF
    type_len = magic - 48
    data_len = len(raw) - magic + 47
    if type_len < 1 or data_len < 1 or 1 + data_len > len(raw):
        return ""
    if len(raw) - type_len - 2 < 0:
        return ""
    body = bytearray(raw[1 : 1 + data_len])
    seed_left, seed_right = 85, 250
    for index in range(len(body)):
        value = body[index]
        if index & 1:
            previous = seed_left
            seed_left = value
        else:
            previous = seed_right
            seed_right = value
        body[index] = ((previous ^ value) - 21 - bin(index).count("1")) & 0xFF
    head = _yqt(body[0])
    if head < 0 or data_len - head < 2:
        return ""
    begin = 1
    size = data_len - head - 1
    return bytes(body[begin : begin + size]).decode("utf-8", "ignore")


def derive_content_key(spade_b64: str) -> bytes:
    direct = _spade_direct(spade_b64)
    if direct:
        return direct
    payload = _spade_payload(spade_b64)
    if payload:
        direct = _spade_direct(payload)
        if direct:
            return direct
    raise HongguoPluginError("spade_a 密钥材料无效")

def _find_box(data: memoryview, fourcc: bytes, start: int) -> tuple[int, int]:
    for index in range(max(4, start), len(data) - 4):
        if data[index : index + 4] != fourcc:
            continue
        size = struct.unpack(">I", data[index - 4 : index])[0]
        if size == 1 and index + 12 <= len(data):
            size = struct.unpack(">Q", data[index + 4 : index + 12])[0]
        if 8 <= size <= 5_000_000 and index - 4 + size <= len(data):
            return index - 4, size
    return -1, 0

def _box_body(data: memoryview, fourcc: bytes, start: int) -> memoryview | None:
    offset, size = _find_box(data, fourcc, start)
    return data[offset + 8 : offset + size] if offset >= 0 else None

def _parse_track(
    moov: memoryview,
    track_offset: int,
) -> tuple[list[int], list[int], list[int], list[int], int, int] | None:
    if track_offset < 0:
        return None
    stbl_offset, _ = _find_box(moov, b"stbl", track_offset + 8)
    if stbl_offset < 0:
        return None
    stsz = _box_body(moov, b"stsz", stbl_offset)
    stco = _box_body(moov, b"stco", stbl_offset)
    co64 = _box_body(moov, b"co64", stbl_offset)
    stsc = _box_body(moov, b"stsc", stbl_offset)
    saiz = _box_body(moov, b"saiz", stbl_offset)
    saio = _box_body(moov, b"saio", stbl_offset)
    if any(value is None for value in (stsz, stsc, saiz, saio)) or (
        stco is None and co64 is None
    ):
        return None
    assert stsz is not None and stsc is not None
    assert saiz is not None and saio is not None
    default_size = struct.unpack(">I", stsz[4:8])[0]
    sample_count = struct.unpack(">I", stsz[8:12])[0]
    sizes = (
        [default_size] * sample_count
        if default_size
        else [
            struct.unpack(">I", stsz[12 + index * 4 : 16 + index * 4])[0]
            for index in range(sample_count)
        ]
    )
    chunk_table = stco if stco is not None else co64
    assert chunk_table is not None
    chunk_count = struct.unpack(">I", chunk_table[4:8])[0]
    chunk_width = 4 if stco is not None else 8
    offsets = [
        int.from_bytes(
            chunk_table[
                8 + index * chunk_width : 8 + (index + 1) * chunk_width
            ],
            "big",
        )
        for index in range(chunk_count)
    ]
    entry_count = struct.unpack(">I", stsc[4:8])[0]
    entries = [
        (
            struct.unpack(">I", stsc[8 + index * 12 : 12 + index * 12])[0],
            struct.unpack(">I", stsc[12 + index * 12 : 16 + index * 12])[0],
        )
        for index in range(entry_count)
    ]
    chunk_samples = [0] * chunk_count
    for index, (first_chunk, samples_per_chunk) in enumerate(entries):
        end = entries[index + 1][0] - 1 if index + 1 < len(entries) else chunk_count
        for chunk in range(first_chunk - 1, min(end, chunk_count)):
            chunk_samples[chunk] = samples_per_chunk
    saiz_flags = int.from_bytes(saiz[1:4], "big")
    saiz_cursor = 12 if saiz_flags & 1 else 4
    if len(saiz) < saiz_cursor + 5:
        return None
    default_aux_size = saiz[saiz_cursor]
    aux_count = struct.unpack(">I", saiz[saiz_cursor + 1 : saiz_cursor + 5])[0]
    aux_sizes = (
        [default_aux_size] * aux_count
        if default_aux_size
        else [
            int(saiz[saiz_cursor + 5 + index])
            for index in range(aux_count)
            if saiz_cursor + 5 + index < len(saiz)
        ]
    )
    if len(aux_sizes) != aux_count:
        return None
    saio_flags = int.from_bytes(saio[1:4], "big")
    saio_cursor = 12 if saio_flags & 1 else 4
    offset_width = 8 if saio[0] == 1 else 4
    if len(saio) < saio_cursor + 4 + offset_width:
        return None
    entry_count = int.from_bytes(saio[saio_cursor : saio_cursor + 4], "big")
    if entry_count < 1:
        return None
    aux_offset = int.from_bytes(
        saio[saio_cursor + 4 : saio_cursor + 4 + offset_width],
        "big",
    )
    return sizes, offsets, chunk_samples, aux_sizes, aux_offset, sample_count

def _replace_fourcc(data: bytearray, old: bytes, new: bytes) -> None:
    position = 0
    while True:
        position = data.find(old, position)
        if position < 0:
            return
        data[position : position + len(old)] = new
        position += len(new)

def _replace_sinf(data: bytearray, fourcc: bytes = b"sinf") -> None:
    position = 0
    while True:
        position = data.find(fourcc, position)
        if position < 0:
            return
        if position >= 4:
            size = struct.unpack(">I", data[position - 4 : position])[0]
            end = position - 4 + size
            # 上限放到 4MB：长视频的 senc 可达数十 KB（每样本 8 字节 IV）
            if 8 <= size < 0x400000 and end <= len(data):
                data[position : position + 4] = b"free"
                data[position + 4 : end] = b"\x00" * max(0, end - position - 4)
                position = end
                continue
        position += 4

def _neutralize_cenc(moov: bytearray) -> None:
    """失效 moov 内全部 CENC 盒子 (sinf/senc/saiz/saio)。

    只把 fourcc 改成 free 并清零内容、不动盒子尺寸，避免挪动文件偏移
    (stco 指向 mdat 的绝对位置，删盒子会导致全部偏移失效)。
    播放器见到有效 senc/saiz/saio 会判定轨道仍加密、无密钥二次"解密" → 花屏。
    """
    for box in (b"sinf", b"senc", b"saiz", b"saio"):
        _replace_sinf(moov, box)

def decrypt_mp4_cenc(data: bytes, content_key: bytes) -> bytes:
    if len(content_key) != 16:
        raise HongguoPluginError("CENC 密钥长度错误")
    result = bytearray(data)
    if len(result) < 16:
        raise HongguoPluginError("MP4 数据过短")
    moov_start, moov_size = _find_box(memoryview(result), b"moov", 0)
    if moov_start < 0 or moov_size < 8:
        raise HongguoPluginError("MP4 moov 越界")
    moov = memoryview(result)[moov_start : moov_start + moov_size]
    tracks: list[int] = []
    track_search = 0
    while True:
        track, track_size = _find_box(moov, b"trak", track_search)
        if track < 0:
            break
        tracks.append(track)
        track_search = track + max(track_size, 8)
    decrypted_samples = 0
    for track in tracks:
        parsed = _parse_track(moov, track)
        if parsed is None:
            continue
        sizes, offsets, chunk_counts, aux_sizes, aux_offset, sample_count = parsed
        aux_size = sum(max(size, 8) for size in aux_sizes)
        if not sample_count or aux_offset < 0 or aux_offset + aux_size > len(result):
            continue
        aux = result[aux_offset : aux_offset + aux_size]
        sample_index = 0
        aux_index = 0
        for chunk_index, chunk_offset in enumerate(offsets):
            current = chunk_offset
            for _ in range(chunk_counts[chunk_index]):
                if sample_index >= sample_count or sample_index >= len(sizes):
                    break
                size = sizes[sample_index]
                if current + size > len(result):
                    raise HongguoPluginError("MP4 样本越界")
                if sample_index >= len(aux_sizes):
                    raise HongguoPluginError("MP4 辅助信息数量不足")
                entry_size = max(aux_sizes[sample_index], 8)
                iv = bytes(aux[aux_index : aux_index + min(entry_size, 8)]).ljust(
                    8, b"\0"
                ) + b"\0" * 8
                result[current : current + size] = _aes_ctr_decrypt(
                    content_key, iv, bytes(result[current : current + size])
                )
                current += size
                sample_index += 1
                aux_index += entry_size
                decrypted_samples += 1
    if not decrypted_samples:
        raise HongguoPluginError("MP4 没有可解密的 CENC 样本")
    moov_buffer = bytearray(result[moov_start : moov_start + moov_size])
    _replace_fourcc(moov_buffer, b"encv", b"hvc1")
    _replace_fourcc(moov_buffer, b"enca", b"mp4a")
    _neutralize_cenc(moov_buffer)
    result[moov_start : moov_start + moov_size] = moov_buffer
    return bytes(result)

MEDIA_HEADERS = {"User-Agent": MEDIA_UA, "Referer": "https://novel.snssdk.com/"}

_STREAM_PORT_RANGE = (9990, 10000)
_STREAM_CHUNK = 1 << 20
_STREAM_HEAD_PROBE = 1 << 16
_STREAM_TTL_SECONDS = 900
_STREAM_MAX_SESSIONS = 4
_STREAM_STATE: dict[str, Any] = {"port": 0, "server": None, "sessions": {}}
_STREAM_LOCK = threading.RLock()


def _toplevel_boxes(buf: bytes) -> list[tuple[int, int, bytes]]:
    boxes: list[tuple[int, int, bytes]] = []
    cursor = 0
    while cursor + 8 <= len(buf):
        size = struct.unpack(">I", buf[cursor : cursor + 4])[0]
        fourcc = bytes(buf[cursor + 4 : cursor + 8])
        if size == 1:
            if cursor + 16 > len(buf):
                break
            size = struct.unpack(">Q", buf[cursor + 8 : cursor + 16])[0]
        if size < 8:
            break
        boxes.append((cursor, size, fourcc))
        cursor += size
    return boxes


_CENC_CHUNK = 1 << 20
_CENC_PROBE = 1 << 16
_CENC_TTL = 900
# 每档清晰度各有一份计划(按 src 区分), 5 档 × 附近几集很容易把 6 条挤爆,
# 挤掉之后播放器一请求就得重新探 moov(1080P 要 1.2s)。放宽到 16 条。
_CENC_MAX_PLANS = 16
_CENC_PLANS: dict[str, tuple] = {}
_CENC_LOCK = threading.RLock()


def _c_box(buf: bytes, off: int, end: int):
    """读一个 MP4 box。越界返回 None（对齐 node 运行时的 NN）。"""
    if off + 8 > end or off + 8 > len(buf):
        return None
    size = struct.unpack(">I", buf[off : off + 4])[0]
    typ = bytes(buf[off + 4 : off + 8])
    head = 8
    if size == 1:
        if off + 16 > end or off + 16 > len(buf):
            return None
        size = struct.unpack(">Q", buf[off + 8 : off + 16])[0]
        head = 16
    elif size == 0:
        size = end - off
    if size < head or off + size > end or off + size > len(buf):
        return None
    return {"off": off, "size": size, "typ": typ,
            "start": off + head, "end": off + size}


def _c_children(buf: bytes, box) -> list:
    items = []
    cursor = box["start"] + (4 if box["typ"] == b"meta" else 0)
    while cursor + 8 <= box["end"]:
        child = _c_box(buf, cursor, box["end"])
        if child is None:
            break
        items.append(child)
        cursor = child["end"]
    return items


def _c_find(buf: bytes, box, typ: bytes):
    for child in _c_children(buf, box):
        if child["typ"] == typ:
            return child
    return None


def _c_all(buf: bytes, box, typ: bytes) -> list:
    return [c for c in _c_children(buf, box) if c["typ"] == typ]


def _c_fullbox(buf: bytes, box) -> tuple:
    if box["start"] + 4 > box["end"]:
        raise HongguoPluginError("%s 盒太短" % box["typ"].decode("ascii", "replace"))
    flags = (buf[box["start"] + 1] << 16) | (buf[box["start"] + 2] << 8) | buf[box["start"] + 3]
    return flags, box["start"] + 4


def _c_u32(buf: bytes, off: int) -> int:
    return struct.unpack(">I", buf[off : off + 4])[0]


def _c_sample_sizes(buf: bytes, box) -> list:
    _, pos = _c_fullbox(buf, box)
    default = _c_u32(buf, pos)
    count = _c_u32(buf, pos + 4)
    if count > 4_000_000:
        raise HongguoPluginError("stsz 样本数异常 %d" % count)
    if default:
        return [int(default)] * count
    return [_c_u32(buf, pos + 8 + index * 4) for index in range(count)]


def _c_chunk_offsets(buf: bytes, box) -> list:
    _, pos = _c_fullbox(buf, box)
    count = _c_u32(buf, pos)
    width = 8 if box["typ"] == b"co64" else 4
    return [int.from_bytes(buf[pos + 4 + i * width : pos + 4 + (i + 1) * width], "big")
            for i in range(count)]


def _c_stsc(buf: bytes, box) -> list:
    _, pos = _c_fullbox(buf, box)
    count = _c_u32(buf, pos)
    return [(_c_u32(buf, pos + 4 + i * 12), _c_u32(buf, pos + 8 + i * 12))
            for i in range(count)]


def _c_expand(entries: list, chunk_offsets: list, sizes: list) -> list:
    """stsc + stco 展开成逐样本的文件偏移。"""
    offsets = []
    cursor = 0
    for chunk_no in range(1, len(chunk_offsets) + 1):
        per = entries[0][1] if entries else 0
        for index, entry in enumerate(entries):
            stop = entries[index + 1][0] if index + 1 < len(entries) else 0xFFFFFFFF
            if entry[0] <= chunk_no < stop:
                per = entry[1]
                break
        base = chunk_offsets[chunk_no - 1]
        for _ in range(per):
            if cursor >= len(sizes):
                return offsets
            offsets.append(base)
            base += sizes[cursor]
            cursor += 1
    return offsets


def _c_entries_of(buf: bytes, stsd) -> list:
    """stsd 里的样本描述表（每个 entry 自带 8 字节 reserved+dref 前缀）。"""
    entries = []
    cursor = stsd["start"] + 8          # version/flags(4) + entry_count(4)
    while cursor + 8 <= stsd["end"]:
        entry = _c_box(buf, cursor, stsd["end"])
        if entry is None:
            break
        entries.append(entry)
        cursor = entry["end"]
    return entries


def _c_stsd_entries(buf: bytes, stbl) -> list:
    stsd = _c_find(buf, stbl, b"stsd")
    return _c_entries_of(buf, stsd) if stsd is not None else []


def _c_tenc(buf: bytes, entry) -> list:
    """在样本描述里扫 tenc，返回若干候选 {protected, iv_size, kid}。

    红果的 tenc 实测布局为 version+flags(4) | reserved(1) | isProtected(1)
    | ivSize(1) | KID(16)（对应 delta=6），个别文件少一个保留字节（delta=5），
    这里两个偏移都收，后面用「KID 是否等于接口给的 kid」来挑。
    """
    found = []
    start, end = entry["start"], entry["end"]
    index = start
    while True:
        index = buf.find(b"tenc", index, end)
        if index < 0:
            break
        box_off = index - 4
        if box_off >= start:
            for delta in (6, 5):
                pos = box_off + 8 + delta
                if pos + 19 > end:
                    continue
                found.append({
                    "protected": buf[pos],
                    "iv_size": buf[pos + 1],
                    "kid": bytes(buf[pos + 2 : pos + 18]).hex(),
                    "delta": delta,
                })
        index += 4
    return found


def _c_senc(buf: bytes, box, iv_size: int) -> list:
    """读 senc：逐样本 IV + （flags&2 时）子样本表。"""
    flags, pos = _c_fullbox(buf, box)
    count = _c_u32(buf, pos)
    pos += 4
    size = iv_size if iv_size in (8, 16) else 8
    entries = []
    for _ in range(count):
        if pos + size > box["end"]:
            break
        iv = bytes(buf[pos : pos + size])
        pos += size
        subs = []
        if flags & 2:
            if pos + 2 > box["end"]:
                break
            sub_count = struct.unpack(">H", buf[pos : pos + 2])[0]
            pos += 2
            for _ in range(sub_count):
                if pos + 6 > box["end"]:
                    break
                clear = struct.unpack(">H", buf[pos : pos + 2])[0]
                enc = _c_u32(buf, pos + 2)
                pos += 6
                subs.append((clear, enc))
        entries.append((iv, subs))
    return entries


def _c_frame_boxes(buf: bytes, box, base: int) -> list:
    """收集需要改写的 box: sinf/senc/saiz/saio -> free, encv/enca -> frma 原始编码。"""
    patches = []
    for child in _c_children(buf, box):
        if child["typ"] in (b"sinf", b"senc", b"saiz", b"saio"):
            patches.append((base + child["off"] + 4, b"free"))
        elif child["typ"] == b"stsd":
            for entry in _c_entries_of(buf, child):
                if entry["typ"] not in (b"encv", b"enca"):
                    continue
                original = b""
                sinf_at = buf.find(b"sinf", entry["start"], entry["end"])
                if sinf_at >= 0:
                    sinf_box = _c_box(buf, sinf_at - 4, entry["end"])
                    if sinf_box is not None and sinf_box["typ"] == b"sinf":
                        # sinf 也改成 free：否则播放器见到 sinf/tenc 会当成 DRM 拒绝解码
                        patches.append((base + sinf_box["off"] + 4, b"free"))
                    frma_at = buf.find(b"frma", sinf_at, min(entry["end"], sinf_at + 512))
                    if frma_at >= 0 and frma_at + 8 <= entry["end"]:
                        original = bytes(buf[frma_at + 4 : frma_at + 8])
                if original and all(32 <= ch <= 126 for ch in original):
                    patches.append((base + entry["off"] + 4, original))
        patches.extend(_c_frame_boxes(buf, child, base))
    return patches


def _c_track_samples(buf: bytes, stbl, wanted: str):
    """给一条轨道建样本表；返回 (kid, samples) 或 None。

    IV 长度、tenc 偏移都用「senc 条数必须等于 stsz 条数」来自校验，
    避免像旧实现那样写死 8 字节 IV 把 16 字节 IV 的集数解成花屏。
    """
    stsz = _c_find(buf, stbl, b"stsz")
    stsc = _c_find(buf, stbl, b"stsc")
    stco = _c_find(buf, stbl, b"stco") or _c_find(buf, stbl, b"co64")
    senc = _c_find(buf, stbl, b"senc")
    if not (stsz and stsc and stco and senc):
        return None
    try:
        sizes = _c_sample_sizes(buf, stsz)
        offsets = _c_expand(_c_stsc(buf, stsc), _c_chunk_offsets(buf, stco), sizes)
    except Exception:
        return None
    if not sizes or len(offsets) != len(sizes):
        return None
    guesses = []
    for entry in _c_stsd_entries(buf, stbl):
        guesses.extend(_c_tenc(buf, entry))
    guesses.sort(key=lambda item: (
        0 if (wanted and item["kid"] == wanted) else 1,
        0 if item["delta"] == 6 else 1,
    ))
    best = None
    for guess in guesses:
        if not guess["protected"] and not wanted:
            continue
        for iv_size in (guess["iv_size"], 8, 16):
            aux = _c_senc(buf, senc, iv_size)
            if len(aux) != len(sizes):
                continue
            best = (guess["kid"], [
                (offsets[index], sizes[index], aux[index][0], aux[index][1])
                for index in range(len(sizes))
            ])
            break
        if best:
            break
    return best


def _c_build_plan(moov: bytes, base: int, kid: str, spade: str) -> dict:
    """从 moov 构建解密计划：样本表 + 头部补丁 + 内容密钥。"""
    root = _c_box(moov, 0, len(moov))
    if root is None or root["typ"] != b"moov":
        root = {"off": 0, "size": len(moov), "typ": b"root",
                "start": 0, "end": len(moov)}
    key = derive_content_key(spade)
    wanted = (kid or "").strip().lower()
    tracks = []
    for trak in _c_all(moov, root, b"trak"):
        mdia = _c_find(moov, trak, b"mdia")
        minf = _c_find(moov, mdia, b"minf") if mdia else None
        stbl = _c_find(moov, minf, b"stbl") if minf else None
        if stbl is None:
            continue
        built = _c_track_samples(moov, stbl, wanted)
        if built:
            tracks.append({"kid": built[0], "samples": built[1]})
    if not tracks:
        raise HongguoPluginError("moov 中没有可解密的 CENC 轨道")
    matched = [t for t in tracks if wanted and t["kid"] == wanted]
    if matched:
        tracks = matched
    samples = []
    for track in tracks:
        samples.extend(track["samples"])
    samples.sort(key=lambda item: item[0])
    return {
        "key": key,
        "samples": samples,
        "offsets": [item[0] for item in samples],
        "patches": _c_frame_boxes(moov, root, base),
        "kids": sorted({track["kid"] for track in tracks}),
    }


def _host_of(url: str) -> str:
    try:
        return urlparse(_decode_media_url(url)).netloc or url[:32]
    except Exception:
        return url[:32]


# ── 备用节点表 ────────────────────────────────────────────────────────────────
# video_model 里每一档都带 main_url + backup_url(+backup_url_1)，两者指向**不同 CDN 节点**
# （如 v95-bjb-mc-reading-video / v5-bd-daily-reading-video）。
# 上游 CDN 会在一段时间窗内对某个具体 URL 回 403（几分钟后自愈，复现不了），
# 以前的做法是同一个坏 URL 死重试 3 次 —— 必然全败，整集就"废了"，
# 只能靠用户手动切线路换 path 才恢复。这里把同档地址编成"家族"，403 就地换节点。
_MEDIA_FAMILY: dict[str, list] = {}     # 任一成员 -> 全家族成员
_MEDIA_PREF: dict[str, tuple] = {}      # 坏地址 -> (可用地址, 时间)；TTL 内优先用它
_MEDIA_VID: dict[str, str] = {}         # 媒体地址 -> vid（全线失败时用来作废 model 缓存）
_MEDIA_LOCK = threading.Lock()
_MEDIA_MAX = 240
_MEDIA_ALT_TTL = 300.0
# 这些状态码是**确定性拒绝**，同一地址再打没有意义，直接换节点
_MEDIA_BLOCK_CODES = frozenset((401, 403, 404, 410, 451))


def _media_register(src: Any, alts: Any = None, vid: str = "") -> None:
    """把同档的多个 CDN 地址登记成一个家族，互为备用。"""
    members = []
    for raw in [src] + list(alts or []):
        fixed = _decode_media_url(_text(raw))
        if fixed.startswith(("http://", "https://")) and fixed not in members:
            members.append(fixed)
    if not members:
        return
    family = list(members)
    with _MEDIA_LOCK:
        for item in members:
            for peer in (_MEDIA_FAMILY.get(item) or []):
                if peer not in family:
                    family.append(peer)
        family = family[:8]
        for item in family:
            _MEDIA_FAMILY[item] = list(family)
        if vid:
            for item in members:
                _MEDIA_VID[item] = vid
        if len(_MEDIA_FAMILY) > _MEDIA_MAX:
            for key in list(_MEDIA_FAMILY)[: len(_MEDIA_FAMILY) - _MEDIA_MAX]:
                _MEDIA_FAMILY.pop(key, None)
                _MEDIA_PREF.pop(key, None)
                _MEDIA_VID.pop(key, None)


def _media_candidates(url: str) -> list:
    """候选地址顺序：TTL 内上次可用的 → 原地址 → 同家族其它节点。"""
    now = time.time()
    out = [url]
    with _MEDIA_LOCK:
        pref = _MEDIA_PREF.get(url)
        if pref and now - pref[1] < _MEDIA_ALT_TTL and pref[0] != url:
            out = [pref[0], url]
        for peer in (_MEDIA_FAMILY.get(url) or []):
            if peer not in out:
                out.append(peer)
    return out


def _media_promote(bad: str, good: str) -> None:
    """换节点成功：TTL 内后续分片直接用能用的那个，省掉一次必然失败。"""
    with _MEDIA_LOCK:
        _MEDIA_PREF[bad] = (good, time.time())
        if len(_MEDIA_PREF) > _MEDIA_MAX:
            for key in list(_MEDIA_PREF)[: len(_MEDIA_PREF) - _MEDIA_MAX]:
                _MEDIA_PREF.pop(key, None)


def _cenc_get(url: str, start: int, end: int) -> tuple:
    headers = dict(MEDIA_HEADERS)
    headers["Range"] = "bytes=%d-%d" % (start, end)
    url = _decode_media_url(url)
    if not url.startswith(("http://", "https://")):
        # 别拿 base64/相对地址去撞 requests：那会白等 3 轮重试才报错
        raise HongguoPluginError("媒体地址无效: %s" % url[:40])
    last: Exception | None = None
    candidates = _media_candidates(url)
    for candidate in candidates:
        for attempt in range(3):
            if attempt:
                time.sleep(0.4 * attempt)
            try:
                response = _http().get(candidate, headers=headers, timeout=45)
            except requests.RequestException as error:
                last = error
                continue
            code = response.status_code
            if code not in (200, 206):
                last = HongguoPluginError("媒体分片 HTTP %s" % code)
                # 403/404 这类是节点级拒绝，重试同一地址不会变好 → 立刻换节点
                if code in _MEDIA_BLOCK_CODES:
                    break
                continue
            body = response.content or b""
            if not body:
                last = HongguoPluginError("媒体分片为空")
                break
            total = 0
            content_range = response.headers.get("Content-Range") or ""
            if "/" in content_range:
                tail = content_range.rsplit("/", 1)[1].strip()
                if tail.isdigit():
                    total = int(tail)
            if not total:
                length = response.headers.get("Content-Length") or ""
                total = int(length) if length.isdigit() else 0
            if candidate != url:
                # 换节点成功：以后同一段直接走它，别每片都先撞一次 403
                _media_promote(url, candidate)
                _play_log("media alt ok %s -> %s @%d"
                          % (_host_of(url), _host_of(candidate), start))
            return body, total
    # 全线失败：把该 vid 的 model 缓存作废，下次播放会重新取流（换签名/换节点），
    # 否则一份坏 URL 会在 _MODEL_CACHE 里锁满 15 分钟。
    vid = ""
    with _MEDIA_LOCK:
        vid = _MEDIA_VID.get(url) or ""
        for candidate in candidates:
            vid = vid or _MEDIA_VID.get(candidate) or ""
    if vid:
        _MODEL_CACHE.pop(vid, None)
        _play_log("model invalidate vid=%s 媒体地址全线失败 hosts=%s"
                  % (vid, ",".join(_host_of(item) for item in candidates)[:80]))
    raise last or HongguoPluginError("媒体分片请求失败")


def _cenc_iter(plan: dict, start: int, end: int):
    cursor = start
    while cursor <= end:
        stop = min(cursor + _CENC_CHUNK - 1, end)
        try:
            raw, _ = _cenc_get(plan["src"], cursor, stop)
        except Exception as exc:
            # ★ 播放**中途**分片失败以前一条日志都不写，用户只看到"卡住/跳集"，
            #   我在日志里永远查不到。这里把 vid/区间/节点/原因全打出来。
            _play_log("cenc stream FAIL at %d-%d/%s host=%s vid=%s %s"
                      % (cursor, stop, plan.get("total") or "?",
                         _host_of(plan["src"]), plan.get("vid") or "?",
                         str(exc)[:70]))
            try:
                exc._hg_logged = True
            except Exception:
                pass
            raise
        if not raw:
            raise HongguoPluginError("媒体分片为空")
        buffer = bytearray(raw)
        _cenc_patch(plan, buffer, cursor)
        yield bytes(buffer)
        cursor += len(buffer)


def _cenc_patch(plan: dict, buffer: bytearray, base: int) -> None:
    end = base + len(buffer) - 1
    for offset, replacement in plan["patches"]:
        if base <= offset and offset + 4 <= end + 1:
            buffer[offset - base : offset - base + 4] = replacement
    offsets = plan["offsets"]
    index = max(bisect.bisect_right(offsets, base) - 1, 0)
    samples = plan["samples"]
    while index < len(samples):
        sample = samples[index]
        index += 1
        if sample[0] > end:
            break
        if sample[0] + sample[1] <= base:
            continue
        _cenc_sample(buffer, base, plan["key"], sample)


def _cenc_sample(buffer: bytearray, base: int, key: bytes, sample) -> None:
    offset, size, iv, subs = sample
    if not subs:
        _cenc_ctr(buffer, base, key, iv, offset, offset + size, 0)
        return
    clear_acc = 0
    enc_acc = 0
    for clear, enc in subs:
        clear_acc += clear
        begin = offset + clear_acc
        _cenc_ctr(buffer, base, key, iv, begin, begin + enc, enc_acc)
        enc_acc += enc
        clear_acc += enc


def _cenc_ctr(buffer: bytearray, base: int, key: bytes, iv: bytes,
              start: int, end: int, extra: int) -> None:
    limit = base + len(buffer)
    first = max(base, start)
    last = min(limit, end)
    if last <= first:
        return
    skip = extra + (first - start)
    segment = bytes(buffer[first - base : last - base])
    # CENC 的 8 字节 IV 是「左对齐」填进 16 字节计数器的（iv||0*8），
    # 进位只作用在低 8 字节上；右对齐会让整个流解成乱码。
    counter_iv = bytes(iv)
    if len(counter_iv) > 16:
        counter_iv = counter_iv[:16]
    elif len(counter_iv) < 16:
        counter_iv = counter_iv + b"\0" * (16 - len(counter_iv))
    counter = (int.from_bytes(counter_iv, "big") + skip // 16) & ((1 << 128) - 1)
    pad = skip % 16
    plain = _aes_ctr_decrypt(key, counter.to_bytes(16, "big"), b"\0" * pad + segment)
    buffer[first - base : last - base] = plain[pad:]


_CENC_LOCKS: dict[str, Any] = {}
_CENC_LOCKS_GUARD = threading.Lock()


def _cenc_key_lock(key: str) -> Any:
    """给每个 src 一把锁：播放器首帧会并发发 2~4 个 Range 请求，
    没有单飞就会同时去拉 moov、重复解析上万个样本，起播慢且容易被 CDN 限速。"""
    with _CENC_LOCKS_GUARD:
        lock = _CENC_LOCKS.get(key)
        if lock is None:
            if len(_CENC_LOCKS) > 64:
                _CENC_LOCKS.clear()
            lock = threading.Lock()
            _CENC_LOCKS[key] = lock
        return lock


def _cenc_cached(key: str) -> Any:
    with _CENC_LOCK:
        hit = _CENC_PLANS.get(key)
        if hit and time.time() - hit[0] < _CENC_TTL:
            return hit[1]
    return None


def _plan_vid(src: str, vid: str = "") -> str:
    """给计划补一个 vid，只为日志和"坏地址作废 model"用。"""
    if vid:
        return vid
    with _MEDIA_LOCK:
        return _MEDIA_VID.get(src) or ""


def _cenc_plan(src: str, kid: str, spade: str,
               vid: str = "", alts: Any = None) -> dict:
    """取一次 moov、建一次计划；同一 src 后续 Range 请求全部复用。"""
    src = _decode_media_url(src)
    if alts or vid:
        # 就算没有备用节点，也要把 vid 和地址绑定起来：
        # 全线失败时靠它作废 model 缓存。
        _media_register(src, alts, vid)
    vid = _plan_vid(src, vid)
    cache_key = "%s|%s" % (src, kid)
    hit = _cenc_cached(cache_key)
    if hit is not None:
        return hit
    with _cenc_key_lock(cache_key):
        hit = _cenc_cached(cache_key)      # 排队期间别的线程可能已建好
        if hit is not None:
            return hit
        return _cenc_build_plan(src, kid, spade, cache_key, vid)


def _warm_plan(item: Mapping[str, Any]) -> None:
    """后台先把这档的 CENC 计划建好。

    实测（1080P 一集 10MB / 8640 样本）：播放器第一次来要 /hg.mp4 时，
    `_cenc_plan` 要探 64KB + 再把尾部 moov 拉全，整整 1.2s（720P 也 0.5s），
    这段时间播放器只能黑屏干等 —— 这就是"起播慢"的主因之一。
    playerContent 本来已经花了 0.8~2s 取流，顺手在后台把计划建掉，
    播放器真正发请求时直接命中缓存（实测首包 0.14s）。
    """
    if not isinstance(item, Mapping):
        return
    src = _decode_media_url(item.get("src") or "")
    if not src:
        return
    kid = _text(item.get("kid"))
    spade = _text(item.get("spade"))
    # 备用节点要**同步**登记：播放器可能立刻就来要流，
    # 后台线程慢一步就会先撞上 403。
    _media_register(src, item.get("alts"), _text(item.get("vid")))
    if not spade:
        return
    if src and _cenc_cached("%s|%s" % (src, kid)) is not None:
        return

    def worker() -> None:
        try:
            _cenc_plan(src, kid, spade, _text(item.get("vid")), item.get("alts"))
        except Exception as exc:  # noqa: BLE001 - 预热失败不影响播放链路
            _play_log("warm plan skip %s" % str(exc)[:50])

    threading.Thread(target=worker, daemon=True).start()


def _cenc_build_plan(src: str, kid: str, spade: str, cache_key: str,
                     vid: str = "") -> dict:
    probe, total = _cenc_get(src, 0, _CENC_PROBE - 1)
    if not total:
        raise HongguoPluginError("媒体总长度未知")
    moov = b""
    moov_at = -1
    for offset, size, fourcc in _toplevel_boxes(probe):
        if fourcc != b"moov":
            continue
        moov_at = offset
        if offset + size <= len(probe):
            moov = bytes(probe[offset : offset + size])
        else:
            raw, _ = _cenc_get(src, offset, offset + size - 1)
            if len(raw) < size:
                raise HongguoPluginError("moov 分片长度不符")
            moov = raw[:size]
        break
    if not moov:
        raise HongguoPluginError("未找到 moov 盒")
    plan = _c_build_plan(moov, moov_at, kid, spade)
    plan["src"] = src
    plan["vid"] = vid
    plan["total"] = total
    plan["created"] = time.time()
    _play_log("cenc plan 样本=%d 补丁=%d 总长=%d host=%s vid=%s kid=%s"
              % (len(plan["samples"]), len(plan["patches"]), total,
                 _host_of(src), vid or "?", ",".join(plan["kids"])[:16]))
    with _CENC_LOCK:
        if len(_CENC_PLANS) >= _CENC_MAX_PLANS:
            _CENC_PLANS.pop(next(iter(_CENC_PLANS)), None)
        _CENC_PLANS[cache_key] = (time.time(), plan)
    return plan


_RANGE_UNSATISFIABLE = "unsatisfiable"


def _parse_range(value: str, total: int) -> Any:
    """解析 Range 头。返回 (start, end)、None（忽略）或 _RANGE_UNSATISFIABLE。"""
    text = (value or "").strip().lower()
    if not text.startswith("bytes="):
        return None
    spec = text[6:].split(",")[0].strip()
    if "-" not in spec:
        return None
    left, right = spec.split("-", 1)
    if not left:
        if not right.isdigit():
            return None
        length = min(int(right), total)
        if not length:
            return _RANGE_UNSATISFIABLE
        return total - length, total - 1
    if not left.isdigit():
        return None
    start = int(left)
    end = int(right) if right.isdigit() else total - 1
    end = min(end, total - 1)
    if start >= total or start > end:
        return _RANGE_UNSATISFIABLE
    return start, end


_PLACEHOLDER_PNG = b""


def _placeholder_png(w: int = 320, h: int = 320) -> bytes:
    """无码可发时回一张纯色占位图。

    宿主(无名影视/影视仓)拿到图片地址后是当 <img> 或 WebView 直接渲染的，
    回 404 + 文本 "no qrcode" 的观感就是网页里蹦出一行字 —— 用户看到的正是这个。
    这里只画浅灰底 + 深灰边框，保证"至少是张图"，错误原因走 /login/state。
    """
    global _PLACEHOLDER_PNG
    if _PLACEHOLDER_PNG:
        return _PLACEHOLDER_PNG
    bg, fg = b"\xf5\xf5\xf5", b"\xd8\xd8\xd8"
    rows = bytearray()
    for y in range(h):
        rows.append(0)                       # 每行 filter=None
        if y < 2 or y >= h - 2:
            rows.extend(fg * w)
        else:
            rows.extend(fg * 2 + bg * (w - 4) + fg * 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)   # 8bit RGB
    _PLACEHOLDER_PNG = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                        + chunk(b"IDAT", zlib.compress(bytes(rows), 6))
                        + chunk(b"IEND", b""))
    return _PLACEHOLDER_PNG


def _esc(text) -> str:
    return (str(text or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _login_qr_page() -> bytes:
    """浏览器/WebView 顶层打开时回的自助页面。

    二维码只有 ~52 秒，静态图根本来不及；这个页面每 2 秒看一次状态，
    快过期就自己换图，登录成功后直接显示昵称，不用回 App 刷新。
    """
    prompt = _esc(_LOGIN.prompt_text or "请用「红果短剧」App 扫一扫，然后在手机上确认登录")
    page = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>红果短剧 · 扫码登录</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;
justify-content:center;background:#f2f3f5;color:#1a1a1a;font:16px/1.6 -apple-system,
"Segoe UI","Microsoft YaHei",sans-serif;padding:20px}
.card{background:#fff;border-radius:18px;padding:26px 22px 22px;max-width:420px;width:100%;
box-shadow:0 10px 34px rgba(0,0,0,.10);text-align:center}
h1{font-size:19px;margin:0 0 4px;font-weight:600}
.tip{color:#666;font-size:14px;margin:0 0 16px}
.qrbox{width:100%;aspect-ratio:1;background:#fff;border:1px solid #ececec;border-radius:14px;
display:flex;align-items:center;justify-content:center;overflow:hidden}
.qrbox img{width:100%;height:100%;object-fit:contain;display:block}
.qrbox.ok{display:none}
.st{margin:14px 0 0;font-size:14px;color:#0a7d55;font-weight:600}
.st.warn{color:#c2410c}
.step{color:#8a8a8a;font-size:13px;margin:10px 0 0;line-height:1.7}
.step b{color:#1a1a1a}
.done{display:none;padding:26px 6px}
.done.show{display:block}
.done .ico{font-size:44px;line-height:1}
.done .nm{font-size:17px;font-weight:600;margin:10px 0 4px}
.done .sub{color:#777;font-size:14px}
</style></head><body>
<div class="card">
  <h1>红果短剧 · 扫码登录</h1>
  <p class="tip">__PROMPT__</p>
  <div class="qrbox" id="box"><img id="qr" src="/login/qr.png?img=1" alt="登录二维码"></div>
  <div class="done" id="done"><div class="ico">✅</div>
    <div class="nm" id="who">已登录</div>
    <div class="sub">可以关掉本页，回到 App 刷新「我的」查看同步数据</div></div>
  <p class="st" id="st">正在加载二维码…</p>
  <p class="step">用手机 <b>红果短剧</b> App 扫一扫 → 手机上点「确认登录」<br>
  页面每 2 秒自动查一次状态，确认后这里会直接显示昵称</p>
</div>
<script>
var img=document.getElementById('qr'),st=document.getElementById('st'),
    box=document.getElementById('box'),done=document.getElementById('done'),who=document.getElementById('who');
var busy=false;
function reload(fresh){img.src='/login/qr.png?img=1'+(fresh?'&fresh=1':'')+'&t='+Date.now();}
function tick(){
  fetch('/login/state?t='+Date.now(),{cache:'no-store'}).then(function(r){return r.json();}).then(function(s){
    if(s.logged){
      box.style.display='none';done.className='done show';
      who.textContent='已登录：'+(s.user||'红果用户');st.textContent='';st.className='st';
      return;
    }
    var left=s.left||0;
    if(s.status==='scanned'){
      st.className='st';st.textContent='已扫码，请在手机上点「确认登录」';
      setTimeout(tick,1500);return;
    }
    if(s.status==='confirmed'&&!s.logged){
      st.className='st warn';st.textContent=s.message||'手机已确认，正在换登录态…';
      setTimeout(tick,1500);return;
    }
    if(left<=2&&!busy){busy=true;reload(true);setTimeout(function(){busy=false;},2000);}
    if(left<=2){st.className='st warn';st.textContent='二维码即将过期，正在换新…';}
    else{st.className='st';st.textContent='二维码 '+left+' 秒后自动换新，随时扫都有效';}
    setTimeout(tick,2000);
  }).catch(function(){setTimeout(tick,3000);});
}
setTimeout(tick,800);
</script></body></html>"""
    return page.replace("__PROMPT__", prompt).encode("utf-8")


class _StreamHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "hg-stream"

    def log_message(self, *args: Any) -> None:
        return None

    def _fail(self, code: int, message: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(message)))
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(message)
        except OSError:
            pass

    def _serve_login_qr(self, body: bool, query=None) -> None:
        """二维码端点：永远回点有用的东西。

        - `?img=1` / `<img>` 之类的图片请求 → PNG（没有就现场补码）
        - 浏览器/WebView 顶层打开(Accept 含 text/html) → 自动换码的自助页面
        旧实现在"宿主先于详情页来拉封面图"时回 404 + 文本 `no qrcode`，
        宿主把这行字当图片渲染，用户看到的就是「跳网页显示 no qrcode」。
        """
        query = query or {}
        want_img = bool(query.get("img"))
        accept = str(self.headers.get("Accept") or "")
        if not want_img and "text/html" in accept.lower():
            page = _login_qr_page()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Connection", "close")
            self.end_headers()
            if body:
                try:
                    self.wfile.write(page)
                except OSError:
                    self.close_connection = True
            return
        try:
            data, error = _LOGIN.png_now(force=bool(query.get("fresh")))
        except Exception as exc:
            data, error = b"", str(exc)[:80]
        if not data:
            link = _LOGIN.qr_url or ""
            if link and not want_img:
                self.send_response(302)
                self.send_header("Location", "https://api.qrserver.com/v1/create-qr-code/"
                                             "?size=360x360&margin=8&data=" + quote(link, safe=""))
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
                return
            data = _placeholder_png()
            if error:
                _play_log("login qr fallback: %s" % error)
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        if not body:
            return
        try:
            self.wfile.write(data)
        except OSError:
            self.close_connection = True

    def _serve_login_state(self, body: bool) -> None:
        """诊断端点: curl 127.0.0.1:<流端口>/login/state 看二维码生成情况。"""
        try:
            payload = json.dumps(_LOGIN.debug_state(), ensure_ascii=False).encode("utf-8")
        except Exception as exc:
            payload = json.dumps({"error": str(exc)[:100]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        if body:
            try:
                self.wfile.write(payload)
            except OSError:
                self.close_connection = True

    def _serve_danmaku(self, body: bool, query=None) -> None:
        """本机弹幕端点: /hg_dm?vid=..&sid=..&fmt=xml|json。

        壳子(或任何播放器)按 playerContent 里给的地址来拉, 默认回 B 站 XML。
        取数在后台线程跑, 这里最多等 _DM_WAIT 秒 —— 等不到就先回已取到的部分,
        宁可少几条也不能让播放器卡在"加载弹幕"上。
        """
        query = query or {}
        vid = _text((query.get("vid") or [""])[0]).strip()
        sid = _text((query.get("sid") or [""])[0]).strip()
        fmt = _text((query.get("fmt") or ["xml"])[0]).strip().lower() or "xml"
        did = _text((query.get("did") or [""])[0]).strip()
        if not vid.isdigit():
            self._fail(400, b"missing vid")
            return
        req_vid = vid
        sid = sid or _dm_series_of(req_vid)
        # ★ 切集后壳子仍来拉**首次进播放页那个 URL**, 直接按 URL 的 vid 取数
        #   就会一直是上一集弹幕。改判为「最近一次 /hg.mp4 实际起播的集」:
        #   同剧、且该流请求在 10 分钟内才认, 避免串到别的剧或旧会话。
        try:
            with _DM_LOCK:
                if _DM_LAST_REQ.get("vid") != req_vid:
                    _DM_LAST_REQ["vid"] = req_vid
                    _DM_STREAM["vid"] = ""
                    _DM_STREAM["t"] = 0.0
                cur_vid = str(_DM_STREAM.get("vid") or "")
                cur_at = float(_DM_STREAM.get("t") or 0.0)
            if (cur_vid.isdigit() and cur_vid != req_vid
                    and time.time() - cur_at < 600):
                cur_sid = _dm_series_of(cur_vid) or sid
                if cur_sid and (not sid or cur_sid == sid):
                    vid, sid = cur_vid, cur_sid
        except Exception:
            pass
        _DM_HIT[vid] = time.time()
        # 已有结果(哪怕只是上次取到的部分)就只等一小会, 别让播放器卡在"加载弹幕"
        known = _dm_state(vid)
        wait = 1.5 if (known and known.get("items")) else _DM_WAIT
        state = _dm_get(vid, sid, did or _dm_device_id(), wait=wait)
        rows = _dm_rows(state.get("items") or [])
        if fmt == "json":
            data, ctype = _dm_to_json(rows), "application/json; charset=utf-8"
        else:
            data, ctype = _dm_to_xml(vid, rows), "text/xml; charset=utf-8"
        ua = _text(self.headers.get("User-Agent") or "-")[:24]
        _play_log("dm hit req=%s use=%s sid=%s fmt=%s rows=%d err=%s ua=%s"
                  % (req_vid, vid, sid or "-", fmt, len(rows),
                     state.get("error") or "-", ua))
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        if not body:
            return
        try:
            self.wfile.write(data)
        except OSError:
            self.close_connection = True

    def _serve_danmaku_state(self, body: bool) -> None:
        """诊断端点: /hg_dm/state 看每集弹幕取数情况。"""
        with _DM_LOCK:
            cache = {k: {"rows": len(v.get("items") or []),
                         "age": round(time.time() - float(v.get("t") or 0), 1),
                         "error": v.get("error") or ""}
                     for k, v in list(_DM_CACHE.items())[-20:]}
            stream = {"vid": _DM_STREAM.get("vid") or "",
                      "age": round(time.time() - float(_DM_STREAM.get("t") or 0), 1)}
        payload = json.dumps({"enabled": _DM_ENABLED, "host": _DM_HOST,
                              "series_known": len(_DM_SERIES),
                              "hits": len(_DM_HIT), "stream": stream, "cache": cache},
                             ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        if body:
            try:
                self.wfile.write(payload)
            except OSError:
                self.close_connection = True

    def do_HEAD(self) -> None:  # noqa: N802 - 标准库回调命名
        self._serve(body=False)

    def do_GET(self) -> None:  # noqa: N802 - 标准库回调命名
        self._serve(body=True)

    def _serve_plain(self, src, body, fb="", vid="", name=""):
        # v5: 未加密标准 hvc1 直链直通（ByteVC2 兜底用），透传 Range，
        # 保留 206/Content-Range；额外带 url_expire 过期自愈。
        headers = dict(MEDIA_HEADERS)
        rng = self.headers.get("Range")
        if rng:
            headers["Range"] = rng

        def fetch(url):
            return requests.get(url, headers=headers, stream=True, timeout=30)

        try:
            upstream = fetch(src)
        except Exception as exc:
            _MODEL_CACHE.pop(vid, None)
            _play_log("plain stream FAIL %s" % str(exc)[:80])
            self._fail(502, b"media upstream failed")
            return
        # ③ 自愈：直链过期 / CDN 403 -> 用 fallback_api 重新取一次新 URL
        if upstream.status_code in _MEDIA_BLOCK_CODES and fb:
            fresh = ""
            try:
                fresh = _hg_plain_refresh(fb, name)
            except Exception:
                pass
            if fresh and fresh != src:
                _MODEL_CACHE.pop(vid, None)
                _play_log("plain stream expired -> refresh %s" % (vid or "?"))
                try:
                    upstream.close()
                    upstream = fetch(fresh)
                    src = fresh
                except Exception:
                    pass
        if upstream.status_code not in (200, 206):
            # ④ 播放失败自愈：作废模型缓存，下次 playerContent 会重新取流
            _MODEL_CACHE.pop(vid, None)
            _play_log("plain stream FAIL code=%d vid=%s"
                      % (upstream.status_code, vid or "?"))
        try:
            status = upstream.status_code if upstream.status_code in (200, 206) else 502
            self.send_response(status)
            self.send_header("Content-Type",
                             upstream.headers.get("Content-Type") or "video/mp4")
            for key in ("Content-Length", "Content-Range", "Accept-Ranges"):
                val = upstream.headers.get(key)
                if val:
                    self.send_header(key, val)
            self.send_header("Connection", "close")
            self.end_headers()
            if body and status in (200, 206):
                for chunk in upstream.iter_content(1 << 20):
                    if chunk:
                        self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as exc:
            _play_log("plain stream FAIL %s" % str(exc)[:80])
        finally:
            upstream.close()

    def _serve(self, body: bool) -> None:
        parsed = urlparse(self.path)
        route = parsed.path
        # 登录二维码: 详情页 vod_pic 指到本机这个端点, 无需外网图床
        if route.rstrip("/").endswith("/login/qr.png"):
            self._serve_login_qr(body, parse_qs(parsed.query))
            return
        if route.rstrip("/").endswith("/login/state"):
            self._serve_login_state(body)
            return
        # 弹幕: playerContent 里下发的地址指到这里(B 站 XML / JSON)
        if route.rstrip("/").endswith("/hg_dm/state"):
            self._serve_danmaku_state(body)
            return
        if route.rstrip("/").endswith("/hg_dm"):
            self._serve_danmaku(body, parse_qs(parsed.query))
            return
        if not route.endswith(".mp4"):
            self._fail(404, b"not found")
            return
        query = parse_qs(parsed.query)
        src = (query.get("src") or [""])[0]
        kid = (query.get("kid") or [""])[0]
        spade = (query.get("spade") or query.get("spade_a") or [""])[0]
        vid = (query.get("vid") or [""])[0]
        fb = (query.get("fb") or [""])[0] or _PLAIN_FB.get(vid, "")
        name = (query.get("name") or [""])[0]
        if not src:
            self._fail(400, b"missing src")
            return
        # 每集起播都会打到这里, 记下当前集供弹幕端点动态改判(切集不换弹幕 URL)
        _dm_mark_stream(vid)
        # v5: spade 为空 = bytevc2 兜底拿到的标准 hvc1 未加密直链，直通转发
        # （Range / 弹幕切集标记 / 过期自愈都照常）。
        if not spade:
            self._serve_plain(src, body, fb, vid, name)
            return
        try:
            plan = _cenc_plan(src, kid, spade, vid)
        except Exception as exc:
            _play_log("cenc plan FAIL host=%s %s" % (_host_of(src), str(exc)[:80]))
            self._fail(502, b"media session failed")
            return
        total = int(plan["total"])
        requested = _parse_range(self.headers.get("Range") or "", total)
        if requested is _RANGE_UNSATISFIABLE:
            self.send_response(416)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Range", "bytes */%d" % total)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            return
        start, end = requested if requested else (0, total - 1)
        self.send_response(206 if requested else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if requested:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, total))
        self.end_headers()
        if not body:
            return
        try:
            for block in _cenc_iter(plan, start, end):
                self.wfile.write(block)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as exc:
            if not getattr(exc, "_hg_logged", False):
                _play_log("cenc stream FAIL %s" % str(exc)[:80])
            self.close_connection = True


class _StreamServer(ThreadingHTTPServer):
    """★ Windows 的 SO_REUSEADDR 语义与 Linux 不同：它允许**重复绑定已占用端口**，
    于是第二个进程(比如调试脚本/重启后残留的旧进程)也能 bind 上去，
    连接被谁接走就变成随机 —— 表现为封面图时好时坏、播放偶发 502。
    这里关掉 reuse，占用时直接失败并顺延到下一个端口，行为可预期。
    """
    allow_reuse_address = False
    daemon_threads = True





# ============ REMOTE SIGNER FALLBACK (2026-11-26, kstore 漫剧|小红同源) ============
# 上游取流签名外包给远程服务：本地 envelope 签名失败时用它兜底拿 video_model。
# 鉴权: HMAC-SHA256("POST\n<path>\n\n<sha256(body)>\n<ts>\n<nonce>\n<client>", secret)
# 服务端直接返回签好的请求包(method/url/headers/body_base64)，本源原样打上游，
# 拿到 video_model 后走与本地签名完全相同的 CENC 解密链。
_RS_API = "http://211.101.237.42:8788"
_RS_CLIENT = "java-client"
_RS_SECRET = "7683cfa39c6fc5e700b34ffc022eea016a85c6ff641b70cc1c9f1bd09b0b6f92"
_RS_TOKEN_FILE = os.path.join(tempfile.gettempdir(), "hg_remote_profile.json")
_RS_STATE = {"token": "", "exp": 0, "at": 0.0, "fails": 0}
_RS_TOKEN_TTL = 20 * 86400  # 注册令牌约 30 天有效，提前续期
_RS_FAIL_COOLDOWN = 300.0   # 连续失败冷却，避免每集都注册


def _rs_load_token():
    if _RS_STATE["token"] and _RS_STATE["exp"] > time.time() + 60:
        return _RS_STATE["token"]
    try:
        with io.open(_RS_TOKEN_FILE, encoding="utf-8") as f:
            d = json.load(f)
        tok = str(d.get("token") or "")
        exp = float(d.get("exp") or 0)
        if tok and exp > time.time() + 60:
            _RS_STATE["token"] = tok
            _RS_STATE["exp"] = exp
            return tok
    except Exception:
        pass
    return ""


def _rs_save_token(tok, exp):
    _RS_STATE["token"] = tok
    _RS_STATE["exp"] = float(exp)
    try:
        tmp = _RS_TOKEN_FILE + ".tmp"
        with io.open(tmp, "w", encoding="utf-8") as f:
            json.dump({"token": tok, "exp": exp}, f)
        os.replace(tmp, _RS_TOKEN_FILE)
    except Exception:
        pass


def _rs_sign_json(path, body):
    raw = json.dumps(body or {}, separators=(",", ":")).encode("utf-8")
    ts = str(int(time.time() * 1000))
    nonce = uuid.uuid4().hex
    sha = hashlib.sha256(raw).hexdigest()
    sign_str = "POST\n%s\n\n%s\n%s\n%s\n%s" % (path, sha, ts, nonce, _RS_CLIENT)
    sig = hmac.new(_RS_SECRET.encode("utf-8"), sign_str.encode("utf-8"),
                   hashlib.sha256).hexdigest()
    headers = {"Content-Type": "application/json; charset=utf-8",
               "X-Huolong-Client": _RS_CLIENT, "X-Huolong-Time": ts,
               "X-Huolong-Nonce": nonce, "X-Huolong-Sign": sig}
    r = requests.post(_RS_API + path, data=raw, headers=headers, timeout=10)
    if r.status_code < 200 or r.status_code >= 300:
        raise RuntimeError("rs HTTP %s" % r.status_code)
    d = r.json()
    _code = d.get("code")
    try:
        _code = int(_code) if _code is not None else -1
    except Exception:
        _code = -1
    if _code != 0:
        raise RuntimeError("rs %s" % str(d.get("code") or d.get("message"))[:40])
    return d.get("data") or {}


def _rs_envelope(data):
    method = str(data.get("method") or "GET").upper()
    url = str(data.get("url") or "")
    if not url:
        raise RuntimeError("rs envelope no url")
    hdr = dict(data.get("headers") or {})
    bb = data.get("body_base64")
    body = base64.b64decode(str(bb)) if bb else str(data.get("body") or "").encode("utf-8")
    exp = int(data.get("expires_at_ms") or 0)
    return method, url, hdr, body, exp


def _rs_execute(env):
    method, url, hdr, body, exp = env
    if exp and exp <= int(time.time() * 1000) + 500:
        raise RuntimeError("EXPIRED_ENVELOPE")
    r = requests.request(method, url, headers=hdr, data=body if method == "POST" else None,
                         timeout=12)
    enc = str(r.headers.get("Content-Encoding") or "").lower()
    raw = r.content
    if enc == "gzip" and raw[:2] == bytes((0x1F, 0x8B)):
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    elif enc == "deflate" and raw[:1] == bytes((0x78,)):
        try:
            raw = zlib.decompress(raw)
        except Exception:
            pass
    if r.status_code < 200 or r.status_code >= 300:
        raise RuntimeError("upstream HTTP %s" % r.status_code)
    return raw


def _rs_register():
    """prepare -> 打上游注册 -> complete 换 profile_token（约30天有效）"""
    d = _rs_sign_json("/device/v1/hongguo/prepare", {})
    tok_reg = str(d.get("registration_token") or "")
    req = d.get("request")
    if not tok_reg or not req:
        raise RuntimeError("rs prepare empty")
    env = _rs_envelope(req)
    method, url, hdr, body, _ = env
    r = requests.request(method, url, headers=hdr,
                         data=body if method == "POST" else None, timeout=12)
    enc = str(r.headers.get("content-encoding") or "").lower()
    dec = r.content
    if enc == "gzip" and dec[:2] == bytes((0x1F, 0x8B)):
        try:
            dec = gzip.decompress(dec)
        except Exception:
            pass
    elif enc == "deflate" and dec[:1] == bytes((0x78,)):
        try:
            dec = zlib.decompress(dec)
        except Exception:
            pass
    d2 = _rs_sign_json("/device/v1/hongguo/complete", {
        "registration_token": tok_reg,
        "status_code": r.status_code,
        "content_encoding": "" if dec == r.content else enc,
        "response_base64": base64.b64encode(dec).decode("ascii"),
    })
    tok = str(d2.get("profile_token") or "")
    if not tok:
        raise RuntimeError("rs complete no token")
    exp = int(d2.get("expires_at_ms") or 0) / 1000.0
    _rs_save_token(tok, exp)
    return tok


def _rs_token():
    tok = _rs_load_token()
    if tok:
        return tok
    now = time.time()
    if _RS_STATE["fails"] > 0 and now - _RS_STATE["at"] < _RS_FAIL_COOLDOWN:
        return ""
    try:
        tok = _rs_register()
        _RS_STATE["fails"] = 0
        _RS_STATE["at"] = now
        return tok
    except Exception:
        _RS_STATE["fails"] += 1
        _RS_STATE["at"] = now
        return ""


def _rs_video_model(vid):
    """远程签名取 video_model；返回与 _video_model 同结构的 dict 或 None"""
    tok = _rs_token()
    if not tok:
        return None
    for action in ("play", "play_tab"):
        try:
            data = _rs_sign_json("/sign/v1/hongguo/%s" % action,
                                 {"vid": str(vid), "content_type": 1,
                                  "profile_token": tok})
            raw = _rs_execute(_rs_envelope(data))
            j = json.loads(raw.decode("utf-8", "replace"))
            _jcode = j.get("code")
            try:
                _jcode = int(_jcode) if _jcode is not None else -1
            except Exception:
                _jcode = -1
            if _jcode != 0:
                continue
            d = j.get("data") or {}
            vm = d.get("video_model")
            if not vm and action == "play_tab":
                vmd = d.get("video_model_data") or {}
                if isinstance(vmd, dict):
                    vm = (vmd.get(str(vid)) or {}).get("video_model")
            if isinstance(vm, str):
                vm = json.loads(vm)
            if isinstance(vm, dict) and (vm.get("video_list") or
                                        (vm.get("dynamic_video") or {}).get("dynamic_video_list")):
                _RS_STATE["fails"] = 0
                return vm
        except Exception:
            continue
    return None
# ================== END REMOTE SIGNER FALLBACK ====================


def _start_stream_server() -> int:
    with _STREAM_LOCK:
        if _STREAM_STATE["port"]:
            return int(_STREAM_STATE["port"])
        for port in range(_STREAM_PORT_RANGE[0], _STREAM_PORT_RANGE[1]):
            try:
                server = _StreamServer(("127.0.0.1", port), _StreamHandler)
            except OSError:
                continue
            server.daemon_threads = True
            threading.Thread(target=server.serve_forever, daemon=True).start()
            _STREAM_STATE["port"] = port
            _STREAM_STATE["server"] = server
            return port
    return 0


def _b64(value: str) -> bytes:
    text = _text(value)
    text += "=" * (-len(text) % 4)
    try:
        return base64.b64decode(text)
    except (ValueError, binascii.Error):
        return base64.urlsafe_b64decode(text)

def _branch_one_bytes() -> bytes:
    if not hasattr(_branch_one_bytes, "value"):
        _branch_one_bytes.value = lzma.decompress(base64.b85decode(_BRANCH_ONE_B85))
    return _branch_one_bytes.value

_BRANCH_ONE_B85 = (
    '{Wp48S^xk9=GL@E0stWa761SMbT8$j;R-wN{#^houf7QIIVU7<Ew*6C3?&vQR7`VixMIZH9HyzSRN)dgt5HsOFl)*@6hSxGmq5aA'
    'QqcTJ>uEXt3ca?@+^++8<`vdWaS1a!^(@3piHN^UDea^utz&m68PwK)la*43U*mNYT~Az3vWRR9M@u9%`>|`oTuVAm{6Xbi7<B{L'
    '+9%}E{{R4tW;N$iTuuPgJ`u;tZ?qE#6f{J&gM{zloCXZoG-hquoMj#I1srY?B&~p9xgbUzb@!5*4S7ma&y#>iUoW)6rJ_BOyLIpL'
    'xODyDEOHDUy)Hr^$hEEodD$hbGrZQIEu8`Tb_H;~Z>VMWKW5~p-hONtZJoi*u&tO=m69!Z>V7E`+W`F%rB6Z`>9J*SJ%Azqgna;j'
    'pyLxZi;ycJaM~j<o%H|7!w`?YyEm7i6pMnWxuw4z`~B6UKR|wY@2gl<iXrJDd{_1*$qp;ibMN}xIL<*Gi$aI_ToO8niDZ|W6uz1!'
    '%)Ofu3qfRq1h1p__0g|vqG(?;aP76#`-*@WsTbSc98!AL83wt_4q^NHqSkY?D&ko53i_{F9n~l_{x^5C{H|fMAIX4f`wb7ERjZ3y'
    '+#;VMHu5P=Jv3&yp^-ASDTXYC%$TxN7n?j-=xsY0676yMQ)eWeYkG3JD<>_>t{HhAIxC^4(?8&VcUx=ux(qrgcIAXU5Yosc?z1$('
    'FqfP|)2$ve(&}uw;(uxdO>E6dMMn^`79eTmC_B=qkOB^y=1A8sQi<MgW~fDdW0t4{^<IjM^J?x<&Z1M)pYO&uEA!yRw?Np_Eoi{o'
    'V9dD%VA6x*g>j#h5;4}+#ILn~##Qh5V8-%l`Cgcy0u7DR!N$07Q0#BWZ9icP<a5UiL*HS#iW;QiR{)ut8&c9ibCtR^s-hvxT<B5I'
    'pZF*<3Mz685I{5Bn03e7@&D%xea0+oBiI=#Ay^38D377%<QuMZ-O*%Tv;8|=X7k@BR9~m7iE|@?x%zlQ3NE968S;+Y@OKTIO1nRQ'
    '%$PlmG26EWG&hsL(A8Kvzr*S5Ay&gwR^Qs5EP|lmJc;6eX{5+3>-W3P^XQYY)|Xa<5v$^`p|naVLW^*4x>oTf$}?2%{6bD};l{wp'
    'UXx&>{O<J~x}|>(!V18p93xBW_5+H#yeu03vRjESLXD$A9{yVQwj)I(NohO>ORrTjPEA{?DAU0dxSX!K7471{McHXwNi-H;o*fS{'
    'A^u%?y|GH!Rj#yLuLt`!o<Kf)Y(ZpN4Tz3<fO`#$DE7bF-%oqDst*3_DWg8nZiEfL0Og$<i9XRgsx?2^G>t{jYLYX|a)tAG>|ahQ'
    '(CvT4r8nG+e1c=US5#<;4qieQKmF}v#Lir5E|do?DhNZDSa32d|8J@+jja&PG#}{s>QAtW@PV$U?q=(1XE9c#V$_wg+bp&V&B)eE'
    'w|E7%&@=fW46%KQT|hx-6(^7@;GSAuQiVAKWj{$=N<Dko+Tu^~&_g4k&tWyT+RiABes%c{2GlZizn~-ml%l&HeCQ7Y89{*{FhFJ$'
    '%A0T5Ok9YTqU!Y`FOD0Vll<93GAUvEw{f##S5Na@_<&-g^C8;XNP;Jns4P4`9G&OuVy9F{ye}9pZXFBGaV{9GqWseFXXDkv-Jtr#'
    'X`v5*<V}u7WzA@LlIItpV&L%Dnu!B`Tlz^fO$|&4Ecr^f5@l|Pk*?l`Q0k`=`(J9}mTP!oxXK|5+g>iFaV|-^t;>U+e*p}pUxsGg'
    'R<;C@A<@#B?1bIdg$yI+yA6AxY23cPa12A79#Fv)!=h0N+GRs0Kg078`}Jx76kkmF2?7`fU$Lt8m3@5>LUp7)McaOF3%leJQMA(V'
    'z#j;PC$N!2YwiDp$FdZE3B6)aNBYUa(TNaoy8X~=byBHab^*nv9%*}Rf54ca_b0AXoR_G3a@6Q#ZFpU^6?~3S9&n|oyDT=y+-aSh'
    'n_@mxq0;KkI{N4=aOj0w-G;T1{5|jUk~rpYu}~n&xeXONR{x@w=wxoIjOh3^cwp6#*_zNzKwGmt%gS9r?F8cMjKT$lB|br+51yB2'
    '=wZV7fy7D{`(29#`6Q#QIa%hm)is>KD_ry#_H*-F*|Z?%Qv8Wrj@X=do{p=*x3Fz@7wS7@0b~~-n@Ufde^yLqtQCm?0O`Da6nn-j'
    'r9Pog2fjAFwY<gel`&!+$DANDLZf`IKhg4BZGPdEYX1n!8rS+gQ7lP{?{KO45vsUu2dS7*+lGbck?L*-g91mpEav%V%JY1;m@7bb'
    '!~8*@(PmIx$hM4)kQD#-N9l_sU8UpQyq;#!2cR64Gr9}3BImqV(P!p6uw?K%E^%~`2F*P-WIQ3uw-kIk4m<8@RYF5W+XhoQx`p6k'
    '+9I#{E}8>IJkyQ%q6436nF9t#Lsz;}b$hp5{_)$_DwZec8D&xJpU4!-(s}b112NIK72XtvrrGX22}y~3_iro{&MnhETA+DaK?Xi('
    'Q0J_&dFeJ5#7fK#kt7e^e@c1D7iOsd7Y$~wsRTJ#qi|^(h#yWd2}FIU8B9IG^z<X74^tO-6ur(^CZ13AW`UFbC{Pe%@)oIN45MqI'
    'PHdq9D!Kbze*P?h!OC)3qiB!l?49WS?)rHvoGtFxap`)w1=tf8AMQ5IfrG3!9*(uQp>&-907)*(j!(qXjiLbP^#}@|w33k4F~`7m'
    'K~fLbR%d?z%hl(M*M#B6)+ez&D3$JDYg5AF2vDMPEE2G;dt-P!gtE!qaJ41%TjxghS@IBUwUEIbBB|AJ4?hq}BLavJ+^|F^sE80o'
    'uLA?B96n!Yic+9jWQ6baLx|+P0BjCKJP6CmKDt5GssWs1oekHG4ifxLAKG`*ebaE=-5kobMB}Pz;R0REqN-x}q3%W$B*jB?E{A%B'
    '2MhzK1%uoumz1tpa`{9cjKqgYo(@1|z(N)PeGvIibln>rkSAlt;@TjZ46mVE-PxOR1;;0DloppysYZl<liKBRKRt?9$YPa;+3T}O'
    'tk(2rC{(dZQ`ym+rqP^|wr0OI>e6G|A!P|?bB1T7wCbzf01t(nEUGrFWjeMlraZ}~O%Xn~3S`Ij?3XhZJj44r^n=^V1+N&4lbxGo'
    '0!x)@u1Oh2G558Kzoz_xRv^@R+Sg`Cz7G*Hrru<u)3M&MHearUo8*q=Tm|q>F#dZW2&@Gr5H7wXs&LAz?4wE7`UwBTRkeMY-w&~x'
    'xYPt=bzf(89ffpeR@daZBH>+i&9AQXz8Ag>QY~)CA!cmHgH<ADaviZ)5dYJuj+}hxlHaonh`lzE$v|TZ2F?t}1iK6w3;xx3i`k5E'
    '3fT8$h)$9gl59pjn9!Wyy(CiSm)fITqjj_HC6bB*xqNUV@F%^;AJG{&N#upHz)q{2eGtJ{3Vt*~?n6mbI5?3tt&&kjlS^Jk`5AKk'
    'stC&F!}ev&(y?w&Bj#pL<xuFqZlgCPdA=?Pv0St5C9@`p^%+}>PV`CM4&WXiAA=p%;HSE^I8hyHb@HbJlKm9(B<&rvxIdWJ!Ra`W'
    'hBT1d#{e#>cz9y9sU9Z>FD5Whu?djyd$z^Ls@m~rs_#3A*V$?hFlmO6p0uz~8wP--L+&#T9-XiXKJ4AQ%8r0jK1b6h*9Wi$-*5_l'
    'O#gg!K%y%um(KnRmO)=2JlcF+X}hP7Gn{v@AW+9!+?D4&s3dzwJ?<}0CzFsHw)I`q@f#x}7%g)SCviR=d%M!Rmu0E64)p8)od~J;'
    '`uAVx3hx(ZmT&ZB5FN_#N-S9Eo!g%GuzQb%boa1Ar5RHkT*|?FDT530rxbxdzA|UYb0wSBm%7Qn@nee@gz=>xU=<{_-qSfw5uiL;'
    'Mw2t@X*I@v5gyeO;Azw^vnq!jZL<eeC#YGoyR%FFGgKx7>CTY%Y{$jEnTUhmlE>vWa&xR^daeIgtPS9t@UxM+5D(jQtQ_K#m>{iU'
    'O?L(Lsk3<&K&Ums!V4(!0{&6z@!u^0I%2ikvMuCv?M%o^RU4iL9Ul=Tq`Qq@Y|gl{oFV~Pg{3!t#0?>Pb^@f|3o+DkcL3`=U&&99'
    'n1ipU;k(6$Nz26d3+X9kD2Xa;);f=qm`iT8!@&Qu*cJ5i_@Hd;W4ON2#^@~rt|oiREpd1zc0fLvL#d((Kta6BI3vAn-V@xZV6?gw'
    'BF+>*#3Zvm$iZ0&*L4xFf>P65Fs@w&+C#wM^s41lRJlT>3OUK+H|^M(l{gmrAm#*VIo*I{)6)`Nzr6!nmw#7l;a=;Tn6ly2vS7=!'
    '4~fE_r9)9&$7RnSmaUHleEM)gsGR)UePI2Z;ewO0?U{4Hj^NSpP?ZKTS1ny~#up6i*JvMIBxfjm6!LI8GWXS)_4~GP0Tc`k@RHlb'
    '?H*yz0Ro+%R`J|{HtsE%xxbx|k*{5o_xZfD-4bteruCah1ep@1vlv6^uCy1}`{fpW42@`+Mu;V?l$yPujd?<|dg(yXnEsC)#1?($'
    'zKI!)WJ{_o-+z`%>g@GCWa}v981h|wyGx=%oNo$4GCZGs6t-$my{R~~VT)-|t0xOmFH*mG*~zgs#tB&P;ZmopQC~^2%k>{0d<p}3'
    'yiuQU#kl%qM@J@o1s$0?AI$+a`tuRJtV4h2xCDaOMA266*nM}E2{;$JcVMOTdlEtNJv@?I-2L%@2q=VCUrysWM}fF%iaD0e+pt)O'
    '8cDVSi$j093_3X&BFLbb<ehj->IwfZ|8hkc56tni&2PBSpf)>hw3C=z-?+kQb#d26(o17askq>W4Pr};0!JE#@sxOF9my2)h<;cb'
    'qT6pG$%k6+f=FhWam9}cQRXZN5wlU$%U1vcZ{jIriu^h(0M*xQrm~b4xv+A)2*h{|*OUZHRs|f|)GEKa&*g~)W2TtT@sp!Yi~Jp6'
    'wj$ze7Qh-nn-d7f*<Tva>4;;Fh?D`p1icS86F*iA9ztj-WD$>79%gsB#1FbG{_>5LsYa?X69@8s3xd{bEr<N~$Y>`6YU0#ux0)++'
    '_%@p1W~Su8mIu&SDyjn!G5Qr|8K|Nb9}JFJojQ+6p^;w+uT6lnyKtZS=3elR)`hl>nFV_s<6^h;+(3*4)YFb;uPh2sE(;xkw=o({'
    'rYtN4S@zdyB7&z_aWQZ;0%0E*48M`@aATEdR@V13+j;5YhV?niH+U<3IVS)kl|v>n;TU6E(jG84m^*Zt2HF%yZ60921r25wAoevU'
    'fmk@6FhGsIlMK1CsV8Jm4?>-}sW4nU_xov}%a{Q;0GBl>+%-!r4`9mrOw6!D_zy3Kwa6^~rCkp^A1C1|-Jv*l9M=p(toY6>j|X}F'
    '&J*W-E$Lo`K*Nd<EoHO-T}2;3saoc$h$~Cga?D2<*&5Hg46wV3^&u}eJhkX|agkeS8;CBK7iTXMl!@!z3#Xf2x*z*nF)B7N^U=Vx'
    'B1}XSW_z$tJhrx*(Dmrr(Zpe6?bMoEU}Hd$5nq02d;8BUsG-9!=<GO0R|^ib3p+0%`}yu_v~J#U1ypv5yk<wJ>O**eB~TiY`XMSO'
    'jw!2tgE@FcbNS9HRi#}gs*>CRWVgjZ+WHLslM%L{zLlX8<O*U*kHTO10bKQ!rz((U%!zunm{*;U4v`f=tki_GYSn_(WA2Q8P=Uk7'
    'YSNM`v$C{T^NR!Hx9ak32Of6EQM^virk&Mt_!gSCwpt|c<Bx7L(PQoVzQ$tp*1$Qn_;wc}g~yzw-duDWuhv`_SQ;@;W)swM@m4Vb'
    'W8AezVn#N9$eYHZ>k>UAErfG>z6II2{1c-NL1G~)I^m>#6?6%=NdcxVnD#ni3uWui)jx9C4=W~kLY|Oe*bewS|N8*!A|#x($!+mR'
    '&gaDU{A&eA&TJ~XwQ`Fl%NrdX4IS10ui2`WfEQ~bHe>|0ky9r;QeKb->WHB`kP<Z+-rb-v6%0~3m7?si`($DP(UgVNbXscA-z7T&'
    'BXqY|qYp+5s?p-tV9KAT`%Lp&5FG+vd$KsO$q>(B+bZ<Ei~zr+3)btP8>-ZV!rzOtPOZt8Tzpn97eQ+wLh9Tl!))xz{-b2}kkE)X'
    'EJG1G<A2Xjg)~Ie>3IPJPD;I6su@*;N(}z!o7+h>cAl{jEcZ2<pFrdhcbK-&I%8!iASA~9B`vDzLN3vW`c883<BT$M^gS3-#&^WI'
    'LaPGGG|E;t&g46)d;@BlL&Y*3TS~FomoxyY%V}Pk=!S-=MV^{`_4HbM-h9Yp8TC*Z1}*{l<!U)PYL@jc@=-i0{QK6{pE8y3AC#bp'
    'l9ydw1bx^a*@@o{E{{lozQxm*zb2_;&9t(7?XIcrpX$(_zxvcvGE?2(4pMG#-_Z%)u7M(X#=t?VqDUmnx$qkPx5p43&eK|G@e;E*'
    'bjQLK!U%%6Tou#CZjwn|W-T|PT}A8LCPa(L@7n%1m>lfCJ3Ne0NKDBGgit}LYoOSmsl1ef0PEllmj*@Js#r6w08Lh9+bSeom$_*!'
    '5|r6Y4Dx}JPapC_RA{VAT|+ZpKEEoA@4)`4S6pmCKGSZTTrRNRB@V7-ucDbG4nM^oJlA)h97s`h>~c&iC{2ig!d1#Ms|2EpI4<pg'
    '5{k+uapUbX&0|$96o+LU(VI+VYjGtVqIV$Uh3`7JiA?nYTAi`>VS+bD+GS(^tdl5+xK6nJ(&b5xU~owi2wxtJwuQfZM9MOwx0S&Y'
    '0M|tBN1P+_SY#BSCCwPqU4kW7U(8c0F&W4nF1xcA91f)B#zz{gL3*#w7izhnq>*o-vc{mLA5QT^YFI*ri12A+GoT(*4sD|;Di3L;'
    'ddvAmG-l-X;ZAVo5xfgM2m#Lip2TfW%kJ?d*tAJDuo;B0EcW}mr$d+~fQI<{!iGQe0|xatE}eU4w=svBpHR<fP(6WoFy&FT8NGV8'
    '(&Q+7Y;%mbwDXyAtMj{#^RRn?x;8cRw3_SKOUhQYa!+q1OWqIlj)JZrOT^1u$Bu;$Y{3nEyc7#(9Oelrup)4yx6w}}2nJRD4O|)s'
    '%rB{_+nfdK5eNdcBW`Z9BIod+IMwsclUxn(!bp2P0C7SD8_EA1q+IBikyuTHEyw!3xuIJaTvfb8c7EPcg_1Q!C~I+Tu`$dQ^{tD8'
    'gUR^F@;|pVI(>9nV9L4ct5-EG*Q2vOh7|QvY@fsu-mx4=)2$W&H%Bv*6Pkqo!X)sGUjZ*w?($clu1BKNR!cvm&l_A4!QaMjH<)|8'
    'n~62K-9(7nUGvuX);0QFvfsj__uhI8O;kdf<L3V*IPRzzDHf|ly5R+Y${!EQG?PpmLmZcy7n{u5$Ua0QuI(2yZsq;qPVdC}peq^0'
    'z<@pjzs`{sAq=EiGu9Zu+w$ZG0ss(;51f8bw)di87Zb5v+Ng67DfaSH=IO^;AYi6tkt^qUHR;7g(k?Vefu`^xoQN4#U)%-JB;8EM'
    'fQT`aG&H`LFoR8qO}2be^6`gmM;n?H_TU9O4M)BE6(zNvxy&tDQKK}R@Gy?a8rvU7vhZ$)+ei#!QQJ+GjyN1|T=)K-%FGHQA}M(+'
    '{CK+xt4R$YYgYPkZ+(JWiO4IwTumqD+v@f?=)w_CvftQMa>TFkgOHe@qOnFRSEJtXUJpu+LXnR*N4v`Q83l2{m1<!7cv4+eKzRpV'
    '2($w<QJ-5OPeQ6Sbs3`oUsgo-SIo}`aMI5R709Et|3kbwyohKtqkky8-SiNU-g&<Xqi5x&!-HhOoNw8lf3gR}HgICxVvi_#kSC9)'
    'wB!Ay+V?oB77Gr3qCQPEpF`s{=+%{~77M(Qz%mS?J$rj8RIJhq*k~4KsnvBFZi)F2=<j9bv;N`cK71xsd^U=)`imfOGvOI6yCL9t'
    'u&`eXa1#S>pvspU*&UREpagCvg(lKkm+jlKin}pFVycXE6L%w(vH&1}baI9hBwpzi>I<c3v>O466<?IPbZQ=$JR~w7xp*k*VFacd'
    'Ev$B@D+QyksU7=6>7L%@%{_50Sj9%@XzeAAOqip=#fq?ykn4q)2(|F|?HnUV5;G%>lG*m}Au;xPFQ4(+j;)-1SD^9BtFjE^O?z}w'
    'uU|!m6Hy#z2M>UblgTLeaF%`8f16wkT><Ui+TSp}e70Y3l6@Zywj0Dv=uQd*K9?KRag-yLHji0#P!`p}>fnKbEb?e@em~s>XttyK'
    ')TceKHQ-~Tnz{k+grpi-x2T;K=yM_^%S`iDEe!1{lj%g!G~tdPIc}F1V7n8}8Nk*~w27SR70RK(##!BZ^@G6-XQEb<XjCmyJeW|2'
    'XX0>9t|3(uBG74aC&5gMh<}|_L8@RrOvt1qn^KyK5@*eAErDMMa|H4mlpeX~;P@EIw^#%8$Fs3W*5yK!O*hzqcb-^@pHmxbYO?i7'
    '&%4x!c>e_}-F<nWRhBR%3=2)xzCHs^{<K7x*m|<326#w9!z`yerW1}xe5UXui?A2ej9YGoX%gTbL03dT!(E(sf>%GGS6Z3v%bqA9'
    '4&dC6(7GuQAaO7{=>r%0nX@Q*tc%Q^bME5x!^o=9e2DXGmRdV?tK*Ze`U*vd^Cc)i6G=%2lu6SA329j44pM323>Q}aW6O}TIN}PJ'
    '(Y^EKmiAHwt}ZeXj;B$)P;W3qGjf*z6K>R6{s4ufaa%$47e&d32a{7%7`^=alj<NPhZ@hrzhw;a#18X!#z3;X>ldOIo_7_`9PMfV'
    '<86~9RK11O2Dr2@VfeqJ)icEr(oVh{jrh*<GEoJ|tt|5^L>o6W7ZNCf8jo-ka?*2<v*ArvW?28ls)^>>c9zWz4|pJ^$coH__5~}='
    'Mj)2(s#paw69f{;*cw2J!qurM{7Qwa!$noN5)<Y#1iWs;q8UC~2obh<a3<t9LyEgExq<yEfT4Mm(C+LE$m6s3$VS9bKkfQ)EW0|@'
    '!lyspCdGd}*}LySa=mo}lm^U7;%hc6_b*`k*A>PTcp)EoZhP@)Myju?zy}cv6x0d0J+gd~7-ByisLI|O>X~<X^2b7+uyX?^w|Qy#'
    'cod8xtTucA9uQ#BEVOLX@^ZZJDym^TA&G^UOd-BN3&jFO%zpa1qAQBQ$2$KwYFL7gnc?1|NCtBU)c5g*+y+O?9GPn%0BPvtEY&Zk'
    'Y906LZ{vwED1*AK5pGUF)e!*f0FPgD(Ecs+F0R<)qqRk)^WcrAhga_e#QaKU7;tDMj0Qi0)yCV!K&A&}V+zYx9w#aTHoOz6Ws^NO'
    'e}@L5x^ldz@k_mQM9=dhSxYFr*K1pdF&=LR3FTQz=m0rD>HCtJRO%=b97P3M=iYoR9501E+f|zhkdjB-ml5ulYLJmy$;X})JU$+3'
    'zyNT=s|&ZPb^&RRoPE7Wytzt^5i^-iyOFQO{2n1MjAr68i#lYjQNZ>4=eooL+zpM&E4Jkv6N6AKqDj9<zDA8vb>hEF2H3f)Ehqph'
    'I$`&19~xp|KthQK>8t|DOAF0Fq&AUnTMuf6Q`n`VsVE(_4L~E!cl}FQDg=W+@HIkucI9Q2%PY>X`q)7P!lf>fPm4&yX5&a%bZKEy'
    'm}FRrxHg!l1$y9y<eVyWWULXlDoC2j#@XxmXGO+0F>Ss$ukj&~twB;p_?hAab<M?AcX8KE2>Q`}9Mgt9Y23OF3A&X_>oGi<n#;$j'
    'BEXenz0@hx%7?+1$S)@(_&&O+g8x<~E>GXT>tUe>LAG~6d7{>2=VA?$j2svmjI9LncaGVXPfjK{J9fDKJ}7Z+(7%Sy;<ZL>Z?g;K'
    '7rYq|cO>Ma^A(!fsLpc`Ov($85(=_aJTcHz>vfvj)8LIb_vkeqBjdiddaQl$Cgs@;xAk@-%pjZ7;VnIFoD7wecc47Pj<RPokEU=w'
    'k{h%I+G>S4z<AO|;h%k8`JLh<>81ELs8~#u1ku8y@4?1EzR}~D^1Xc-^Z2{`=hMlANbzs{o6#@S2T!_-b^~V`zxQ4kKB^mHF*;r*'
    '6Y@H<<CsJa#Oq9;Y*T66-+(OWBOb*~$-hGY(K7#g?h&LUPT{hU3VT6*2i0(+uiRoUs&{rWb7?y8c*ao7<8qnl%F@!3zh{8F`$Gg&'
    'b6*)k5j6>d&y(Wf(Y&q8zyyKBlvy}_Y&I{%!f#$Dgrs}F>QGh*hn2}#WNst6!Q?wz%p0W6njR>>cz6a+No<0vS!G=N!4Y^o+q-*U'
    'yD$@p!i|$I@`{X;v1fX|k5z*J{TaL8RKb)T!vpi_gd$?mOSdG)%3qc4ix46SfP;eZM#Ii((=+We!%sKq3UCXmEEi`{eY;(`rmdqV'
    '9;(y1{6niqWj$+zPeg4?MY__EReO|KGj2}I%NObBmiEKx{CB!o=SIv4ZU2KJOMhs^ZQqbs7obl9^|8){XqaNp+(039&^000Sa^h&'
    '24%u1SGd{X;_&jh|1^|z3t%L-=xP*V!u%w_`$IegUxv>39@ku+aJiCq1DyW6ayl{SLUVR268{cZ7$oh(Yh~pAabC9C3`>B^8i3jw'
    'cgyaT1*d%;V&x2?QGZSpJyN+@7O?W_)zWXN34Eoez%c<|^4mu<_KPoCRvjokm69iJ4ACJ``8J)wK6{|9dL=2{C6~&fSHc!~4x&mH'
    '_m^imaD|EzFcow!V^y|CI~T6}1`sCH{ZqL`LG|rvl7UeLtOOY@id@bc${0dnFCBGw(}}p5kA*qB*?g^Av553SNeW~CO`9#pr~P~q'
    '%2(z1>q&+-X%*JJebW#_MD4<r^+IaE>N8WZk!u)-rsr(5H2#)1>;iC;@*8I^B<*_|q=T2tOtpm+K=Fe3%P2`ymsz;GR59Gb&>srW'
    'k#lwi!x3Q1M?^Q_<cIisHUzTJY$N3z)A9V)KS%uUyAm9`?zuUXoQ8vEg0n7WrlI?l*AF8zz>enuOH=X*9c}(leKhA-qQ;462_!#*'
    'Pe?r;M_4Nwfd6-`X_Fb!6PT-;zt-+O=^Jz`-JR1V@B4I>eR+ho00s6eD;9FgSLqH1wV%@F^$gs>b_zxfvulv|;zIweZ5Vbbca$B6'
    's@#B6JERzQvsUQ5FOrX6>Ta#RVTbm@km0(utG&Ke1hcv4<CvH{mGy&ILfBTA0o8ZZ1yM{x%H^Or5jf6J?=L-8d`Ya2m=(uTGO(Da'
    '+OM)bRzW@xBd(3xkWyM7Sk5&>&zdr8=7AX+Cb8!iUv`?$Cq*}DTOxb>yY`v7Cd1^lBF*GQTHc<l`m>8cuX*^|dmbpr#7tt6J$t`2'
    'h)c&z03gs}>eWqo9~BsDzYw8VZ6t&9<r_cb_PL<iu1K~&p<x4ObUO@n)&_pV((HP8j(!4Ww}-b-@l3#jzoJ^zW)Jo46N+raSUzhe'
    'o4wrTSZg;LJ1h4I{|#Q%(7-J<6D|@$s3p&ODUo<=7_k%O=0@CARS{8;_fY&6rPJsyQsdN=7DTusc*zmfTSW#9-e%EgiE9KQAk5kw'
    'P#)s%h|B`?%7FRrlADbY5i^sEZ?Mf2zcdq{@_fYD`^h=Lb+Tf><b*ta)$~*?$wYK3e83b!e%;JNFx@0zqOzKQZvWwq$BWy6$9API'
    'VZFw%dKnNS5G{^7$afAKLlLTtPwQCM61v<iaU7i84HGLfXsmQlak5RJ43|%i0sgQ!s?GS>oB-kd;m}c>Izd7vAu#xnYZ<?hz~f&_'
    'MO+7}p@|VlWy(`;rl}eCv@HpK9@mUp=M^5uaE0Z4`=_CWa2@hJV<v*B=N%VWl=bFii>TO{a)*YzAsX^Qw(@XZj})i?G07nV$&I;u'
    '%-}gIAIQPL7P;M2&tpL#^K}aqG%oNFJ061=`7vO4x-ZAbJcX|RkE@67);I>}p(7-Ot61m>5`pjRH#8yI+EnmtUM@g1|3oI-8o7kQ'
    'XFxJ3X{~ep;*5O>;?GCGNf3Ik+hbD|lDo}<_L0>GCo1cOkABa4L!<<fmJ!BQ?Hf-8V!dr8IOEP$F}zZBcRVol^D#-;-~Eq0?l>eU'
    'DiRZy@DdfK8_H;A2RBmyBu5ZmFRm|Kh^9CX2Dc?c6B)~b(4p0LX-x-@DseT}jD`^fcOOR9jVk-wZE`NTC<l2ZQJWS7TvShg%Z(*E'
    'r{T;Db4-Z)Wjw`1c%U1gbN9^OAQQkl>?z!~Skzxz2-410{ur4^P<f)v|DZ}t_132kScw^ni-t%9k9XMrWAC*RoMY0gP2|l7wl?CI'
    'fX=R%qA=dXXCFt;2%Z3h9<+nW(5GWU%O+DyU5xND_xM+(3p4ggSuW|atHu^~y)H0&E|IuYsXqh3h}*P;fn&8WyoXi?V)la^6zOKu'
    '0vPp6HamL%z_>17CZsM5cApJR_U{*36Rh0h1qlg3`kuxmj1&4b_-W|F?OQDMg~ISMnec^>kZuYed)n)eYCT;B;t?v6o&>CS{dIJm'
    'h+srIc=rKUx*PB&ReQB1P*m=|g>X^-8n@c_m4^3iHpF~BR2j1EI74nv+CT=J`mNSK0i?*esv~zHAWK1x+Z%Yz5%)Oas!b@;O^G+P'
    'Scz$&p&^ff`xXeMo?%gXzQkm3#=HuMGK?FzmL!C?%B#M|2k{G&_vC)4OZVM28#w-UaR0hi;XXd01qr7u-w6jPmXxv^G669<bmU^g'
    'k+MH?ay-OD9|W;<mF$7y>9cdq_xA7mS@3B-o8AmW1LfQ1--jU<l8po8B(RMIo!<!Fb{Lh&1{Sgq+Uh1dOGN;4W@+k{BojfHpr&UA'
    'oO%t3YNigNl<aCMd9FH7xz7`w_R8vdsng;ID{aN*OoF$jqkTB3IEb2X4@4`kt`e3B+FVzcN>}%nDEQnRap1LS{?U~c4DpUHhY0S6'
    'A25$sj&A}-vlo!^Aj7uuHfJo4AF9&@aQcBJGxwBs1gSWVx_uERU~L*5S%AWc0x{~y*^HAe`tvS8B{lhL!;4_w)`h|Gd}2C3lNnXv'
    'D%j)-sc+g0Yqn=4?L9(NP}4E9ad&rw1)lI%AV*+j7sEtnt4A5pN*{C(Jf&<7xN1};$2>_POQ;>Il&(22NkLQ`Bou-_`OI(4!JWTL'
    'RXZircVC}Jyq>2M4z=*F(Jj?T{Zv>@X{h!2aAq<jyp7FRb2c9oI^0V46t%WfhFk;cd#qtsl+541VDLDia;TeZg(OgpD#k_6MMBC9'
    'VKMoyj--blBNw>I`O+zniuZIe{-amNawhrOslk5blTTIXyeg)+>r|=?Qr<-t!EHSMqlhJI4%Nkm3hZ_Y-<|;Im_2<>Q?cf3YCTp}'
    'xD9UFPR6GR*P6ZhzS25DiP4&TSD<oQpT!6Gs>7Ce$--6qbV_n?RF?+>$8I2x5+}Wy!@D3%z@X%J!!nS-qms$q)YOrjaNG@3F2JeI'
    'B11G89c#!QRdEil3SS2Dcnx1iDNx4pwR7xdP$NK)7b!FPocY>_k@q|ua8R;6)J3Qk0h+YL_iRENH_!Lu9RP3h3_ksx^LPNmXlY!{'
    '7y`-skrRe=0^nqUEM%ZKm{T+YFg+{ama`H$UfOu|Wo}{~Q`BSA6bB`&x3baJSvimiBd(B5ZRC?ntIf;FDi^~|FS~vN;b7}SAjEQE'
    'NTqu30xy1@Wo%8r|4vgb{Yrd0;iN5E6jIh5Rqv4W^h#gT-7@MKFZ93v`_3A;JN=uCYZaY$MbH~=2QSWKOa(W-8el4Rrqrw}0UqvW'
    'P{g<?Bt(*K@H)3PwgsJ2FAd%whMYD`#D{0sxpx!Y>0e+C5|+DNKFUJcasKKjYAptG%7uRTSR<4>lHQWJAhTvl%mRf9J|F2jA1VCT'
    'gN{3cA?R97Pqm#W3xbIEg_2nC;2x1T=Vnp5tTwP{Ju9N9BufCnfhrWLxnbVa>Nbg9{u4TMXk;+<XO)1>SDrjnN^zdI7K@#L(GW}r'
    '1$=l=ni>jyarNmc<82Z4`)X3yy%w^5i0Y*JfayxJ_Qa-04?vh6Fk8s&`+ej56KkW=49@=^@F07CsUMw7*jhgv%4+P~bl*CSz{!U>'
    '0tv<kS^Y)vpjZ06U*eTPN8;lIA4NNo?DdCQvS8?5w3-@;=+Ev%Ll7Ej!x$LO$sz?n@I4~$|0`L`SQ_;kZ5CSY<Kxa0^i9u|s|~Nw'
    '1~5HbpuddQ^Ls>0M2!hDjcBkR`HCnm|M4_Zd35d!3Jl}iy}c@|KWWRIr=Ay^i6q}#uB|s`G+6{D7!;GO>PnRIcm8C2<lYzvT>lJ%'
    'g-Qxx`=^<B{^573Eqcl#pWtT(pe$O5MQlBxkJGtydEiQN5yXoyI~4#ukHZgC6_hqaouEeiEDV^SV}&gd_|Kg2iBR}rqVapm%xvks'
    '+_d?6R;8{Ne?lt&9&8h|bep_%wskas-S03-<Dd#?cRAcX=fQi)-~%&vdi_wzuc=b0-Cn15PCxDt`9i|kR}P(Ix=cz`W-phCNH*|C'
    '$~;?wMTXi1Wr%iOGm&&`tjV30f-9zi!?Rg$!A5>w8HU%ynm-43nYiihePYn9HOx^R;5HPrpPdt^;t*iC0Of7gK}Chl1FPoEOA`_^'
    'm17c>k;23<nRV#)K<e9zZ=+#20%d|kP6k?-Sme<)C;_s546EzYujIh88D_MVwUz6H?>UIcHHbN9-H*(*c5_<;4{9T#v6(WzF3$t;'
    'EYj9-3GTeJBGZiFNKfZ5l*&M>sm0<WfGpwL!Q2|l$&f=h<<)TL9cRRh%(r#<`*CAPYAhKG_Du3T9W0QY!RxRsj@S+GJ=_sC>VdpN'
    'ME!|1EI0i7DC!}j!F=O0{r#|e;TmN9x9#V+$?D?@8kBrC7+}JyX^5r$l(6F_olq+fQsDS`-zif_4dt3f)<beuhGeLPfZo&KLAPMw'
    'M=(g;79BJhMQwx#5*JRT^S8QQv+p)GzL&Q~$>C5IDd)a9lO|(VGa#SQD6ufB>rh;QXVk#)HCD>Bs=K#9oL`T(odYss>huj7K4c1I'
    'y*S~@u!&`zXR-(oQ+u7y{IB+?57IlVH^Qpk*l7x1?*jwq2@A{)T~eLshb|zTAx>`{)%2h~vcMAj&+PCLt~!4zq7UDMO3ZwxhfGB@'
    'uWYsiL7L8yuzEOYXQt?ICri|!tliMAM+#h@$cAQ#foiQnkY?e-cVsf$aJ>5{r4R(9-Fko?JK&q6ghJ{5f+M(2<vkq0iL(e8$KZw('
    '+d%060x0%>f<piGCLK^r?LNFFyU{k&0k7}RgHx^U4*(d^kWnD*SbySY0(izxtv95wcJ)ipKUj<$3$nTvw%y7=hV%U*$>QefYLGM^'
    'T~Umh53Lk870J46*~Ox!KPnxp`iD#S33?+Kd|fdDS8d4&TD4gepnv>~(u@UL>;eZG!iMVaUqBy@YFr+BNO<I7ZmokXvvew4`hH5G'
    '`oZzpURSOpTv_ICs1AbgE`Wf1DO@q?h+k-gy5v-O_BP%pQCb^qb^$_b+afLiAy%tz@i9@W&!~hx(-SSF%@*d|Gvgc~y>a3HhMq)E'
    '-18&ss>uppRbGFzP^<W{&wIK_2*T;BI?3o7odv~EUP_#eg{Kc>Mpiu=4+^?@;m+KYjDRFo{za}^k{a<U9fkam3lZo%1v(+(w_NXp'
    '?{(sHuPZH_hRsv+fNFL*FW9~I9}$tucVNTGvgamlc2R7|Y{ol52_NKx2%v*FVMH;5OYhA?6*bUhj~*-gkG^4-A@b~K8aja1j&rg`'
    'm#+0wCifK|as_}Wj@L>Q>YyGPAK9M43FD((nusW0IT*+ly}1$@8pI+c%49aac^b+PHy0vf4s;zYuri`)+HO7=O($SHgGK3dRS!R_'
    '%tVlLnUq<~?=(hz;QUB1uYz-PLxKWg2M7b(%hVJ7$NV8KhCqc;KFuEdcZcHS^%5v6TF~?Mu6IMhHgd9(KjXk=NecW=DOiM3<tQ5o'
    'w@B<(`RDmcQ(~Lc&twS%Wznhn@XT#+xB|?X{cSx0QGj>LX6^#%xSC?oJM;`w-lm-8DNY)2jd*QOv;_C3oxj2VQYx$4u9HyCMt*02'
    '>TbVw^KT>+txMSW?gE38;peu{7aJ_#Q%Yp$rngee1j#KQm|po#ODOzV7`HwTx>NJ;z5hg_zSvdevUyE20npPlTB&@&hk^WNw;Qe5'
    '9?rlvL%>R=UeauPL_M2r!3r`F6|@5&=Gu>tPE$PPeJ=-ClQm6vYTe<!0exa-Ou%Xn?eCH==^DbO!7Cy!Ph0f^iQF&cYdj8!hEPe;'
    'lY*1z!QTsLiCu4Z@GGL+`=d>RpRm)aX`JLg+H#}d@`Dq(U|J-fo5Lme&^`s)t=@V`o_maG&Zq|AJW@T;h~R>*pEQJ&!{#3HRzo#v'
    'Q85b|&tv;Rj`J#XLXktDIwu`Fvu(>LYz|eSD(*r9X>q{0Qmny<`$-B&K!owrcmk&`P`DTd()hw;9KPkXSn}lU@+72T*+c9X!p!D='
    '$K*OP!Tq}sEX&>);@WJW3uLVyn^jj0GUq(q>++wMq7wGo1gSc5Nk6TpVG<9)^HcKJ@j)q`BCx3XqFFHGj>TThkZd0*!EYiPI?K+n'
    '^rE;EHs}@#vcp7^SOvg(YD93MwOC3jSB;(x*NRlv{hZ{5&_bsiBgNkFK8i=E-gf+Z(K$POGN<eHgH=$yFkJ|zaN5k_MRt%46gO4S'
    '<F<N#^;cT~IKdf@zcFK;G~a~25u#lX81ig1ux>5XS;%%&fAZA4J}r6bGEb6JF8OBL<11D=ql-*c0LTwkH(ZLaU%+KkthH!!Lp`96'
    '#in#0g;9i?%;TtAR9#r0I{8rj)(5EMizbJN)7~u~uMZ^-L2i?IVB3E|jp1F;)aS#nvGCry<vf3Rch`0)faSg+lp^$s4mD!59s<0#'
    '@|e)#yWSAG#hJm;EX4u*aP>svlwdad9&#wZoPW;99cjSie{SuwaOJ_XgZw`6ze^wDH(y^9itJ)CtrOIjX9L{yN2H2kV%ip^uyh22'
    'vu;BwHd$IZ-rBx^yj=t{?jXCwe-??jLwBgB*b%db9Y@}*SBj7EkRQDLR@!#mD-6sY@7^iVIW;@dl8?vS3FM@%O??6{27M%m@@L{q'
    'bJ|-yyxxY5>y{ETUoKIG34YGX_w7}E=tAk&XI<`T(DJ=vEX8SbX@r<6q4+Dw+%H)v9w+lj-{MzzKZ4fu|J%>^wo;3@KKBlmYN=!n'
    'R^G$2EPlIA2wlQU!5)NYp&hm;-pM}VJ$pj^nzg5fYnWxSxD*%zgZ~iHfX*{}-7U&o46emBoDj$b@*7`qi9q%WV3*+6qalokfCVdX'
    '#+;==oWs6^e)Nv2atQuTi#@>N%pL%GJL<PtLx$5_vX+;X#+5Kz;dCVHX4=;*71k^mLXZ6@MuH~Axo2K@u+98{e@h}w6PA1Z{A>Qc'
    '`JevS0ax!p1P9{~B|h?cLL`=GZ@)OUaL<(V^|Xfnx_>uUv<%F0#rBCV`93{2r-o&h>3i8GUjqH;I+>(+U3_5R{^}+60Na*X`#OfQ'
    '?<l<FAZ0uS9XPEt>=|&|Q}~MxI3z@Y228_}eSbC>I{fnsfzaK@q<sk}EO%#7q)l&+O+_rG0cFqN*eroM4D?lU(e9jJc&T^a1OWyT'
    '$~vt^{@-J!e3g<f(3#ZRhO3yj%*>nZHBa|<G$-e*5AtIQ`#+#w$mxl96E<3p@{e<TmNb1sw_HZenAoH%T0{RtOM0t>xD-3Ms26qF'
    ')qD=~o2rYW7^%FwH(Aw`GMUFqMAIQ78>4ITjp=^q?Y7-DZ!vd<lHt1-7}S7yE3EnT(NlWg0;<Qw)r`|ejP{bFpL`+gl?;{`Q`<is'
    '73)<5iwYB806>2UHeW4twMP2!x7EP{`i*Gb=VtdncHYhU(S%x4vA)gWO9cJ>ev_@q^s$@HuelOqzx^%2oc|<7ftbi&#?l#L`H3*1'
    'AmSV3(ov@c+bG@TE8J$gKTUdKMIyL7A!Z{&w;xBRH9YsAdm7<{z_--GVD+Hh7+GvUj!U<KVqhhEImTMKX8F8DpwD<*-_>Y3A!<%b'
    'pW?3UV(64!EP%Yls1FjvudIFch8XVZgLtr0%q~rTvP4kPv)fdAz(dq3OHLuYPmip({U$-D4y|(d{UbKzbc(jT+2Q&jO%3(}l`u|f'
    'f_-c-`b&Fnnwxo~`jTetvI)s6Onu|bxIp?N>o~S^5`aL3%Mf`Y<r^RZ15xwuRk2j&FDkt+sU7YO`H99o6H7Exc-f}-)Y-aefpr|{'
    '8g22E+sOnDBx(vL^x6EqS0lnd@oFEU-*S6HvL1~yaRaL3_V?Mh8JYev0cy3j-6a2rRBBFLEA8jAzDwrYDz!x9gH@nx5aB9o@)D}s'
    'RX^!ov~^^bi)f?21<h4Dkwth)9OvVs=jH&UupwJ59L&VYjM<66)!!>Af%KTD9;V1{EO0)x!;D-Q1kT>!s1W)P=n@Nz?`iU@pYozO'
    'VpN_br9K_$!Pp?$9&_+l_B;n@rJ(S-%-obrSw{1Fwz_!ujwm(4Rpi9rDwUlz{~cy0-v`_X0il0rImnuoBj0lCNeTFXt%s^&#i|HB'
    '!@6v7N+G|~#1riQr0u<b28$fFD+Lv%dke<?R&I+eds`3<H>!@_W%#i7J1IjkRb03f5w%O*!G%0yD9lR$>Y+7;Y7Us~<NL@TZ9;Bd'
    'Y9*16x?#^=Lr@UAO3dE;{(pJK+AT<JbZe=QVio?1)uS6Y_v%FKD@lq0#lik1hBVrkjr#Vk|7%d@8m3yeY0~M6rj|{e<DPY!kVJ`E'
    'IycP3Etdxbm+u-?f2(yOF@->8p;i#>=rQMMb;z_+*MT8HU{V_A)Qi~18YC1+>}OW6c3x+>6+7_YpazZ-K$NxsJjxeLZ~`&$zxE{!'
    'A^Ie=5~$Rt<s7tV(J!Pjuh8K>O6G;P6l5Yc<n3HnCIZoeTT@TcfVV(iWi0OsTdMPZyk}BPR~DtEl&mL_Rg=9OiF*14c5+xZuv`n-'
    'cdwgFEYPX$xM?e`yJaEpflryM_&R38Imep~7lt9@_T0#Uue42e*QXAK@@GY#?(o{pED@(G&w<lXonJ?7xR;)=1d_catqe^_1V7u7'
    'ob8zzlT0#^@FlhDHC&du84=FEp9WOI+_)*S>3%Unf7~3%0%yU<fBj9PZm}O@%<e>xJ2xEL_^JX!pN|<0|C!gh{HMijCoCr-$W@kc'
    'B+Tt<XX^vmPCnK#A9B#!MOv!CBLh}u=1NM@;*wmTHfBjg&py@arKmVd-jKxI6)gk;n7b44qwwGwMB8ZkwaHlnQ>bV5PST0NmdLIS'
    '2JmUE?0V{l1k{**-iJG2gsj~g@+y2+0PvLpYAlHD);P94gSDuV(hIYC8IxhGI)%1Qe{mjP)4mHGC7U)F$nxy>)39taxgoD&DXz$q'
    'Pb;76%2-ufniA5KYZX2rR&U|X_aRC&SR#fF-+k}c(rH0e;5W0}cPIref*yb}$9yP81_jHWq4A7&tOg@A4}66o>2B?BcyD44JgQNY'
    '+#<@RF=sHtBm!&&8y0b}Qj4LNY?k*`-?Pp$8g39{S$-{i{mp~h6A0lRYq1HkvZ-gaDA;M^GVuHGuu<($c*&}I3hok&01*7;tq6mp'
    'EOVB<fC<(kNj-2i*QtnpJPy#dtSC2{a9TqTNk}L1Ijd0I!ys341)T<e;Cx(~XO9z#f+VbYL=5MNCmtHG=fgM8?pU{YfsBAc04QF1'
    'paQNJvA<12N*iknmAAVOrd7|isR@p`vv)c$Grq7%?BLkHPM@xq-I~zd4ZHjy0_dB$q_>#Crf*BK^DQj^AV7bQHHLYNN+vc_f)w!d'
    'CioL*WE~eU+5%7LAH0a2;*sz|Y1DshF{sqDneAZI9CX?=nEwXQe>yHBD2Qp0Ghb*<dHPXF+=8TQMXK*VMJM7N%}4jzGYF-y@~{WQ'
    'z|wEQgEZLr;g`Ta`)h;UG&9mIa`r*wI$-V4&zq5`TZpV5lnAoAMn(JMTiyO6${`%o3leyFVmpu1EAJd$4tG(a<OQ>@0?#B0%&tCE'
    'UErk2-Jt|*$f}k8l-W(kD4eyQnV|-0s(oDmBz2UIi?%V6Au)ROf!?F4Pu7?6qfyDvslVqiDUF}(Q>u|;Z6h6{7e<LIalS<H1xjH0'
    'l)<%Sx8C%<kOc1WJ&qMGty68S6O!>jTh#$-XLg}5!IIiDP>)6pD6fruQPWy?R2>lvnK<3!;d)o_z?;`A3defn5W0?QT!^Eg#3o*?'
    'h*7bB2!FXn#e^51^xzfCr}EbgIo*+qT`#AWEmm<h_d1idl0n>1VvQ(^8{?qyLaZL53e)-wl_#fGC0e=>L3aot4lP7u@C>Z<ZR^p{'
    'F-!YS9+LWQIvt=K3EZiLn5F^0XWpLf54M0rP^dU;#DnwZaaM7v+z_M_sf8#y10Q9Kze!|yoNv*NNVWti-^eOml#L|=r1n=WFlPN}'
    'c;rwi^RSpkx+_!Ohd;<*Yhu_-P#bVU77h+<jeWUF4n;`LI3&YlSut?>Q2dPT#Bb=B*!*{29i!*_hm=(i>UILY)3m(Y=n*lw8-LJW'
    '@EP8kQKnNMBXo`OJkan>WAzT?kQf}r2N6H%CxiwA5khi$S)r(Uq7m@#WtEYf9^dFj78!-=nw6uw!Yl619#A@CPUb#q00d(*FkhXb'
    'N3dAvhvhl6%^QdFe>M*cpi_h9Jr>BGI&R&06Py?HUbm@X4(SHRN6At!XK@m0+k_8;(Uifw$uZ|Ew%k_i`_Q~07o3D+C4v={T)W(I'
    '-TFS++nEkJ!dzrI%_<ynq1Q!^nOdJuVb~6Nm5u2xE)gLHdtm||EaGfJbkPm*t@*lG4`a%rN+RPyk4oe9<5Kky2}ka~E;!KxC>$K='
    'j!48gUC6<5#6NCF4gM`3;Zl#(BuL)dUb6{@SnpXEqYXwJI0qs_lcP$2=%hfln%P4SU=no%QTpM`EivFGgHiYAD?70xS#(q%Jv%!0'
    'xVg;%7Ot_bq5P4IDq-12K@rql$TJ7Y{jctn5+N$^<@%vs^!rn9U<fmh+=8BhXI?`YmalNkId&f<Yy`=dPBUW|asE*Bz5LH`sN3kJ'
    'cX7E5?x$NfHxufSw>kb$^v}I8w>n<(Y+X#khf$dx<`D+(=yeAg|Jg_EOkf4nXuC{#3{+aVY4m#UY0rH*aXkE)Bxpo?jPCni=p@3?'
    'Y=Z1g%Gh5#FLMe`f9a*b`9dG&2MTf6lwdXS(P4`1sT+Gf^v2k4tGFL2Fwsu;+N<fAR=ku05>wy~Z~ugtt^Q<Bz9I)MLGl!buRJqh'
    ';Fg#9d4$4gKv<8Bw#!H;S-q`JqTV}>8Hv)4^nSpLa02aqKmx7FQh`Ilkl2aQ9QD~t`!oQGL7B4RCM)7)FCwiu-F(~3Wk5>K?v#?i'
    'PhG3`5Pq>9lz-Q!R$|2UA-8Osr@y(^0gld*bGa1e)-#GTO=sC_FxYWrb!CrdgTxAfId36?$wkqB*nNChJRIc_$P8*!edLw?NB#m_'
    'IOj9vccR(-q4#lD@gFhW*N_e44jL1z>4U>}#_0epu=tbIme!p><0%H{W3zh=3_JO-NYLtM|Kg^hL+kZ5A(O!9!&3)s{z}mWCj0w*'
    'X*6EJB1##K_3BZ(qJMV*t_?ies?qcaVQCN4grm!KxpP0Mz~9Ja=RnHwWp83l%^&>epGNRVKl&EGhQ5T%;W9#h@Td@Irmx4xYg4cb'
    'o3<)AgQVV-NerpM1ITi4BkcP13}xrm)vHFXmfh!!0*qto`#oH7kmrjI(48{SeW9@&9NUYf+rRf{@8+BvKvjXYl)7m9E}1qz^DB`%'
    '<$awn^^-bvNx$kieD3hj1b$FJUnhUK0iLk}I0?T2FMhFDB5nsH3g98?Q{`u|Rw=1Hlgqz`f6<|Hg<Caj=VkI|ccbunAPjQzj4s~J'
    'TK_Ff$BsiUD>o@#8KUw>+cJv_YsM;tz1nPIZ)`M}`F=)G+i*p7#5L&0Mne$APjX9$2!dTdJMCxN7c?@^Ry;3Pv9r~Ag1*gV8*Y4j'
    'x!(qmMI-N`y%WS)G8G@xGpy-Z;7{r{iQ`fqy}sm1z2gMy^4j+GI>IN}clTxp?BNc)N77w#@z2lK+U(O}_A*75Zpq80tV`id2wW{}'
    ';nT{5_HMwb=|3sNQ_-ZvW0^kh`lM6Mv%I8zm=M3oJ)(*NxN+9tSb9xnGh!kbSf5TybGnlsQ$VCrm+$KjSE{+OBM9@EmjqrMUx}>+'
    '-8c=@sZ{F%0eSJHn_lX-0w)wWnIOkYYo5(~+?dWQ$Xa<XC*s?WtS;g%9<&z!c2y&Li&dV9T=FnuM#6u*&;7Z~pHT_YRe#G=l3BWJ'
    'QZYFAHODnG1cud&BE}tij6O|dB?HGUYs}>MFe15G4CSPj4}nDKlN1^672=LN@o@;5HM?gD05x|XM*f7`CzG)-E>Ap|&MzLZ8-fli'
    'K`y-TgLip(HQlv7meBuimanXZlcp{K+hUsTOqJA_w;<;SRGZ}*TTR3N=rGV9TR2^ds<+61jUk#A%GJ8dg5KVR3J><2f1x2>%hM8J'
    'K2z$a^u8<D5CVCAlCfq-kIergmml>I0M(nQU-$MzFzMymW=c8pPB|2EaDbE87Xh>R5Ry@toauWkT9d`49kxd-mR<&gkO^Gtj}R!Q'
    'FEK|U3xFlqoSEjcGO8>^;;YqZqr-#PVo9*%gC3a?C51Rm-aCVe;shaTv8`=%RHysx2B%2>c_}FubRjAA+4HuNIzw<N<#n~=rD|Tt'
    '&p1X;iUji#jBUr%Dmq`J<X%~VwDYxhV_m3PX75=nl8NuYjWX5QH>N;+36@+DxQ&7y^ID|tP|ECKnIb)(**9cac`EpQvpm}wvg5?~'
    'G^O_Da@}gO8Iz2C?{Q}02C3COVAmlm+6cdN8I2sw_*xc}K{ZBc)DYlCi6Bm??QPvsOT(=@VX0|r1cF}>Up-eboNAe#G0%%<tWzwW'
    'W6dU-2(`PO)1rC;0~N~j?N&HG{Wmx1qZ_)-?iuD7ST!Lm!X0#GVw-eK{GA0%8x(K|adzWMWhLlWKq&oWQw|<?hgAa(flcdKT>UNN'
    '{j=FI9~I+j7;EBBXCN}KKOSqH(V$ZjG-c=n4g&5I9GS3~?!3d_$qd<`<?_Nw#OOgE6UXHx?7j|Rt-l;Czd|DAP+pu<0kPvfKltQ?'
    'YwK-Z$iA4a86@P5{h~4X@#G)l=cf#8`_oo<S=C|kg$*Eu^>W`T>RpC>0M$zsDDo$ajL9KV;$e)%>1Fqn1LCRKqPtS>`n{sn`3PhX'
    'mQCme6?r{%<}O?y%+v?Fmg$=aQr&iNZQ^IV^rdr{nYEAxJBJlh&=syagaFqR$ws<6<f<I(9JVFA2v+e=x$(LXCyqPMZY^S0SDMlN'
    ')xf6n$=yYpus=i)X~h~<{1C5%wp{}2?|SO51~=nD-K^Njlakp#bJrirmz2#Idb-9gNq&`Xx}jd(z5?6LrG(6*>!@D$bD@-0F?f%<'
    '!+~4!ZvIeAH%!b{@;~>!%KOF=z2~T4{AL)iQ|@z%;G+buZ=+Va^kZ?-s?~8PxxaS!?Rah{dvpI<gvNjif%;;&4j`QlTvgK>2T8UM'
    'Mxnlxx(xdoo{+kF{MiSl9ltA|JOJ_N-ocb?lsI-MuM$@+vGN-jP01CY?!dUaTL8B007-GbYvbG@v8?w7e1YSlD5DUw#V+g_Yt|5{'
    '(hTyL)S$|)N^W{=pu*lVI=$OgQFs0|EGWqpaHP&LhdgM#1n$Q_vR)4GPog05BIh?^Cl9HcQu6PyX^EGvd0|USKQGugpaW7f@r3Uc'
    '?$%(6x9G+8F*8$8E5vaR1<>#f3G^n|0W?nfq<ea1X|9(vSl_wsSFBfQe_)cV5pJG_(V;7RUS?Eqc2L#9Faa!blrV7(Q_}}QE3cN+'
    'gdHw|2)RB>UxK9sq%z~0bG>*EJ5jNB!yz}_c3_&6a6FD{D4P(c;50agU;tT7S`z9^oM)Fps(3-oL;6mu8?kTkyQH!;8|ZG?d}1Cy'
    '*&_rjdHQ6&aF2v=S<6@SZ8+;MJq~C>AHD1n)opmIyR`040!+!g^HVx;s&GV(O86#EI^u&5=j7dZ>+2aET@E!vDiCv;LXM)EuKq2#'
    'Ilf`1!FD{%uYv$QRE)Z&M`?K8_4vCeL2$8~DEgm8!Gkl~-d@BXn<0cg`Y*Jw!E&+Mg^1Q3fTUNV;43~s_|2d*y{9B!{sK$Ic7t8b'
    'ErEKcWG{%fFmmH;6OJlxe8^VhMwt|kwD3)H)O-G`PLI=b4firw*@|fy2@x8;1A&Bdx9aa8C|~FS-s)IGou*x+izxC>LRZwsR6M1='
    '^RqN5+j}|T6Any!0P{>~lTFiH(r1Y9AM<C(*(D2PXP~(usR*=^+qM*}*H%qu48FZN1Seri(nVDC8ZIwHf$uYmT*KP%WZFN(2SoDP'
    ';;``l0bA2-EY^kzd7kR<^4yt~&x)-y9(&Zr3-vEW+}h%c5ZYgJ<Es*eR_<n7WQi-9TL((jlOx!6NtBVQ#k_F6ZZ;1f>AaJaIEoMo'
    'Br{?Ht&8m3DxEwk_t2Kq;ADR;tvqEn8{*aG`qm#wwp{&=$|o%e?PSlP8>yz~J2GoU>-uUAfJbUKk%zIfgHFR^J9ld*aER6poV<j!'
    '81gH=<cdVRz_@n#<F5uEssnNV@z5@85N@r?AX64JouwW}pvs|4%*ppou?*k{OW9dAo}M%c(r|q9e4XEt<d8@6=?EnV+)?%AP|Z7u'
    '0l>O9XSjmJc3Hk2ZZUH$)ujeo@O~L5KA+|lv>7Ioa`EHzWEQd}?PkBpcqJ;}2ikhvxDfHzS>uT^6UFxuPaEFh)vMGhl_C&LngPoy'
    'S&J~2e<HmHpa)jdpBaO#efxfj7$8O&5a;EQH1UHRguZ2o{AH#N1IhBaEf&^g7N;EFth(g~NE%y};D5XnX)-IF;F`tw6n*tN_&&?L'
    'SOFsSVi{>FT$>j}A-g5g#z|mJ?sv(z_(KXMH>9SX?|YQMNjAGa3?7s<cX1XD%!m<0B)nRmcX7&F;sZa-_YaSTFhMMt*i%v#M|_Ae'
    'Av@+CWxTA8h{U-+a@YfPo1hO+`SS`MMlAxLPC3>tnPIj1+GoAf^H<VsWb*56slz53VVmp`&Wg?Fg{>5$h|3R2ZJ4v`mcy0~<IY(&'
    '?U>mzC|3$*z9OLqU@${V@*_c0o(j8Qb#AV`fShD^rc1CjyBTiKM#nIlS2ERo1~Xv7HJ6%+=B#<&Md{X&sjJ=5lAXUd@_juCQW_OB'
    'a4nZNS<vtPqQVbzf2|!DON<IQ7F+>bO*AL?R8YCVUI<%ZNQ*g)Lt6vH?DM_+M+u;qN3<K<gkEq>$Og*ftsicv4Z_AI#qI?!Mc=gd'
    '_=s8)7`jE)&`(9yeN6dOuw~nmD1Z2NcrXlFAn6nFT(5ED)Ym!)1}yg5kR;~ZOC8k4feN1CxbkK$2ROd}=_ag`O0Q4--c37|3g8VX'
    'n32v$?z9RxYtz`pqa@ar4GdFz!HUnD>vw+Fwi)&+a;C?2R#Ox}ozdO@GQ+G^L|r>MsAjNozsGbAu0w)#nUa;i%&1q7WV5sihap58'
    '=lHwZt2p^gVacaFos1w?7O<@HP_-F?6B*@eOz2~{q*X&vRUn;-ss?4w1%lMQ?!bqRin7^U6v=Mpv`fFYm1;68a*Q4G6oqn+`LC~C'
    'ETaJazDD1OwjNE0NfM&Qf2c;Q(^<nL=^!0p$HNiUgn~lucf9rsif?<DS;kc<B9Iq>1}wBwx()L&4lS?YvZav5cQ&?GyRZh7N+lEL'
    '`;-qr-m3Na=AbpNRwBKE_y_E(UhnqP-t>H!ql6cz?kGpXo^f_1l*@rG7wK>l-N6FfY1v237Qv5-Iu{#|Ew1VaGi+YIn&N+yqPb=3'
    '86}=3#P2lxdJ9lJ3HPNDm!AVwOB-gzjPT{mA)82d--w*9m^wxyVGxq70tF8cX2bhe9`_Qzh9g~pOcgUh>4|8TdpAg=Tr7x8PbD0F'
    'hF61<WId4oi7Ii2NFbq#LIlifO9<)*TN<8pRg{j2*=S!i=jET%RrhTqFx8sXp;TGee~CZy&#-NB9ptoIIkY_f`ciXBob{fu-2fas'
    'o`a)#48&}l0!z9vIe(*O#RDT68(@iTWD6%EzAQR8t^`5otmt*-V<~$%3r2kD+h@u+t(C<1+1Bqo)!kh~rRQP8R<1>ZdYK@F>5(R1'
    'QB1Q0ssk-ZMh%bK*GJ}QhFTY3C;!JEMR6*P-W0=D!5?XGROPSWk*DZGti*dfFCj%%MVVBTD}E^$1Z9s@q&FUJJ(|75?P@t6-5hda'
    '2a4Vbbj4o+WCHbnaiD)D^fj%UHjh9YwEZPrp|W$?4$X|w(ew)iD~HwhNFqSv$L6W^nM`KUL>YRvIJVpHPfoSey$a5uh0RNqktmkQ'
    'QvTV+?fGU?dG0Z}S>$bH@VIpanZ?@ojRc~-7f~*5g3!#P*G`I$yu8-Rdh=E8TZ+4`IpNrJ@1xc1ktX8_t7bj5e4U=SjL@{&Zm^_W'
    '#6-R#=#eWqAPuDMS;1u>Ed{nI+66w|R3dh()~Pbv$Ux;Z)GRIN=_>kaRf5c;(m-z-V;5F{l1Jdio>qsLC#;B}t~guxIW3DbtuhU?'
    'T+jR3S(UdT!rM!VLgBH~9$vKdX^3lz@&OC>m<wQniQ9fG{LJnM;m7{~vTfcpdu`F*k?HmKIS8^U|4Xv?5D(ft^}nOd7^P0~xQ0SW'
    '>uxa`KS`heFrEBe+&Cch!B(wSi`bcA08q0-RjC6p`TuM)eiU=2%dTDo{s?lXFK?hjl1sF|sp}hiK`A)f^aBl+?il>sJ8`KwyxHJE'
    'Vx!T>V)Y!em{NWlB)nfQ4C^&dbjGD&FEBJa*XYH$WQXH(1u<%*vDO&Wr{6{Pv0wbk8Bwzbn)JP~nk7Nyir@z~lMX%cX<(Wc*v9i('
    'k(=K>SZZ>QbEK7Oj^;}vD3RG$MKiQ8qV2^=3o?RBvGVw^g+^6P1^HZtWGVR)=LTGbu?UU#v;3y_hV|M6pH?%ZUn5tXpb^UXxz4Fs'
    '5vE`_?xX#ln^B5l;)KS>Q%Z{Sh-VzRBPLyj%rtCbu<;F=->IzMwx)!DW5eG4$+ckhNsTD&0|e1*1-*awdyMwIt1J32j<@Xq@h~)P'
    ';P2MqabP3pw^R(hOL3@-*EI=3*VUo}w((}b3a*=g@u!P*i<F}knzWIaKqBue9!6)yy(;%-*g@yfmxCW22Mtq22on2_)_)q|7}s^m'
    '1L;h9mpJ&LXGdL@%!6p#3{3nC$cx)Ffk34o5IhO*3_$^3*Ku4dB5v0@SzQO~ArvFYU1V@Wm#?(_Lk5t5()?>WI_P!6hc5=x2O@VQ'
    'zG}m^S})!w*|%O7Bd;KNYyTow9US?L!M>7rq3O{D&uE|PD01XtQ{r}0yYc>7P;{UC4_ychk$Y_OD>=Xr)iuZ#AyBqH`}Yu|3|Z3r'
    'j$xJiR-RNV^xXKXHz&X5ED1k|K>aZEqPrl<070gqyr@6V(ll9cIfsSI-|uRqeNAL;dPc{fg&1lT=B>|FJvW=|`bJfitY)_80D`BH'
    '3ghX@fAXXtV{x<QZshq&NYDNTKB5PVD9wQK-Km~IVzH@RF9%h7E~m+JrPyJw9fLlOMB?7oCnIkq94?IA=I63<yFIM#glui*`Gvx2'
    'Hy^#vFAkYM)Y3_A3={JgI&CCWE?J&X_{lu?B20eXm*lkbHjV5jRf|O(;iJF>4hUW&N(uPq%oazy=7Ays{f#&@zq5%=f>K5Jhj_|!'
    ';+&ay!%z}d*A~u`JnMi8&&}$bf`BG)5r(<7#d}j|uF8pFqgA$p%1m@uVG|y#^I2k`${3{(Wj%;Ou<rpOcvxn6Bm18JEa60_w7Z?6'
    '7U`a3zv9eg;$WAbT_r&&n&6}+?R;x)nb6G>3WCO;Vo-435GXi;J}O?;7BMNI>XdSoLCp=5_`;iayadJ@<4EE8HDGq0j4&cbe1UXo'
    'ft&a^1iuClwDeg_n;3`W`Q@BWWS)y@%O`Bixdb6{IUo&UK)hv41-M>sqv7k5=x@4BJc^)KHTDXj0BX8ok2W`mh8ut4`Jc7)H%QjV'
    'pF?1qBW3tP#bYI=J^vzqB@)Svf#-clnw#K_2TQ>(C1uXBYZ#T3BXUy-lDL~^&-n_WaKY+QghVsS$Wg+GlfS(h236bpZR{CtwPijw'
    'abx?UN?T%Ysnj{*bUsdri;q?{jX*Dgx5QPOA$4ow|Dt}7ig;bqjIGSvJL1Sje7BLK$$4n`(~H+UL*-ih#3um+uWem21|I#a3XdJ2'
    '8CM;SD>YRn2RZYtzDW<WdYwZ($U-l;zC_9V({DHcn`r2|s1CR0k@&m<D1NO)GHX0b_yP_7KGoB>+`yP;{i;(64xQ2{3K32DB}l=A'
    'm6>iRj;)rAt~ptjtB;K0%w!Ynq%MFP6YJVPeL|z#1e8ayRhVs$ACE)I)@6qa*?u?B=KD+j7wl!v`Ww-r9Eq%4@4d=Jf5y!*-jYWS'
    '(;rH7>DZXoQf6EH7=8j<9Tb=1JpxKrI7nqPlpN2lDnvasHZ@YIYVn!`<H+H-32qdrYq83USbY6NQP&OD<O$2aW-xLU^r?A~&Sssh'
    'hkYbDZ;np15nRg2R_At?3DS%m)b6H=wt|;|C8zsy^ZuhBP9o{IcmsM<NCD=;yXphr;M9*nMR`X~l2-DwSOT_{wutnurbEve(m;8_'
    '=H9%SbH2#nwLhq;N5zrc(gMeJn&`P@ZD8>YCW{A2HC!Sci01+kJ$M$6=XAPW+nZqaha<3>^%>lT$kekUHrmrxd#O`cD?JgNBKtrl'
    'of!0SvlPOAfMUEsCEx5d4sMx-oQDOfKIP2!A#sL?C?11iB)3R^9d47M`_P*p5<2tw)qB%0co(Ny_ZwatA!9W~23uVsM~qIIY&6~A'
    'QtMR1-GYs)&hmb=@_#~YY}~Lk$%MHLU3b_MLoIpAEI$*WEh4TIacq;e=6J>Cm`HiEd;fz~&-{>O?lg!)u#SuTobm{7U_Lu86Hcc1'
    'Nfs17ZJPeWzSp4h5R$z*<%3p%IaYpV5$=lL0FX_fXdm6lUzPl`8f}9dz`JaCEC~*Q%wF_0U8=u|8R6)F!vk|YRE3buzXxXqI{5YF'
    'h)K@gSWL=bR=-{p3*Q1o=*wv@FggYo1_}B-e(yB;GfnpwWKFEN5H65t2CiKyrL5ViNd((~rn0Be+9*LtYhq5eyEADG3mItMPVN;^'
    'kCfja9ub6};jVo_2DRw@06jd|2jT73m(OU^R%Xut+FYObec`vUZaxP8{nv>&l#o^vI@)Wog&P*xPo_D#cD{hU|5kLbnbCH}O-<Wu'
    'Xi^M*I<@`o+l-N5INbbjfYIN>=NdEKQMBcX%ULmyL~gTgPP3`D9FbA_;>8&xhYj-XFcQ8iZ6%OP>!vHMa0z-$`70cmU<^6o92+M9'
    '+!HzUZ%`O^Pp&nG>qn0pKL1eW>XdN#4vlktqSc|+a0VAn;FpJn?0kqt`<((4w4-|92ArB==_Mf_$`%ubD>o@|0<Rx|Fld@*tO&HJ'
    '3r5+NEL+7sjodcWL=ptlF8b#hVl_rcAAEb6k@JIaJL0z@HBAn2E;Ai{OvJ+@Dov_CrPr7{pg@xt-kP{62omewlCRao_?Eu5nGuuk'
    '3zd6K8tE%(>?~pesO50|Mk2s`h*<G5bf?l(=knk+Vmb|5EnwO<V47|A;4<sW6h-Pdh(NR0srFO4tSVM$=yOlXHaJoQe%8jNW#}iX'
    '^-opejxae<<ICh9q3Nhj){qiY=uXbg*KzM2A!#JC^s!-z5s6%(RuW;;?Erz@7SoKtZ`aQ$JG-Ca%mGsCxM;mlU;$RFjkBho$fP2C'
    '_N6T_z`kAesA2t@X+fxHw%_bW*d^vw;7TX-U;ao3C)Ie8#U_4mKrKMMAOAsz5(C&mfjn@U_(!~%-l&ZN{oa7J^0%Xjne2R7omLmf'
    'x^{=Yv1W0E7R0L&aS8U%XpLOn;c@DCqt1pdZlhQe`Vhl=x+dxqB{C<PU?43_gt%6{1{}BYc;jBTtg*j}c0yW8Dbo1jB#q%y&N(wU'
    'zklzIE72Q-&c@*OMTpD3_*H^eJu(#P4VvtR8sKe9<*p(8kA2%DuMF!g;^Qtr&oxN5TrVa5QV<0KBUGCu1@FcVrogFQiv3a~%Tj(Q'
    'S^XQbwp=Kgn0{b+VULnvt5DW0wvuHjhe!+SNqLF9YW3z)G{X|{oy(ANvP&ubNz7#CanDp@w4bzN7H)_SaHU83K@~gI1Y|bIiGzU{'
    '6(ZbHJe}SFU~WEN65YLiDpF3OqO@(XzE2TO1>ivWoxD^JE33&4^~YSuIF&(%HqeDC=(>Y^HhnI<?Oe*x!G1F5W&k<4<;Twt+gx`2'
    '0&A$r>w^Gh>D{r^6^mA|e(?)!30Gc<l?xT<%+_Oq>Il2Q|Dk^v2SGGr>GH<CKQX(IX>O!I!4Me)fa(@2*>+^zitS$ec6$?`>@`+B'
    's+q*v*h`(MblCnuHB9Eo6$r~WSs=0WWyEu4RJVu7U)s)-2b3cQ@v4;R9$=qIktvF59A~3Zt^cWtgPJJ?Eg(%>dlTfZLka(rhej$;'
    'i>fu&giuj^BbMVGBLJ!fHkmm{N9M>sM(JBw*!`F#Lv$K+A{Jam)9t1D5_E_d4B~1?ZwrE=e@}FtT7M<-vmRh4eyv5)ypXY!dyTSs'
    'HQ611@xcT9H5#bX6>vIep=BrEiSRcqVsrW86raE(bLPu?P{-xRl11U?XjmoKQJM|@aNs8G{5K`MhD6V(BeoHA)b`K78n@p9#xjR8'
    'LuEM`tnn>SEjCK^$xwG+-0Vx#8e)KZ@OHEZVe=m`4~Y4~m3t{~r@n)2%ofUi`dm5lF=w(Ws8MnmX-pDcmuUXl4l)8PX@AXb50QK>'
    '7h?8fEzEd{;cUMgjI9jA`H|i4j&#kk{9DRzf&iMAZvs(r5$}D!vN#$>XLIJw(y4t8{92bm28N6fa$R=u3xZq;P4pf;;Ibqgik%6e'
    'HC-QaLrCO@aL8XoUqMmGjQI#GUUwwe?;_!vh6N|05Oci8U9g(pp?<mZdo~dQtaUjzz{ylCp>IS#o_x{h^#ZdA%!aap&jTSbG`XkY'
    'vy+6i$;PgDl2kvSWBeyzsw6jBKME&A)oF@QoitSwHHeH+EJd$?JgxxNU~r}Fdcqe&uKAJhHdl2``;bz<vX@iMF5S`fkPk10XDj+l'
    'dM*PvN1xSVGyTp<-19JT%|2gq*>$;6HGMR$LyEvd+Vy#xU}7zD+te;Pe@ro-cWvoHER0Fl;njlH+bCWGs4g4Pe|omtz3CUhd^UzL'
    'K=HKrsf$`55nc-i%%Kf1w0ww{HhVPWi#<!2_X$1S48EJK7=N5Y4Jz*(A1&iA1~VXR(|-4sx;G4ZP;vb&=>CG*!0LSX(Dq$uB?D_~'
    'B#M4i0ftxcNJDv4ZWJVo@z^Q>T|Oof*ZT%6!Dm~#lDm^i8iU1tAhK0h^~A9u^DI+gXBv_-#Z;M0qMx0hO4=d{9c#rPJvO%#jM4gM'
    'mHsN*d8$bK`S6T%OqZT_!Rzu~{RTm_iNaSzZ*Vx3K@xk$X}o+4zZc_zR`b7A(`=$_EhVG5@;@)%aH@dGpzmM(5K+MMN>U{Hn^50a'
    '>Y_7?Za<HvMWPK_a(Qa%J?v%(o<~H@!+rnAIzj3QoLG4VhkJ13jxt>=s%N{n0|CuFEZz45#LK_>=dj%<S6J9V+Q<f`@Fe(cW0u>0'
    '#(8lEh?i+AVfPIVu20p;#>q)Gc(sj=$TwX5zUQIGl<BactZ@g5Br->Jci6~uewzgx3je0xXvSCw5~1#mctoUZ`3N>&m9?8Ty0&+$'
    'UL&ei4F>zI%ceT+7eO|wl|uqYaF6PCo1E*xswYpCsH(k2=CCMOGQ4~<4dFV6W!{XDirnh$n(M1P-X)p{@i^Rw;OFQ_yHJkUQkGH-'
    'yGjhD&HojK^ZW@WlnrfZt-pp;6<nzBZs(p;p!Lg7*y->w+JF)#R}rHu<TqpBP20lBe?b;;ylygGC~-ts*!r78Lg~htuP^8W?NuSu'
    'C=R;0i2sY^tO&NK#Y8=4em5)co2eWw*r9*p`H1eRR;mfG`n7cbuN(ey30DcN)?H>W^tZ@yZX@1`;C$JJyfkQ9T>2?>g_#aJzxj4T'
    'H8UhjK2`W~SIh=rrQJ#1iBmzB07@O)^H=hCx}<Z3;&_TT9nsJl!tt1<67O4UGxWu_r7g7iVVPj}e28<1-BAkA4n#^ddOcxe(G#+E'
    'L9+K4XXYb5H}}1j$O0HjiY6Za(ddE)s41r_?d|iPW>+O`yMvi0fEULpuxye?Yuf=ZM&9Sd0epP)qKQ(IF&oiq{RE0I;xaYprAuJa'
    'wp=a;zWE$I(CEjHmiyZcL&`K)CWeQfQ>%ZTsAR(cflBe$1qf=>Q^pVdBo@BOKRG-TlQznN9Jh8#yR|H%I`=mj{_{-gn9$os^bNwC'
    'Q->5_^XzwW8p>i|jbV)_352F6{S2ADY$MZ@myhs_*L@t6Y11@S;B2kAPs<W}7welq9~1)Ok8KeeL2~8;t0&y_JT?G?X$3C#w*qhs'
    'D48t|QM*-kte{^9la;23ED2uqT1z`kWMn)~hBHF)tFq!oSi%ZkgDw4Z^}EkXyIc)=wXUB_>0k`zy?PTqu|X2!61zc?z~%kd-yb;g'
    'e5~hUmB1VF&+wO4Zef?PMWSA5F#({`CSLY*?ZsoHDpf91-Y$~c4?wWemU*GLg$|qfrsw?U7sXU!3GZ2V8&BgH+OcR^F(ec-`#aD5'
    'p%&Uft4}I=_D3R)g<p@u{dtB|KDeRp44Dtei$>V<QSC%K9vt>Im?W!^{*FS_J{Xw~jF$c1&2B;v7PQ<#5JJ4hr(iJ})ww&tUI|P6'
    '7v)^v6^ipk53T_wcX6pdhyfpk?ROmxuX>$f<uA9b2enB9dG(TDU-H%zqV)Bfq4+b)b}wn#SV2qypgh#fNsoqXr?sQR`l|1<pB|mN'
    'kGwMLN;c9Jfy>ceX47E?Mff9D)5x^s&N7w-1UOOBDH}DiZ-^$+R;ra%FLa-n_x&Tl$Rne&aRge`L8t}l2f6XCy1{a!YYcS`ad-KQ'
    'ZL$$Yv32a&2^^lUufA3Jw02heA<iN*EVOMiI|L2y3?=31$YPME$&qzRi)JT?*s>i}U-9f8U{B+nb`Bx{{P@{$G6I-(P9I54njWf*'
    '5NCDW)B7AAu=W?_&UTW6Hq;LwSI;v))PYSqTD7$cC1q*vlse((i6j9S-DUJe(gD9PW&($0em*uj0;Y#l|D`gyoVlStFv*Bugw||C'
    '9K)6<zWt!NlcfcuqJdbXx5_{|@<fzwO@#MDC28=}c&E)>Y#sEPwy@;OOFz<FaVJl<Na^+$e$eW5CnEz_1wRZ$5O$}Fj{qFX{%nNz'
    'Jv}kIuo8QHm=%L-Bo7@BwH_|p_ddwbtTc?B)&8|j2l$f6!?Q^D&?dXO4%qsyes$TF%Cb?#<j0o}!0pdqZ_Wtj*W^PmOFt)&U#R%R'
    'X}A)`&xC3IneG6|dJX=Fg~e4R6E;T*V&(G4(gOl~DH5;K%($zr|5cQin4Ml(pGewSjcc4Pbfm#Ww&10~oxchlBkaGqP$if9JVBsb'
    't&1ZC5Y(LJzcnjn&LG{4I}`F%s|l-V5``WOy#-)%4(VM9Vyc>yUDTSzC8p9^9=f_o9ncgO$kV>?M`E&#rtA_tfMVO+HhW*&$Syig'
    'yn6GU-pQKFF0YH%l!m1*FAc6ypqu+`iGX$4a936uw6#GgHd);=-XkP`W`{$oFQ9>}2pYQWdH-I-N9i~W_WV{%4vEFl-UvdH94mBO'
    'KYGVk2}8pFxmWE6T7E+l04E?Bf2lsb<NCXdPZYuZ7@J$`hhQP=!g7zP<P}87EJ^Dq<Y9K{C;F`nS2$D`-P`r3&v*lWCg@rx?MMtc'
    '<Tq#))3T+63T=k{>lxCf$Z*-5(F9VnNh+T{b<+E<rt1v`weCuli@;H=7{5%alLGmE;>VnY)X8P+-6nkmT=^g-15?3k{2R;?q}yv3'
    'MwOr0G{vHV_dG6E{*NY@%_@oPB~s}0cYv#WZLWPGz#JT6*r;tWtv5kwh-*tWB;x6EA~uM{AOTbsZ2oCqm!N&}8(D@j?2w)nQQ)BP'
    'rX7$nEk}SL<b_&ioPqKUotKMhn8V4;_0V@pC9;!QRj@kGVFzLQpvCkH9H+wf3Wvkyw-nM1+kX<4f!>wWd;W4cok=DRb{BM@lqbr`'
    'EXq}%Cv#S$3b?p2H$u6<4D4wg5RWHNQ50?rl5e`y`91w=cZ7BU48+mZ;@M&K*A*{rZnb~`{N9sWs0D;|tf#6@`~|d7Y=?{I-d0ln'
    '0a&%o7j>MbNj)I4G8P$(i7F4mA95OS+T3<(!Dr5{yv8Y0=W(`$eo}J!RVHaAzpIBhzSpZ8zEcBJsZP(@_zX895S2(UH6AK)MtI7j'
    'uFLqthkTz|B&eA{txq@qP)~_tH6b(a$t2_y@WWn#MsCD$3iTBc>fVYQj<PeHNDlPc!pfq-x3st=8)-{3Z<rFsZ+o4Ew}yqb$6PTH'
    'D$#X$KLI|j)=b<(fIZank3q;YjWn_FyUtl5x*3oDjO+3B8UW*4x%Ce_8}_40OW8%Kx#pUtVofMPB>b=jwJ<-qR|woz9LUYjV<Q60'
    'BLb^b+z%E6g5ur~L=#Y$L|U&Cb!*fszvm8avUi5$wVZGW?yAELRS=k`N`tvxlZ@&r_tP>xfusP07rZPKXZdg2KWFzft)Dp#vZpW2'
    'j*3aM{Hyz3kN~uDO$MG+QJL*`COyRr7E(}`2!9-JOceu&tg-FrniY2{9C~{P|6Nn%Z}DW^ylBN#8zsGo-8x^-3aMTL5l)l)**HL('
    'FLS$Yll_eH(?I?w6y(h7sqo&@dRln2yz-Ci6D{7cFVNESd-<8^-PY=b;Ve@2P<Kyml7SKZ)JnWVuFCu|A@dWUc8&Wh0@@viEN%oI'
    '1nE1+?KSot0=;0?^vzp?`8HAFgf#F5l6ZGgzje@#UX{6wcI!t^z{o)`H|~&Z%3^frDJzp{QNVz&>j%DPn*(PjKx_IsD!x^9Yz*?J'
    'goAs;w?3petUc^yTb_!oO~{5)ND(1iIm#UJTOJwQZBJBy+aEZ(dwT?$PKZ-*0C8cT>W9F@M-V%j{|u}kU|%!-+IXkUI#xzJuElZ7'
    '`hEE@KQNU+yh|b61@k9my>4JgtG;Kv)CdKHcig{Co`j}wV&1>mt<MY;c#4PiboBOuFOF(_xxx!Rgsp6Pk`q+cRNq=@0?og|J)>3J'
    'M?}Ka2cruN8%@oJwKZocb{r)*JFO0i4+$_Fq-&)Ty#vfG36Yk#2bCg9n*y6CJbu_<)g3-0Ild11ZK^+1O*(uOKjTmDg=J_@l`Ah6'
    '9x@1>(`&D&@S100&f~zig01{miL}bfDCeu_!x5mQQHY7hhV<xH{ty#p6Z64CP1{XC`Z5r&RbgX!U+D*Xs8O*f+Jxaf@!?+RxmQ1i'
    'mc)EL2E{_{Poc~lh1>f(VhW?$Fus6>vtpX;cx1mKTx}H@hDP{RVar06SF-+;UC+@%Z-tafHU&o5=1=2*jB2{446UMqAQsr_^)-Qx'
    ')y|9mFu<7xiQgB(*Mm6B0*>yVFFAry7}Yy|LN4+)=qiiVSt;BVJ@Hm1g}7+a`d=h?<_@fQo~{dXfjGqy7~@#JYE?fWgmvs+1UAu6'
    'u=B($WsPctS2Spw<i>uc*S{LL#T7ZIMk)1KS}>^_%I?j4OpK!ihBmVxFOLGKi}j;|XkrHY$c!wO1$BpZMvRnj4+6C3^shUyk?N*8'
    '=z}ur!sKCQE22r@risB^?9h!c7duwKIpo$kmuc}NO)J8hne7aV3RGaqUAJJKjvMLJpaQm@rGsw@McI^7s@Pw+9gD`9C>N?e`_s+e'
    'kM4+dE)gDABx?vssHLSXj2O-5$iGG1NDmsVe-c6EA_POwm3!gKe<G?zENnn&z?&aEPmGYVJD5dymo)lp{Bs%6g^%?~`8+xbc&Px>'
    '+xa<{E8SlR-f299*8?(nMun2oIjzOC<rFE*Eaw6QSV+yYB}pI%uM3aOT_M6VH4Q)EwsTF4!&!LY9Z@St+1fwu$%b1e|Le}Fj%$U%'
    'tkOY-vTR*;h?b>F0d-#i2xo812Oy)5-`YZq>#QutTTbUF>jwEcw59Ab=rpm*-DL_H`Xrshi3ARY7r_>=X@tL3mJB{Mub`_6)Lw6l'
    'jp~gu2^9rlE!y=Z0aK3f3{Ha_`SmXT2|eEwd72Rz<`Hr9^fBd~_JJp}CobTZYxbajESga-#!E$J7#N5cNqgt~D#V~iR5VqR6Purx'
    'GKBrOO=%{$8$?LZ#1H7RMoU&Vq)_pv9M+0;V<<R@Sr&b+M_)xjLr7Zst{VT1lrB5uZLTwl%cg1-J-uOqnyjH`sVwT{;Dfv!%txj%'
    'ez%7QrK>elbC_}hrhxEzUO&ivz4Wr?f+5uVH;r<unC`ul`-Y2keF!|UIaOU}R63d;niCQx@wFq8#c>&DdePhp06i!qn1A6%R5KrI'
    'eJf{C6geGsY+kQPrVG;4?>o)fH!N${Pw|}v09KmATQO_wD;Vpv3WDSa#A1~p0}~!dU;*jBVg$feDv;;UH@42#7=7FTY$b!Exs!i+'
    'PdOt;k%EU|TrE_kizVj=fZ-G)KJ3BWg=T5$EtWkIY~QBJJ;0xDwDEx5I6>poyxVg@Hk6$Tx(5Rh%x+sTnyO`fFT?89+((M!9xjWm'
    '1o(MLAYm{d!W<wm%+@_PgQ_Z4CU(fpC&uW`5<!F5|3SW^pjYZZ%s$1KZ7#*4%)wg_f2bKd;opW<(<_XZIL_o)+@7QayTaH=z|X6b'
    '!1wx$XA-_R+(vi>%p{p+t3g?gFg;0o>+a(XjQ3;Dz}1edl!o9hu)2436tmPzzf2*%^3a7ujr8=bHBX_@-DcpZS_BYDaWG_YAGWXP'
    'HDTE{8FMCz1p}MHj$b+wkUvztnyM7Mwsx7(H9Cy5_vZ)}m|E?>S%#t(S*~ZW#nIV<TSZicn_el4ojso&{61h=C`*#f1!q9P)z~7?'
    'j^ybL+rO>C!F>ONMZHFw?)+C?h>_DMX`hPsOi2!{Qr0?Gl8d^_j$Xs(L9~&nN(zD>^NZz`>d0*ChU|l5JHHGxRtu=PNgt^pO>-%I'
    '^(+_0^LXaS!cnJ=(M3>~yiIFa=Y8Ci2x{dljWG|^sdNsn&qH*A?p}0CAFahmC2>nDj~$`cys~a8H0O0EIcqII@>QLjw40C4CU(6g'
    'ieILwM(9RyANj?&X8w!nW(FRNus89N_|r!@)W@D=6CW~K3usE8*+t^fVUHgId2{%UuEM_?1=-WS9!iEPXan)2Qp35{V(J;^#SfbK'
    '7iJFc&ponTpggf7fj!3Yj2OxCT=4rq5)<4rn1x+-1fZ^&gu4B1pzWjUvEF4+xH6MO_$o@EJ?DVlPJ-;uOw_Z=RQBjjwg`ey;%71u'
    'YX+hII(c7T?ADu(qz!T>5ED%HUu4GhJ_Wl>`C&3vg75^YEZaS}5rYu=MSAIFiw*9`lc_%&1~ut1El$P+gnprc0~llsmGbAF6rF^m'
    'e{H+Kp~R!XAxGwxc`BWFg+ew77SN&~U=!`im3Dv&M^371)GAv5v*r{IX=JezaS!*mEL&WL2u2LxYA?dG6*}z(qQh@XNaPnep0j%#'
    'ItF_{he{Qp1oED*zID}X&l&10X*;mLP%5H4J~P3ay484Q54!~z7V8sFy(m|f_p$%jO^!Hh32Wt2*~fNzKTyNw5yII^j7{O63w4nJ'
    'm$LT6kL5)VvjCaM<;e`x<OyK}Os7m(!GhZ4sIjHt;`vyR`fVwsF)%p@quUu{-v(xt0<xK(K{OoNfPa-!gAIdLfogOMn#|6!W410A'
    'Nn|t-hr<I(VS+OOUF|@Bouu2CSEDLK%K=`%s}4JL(Bi<c)KlfRWZJiX%?ZTsHpsyYaOtm2qdtm6V#b_~H)!9h3C#pam}gMFHaA2G'
    'TxF%b`#^<2dUd?O_o!DuB|hB*j$V8c0upBWmE`*f9gKGLe~y*@2=+tXJ-&|=U4jov>@7J3;*c5t1kIoYuB_dBBRg8%#pF}~&M<bZ'
    'j>6hxEHs?Bo4h~xs>pBnhYP)GZmrE~(CHdCAjx@YD2ZLYy3R?6V`nyrPGwxZ@S|$tOm-zuMFs55MJWYwFuENwV(%^v*){)3r$1TC'
    'w^w4q5VEp>OnaM}d{sw1>rer8EVGk@$Ke!@GgL{G-ao1yrKpu^Z<z#e1^0FZPGZ^l$Rr1U=IAeS5md{_B;DHScyJ!?frD;Bwlw@i'
    'wd;yfUQ{r(wnQwe0w3k<4mQs<z+Ia8irJSR&#fD!lGOQzV-~p7B6zRhR+#mvIcmYf^@}%Z&XU5txhuM@@FM^Z+s_r6==*KYq)1m2'
    'j&@&ObNeRW(teN&r^kAR)6mBWvqmOMIH!ePr(SBPU!yiPgYtyiy!7!Vr4E6_5ksbjB>@QL&n-!ae&??YQbk>5>W4Q|k{XDlDoU3u'
    'Y~VP~zoZv4>Km{@FPqr}AsqgL$cg}PtXe$oy8@K2S>{K}k^aTIW&<U15W=6_F?xsOSa@FYtQbJBBBfN(Sld6io0@^A2Z3rCkxk&e'
    'E_vxrd8#G(-{ZaNDyPY?Hvzb35B%EwwP_I8UGj_)ptS0knbY^#Hvgs=<GV7S1>Gyze@Jn=%3QQmpsp~CGKAf#;x4!`NT<~eRkpke'
    'c>;qOw5L{#qD{fOcj*x*&$KRSw;2dIjR?T(l2Pk^s2x&YR2QQ_LR#wMPai!kOio=aeY3I^Y$LB(NqHB`<NnjuZ!&EJj!Gl_m~V1<'
    '*qbu&*Zk{kyomXXNWWr!-}-zjIpjW_h8ewV4HVOn=Q{~+sZ(iewRpIYbnM0Z_IJKLSE}^ro{^MxmgK(r=t5$DgNeoanQ6aqXvn$@'
    'qmsuVGoLJZQ*1655P&hA7wjEsqQ-Xl72Wj)GnWH2!BnbI#3smYag0S6!PU<N1bi*sLA12&YrMt&2`z(BTt%UB=@!lUKk6mfJ-`Qo'
    '6wE(6JMZU;enUK^1_V308UIfoB|8&^CO&gpBJT4K2Cw+>BVvq?f04a^g->+e^1YOk2nm_II6JQ7Z9q@+<4+^w*ee_iuvC2iS2hQO'
    'ahAw_!RenH;#fRTI35Z({y7#ofa$j=J`Awnx&xD$+j3DXR^lja<9f<9zJ!TOyXim%2!ChiyhDp6ALzIrig8d%bXP6~@K+0n5*EpT'
    'mL*F?ZlM(O$}d#M#g$K|6Q`n+mUuPfPDg4*=`t#)tnuI+O(m3NB@SQjhWUl1af|y^Gsp+0q|Qt9dFtyb41T%(u?_%afWqD2vY%ea'
    't;IFlJ5in3C5$=*OFMMjz{9RZ4>lQ=<U|8I9Lu7+E};kNoEiv;J^xOsR?KxAZEHzfNV{P($!P+#TsmL}oT82Ehj(_*SjK)kp-ej?'
    'obZsa*GTG}Jm;ZOh&=}bItBM{GZ*fD?PCNjKnFIEJ~c7#BTN~Ms9Ds9pe@_W$X0=iPXp*C(fl5Pwl0Y&591darbgO#3`tVfGk-8d'
    '+ZPx0G7x)A7sZ>H1CgIX3DTC$c8gGRHqvy+dZnrqNfE#2;ut978$!}uatmU68YEG(+MdEN3-?LF2&=iV-!##jZITzt4GQ_MvLh~f'
    'h&`Vf_U=A|r{O%gA{^3SzP&DpA3y4URBq_9@c8|z004A?z_^snHnG1Yp@dHp#^gNiC-aKa)i*uGe#cML?D)p$<NSZr$?fj~zG<Qq'
    '=cvyqb31lGQi;>I;%O=UP!@P(uUvr@n#WMvZCJDbFw77bq_<&bU1+>sEpz!Jk?!Giq9;2Jsr1vi_pgDSbg%kKOOYy51OiJNpJ1&I'
    'qpO>8r}ZfWhnKZwEsXW@c`#={^du9eCh0stM~I?v0eOKtD@q7ITUE=SeRtM3yAK}}!p?Zb>Wdsl$Nht_8n9SqhGtn=B(ev=Jc$9W'
    'S-6&OgVGlEaSHuF?!Qv^deT&HlH-UScqFC;^1`V%424I_znjcT$nDijrCX2NoMNiN9!#nYzg%#aCl}43<+74-`ilow@au&JuWZGF'
    '0h<`=7>1QH({_@CbojC&=>rd1@NO4WKrEXO>zxCzj1J9I>Fxl?L-k(wE%rk*=PZY5oac%_OX}XWu9C!U>14wFHy}})ka0L8w?`>7'
    'Qn-({As;$yWK1hlgL9t&o3cr7s+EHA-C_Xi<Lp6*@rp02j)rPexYIQ@mrcw(BrkxMDcbPP3s0V3rVGK2GqbI_`mMyRqi1ZcKz_oY'
    '+zcH(^-)?XQOGz@`V>Z+={PO33xQ|Npw1g18aQNXlN43*9EI^Eq5Bx{&o%ebQ?t!8WndF~S3D@>en=5tp2C5ffB2VZcTuZc==4Ss'
    'dvLs!8W-)WJgZaG^YoI#aootxsHQb5lj4Q~gaVy#j2*E|IYz6Nee~kkt?I?Gk(7=3`QXz&QH^6KnAb6A7A<5HH17*p$lqM2jjrHP'
    '5)Af#<ExXbNH#zS=z}d>>`XpWfj4uY<;H-^b9h($#}Re3N@Xb6?}*P5&10V!inykP*`q=CW{GO@E>Bj@B)cn1`M@lPOb3Vu<Kqbn'
    'vmOepyEt=<r6hZ9S3>s*Xi9!1Th5eVj4b5ham7(rk|?cL4WB?49)s+6?}m2Sb?PIp3tNBc6W)t7xlAu2jO;a(BvFC(QB^jLgMB)s'
    '@1L3A(-6df34C9RiC5~%nDf&X{dVd{-ix#CPuED!u4CRX(P$~?DaY_H9sG{WMiBTwY2XrS*NO%$Y68EaEk}_?4=1GCS7pR%P(JZ~'
    '@^>KiZI$gOZovC}wjeNRB@)U_F(%C7&W7yxYH*br20aIwYe)K%KeidLCTXoW<+%9AX`lD|$kVItp~J*BMtrW#sBra*DKw9<=2!Jk'
    '?cN+D*v2p}+F;a-SmU&;DIBZ9`6A7WH9#wlH3%y8jG%I*CCw1U5c)(x(BrN?)*pjX*~h_Jgd>+1t%rI7aF5K$8Um`NeSw@X-<;D%'
    '6$18E0jPTK(kChh6lilRfb(v&2vkw(=+EY*BcC7rr(zIL=nQ0n*tw<217>ZohUu@i??a^sE$_*`!plg_<6_v$HwFxnxdK$DAz0{m'
    '6A&oKq0a_4{6HoUlG*F2?HR^U2M|<OMID%20WGWRr?%(_I<yLWpfLDm1t-rY&S_~GC-4S&xvqegWax~i9x5WzJs5s6%#K??9MH$C'
    'zIc9Y=dbBmksekqVfDRW#UP{#_~5CriY2Um{S@K2Z&fmOugN77j}y+EFqVH^cU;9UXs5#|RKp5N?`-C;^I^=XO#7<5f{(sdFQw6j'
    '*X6M^-sUYeK-?QT9*3U*Keribaf`dJFTq+YPp4nXLn(I)j;>V0ZIPElpxQj5Sa|7v4?)l_#k4srj^6u8_yS#~<`GWi!rPaB(dzYh'
    '9pVV4Ls7C46Ety6=b<)f%;20?pNwqX7Xee5#m^-W(RZW<uE_O2MevO?Pl1kE;Es%knV7&p_{%LTax_R|6~vjQ%d8uUk@)WRn%o_S'
    '(@Q4-rLAuso25RX+20Rj9$R5&{8mWx7KWnZuF;zwejdt<%dgo6_Xo#k4#54V{e+V~b%Wmhxw+|ElpSI5-8g-zv7`Gpf~ST@=0E(!'
    'Vt?HhNJ6`^z=U*qzQPvn(geFxe$Y*YRXLot0RU75lQQFbLp^=4U$~iT7$({VPGvOfQwH!&V#Je(Qeu>}$#WM+a8u&<!2J4+1zw#?'
    'KUZs?&Or33?8&Eu9>ZF>)aS#5SDlQ7dcs}<6hTlffv+6<HC2>Pd3VUAAsP!bsh9T@ka`Ti*P~vg4<u9SHsZ5YmYqSTkAJomRyaky'
    'dplYd1uw4@m#Ak4apIuBepa7-yqBwA8HB8Ib0@5Z<a-2VU1L`5@|N3c6eH#%^c7Ontt1dLeJVm@blH!sqx{f9rLVHxEi4NpIX`1B'
    'LN1GK6*Cco%K`hcfu=QT274`O(Kmk|Vnu{rGw=nEFH&`FD+1T7LX6r^dO_uA_O^qR6*&S)d@4zb24*r-Ad(|G1OzO?)?s+W+e&@e'
    '6xTFwTU`u7Kqp?S8DGKAm{1}W>j!*C+1?u1-OQany&?`|5{?g%R$fUJ(Cm#7aZ8j6hH2Ed@Eq%M^AwF5l0>y9W5&Z|@H_)3+#Mju'
    '@j<E{oZoc(ae4N9jq%yW40UIQX%ljeEdj^=wq>?!cMo)Bv|zD!3j&Ya_)5hl8c>kO+~?quFyq%2?wg3&AStiuR~&%<J`3DfFwW}?'
    '-zyUSeMi1w5m!AoI>^6<<IJoM@`wG#bbKpi+ngHqghEo#WW?wMsoJSqVn4NcdQfb0u>?ybM0iSp0wYWf;f8+cNy^oq+Byfj1!Wo6'
    '_;lpdruG#XD9}PICcTLtU=4^ZmmS|V<8i}Rki<yO65f%N<b}>di-BJmIfxqCl505D!`up6eRas1LQojgrb6^ZP6<&o(hq~O7q-}$'
    'VVp={Iyf)uAk?b&@Uz3_nxYV}maC_F8hwR`Pb?DH=0am^KBeH%R<AZj0GLU)`pkah`JRCx$v~RAz7NxKWkOTYFVmXYdB4o@K(p{='
    'L><?_sP#bje~=m54;BNz8V1QB*FLgjvq$Eb)p4J;*}4}z2LoIEGy(LW+FKSc^nToU`C(PmY#R&>6Rg=FNC|p$2hc$+&{`m&5U__s'
    'ioIovC5m!NBc0mTFH-zMc57`RJ?5wFwk=myhMi&jS*QP<;%~!_R{O?3`3DP1I9UO&pBlwdKBFv8x*-qncoz3?3g@tU;%MdyMZgO8'
    'q|loP>m(`)Vzj=FHuKA%c1s0w-;GcaR)E|p=C`Zu=+(v|VEbS$98~}2rrKOrub&+uHwF3-O1m6yDF@or5MO*xe(^pVI!rhHV=vN9'
    'C0HMM5hKNE4gS(G(+`GT8Rfg~v+)t|KM0)pYy-C>^@t_?POjHxf*Fw-=9{-OpsHm!rg#kat}8Om%Z{FAyJcV7{z|Ah_B#@!Vj7tF'
    'GiWq}e8r9K{sg-NZ;Rn`<-O3PcP4)_-$@R+$T!Sqge=4jypT(=O&yFTusgNij+w)3QrJZmVlbitH1;V_8p299e0w!4z~?6*i}IHU'
    'iS{s|uAJ0~Ek_6sJpqU=vZ@<r?}hwk)~VKj2Qgv}L{cNj5G7m}WAyt^-wYG<p@}5&F-S>vvL<+|g`PNaaPYFnv}B>Yj!5B>x{PJ~'
    'l{9w&*M9S1gVHxHuZu)Nej#STfCt1jUN>x0-_IY{fFR}RG}wPMz7%1(rJp6nD?#XIuN$fy@su`MW#2GsVE%Ju+Q_%(9mRDi?lpb}'
    '<#hD1o=x|r3lnnqIxiK*WDf>uZE+AkhphtHktKZq%jj)<u6gWqR`8Rzx2G*R!#f=5d$-xY1y6xU@BKd$b{YaIKRZFosudmsoczu('
    'VZSO&;z);l@9*jddhj!aysP&=&U@gi4UF3In&bLF^}R>DAzMp64=Lq^?UKU(<eL4e#NY#iB3}M2W&{M8>F}O=9C!|FPp1v3yUt98'
    '2J0hS)P1_vqAu=E9`pw;AG4J>1TI+&;f%sK9Ft_|Lx`<mqdR4WBn(wrM|`X#LfuWr>L!x7d7503GQYt-cWgan=)89tMRISnWQhJ7'
    'zQvhA?NMBib(+>1H>ZSWd_vLY?^NplJnefHxLfLd3J6}%E}%GhAR>D1FGujsEx`Zx6<BfP=1cE3pw5A<L&BV7kZx%AL0gtN3<WU5'
    'U{!E$15AOEtU{vW;;KRlySHil?=(fDNt=(%by#uEQ=r)IQSGB}?vv7=I1^}j+>bX9%Lq_>fxgF5Y}iErW<Vz@+`wmyVKFc7^oRZZ'
    'i>pY&QVhMxcKFvVlY`!damiV-I+@(KYq*h7Tc#=~VXP`J3ctvL>g6RR0J{l(Zt{p^jq7XCq%&>(8RofIWCDX&H4B0Kj);yP>^##1'
    '*h8(M0dXkTGH8gn`K|U@Fh3$Bxa2&aiu5XOU-G1_;Ng>XQdte!ZVh^9UtvWc>7#aG1W9X1_QiYCdRurSY$Rj)^9E~_#Q!D;amg&y'
    ';$gmk)^9twmr%DNTXI7}7sbvzCtt8zAyBdi!^?KEEB;Ri>5(R%8)<LQTF9g@7HIVHCWzlSw*-5W`*h9cK`M}nY5Ra?G%zIT_omf%'
    '2D@}v<gT<;A=M(}!U5pReuX!tALVI~8-@IsGZt1us`M=wg93Vk&q^kPrVQE(>(^@?;WbU3>Y3E+Z&7|^s7E1a$P8Dv*HA*Q?$h*D'
    'a?a<Bv%Uk=Gn2*3@wkDgF-X#D(?_A9BC4mJV#_yx!-tu#N)94-O`yNj@eP_vlFwcIAUc^+hxFegXNbO?ykSamZb|5~rz<i7>qh>G'
    '_K^jtIj%&I>V3T2nhV`jp?fdd4E$J!yM2aVP_D#8$=+IdSpmIjO!0m#f`p=O0-h{AQ+=?~-ahFMk`6m*GECn4`?*rJwj3BhjM++r'
    '_R{zugKqtB?M-;UDp8l(q}M+qR)Xy?Dc-rN8L~!g?C?sB<957uNfUf>I~->R>R0NR&AR;xilk#%Vk=StIaCNGt6YTULKA2o=nJiO'
    '(dn8%wc@S(EDWPMk5Zj<q{jy+js`dgMcEMab%2Jx%b+CPI_vcvksDWZ=?EMzpKmr)P9U$mtKBW$%$954x+2z3eJ4M`-izHBVbaez'
    '#XEQ$(a|PFw)R+CG<b{~kbl00!-8H<hG%CnjZc&2_dGEuH&2s+4Zl1!#8Vstf)+<5RdfP%jH8Id|Hv8%K#!D8Pr0&@VfuN~N0;ik'
    'H2j$E5#Z+NWL|D>@(~9$mv&~M<T`EXHVAF)q5Q5drw3@NDmxBT6Woa9*p(xE>6=AF&Be@i#2!|^0u>XUyy**@laEUNc0%BKxKbx<'
    'r2Ss1Kt`HWn&jQV?Renut`{1_Lq|f&Y9Zhy4*D@B&M@SBNo+tH{C`xV>00{%&{N9kFf);Ev7I4>uK(<$JOn7$5flZmQq&2Pt?X<q'
    'u6d(Wi1uuC$T&dTL;Df%SgF&-8fF?wwWR$*&y>7}+frf>F0Wu=lmyXqkJ-oB6=NgS-aw?Pg?4$)h36-)=APT9(|+MeaD_j-I17^$'
    'X~u$g)7uv$Zw|{`zq9@vY;1Xgdc@=Lq~4xVZzbFk@YlsLL5Y9>vfoO-4ULXbJHJ4OwnNi_+(pX2=ATLET+JL@XEv92Wc){5_2-wC'
    '498E#0t!sarZ`v<HAR{L+MUW`K~AI4hfzUrM#GPHE%Np+U0Uag?{tV^K&OK5I*XU7u;j=DDmK~~Dm$c*F;DIgk?L#@%Gc(}v%933'
    'cPRU`>-J@(OUKf#JGdo|{8$^Y7TTUIDFbofiwly+y+O1VUAEWn>IObe-(0_ZR3pKb?Iny`g4cLZ`}O6<!im&~q$sE!F6cmE*BRYl'
    'mvVfMc&zy8^ew3YzV=z|*~B=PX;iJ3aEdhwQU0@=7@3c1r};ji1OxZoST2nw!^!+~{0?+&n*hG+<qpV*Q`~z${i3eEbN{EJb20|u'
    'm_Z;6oN5tr-1xC;i%6TNUEI=<#}TE!J~K|u{87iJa?>j#you!c1fvB@5Q@jkTr8dxf#E5;vh)ssuW7AO>sOsOo@BPyrB!W0EAs!C'
    'c}&?h*L3;29bf{`w2GnUy-6`+@ItU#ml=6_&uK8H{^F7=Rg<$i)npFT^)#4-aOhUmdL?rXO!>a%OR*MqED~5-t4^Qvy5MIE0u*Ko'
    'd!0V(kniN5W3n14^NlM6_Smt>XD`LB1Nd+dZ_}JpR(y%&>ssrs+VT$C{(hyx3>o_4Mf@hpf#v~)k;0jQM9w38wHxdap!-J`-P4N9'
    '{(G1{;c;pLT00DbK^mX}^HnT^)^IZdy(q$sM?^~BlbFHmwJY<tFTPNw7$?k-vA-14F}&8+nRqq$4fxnGjc9C!VhS(Is`O=Kqdn~('
    '%`8D7j?;)vA@(ToTycsllQoO6PFIJ+#A5*$^GLKsp9jCQrI{K&qF>3P2g%q|0+~4DfKDmZDu9yS;}Ggy4cpDX{g|Y(Bg$NEt&`O`'
    'C~1Fx3Z;3<Iox1w&&6GryH7#hyliC+f9;&g4F-^J3X5HCN&|^``f(c;2k}IsUL)T`;C6OGo=g90@}`ulrmk%`bY`*gIa_$g7s5}X'
    'OC@kfp->besZv-HL`CFNze^OJvxcm<2}sS?#yGA<wcfwdIad8vijn4h*xg2Be#v!|o?yo0dPg(w)=C=SB};)!Cof3=<>XOlQiw~-'
    '*R(nynCmP#Q&1=?Sm|9J^PrSENvT9Qb~J}*em?0%=W`F(@*oSy76!$5S=7tK_oVG?^Upy`lT!*af3Lm_N!1?MFDn%<QJz{s!V|!7'
    'aG`v-NKy+n;j*Vbffs^}f3aN>M+f)KM~fmI$1*rVWhK1?b6c-;kK!VTo!sUuM-T$(+wvsBJ4`iBK@#Ye_L5m0qkwH)7U{9r*jf<k'
    'iAs~T+-pjsE?FF!mz-PkV24?LcRO=Syrd--`p_{YE~w6;mmv~|#PCmz3H9(fCwJs@{lRwB*LigW55&FIeOR-67T*Nu=00R4jpOw<'
    'Zt$-#`3(`qqO~}Wqs~G!Qs6z*U#80KG*bb=N@wvW_tfiz5W2T8D-dLjzDjsr9(bA#bx(R<|80O;!eHX%ECVv*NPq#@OVN3O*J`P9'
    '>ewj{C_4&{zlw?g+2)RtO5zX~GBI7&JjSfcJRyGG-H3^I$-(1iZ#IG9M{F7<MdMB>8B3XDAskKqL>+93qhCAU!p>9Gnb5qXP~?~n'
    'l_Z4nR%u}0(1LYTGbH$>6ts?is^15dR%8Q+N=l0gl85PN5Lwp;G!WkVt9g8o<uKN&AzBC(nIc(;=;bqKNRC#|kKQhlW-8d4!!668'
    'ZJ|dsA&je@OGq&c(!*LfTZ7ok-(nsp0)X~;he9A#$Dhb$*KOL64Q~&T@OR?V6V`<9iB|(t^1)ER?j`vTSa<~Z^4)vj+^Tlk|J)>R'
    ';#SCj{nwu9TetmJ<e&8i5ONy?zi7P@zvlR8zXe}yW;vU)ZWM&1^nR(x9GZ5;?|f1RD#2$`%qd?2XC_)7>7vXl5|J&qFn$F1g8#kx'
    '?P?e1!otbn&Xg&mJT{Vj>_dM(@i@x>uKGN|y2f%3kPWe?sW7z@2#0xRtaJ<CsU{0ekRm8Htalu{Sd)FlOEd0a;N3{f?MPA-4o8ZL'
    '*{LeAF-{#7|8}5|(7ow#&}j0EWc;b&EZ4Z>jYXy8#Vt~@w<g}vMs5-82HfDftmcvSkYkf|`4$E1S^6FnOF@GH%G_t93$$#gzakTa'
    'KU#4X(`w08uPyi3*QP?B-{J(k8(q);l1Wd&c4}98=1asvH|H+gV~2b@^bV!%rnJ?xk=ZjTG&g^v?&q8oTwuQJ0(hx(m~LTZX(yJ@'
    'WEzBW^Q*(><KO+KxeNsHlltE=NnXs+(RcYH#b%78%muhMPpYdVl3Qte;D;7C_}?YVgXEoV)UGt{02~fv$=|Zq&tBy^ZkIbNZV#l9'
    '3tuEHvn`{>L-?U+SGn={jooxT3odQ*^rf>}OSeK@t%?V|FJ{4&HdvyWW&Ft!gH(>~m%=+EA_RPIyfe)-48mG`=!YX>I_++t7QG~?'
    'e7Ad))?=%~KSpp5Q>YwSHkoWGDN)I-uB*DWiw6p1HMs*CUw*D!3?sS@rRWzGzYp;0mUHL+9~6syI4+q@M@HM}5t~wqSE)cBHE{he'
    '$4>$#`R}LzpOj&<+V&AQJBXk$T@8+{YifM!jDCD7X2lEVz@DY<xcLwbc?Dx2^vF~;-R84Q$4a5~zW-2YagcV4zS7PHTht&Qs4QL+'
    '>&<n0WR?IpZ#_SP9mJi#x8W?*QdN-S%53#UtcCj!V#k3}b-ULI5OHOHBfOmDuHm-kxK~~v;WQ0-QQX*&B-9<ZnAdv4v6kIu-Sp%`'
    '&}i86ef7a;ezb{<B{xi?-H=R<Fr$xWxtTeZ90GJXLAH(%jN-2Z^^)U@*W}frL&_RvPB5)KaT$jutmPW)x*Xop*PD*`Tm{R>mqNIl'
    '8l_p~H4T&H6(?5IcAKTstD&O(?W64h`8h<;j~vc$lEX`-q`2?=wpa)WIX{iSE3v48DXRp`q!tpXzT%CRDYr-5!t<N0b7^qShXn?n'
    '`Q|bdF=hZ@e#ZXgTpgHr^gEl^W%aRYyA{JJU?J4C{+bgvLx78y(KiCnL_%TY9Pfb5TtbSzbjsVnaln}Bl<hj`1=g{s-zAb2p#fy)'
    '?gIY%o}|sTbGJb+{EaOKG}KFmNJgOFZH1-~rE!ucP1;`B@kf!|l~tM7etM4B{Gt}mmv)xc59+tS+`=%@qy@<HxpdRd@!H`4_7jbx'
    'N9Cpc>+!M8)fDfsTj-zje5lK<5z#d_j<&&FXG(wJ-fM@ZiTquoyD5`AL3a4#XWZ3tB6Gbi+EfkulW%g;KQGo3x7h~iE3T1x<k>0H'
    'Ht=HSq139tHpvP(mGTzMLf-Bn%63~tyw0+2@3|X;Y^u9(T^Y1>?^}V+?dI@G8AhtZ<qL+BxGVfQKF=B>6?z6i0p_UTFMKuPo`Thn'
    'f?f>K)@d+`_bbwy`YMlT#4iaqURDMNmqxn^kUAB{51-)B#{}&wseZ|_YAB5JTwZAcl&w486(H&CArd_Rkmc8|!9k_}WuwOa6QA`$'
    'sfr_fG2)3EF9udB>N+b|-j^!eN{4&?mKd05dTva<a1}<M;atf8)iRFSipEZ*2k+#u(b>Inhc?`X8Zut?cb{PPi9+y<#l?qI`=5JY'
    'V<p2j3nF#5ZR7U0byYDRR3<)ICq3XN(Q$2yh==jebO7aw+T%ZJ_}I6~uu3d%9+X$ah~q5?>3H+PB<2KYXsOBm?;B_0x;>@g2Z{Vo'
    '^1J4$3a5W*ZUy-tJ&#Ck5#sZLKM>sh4HqdFD*n@&6yw~xAgQTN=qLz7wOYpM0Dyi}$k-vxXZ~hKFZ1PevZ}-zAIvW=<YqIQv~7p9'
    '^?+k*c~6?VL6}NhUdtzed*d0=I@lkn5?-6x9a_sq^KLJ1nRnIan$JAiH0qCbA-f+y4j&m2ntNax|HZ2?Zc4|yn%7#@eZ)i9%{G#9'
    'uTFtgA~wVxK<359p`&J^5^OO37O--MTIe$1%5U-HW3NY7L1WZ<Q5s-VCh053!buANOinQS3;$C6DxDI1>R8Th+(LLBaxh}djk$=x'
    'M{4PLi;}tH_F4<~BaA#fkR(4cHvGKRhGlAToKga&S4ZX36Rr8f5F4VCZrS*=5DI*ftxW5nWAU%>0iU!_Lcw-&V#Kjs`EmTplKL$>'
    'tO}Jeu==wk=dvhi6>0Np2MwG*=_k%p2S$)w2%W~wzCR3Tttp-%@Z?0pZFKYNAv(&)x5I~Ho^tZ+@5HRNvB<rv-g3fZP3Iz@XLZ~m'
    '!vc-Kz#&IDYcX(Hq5tN^?{5fBIQvPCrsDV3#-t-Mz4LILXaV&y8e=Wa>^tDr7?v2ehFc>_J^YU^8qO*26C-@P4$Tz8#c!8v+A*;s'
    '*VGI;{E`X9i9L_7rE*$e=cg@c)UQ)a6MN~`C&8%wzh4fts8XWgKK{xJw*wpuXivcsMXiH2$O>%ve>xj%qEfd!YoEOx@)T;qXhPuS'
    'm*SYjU|;XtGI_t0MgLC>r*e$?L*Kw`C}~-8t|NRrYFsW-jt_CCJKKs+A`n1X4!W&+YukWK?4%*e{`2(goAX%@GELDo`5TOpoH$<c'
    'wVwaiVxE_JR5uiC%0^e0Ej8^iT)^hN0B2i>+8K5!8@Qtp6E`MjTrAz7?v4Z|&rBa^GiJ=+fU2G!m!|z&DfP!u0x$N{;sO(jrKbZo'
    'dFAfPZ)65i?hVhw>gv!7|H{4zmX!&4c{LSK4U>(}#2aVMx;+Mw#bWj4zi6EQFFrF14f4u1KV4X+f;ns|)L@}sP`ZMr6V47CJW>Y5'
    '2Z{iLbu?S0l35hkUu6VTrG5xfTWRB1EM9|)e!Sn~I1Sv*+igmJ8?OV&5>y7fIX~NEs%nWrqJkMV=$QuAZp8oTWvb(-^C#L<;THLa'
    '8*K9qTyd=|Bm&gK4z6oQ-(=LlP*!fuQ6g$=+6jXM(ePulm8DV#9O<<k^F<$}Ftj=vOjZ4jM*=l~=$U<2g}w}whp!DNLU9jItLE{o'
    'y-Hw5+_VT#uYO-Tpn+=zXo-z6nIAYM8A$Fvta#5ye9l!hoJ5Q@2Z*4#f6wB1(f9g4M2y;NHa$ZDkh~|uzeuOS>qg<_KTPmZKue*f'
    'hAbj~wSz)szh>xkydILXnHl3u_ICk|N2T7N8KJ@uHtQcGCFpmtu`MO(3{#)@l8*3XG^@qmz7h<wG9E!t3Hl5~a#lohhAvUP1_=5e'
    'z*kc1hrGitVeFqn8kV0trKcsmGSJFd?G6DT%Ai^4Qc8jlAY&w$!fH(*k;-dZHXXqg^P3f{)j4(qy@WFGxbp-hF!kc)bh+rcNK)Zv'
    'ddo2xaO1?EIta3ZF29i?Ix=~3ReZ1lHrWHUvKL|WDO+!BuC3tLxV==jvng|o9&Y*BNKhd;F~yZq`+4-DBN5@8hvtqU<N8PNf6)t%'
    '<PL*h-k&j%p2JslPOT=boSF;US@W@vUr(OY4pb+)+P5PU?C_zYBozvhd%d*j+vALUfY@&o(miM!V^;hfiP6|mspBMJ8qa1*RHvX?'
    'xXbTeFt_l#u10Mr+yZ8kUIR9UGVC#C#wx57@oN|5^RzIdc*cs@8w|>;X%VI`U|LmnyG-Of`A-<)?U0{%K%6Bx0$eSJQ~~Zs4WOl;'
    '20K3Ol5cPiq5UqC9_q(VyqTa1H9#Dw)!a?t71?%6?hMkZu(c7;N6=oQ$NH<s(rg>2_~Z2jW+cQ(HOyX(Y2`sZS`x~Qi2nb{c+*v2'
    'zJuFOuPPO7Ib<~-yqr#1ZQfMC?!PyzL3YnA2ca~<xyj2C?q?t5*rwPR6aCl=)y=8@4`Q)bd%3nMQv(5oKl-{}NJJEMM?3#n>=m?a'
    '7!rw4qwk+SU@$WG>M{BR-O<%_`g}J@s?6na1c(6zL1Ywd<`DaJ!EBuT2}@1L;-f`JP`z@z@GO4in#=!zvPk?ZrTbidPj-2bAT`Mq'
    'FoFjjUIj&po%;q;<Kl!`*Y{_@6fW%_ufau5{}5&+dCZZkOEH-PrDJZhGA3$jmk4Bzmb{j6FLOOFjcB0epxTX6(PX?hi>A}PjV)5~'
    '_l|$B=d;PAJVFfGB#7`f{-%`_K2&N7%7&u+QizqoCMlPDkonIvg}rB>smccZbdv{Iqdt6rrV;}MljJM<pEhfw*Aq~)y|A1z;T&(J'
    '+B(CNL1Zrfg^GoE-1s3D`anJjETGa4Ae%p0+_9zYTsOS|y)Z}^Tl)uEOV!GL(nTX6_85C5VDy9Iz#hEzbM`2+$(rfFW?(j5<&O0Z'
    '4>~7OEko2xPkl&?*|%%4<%p=x`9)YeiN}<B4dKY&We_QB%dG~SM%jK^uvu$QEX^>VtW8VlZajMm^AO=06^aLsI%8d4!}$YFV#Eq5'
    '#NgA}3B?j_va;C?|D{zcCwdt~7JuTI2+OfX#M-B?Igv7Y^r*()1Qwm;Xw~Dn?9F4-4~Fu^_t8tNY{tRx&UKCROa7T1Bv?83F%o`Z'
    'A7wfGCHSmSJQkwjRs?2cC)J38U&|&BsECL|AWc>9hwt*gFXlA{w8qEv+&tPyqNhIWc@~kc4r<eQ&$a?3Ye0qWt$&7N17zTMhk|Ox'
    '^4kjHfmS#Om?Fna;U#9`Q(Wp79QOBC`96lacvo#4JRcGBG7{(QuQE(AF%rF?oOT5%J-s}*MdbQ5wj21GChHVr{NnpV+EWEa&V3>z'
    'C7F+jZbT%h^37M-ht&>yJFecFpj@(>sseTGjo~O_A&wz`aV=I8?Q!JN8|4I4h+r(C$!1rB$@y0koTiNcDOA2PRn-%@`NHNGO2&)t'
    'Mg{Ei!87_v+r$so>#gPsuHW<%ANTL@OH_{Aa(?+@LSXbq6hg6mb2&VX;A11~{z)vZtu#A~jY7}T-9WtHEO=kHrM4MSmGz@F$YEq*'
    'o_WRFOgOe}WBuM0D4{QLvFvD*171w7ibWz(%cc~KS^A9+P0lGMV2klaz7nuU$v~v0D12gaa~CNFV~2r5>>gJ(*RFfz(p=6C#BgzJ'
    '9$iu7RP#Ly>$c&mK2zh-J<EQ=NF3w%jGz+*A=h2sFCS6@d$K=LX-ejsgGCf`<tgH7iG9M!`X6vPZf*$53)zRaVjVyS7raTE0le#1'
    'UOxLv&r%%ED(^$N{YY0imu6$RIX_`(^{dy_KYOviTP7!JDjXQ=KiBBlasE^D2~I!;EYEskqi)7~DrYlE^^V57FVrUjp5p(ot#)`?'
    'e<CGz{Mv7JjYz<dRM)3=jlOL?X1;iueA6*~a72L@&|dt^YxXS-36+>#D{iYv4cPgB93<h2UN_-zaJH+|-owH*yYo3ZXv~!%uX_oA'
    'f^^tB-W~jIj6RLWs8mJi5%Xe-DFbM5*t+re@Wy@KxK;;!9%3l+p@DOBy?Oavh`Ux5igL|r{lzfcG*q_pnj~TPpDEPG%2#}f=Tfa)'
    'I*PeY6yvNwUyP7@+#y7JPty2vqtXuMS4R_+QzD~U%xivO2e8O;lt$fCl4Z$WdC*@UN^0vnTzI=Ox>Uoz+gZG9l_qbNW7fJhU*lN='
    'F#QJqtdt{w<^P@f>2Rr82FO}=H*eiTt7`=V!yqQexJGXHbuOfi%)HZyaJ?heCh{Rke2Bp!5HU(P(K%>&$dw@NMc_n)wvzQ@0M5zt'
    '9&+zZMkvdqpE$`O-dLkX%cOvQn+Le<zExi`<8@`Ui$9ZPX~A09y9qBvRF=!XM(0fN9BmliQ+?LfXQ#^FN|pVCO7bep{N^o1iWeuO'
    '-w=ZIHR9*da+3~*oSm?rJcTE-)8A5jm=D^7;4rSWmYrb|UZ<gZV5MieSQ9+GTC+N<(vqKo$ARB0bjeL57~Z%4r&oH#Ldel1a_Rjm'
    '&T4GF-UXXFm$C$r8Z0qoGo4*SHRbN_IjYa<EiGQ3i=cD7Q|Bl6{pLs&d#f_MQz^#W)(cJHWVC9g8sfXEw{W2Vse@*ARm11d#^CI6'
    '>-&{9rkBpL-h2~!I$NzzN6lLOmwK!>QHzzNl=9o@_}rhsbs@tRc_g$%Ar&YLy@s8*$H@Ytamz_#K(ES2Tow3nklFEb5P1<La|b%A'
    '3~zG-i0|B+xzAR~3&YXN7Fj!$s2)c+hWu=`rVy;<_67w*mK#~iNM`CA(x7@iU!w*vQHw_i_L>;$+AYxf;-*Tsr#A`;OP2(zMWhP^'
    'Iy?UE8dY*NvE$`y25pR!F|B|3!DT5e76thELu3r-BideiczfZJ>;o*e-Wj=iXSz#8#*A7?y~1g=N<|4JC{5-TE*1y(iThlQHw62h'
    'AR}RIZ&#AmCD_5M&}>C0mJ|*9Ws{et5{`~&rMjP|gg$47;QR}%Y;W<A<LpmRwfc+0%8AFzs_YC7rb0a}JMIXAsAB}S*(HME#D}qD'
    '5d5W6Kd6j~PgEUaF=`$4<ufFp>Bn<57H~D-IkQwyf5shZaJyj{bk&^r6VP6gtKRgYr0m|{YtTz&eT(R~r}Qv{C<a5OROlri26&J|'
    'Zm1phiHyR@eAYjd<A<QF=6#*e_#n)Hq7+lnKtRDMui>H+J;M)wt(UmrK(GgZIM8&&jSmI49poK$_>*MZp`TEk6MC$^QJuQI1OjLr'
    'tmMXNN-T-W5o1BkTRPM*OAUx2I>|Q+MN#O45;CDYF+;nr@#tEPyH;F(4%7(U`tgkrmpwama>^O**gGm0!~e=BIcpMZ5}bnU?F4`8'
    'n?$!dX)=GMo=C^EJ&;Lyhd!hRl}cJj00h%y{-HWM&A|>vyHu*|*eE0dt685d&g>7BpxUj(=kT#|1y!l9gi=}tRrGZyG?)xzQK<T!'
    'O>gMMhB$Q2Z%4S3s6}nP4)be7JONAKjf3m%Bnpg&9b7@tAk)r;@-D=ISTdrJ!MOoK*B0EEA7<=p$Wxz(d6)CT<l?rG+)4c6&S9Tf'
    'ZW~n+bmrYKhr^m8nyar!?z0OKBT-;%V>ANh0Z6?GY1vPzH@Od|By#o3=cDiL<df>dSi&Titmrd|36BR7L2rWPT`F$@$1=+TJBe?s'
    '$0*5O>DXu9fQsWQULca~4g8r!&_xswRT(8%{Rs8!$2mo)t<tf+8uAbj83sPaRlD|&t|DNq#{)PRr>9Q5OI5?a%3)9?DMbJ`=sgh3'
    '+tqP(0-YaHSxecDpXIsLNLtPB=bBAV0r^DhU}mH;Mj&hK<yBSYbxuWxbM89?7W&Yol7{nDa-VlWf##FNu(TZNZzcFh!bA4k)5>JT'
    'axAHazD-0J3;WDWQ&ibO;#7XWW-%{rVGf*y652d53tK=sgKfSMdZ&%48rDQ#H8M3wBm4{O`Ki{oY+;qh7gH_cq@St0bz5k4KicRT'
    'd}f(q0SA7bmQ@rLIp)%_`&L1I5KYGgzcztLC0$+__0v#tCm>J%E6FFO|G=V7g?@t*{HnAN?&>s=shIbLqg_lqUk47ZNa#ChH7r&k'
    's{*5m)v$+HT?e(8UBla@UvNugS65PT>!4eNHlGJOrThurCMRJCZ(^fWa|fx7R6Fv8!iXhJ3oNX$dKe2*mdw+tq-OyN5DZj-Bfop~'
    ')<D%buGHVsuK(VkNxAvj=Sr(DF8JS?wEhlh!;zw%P-riDkhXvD536mWzP!=X^r3uUwvR5++@8YjBMtOHiF*7uc1j%_-T7xGC*S)s'
    'Zl@p({N}2vTS{%sx}__qV3gq5CnqER14rS;<JOD$NXb+tDMU?49vv$SY5|)NA)-TFI1lR$iI+e@%L3KQ6R8^}w6B(7s0E01yAh4w'
    '^C2<)rh-dCj|K8G)h1?dZF|T7WXLpT9Qj2Q7Z?Y}qM%0^WN5Octy2XDeAzpWoG_bZ7uY_rrcVIi3XZED+n)OO)mq=QOSAKxoLpTk'
    'aTDS`Wu5L!(BUUv)4wH7K1#-Z1q4v>2rP^7&pjqX`XjKQuvNIxdz}}L8QdN8rvG}e9Xei>8k*kr6E$Lst3K0)qHaMyh*uk29b9RE'
    '0MO-H07S^tC$cskj|}8H+}=gEMHn<N>VZDt)l<pG!Wb=^PsmqIpw@>Z*2#*x8A`(XJymeKqCqjjTkfdU=OiYGcvvwYqxNIHG`h<T'
    'IC>}0T;7L!oM%=`bC-6~xz-vN+4lk?SfLl?cT!ZuN_-qOlkFuQqKjU~_623qx1w{ywy}(+^Yp0UAc60}53ygxySN&jGbb3c&A|$1'
    '4aGjFp?UKP0cqQu;$<^fJ^7+SYSTp0;C2sLGG$n8bnWul-#8-yMWv}w!Xamw!Vn&A)jL*}eeMB8wI#gIe#`BXiD@ZLZ;kn?w|=s+'
    'YVA=`gnW3U*H1-+0NVoGn=~G$#I)SmLt&{0>)wPw%dY~z&kQk98}o&M%TeD^fNG6x5?i0q+15rQreNw#>`i1+LoL6Y+J9+cs1<et'
    'y~<LzHs0KarLg-Lj@>kK{06S`*F#-ZZ*q56NE9^i-p+%_=2q6FdEgs9YcNXOd-WItHE0}|4mLRzgX0QyJ1@$F)R=nF?gAKr=4=*|'
    'FR+BrbO^gP!hK<&&wyd#Cem|5Bw}4*Se!Evmv%Oq43qSQlD;l{^$Rn7Ls3+ujG3=KFhB2pK|nndlU6O5)a;z*nf#+?Jc|))ivsnE'
    'Q==xe89L`ovs~&+N;7N=dxV?mUboc`Udt*=z-3X>2#gPv^(p6V0F>agElp3d3y2eKrnzWcDH*DSQ-umS@*wolwZ<tLKs$JK!O)CH'
    'EQlhZ-_(U5h!Arr_L#{I7II`$CFki&y*aQkn8Ua!SjDSEn!P$}{_-Q4t*f_=+1s1I3>B|amIzxCowrQhq8;Bvq`V1-kLA3cr|1<Z'
    '9JmV%dX!3$G)ewVwxXDAjoXPYG8zd=@ROE$=?+BXGTA&DO0|pXjH!_jz(QKUa)zsbO0{R|ZpTr>@>G23l{O9Mo3>P9hA=nIGpb7@'
    '!maG&osw-*3^!(l=iq4|Mj=sIf?s)_F|R2GUIgLLFrmVPdShb*i}Udbr4|RjI#3se%%93)wcz>-#d;6zZ+-pc*m0wvnd=mNaFsC}'
    'k*XXqSYcEm>V$Ey+O{_bwO5kP@ZrN^A{M7EdW0!W|8C`AiK&URQKBtMX8zZv)<Ca}>J*0$c`Ym~14ZXml9TJUa^+OU&<Q+B-t5qa'
    '%ns&;bLEOxgxz9$_ODNRkkE{*CjQg+)1d+}UIi!(Yp3>*H!lJKaBu3f1SV`xS%G%y14e^Nxlg96(qRhjY*;I>%n0hhc41Ebs?`IU'
    'U>g`o8MeG@Fl?;wS*m_$`Bua|V=$5%%bl=qh(nl03Fet3lQu}pC@J+;=9>DT1^4moum&N2%kQ9amDD+fW{!scKzhi+X9j$f89`ec'
    'kyFX?AS`-YoDC)+3tZ}?GoAm7F%R$x%I}<_YZNnjXpa%O5Z8l-xS6oi?+3cQRV9sE<D>uMlAp$0)aE;(4(2k#DQjd6Cn_6mQrs<i'
    'szxsA6JmC}(XYNct7_`~CeFsdYY_DQlb`HL3Qj#0h3H5)dH-*;r@AP3JsLE;6i2d|n(m@&)PEzGqdz+#8Pj@${I_huBP9DPAC~x>'
    'XFsQ`LMufBmNW1JmUY(kWQS6qf&En%++fJE5@3)+w=&Ik6<n0$WHdzvmrDsrNE+I1et&e0s3lM4G^NAIzmJ~?@wh^n#M10aw~feE'
    'BsF$^kKEY!viRe1V?)YZMpQ4q9b<I?#rk?}>fbidlo^IdWab-N|1;ZjdYNFs@(Bk2mZgMJm=DJTG<-CLDo5x#{9%0j&c$0*;`0c2'
    'eXt{nnt}c{U_}5T4u&1BlpnsXW9J+zlu^^jVVn5iDL-%ykFDWiLo=1jGk4*iqk!jT6NX*C)vCfX<!$y^r+l5@CNa~Yhng~PDCg{g'
    'zk`iB5Hn<a{3D%<&N)j-M77YH{=JQ@pIjN$vl)&J<qN?FuxD22Yj8}*Y5(aMkY(k%`ig6E^%(!Cj(}OzK$s5O9!d!&jX4qe0B%31'
    '=+VR67l9vynmG_6sd9(+8T*sN?C%{*WdfIPmreV@lf$Qa?|Ag(WvYs~%y=>=e7oQH0)4geb&uX<uf%NG7tJM^Tf{-+jWDwElLzO5'
    'rh@9DD6NWFW$Rvw!vgem??G6U!RWPnKr2`*skS=?W1ElHujO=Zm9duYsO<xT-<J<@it(Bk%**ChyOsh>l~^TQECz3k%gd00z_O<Y'
    'b$nasu64JG49`=TYDAVnVlQLViDtm(P+=`A3h?o~m=@%`|CKQpK5FnRD#?(1Ua{gidco}9?}z5N=@pO=kbQWK^5<$0L_E5rJ&YjA'
    '!vE(0rCL*Ktwqx`s2<BuiXmkX4*(3prPR`w8&HaOCP-{p`NL9w_uaD*nNzQ<7!7bEi@-D<E<dzz7a#96j1FA+ULPYNM80t-R(ba-'
    '#e5Pq)krvg*s|33uw1dUO4SV%6FRZ!f*ryT*DMFq8AvJzEyrEzQeE975=W708s<eWoJbz5HqcZtB+OvT{&(HmCy4>)3T>*p8^DzB'
    'buIk;4Vzl1B<mg_9Vut5@9`rQdoDfx{<DpW{oILNvwFwpZeKwA-t)D%25LYk)je>U8j>$HmP>~w;`)3%xfgwScC_M>a+WtFf(PO#'
    'VJB!~T4-Jf6l~OncLq+X@z(7yy_wVi1N&%n-GRRJOfLCeVI4_Af1+X^?Va0Hndxq)b+4U+u9US3KVo(8AhB$(c6me`?_$w1gI&NL'
    'yP1qn<w~YY4NWC35Yi1;RnpTOalv}+hVQ-iHvkye_w&u<$f!I_yv1dMyamW_;nl~Dn!!mj{gFnp8#z_p#n!ud^9lu3h|*F_M>}^V'
    'F@XgUX5%UH#+rM$fufz{`(xkCE@ySBl73CrtuUXwsWL5C1{1WEX101I5OA6qH0IE3JK`eppH&+LHK;aEhx7smk0X7t@vlb=`;V(T'
    '(J}Z~ngTP^r|LrSF#tU=tgRY_nB4oo<|x9@oxs==5DPKNz|S_2H*L92m-K&qnG=RFnJEg}QF+1a@?7pc{vE=9xwxne{?0fc_0sW7'
    ';my^6-rnW-oO5Y(QY-kdH3mDipDK~|bso5bJLniskNLYjP2W9|$)Q*JrB-Dr_x~TzTMRKc4@e7*kjgzhuQr<VQXUG@hR!{Mn(jf7'
    '<n<9U0?-6Nrm)oqQDw(@(%fdfenF?9+$Y9_pp&*QR@H{4V#(l<nQ7XxN2=(u_i+7iGEUG#r$4=7!l#6n5%a2zqtHU`!U7W$c<^m$'
    'U~U^<M!#dOY3H%r4U8hm(grT)H)B{54TBvjlnEi4RSpMHqOLgkmCbVW6?424P~S99K4+Sj#Joy%V2%QmH(|mK{;<wx^lBdMo}6Ql'
    '9wzN6l4nfDKnpBws7FUN{2^ibw<rsJB80y=B0USi%A?=I9~F<K`|mbTb0H|NaLF-+3ncUyF$YiNC_u$#V*MUu(UE}54z{MLPPR~>'
    'Cm5{(8rdhZN6hIb(Mr{c!u%-)4n=wrYaaIl3l6=#0o^5l%t7ds)S~9ENNoM`iX+@iw$i&Sd4K9Jm0-zq90Gf|!ywZL>BzK~<*s(>'
    'fl*2PGmbB*$C&+ncoWF4ZUlrJbgj>clOeym$S)(*ne}-j<s4n3Y1N7nRss)FS5bK5O^8x$teTwMnO$7iJ@TLDz-}6nX5k(pH!VCE'
    'tItdWI*_}(NV^$}@GVAI_}nU+HAH{@mb7-$=!PSM8m$;L^V?pm!f!X(DV(L1U?r?uT5GWQp7rzKoWhMx(!i}wtD;=c^?hT2{VZ_a'
    'lOp(jnE7X&Ovk_whV?U%$v_Y3CmMAqWP^^&wK3jgRwVZ2u2-aU+bqc67cn-?SGHQ%-(y!me2{Zj1%*8Owd$d8(xl={e5hxMRc1i='
    'BUaOUZgMd7#DW0F!KY1!L18t09yew}M$*xs4wRsihwZAqsp@15;R?MJLReZ_#|8FDS)^*)oGJSw81LpK%P;g28#6r{(iCT7)lghp'
    'acF=2ymTq5u});r&*uyt*7;^tyM!Jg@^u`?_qssob7of;Vi1j}*Q7=`qJCpOmWFZV&elrUYN~KD$(}BUyWjqd&I~nZ1@D)>UmN6a'
    'rR%g!2Wiu&K8*#-@TFtL+k}v$f})K!mi+-#1oS7`VKPsQuhxS%12rC!l-$sSWkWq#K@F@NLL&aAwM#y`t5LBU@FQ`tIs&5zAoZi<'
    'Jycd^03bF)a5A!a`~?YE@Lz)7wsj+JOGuA#>|J+6L3H6N0O4@pMUG~Fl|tnH?^+<%V&Q00!0B$S9>ded9c-iE-wXIzI*#~OZy1C~'
    'jBjHjC>be_MA)<D1s@TH!LkvT6oYZGIdZ#!!n5dwz|ftNv^N2*Mr~*mkJ(&X1OH@%cb!>A4^*>S6N|Mg%4(eXc#3*f<&>Qn{2=m<'
    'xiG-fa~MZp556^Uyj+m>M1Iots+g3#U1Fh^x!WPZ0}E)kv_-KNMM=4ZBLQ1%K53JCJgF*XK9@9_)fmLndzkt7p^$kTr@sL+4XjD<'
    'TgVg~So-e_jaJgZ^}_sd&YQ^z3iBAi%AtV9s4-VM2`UP_m^?nGHKQ}VF}_Eyu$_swiwQ4a&YnoL1cY^nr<!8jAHlQwxUiy}IQLHh'
    'ZFree@Yc}GU~qsXcy$$v93Bw>G@!06zTuvQ5GtXZ$35n60Zq!ZJ=%m~+%N@uMQ%;RV!r(qFL+kt7vnadMA-u#Pwqx@^=5Sq{h6*I'
    'K669J0kZpvQfG@mPE=YS-%@mlL&__X*y&lk2Fsw?b{A9w-kSf+2MMv0yOU-H+c%vDQ(O~$46j&rpMNx$(7199OdAcK4_q<k002vl'
    '*rc|u?<JuCc2P6He3;vRap3o7efNKY75$P@0|VoU9ezWo3c1b)9{(we@P!Tdir{EA0Zyzx={+Id6IVcSKzgq$LyP!o(G>3Kdb1Ji'
    'O07ex-at)iq#_4oVL$6+5FNvTQ?{TDW{}yFfSD}D`1H|o_j6?(F0n6cE6krXh3uRqs~gw**k+WTZ=UHI@m+edH)0XF{|2WK>U(W3'
    'HYdMo?i;o=z1A$M<K`FJ<l^4k+7qcVJdlw%55dT1{AtNh`D(E+3$b~HGaOTBWGMJ%jpx9MJ!d(I6T(KL{;rW|xJF#o^T`Ey+$sv?'
    'Fclhstd$;rl=!T~Gp!DHOQXGSZieK^qynH83X5~6Ym)EaSk1WZH%c2^=oFbLJi-tJY#8J&be^K+C&I(7?)$)m$L|ff=^ix?@L+F$'
    'QWrcpyr77$(oRs_C{%Jr%cb+)KGrOJQq9>AI|e}<BIcJ6%+kU+N!qozcU6=TbZEu}j~G5WjIQNMGYGgS7l%QIxX72Tx2+BHulX;g'
    'UG2=kA>1_Qf!}Iu_-gS@TBIR?sTLtTo=>8t%WY)|+@+4@p3H>DA)wH>8uWlme|vm#y050?#z%1vVH6xXRl*{|A+a^pvH2mSny==8'
    ';{8@z;kn}o={`}7wPfyAWOP$u3z~fq5!VCd_JDE=3V9yzh6s}TG{ztdUK*Z$eBC*x97ufac2!s@SNQSHVnG27D91a&!c7Z_MUwA;'
    'Pjs5DGLO4>-GTIB$LD#c9*J?T_ne7Uu&HD8Pq`syO^5v4m?N_wgMy&t;Y7k>7<OxR@DXf1E7m`fSO?#mWQ96W%oD6WA05>Fy5fG1'
    '^a&cOQgUK)_js@~0bJ4leS>CM_q-df&nvmIy)qgy)jga8H6dq3!DuDu^;W%_u$LPhv0x%teww&jXv9!Xhx~<N-T*f_Jt)Bn23lJA'
    'p}cR774eYekDA|OjfA1B{KBYX6u~Unlf6sg=yu*aNuFYhe<%B<+tJ3ht?BX6bg^=V@{4&#%IgOl)GKM<UP3j7_ONtQ1nJ&l`~P4m'
    'x44lmO1}Hvkk=66tt4c4Jy?KQde`~WlwirI-&q^21#%sakVQpj(81=?m{;`_0s-j8T81HaZV4+#oH!dd!6-dlDt6TA&EZO2^Vcv5'
    'ki5$BC^f=9C1vd0o$_VHmAJs|)oP5T*qF_a;|D7!R2lcn`1Sq&3fSA&VxU>dG<!|A2x8!2gS?Dya=>g~B^!06u&RFHDtSskRd=rH'
    '6exw)cLv(!a&hmbbD67sQ;&R0?hX(l2%ZUvi$sLZaN2w9Os|<5i<!DXHLdAS7A+9W${P=0V3`2AHmzRhI&NH-j}-85Um-aGDs+%T'
    'kxtsCv5B}Ba^*>o_eJb*AUffoF79^^`qDynhiJTv<9JdOg}BP2w^|mL&hPG_{>UhDaq1EQEV2OP8~uQ$v_h(whCZz_h!H+ws>;PG'
    '!@de=q-w_$t2Z<>%BuoL=u2`kZ5|B-h{_JNbu5V@f5jDe0Q%aAQ1o}X2qe6Ttz#lB)TYF*bX2d;$v$PE%k%;V+FL(8QROi5<XNbo'
    'ZSC}jGT%L_7Q3PYup$+~T9&T<99GO48It@YZN*1Hpc>SWKurNU#y&uEXrzzay~3gjbTiZMZc1=U<os0T@#cZk&LCWwgQ^3dFb3))'
    '^m1#ZYGZJxAtQV!PePcLmmpC7+(SNbG-2l5nc$x>-Nn#O`2;~mL~j2lYq(KlctABS%X*#??AAKZeKHfL5FNhz^v2o|wW`YDpAz55'
    'w$t1Z@VC2RoXxR|IVxSLBjMA=`b2pXXB&cEynbkaZ`a+tR4^ivQlCD)2V3Vy55=dk#ZsA>T}={QG^jJ%#SRMK<fR0R2mZ)eXK~8T'
    'C^2vph)%Xz7ux{0CM?0>ZZ6-KET__Mj|h=liLe&OWg6T;I#tz3$TsR<B9liT<Y*{i&_uKwWNd$5VF@7%=gv0A?f?#CM~zFVa~2Uy'
    '<t~#YcOY7ek0+bf#bR3ZZQjvC)M)*I!>7=^iyxzZc+}}x6L^2GFq&H>%xnmRZ~qK)PEj{L**6zBcsbGanWpiACA-`K7aU`qY|QuV'
    '&pT!45Jd*TC_A~sBLy^`&gnIg_+QDs?H&~OFeU~VV4Xyodb?elq*zHosqs3ZA-Gs77H{^3gf(;Bx&U~C4%z_N0s?J-H8FZ=GI@G6'
    's4N6>xh9x2?nCsNNYM(PHG%t*ajhagjk{<+1*2#U^!jQ~Ue@;>FgAk>-bW)aQE`4a9fO9$V0I^^_)-4X$|8IBEYk@icvZriJ0P_d'
    'B<*c;n0DlG=o*6Qo-#Fog~PSN^(fM!j0}781+)iD;hMUAtA;gE1N1WZY8V9i4CN%{$9=dfFq&qL2jjv2b>HH94MFIjXuk^IOWCfE'
    '=ww@Qmblmej^=2l2P@=q0cAgj`Y4s={st9)YGhY@7i_o$>YiVZ$=%gs?@REn)9t+}aO#XzEP<<>OJtmEG!5+{AvIg?=2E8C+SE7a'
    '-#>gg9ZZrLhC`H_J>U8OoU>1CSlIfSH3!(7IifpL>=d?&b}!gb#?Ry0D7j+J`D8n)F4v9r%RQ5RE)%jgCOnb!13*#xm~R0JCmV>#'
    'YUa#NJAy*bnkQMKx!aV6z@^KnTZ0q@k>A5E^)m7nu>A#R%)0p^^8go=65?Hwr?ctV@UAIiX@N%PdHbk#Tj`3AL9@<lMN7PV<WtR3'
    'J!=mg_(H;x;u1*+-bNNCz5Uf*^D4i~@rNd({@e@`Y0zE6EiS9W$&v|aX_#DRSrC5xS??`1S^PZClBH73NET%2_;PR)3=6=?qIyc<'
    '%LMLK*1gqPdA})>@}6QTZh1H%K|#pV<UZ>xikUj@v|yt&lS)ckyc4-p%`7{wu*6qjNSlgVV=)0QZPwn@W-@#P=p(=@eTEV+6ySxL'
    ';Z55vt8ot#@LW}qKd1zLj)kv-iyk=-*HkM!n@Gh4ene77=vgVKjY#<_g<e{b9*1HL&otM+;Nv&MRMhTsWHDy7J&+HeXAkC&mEF{4'
    'LKU;T3P6J#jX1-q^cO$8DTa{6d%RHmPjg%ynk*TUn^CYc_gls#DdiesZ+22F8O2dk?L>+7>OF<4XqqJW@l^*&Bs@^~#|7!ZYWjjF'
    'E1S6dtyq%EG{V0_IYT9m!dwaRe2O+>+(-_w<|{w5pV+NB<916^jZU{UqVJs`)q)F)q}po!4h^?))2mXs-{ATrS$ayy$>5_>5t|5x'
    '6e~%jY_9p93GLG8ahQ}fjj1!Y`4W5%aPiPobz115w{Ph9WbZO5WDlB|A}_HVdIkaSJeNvMMt5}~ZJoE(J%*y#H<H{iU|i`$C<yYL'
    ';0Y4Ab=k8aKKP(Nst#C7Sf^JGuK<mr<Abubp7DNV6O0=}BJ4qD`^E<Jqp=Jdn*&pEztGp2`wqledj5_l-cBOl3NJ;&46~A;K<4KN'
    '>t_#XE1G)6MA7;UH|aViEHSddDDtD+&ZH`>MTF}`3Y1Nn-AK3IzSL|wKIwUAm)AN4gqfpBA2=X7RtIg37znQUvJSH6*Rj3-#?1qR'
    '7MwFMtbQh~h3L*=cIUNlUnfajY^sjvA+l6!W0dC*oktN(p%OqMY~i5*FGvtHxo<K{2CdZAM=UVS&Qx0diGH;7$VaLVZeqtlKzv&G'
    'F+!KcCBo^9_qk8tX$wUx>OGM6oPUmLlI0;e)e4Nz={b`lzjb-_GnT>b&-CYn%(^89>E;r4bNo6x+c=G$o-JU-eYD6bo{mU~P53V~'
    'Zd4EDKWwCx=uV`dvOGYx27p2GHZQx(H!4I<uc7=RPr5uflcIY!8EN2%8dKn}Jtt?ivfI~g)Mo;EHr?-8A-2N5lyP?!`TS^dFx$<T'
    '!J;UMh616JXAJAFWHef!fUR|O*wdqu5ueoPPbo4|=ywD7G$k@0!2u}4K<!#$;vM$OCl*F-Qt<G#Xcs<mBW1pi!$rf&;PoI$sR(xH'
    'POB3N*6w_9#%MlTyK{(GlW(4F*aN3kPRUAWSuk$sNo%rhD=={0bfv($HXdGro`ZXlHuBHYhv&>~$lN>$ZxlIM2Z=CXV8W+Q-7RfX'
    '$t2y0d?!)LmIT+C#uLa9-g$C}s+rkMUK9!SXSQZ8LQ5&bRQ=RWMzo-qX@)gxFUksii8v$>C`6X77N@V<f@Hn>d#Eif%}~0pnQ}AS'
    '<8arMNR_4i8LE$!8NVsPRykF8;BvWmM@zSyX{;E&NtGCoq7wI?f2hb2>2|(K5o80*SdZoZ<jwG+VQZ<}G)tdl9k5^E?&o*EZe-Cp'
    '(H>w#p_Xb0eP4MWxI;&rH8BC>Aq%10KKHFMBu{#*xS`o&=Ixu*c69K2manElI5+yLaXgA0@tLNS)2dhAq4jQ<#^}NX_u2n1q}%H)'
    'ux*JyMRwdW5R!bv1?G}GXl2~pzK)juV`thdUUwcuf?RxAMm}_FZNg$xQ4J>}1rUd4d1hkY<O55o9sI8hA2Zl!towip+-y;7Wqnv8'
    'T&?FiqbEtk1Ujq0<^a<?FvY}=(upO}@)4i&qqOWd*xfnqpH-wK@jWGnctieD3W4@QA8dhYh3^}@_(dQ6(It_V5lJ>`>vWK)6P6g~'
    '>odgR^w?^JG}Wi>N2A)z*kU*rO)OdT2LufStDL-{=lwg@nY@8y3Y*j0oi8@PV5eg0W>eOIMz@lf=otSdYbbcDcez2p_qzVbmgui_'
    '%4b#E`lm{b(sJ_I)u=8uW`SraQak<U_GQxb+Udmg>S!J<!$Q<Df1W+HvIlOr`H3KZTru4s5nu_v7gqH{-Jz*C{EqN~gV=I=EQ1RN'
    '8rqOq$Jd*rS~H>$o(hSFcWuB4yYb#%ps^>s6Zl#BT{=r1{k*z`t`wb~+0l@Uvb=IG@(J~)IHzT$CAUN5DiM|pv{H&Fe$XME9TYPk'
    'E0QnYhyg$K=;4S*!%jL(NHQ9I4^j?9QiIla(WGUOL2s<y_D>E6`XX95vLF1tz$B7cHTd_duK-3;ig1dmr?l%03`mHic(b9AC8jIf'
    'dusWl46$5IeWa%n*A>bc5lQDT`~3pzZAgQE=O1se7uP*X?iQr39`^b}QcgXUiXJvTD_5!XJR|Fm|C;)D6SYrADwp(?!J)z=5Zd^H'
    'zzsL5R<i5P&=76#S?f&w*-U02Wco%x>bWb$Qg6PA`+n!?%t+jKPrDn_PLz8ZyR*r4hl9fJO4XpqXOiw1;iEPN?N}wYx?Ve7fmUnk'
    'HuxA;=&a$+6tU}L)|zd`4Y{3M)E2pQ2v?5Lj`bMoRBN}B|D<lHeSzAdj94G9&VG>%$QD&o-_(EUeClxX@w(+)mawC&s_z<5$GVR{'
    '9LGNFFh+DF>UgW-Fn<h!{31*KkkF?pS2AbqLd(XA!V8cuz()gO{!b`7C!}>url=`x;u5Ty9hiB*^@y5t`JS?mSq@TDa~O;qyh^C`'
    'kcxj-iJHzro{bBN+jm0nTAl#u({NBOar(6M8oOh1gKJxJGzxA8h-yIv8S^2~nchX;2g_&K>c&BusTI7OfhRg+A;X?*iQ8U`>uM%i'
    '+jO4h>thN#N02g$)n!c=j*|(~`Jm^?&C;eK$7RVyakBK+Abx15P($*9O(Tu+hB8P7ak`7K!2uz<k`d#{r0v?;TYr6x;X_@)b8LrF'
    ')2aFBPpDtrQS`<@l;EjlsbqoACiqR=C@8whmrqqs!KKx_*Nj{VD7QvT?37(Z-0DUv!5P>m91FMb@<$cb&Gd-M6z3RYr}G2Umg`I<'
    'GmnGT%ZSiKRd=lmzv){P>s=3poVlu_AxU%f7kn($J-PoC6Vw=9;QQRm@&*`MbUk(`$~bN3oWzWvLkTrroJ(|9K~YLq`71`~@JqA6'
    '1NqR)HMurdt(Dps`xQ+-Ob1xfBA#PWWR#dSW(rs`Eb*pIv0@eph^OlR=AXd4jBgrF%x1aP%PB5hOgSAGQwv!ICQ(vkKS7FQHz6K&'
    '#k6)wkx?3Z-A~IRmnn5GViS-ilX~~prxfXq!<8ijGy&jF{+~NiqS0AuldE5S7|w{WPJdk%W;T*7=l-{i2{?dIv9_XFb%u_P#~~z}'
    '2qn>=Mkd52M$a$FP3)2*q^2kY*L?RvxeY&r&&Xw7^7}f$Vv=?KoIo53V)VpHWC93j>UuyyUQVzd8Qq7B#uXexLO@*1{f9o7&6xWG'
    'SZ&2^ECp)GjQI*-FRS%7M+>f8m<u5p5e;p5D>-7$gpL8K@eURj_5|FW2mk5+mOUir2(1hFWbW+$!c)5`*__LN^pv;lk>|;m{-RO4'
    'g(d+2ZO?M6Nyq-Jp-dQQ24CbKEb?}udPf?pR(<mp&qGtwglZceB-QOX+Of_iS{EXL#TP>P1xn47F6}Njzr!ndz?9xuEgi4{$FmDR'
    'G{V%59izC1kF>U6&}HPdjIBE{sH6n|R--HGzA&KUhU~A^hXpg?1t`78%q&qo{D3K^sk?cG+qMNL8hqS>?5-P(>FRTtG~zk}G3OLP'
    '{YbcTb|grc0S1e`w}m~tP4*1*KvvD)s%GlFpk_Kl%MWz=sAG(ZOJ_MPLOLgN7+Ax=J2Rq+2f$=b{z+<kkV)53@ZA&NndGW2qKmdJ'
    'S$Cm;VY~NHbY4FQz<8%2DM4g9ZzwG@=SJ)2s_#V?vv&-=PHSm(8Hu*KsQqcFEw5qSM-8lM0%(v6vRbac>*m|SMV7^8XJ>YN2bU%('
    'Z^WQUAUsGE6TfIW&Eo~oLP%S8Z*m`ts?)|PF6?jD^ohyCe-XdpsmSWB<bqW6Hj+I$g30Db&<H5P)ZJ|c%*3&NL1v7%MvxpTS~h#F'
    'lKVIaDI{iAM;+}L?Aj1$hBv{K(xZwUY}=Y@>58PayM|-}4&8fsJT;siTBv;RH!otwz5{Vs%CA62e;a=fE~1dt3m_V#$J$*&m@%L3'
    '_}C=81bCehH8hu3QDj$S=>)jQC{er?f=SxU=}ML(x=yPz*4_~^j1Oic@PXhGuJr?UW)2fe+~?+z0K^-VzYZbE%^?daC-d{_$?8N_'
    'vqGknH61UXEYjeR-|i%f^IL2Tm%B=e0fS?#y0{r$FxApN>KN*uiBZnLE%XIRin)@eDaR=(8HPI31y;y^W;7J$F&)>OOrz_0wx<gF'
    '8XUzJgmH@6x@=&T;>tsV#>3TRg!J*E;O+%1JNpv+HdMh`6mY%oo;U4FKQ0yRJGZaY63{H!34Yr(-@9niS)IdZAUTR_NG7W?h)I3&'
    'J5bdU*b_(gO%WJ1KPqYnmz9;gj_Agjjgm@?Sh$oo{v1~XW+54SDY?V63j2`2M4&a!C+s8cJ`d#MrE*L7c5(YXXVzbe1b^k6>jyNC'
    'HqktEK->Vc0_VZ|f$MR7)Kue`Z8)prgur<Y%xcIAEh)9OX9H<fE;KBe*`#qaZ`{h+(u2PuLCYs~=}5o-#A+)t#_~KXnue(5h3ElW'
    'k$vE1E27hJ;HTzmZq46=PeB2C9X63IRuOs{16|Z<_2CA)dDTye^k%qq%>9<Z_^<Fr-Qc+!lWv74gY*Qw4U|wZ)ZYT0$LBJyc#GW<'
    '`HccbaENJINeYG%+_m91-1+D;BjOUkXcq{0AVi8q`6u6#Yo0Y=se$+uuZW{;<K+lDi`X<4w4l!Qz$WfWZRzI61oEnjxkhW2k2}#{'
    '+N`m?4SruiB-Ab{1wwk^;Byk^rCjxX8%PJN_<hW}i;i*x4As;#g;%%Jh9D@_Y-xr3DAF)7XK6VVRLxz=U#HkRQB6X1-$mm_|BsnU'
    'PX7bE{+eBk`p#;2*3E-MH0vIiTHQ~nVj)aUlb6b5x_2g4;ZFR%0Mzp#6iJGsWO{Uu>6*jOL+W+~mP`ThS?k6#>|8QH!mix4u*H66'
    'B4f#_Ja6qdl}>i-PPB$ip$&cvq{(S~P1zEJZ+Mp$PDkp5O>*+>!Ox$-y<hFCpb%wr`2%82`x?KALSpk_6Uh}TG!t6IaoZb_Sx}7#'
    '+zuoOUhB_*OiqW0eQMg~`HcUUWTR5ekpXR1`cn}(W5E+Ltpp=4WJlafIxjM$Xiz9ywz!f=cYyX^6)Q74<udAXHARiF;@@m!k;i0$'
    'gj#iL)DnjX%Nzb+?q0J|`w`Y}YL9^tb5=)fHEa%7J(qiIVOi=Mv{o(Ivg{qOZ%W1a=Uy`4ZJXi>KkNZpL3HblCz?02Zb;5p?34L7'
    'pXINHOwA5JTEJ=F;97PUt2eX;!S8>8bple;)$OQ;^>+yo61nC??!3y&j7R$?<sC#LGm&?aRqNS(pKP3xr{$S{v-0a{N7O#lBn^%e'
    's>d!F&ciK!ny+5=Tin;~eVf-7P|-S&l2+3^mTzrxzk^jHa_(@=G@BfnJdUZF_%enchK#?qLdaWVxa6#CG88=<Siqq+a-f%tGK*|t'
    '-<AYx2q+GbvmMSD9vp?*tEid|`@@%oxEswySVdLQ^I|d~jXP8T6k%E%glO+dq1CXxVsus{XFMDJy`CkagaXvmJ}@h#XkpEIID;@!'
    'ccFZ1{N>9ly($psgO<h8Ih?HmvzT~0E*#bGQaOXuA&k#eCk^&!kGfn;9=sD}Ac4CoFh}NU?7=Snq5~`PNwpNVftVSyR9A1_vY$br'
    '+iDzw2tn`3`iCMFKb#@?C&deTi}S6hud+dLlP1%-bV*Na5;#8BT}kO&`=`AzFvLBj46VHGB&@GA>TZ<-Cc{y4_hYPE)KW#s9~VoF'
    '4TA~6Rp@niVCP{GU5%)}!(2(lP_tBt@}buLwKetaVy1Zzx9raT5bg-rSpbE4z`lb`R?nT*bvvJS9J$P<z@D`y(=d*`*x<||T~Ct&'
    '`AmPpcPpPFA|V;ZcsK16NUEg%Cj2zQrsQVHteQ-<5y-*v>mSD)egN?L>XaiUY<nrJwJcW2q;kbQpxpjRPXxIB**u-U?C=7w?(@iA'
    't{IOE|5}iMNh7xi!b39m7T$8P*Nf`26fc38P{9*}$CB*@1}vtbtuf{PrIK-&`;6Mo@(<tE)V*f@lI<)%ti%_yO!<o}Co;Ku3GcRa'
    'A;VPcvd(B)_6s*xbR|d%0P@l=P#Aj*<0)|*_G1uDnGH*QSKPSX9EGYTpy7KO7(M6Vj(-<S-F7x=olvrq638e7n?FVvGA|u>QFAQ~'
    'X)&eEg-Wz<&P_}<O{i5@hm=vDms`R;HEc%1IWNi)&zr!zZfA>L_6Sk0MUYGZ0x~9%lJC4(vCW9-0JH9-mfRK3M(dt8i|3q=ZbS?7'
    'r_$KdD??39LW?*dTQ>gTn$ZSJ03cD=PolV$Ha<`!Ygq+e9r)TdThniC*Zvz!aN61v=Q5v&0OraO7^T-TGP}a1AStn$SY&fcfSC{&'
    'pQ<!ngg@BF1hTgssftTToX+H3f?l;~q<e*!Xf=5@)arHdYI*MusKq>NkT8QlCgVc5sbivxEh&hExNI@EsYOCCRGf%a>8|x}0#liR'
    'LTQ|#X!PD7i8^d9XE2%S;nsZ9ujqO!w5(`PFSs<h>E{i@yk$bu?pG1w&FvNNnt|}Zq{QF0V{5U6L>#E-zbiRV$w9^jK1k$;HIG8C'
    '%BU%ofy@*@YA%K(4DPS`MAyEe43Qw;Z!wa1n+wAVuhM{EL~Ky;{>ZX2p{S4`TK7x!3rpkT7ne``z0?>jOB68VuCj6W`v`As(Je?|'
    'Ja@F3Om*&RFN{RjKW98?yl<(|XSa~$+DH(=1rTO>+Rb#%o=wW8gUQ&GT(f#cdO0oF-`7%Fzd$P}|Hyq+NvF4y{JH2$F*(p<rzKKf'
    'Z_Rsc)%&I6KqO*Kt}T8SV-At~n&jeObFVW*XzI7|2w-Skzwp1Yt!Ya<1r{FIEU0>21lGP+zx*N<S%^#}Jh>kezY0bnsKu|mO9M;1'
    'W^Kmn4L-2@r0TDw<hFz`JwXlsbb00hhJZSq&u3oZx9w$3T|A%<J$9zAl$L^7$TtQ$uUn8FkiI#me?ZHv`1RPRERuK76(tNF7@AQZ'
    '3R@t94_^H_CTi%dqc9GwFDr)IG)tzn=3Mrq(G%h!{1dbGxO-oQt5rcW=@hYp>^OmGsrZrxF?RFpuK;|lWm{;%xT7_Rc&b&&%!I2S'
    'zJLoNxf&`}N|9B)jPk7kaI?qLd#XXUB``R&G)R#QNr(TVMlsg({B0M74Lb+$+<TZMN+y{kMy%>OslA}gLCz^3&4Uk64hJyo6^y}G'
    '26edpM4Q3hR9d8So~zY-T%kD8L@hDm2_Bv^x0gI3LE;@!{nlLIMy=*FjBI{Tbq}qaT85YU<Hxz^8a1Qv2a~&d2y|c1<C}tHf)Gaf'
    'Y7CzYk@B$XCQ9eyh-JT1L3w}@jlf<C&fg7ADZBy4Uu(G{dsLCubGufZlnN5_M~y=Rv#CH2Zf;Rg$nT&jZI#vCa#&GK$%yzga$ZR|'
    'NQe{rM1Ec}JK>rw6u`UkG>ExX)IFvP`JN1ZT%IHhKt)wdEL3bG7VM<3Na{0pg(DOW@e4(`$*d^uvKKM`%ZAcjLr6o+BNw&Sd)x<w'
    'A+hEjB|iurU;r20kY8XpWLcfywK=3oBxCSYhTpNVz7WLXiNVG0Vhq1p#dA$5+cZz4N+S_$u{6lzln;I9)wV;O^~2M#Twi*wiTj_9'
    'n;7Lc6B$2&l8XS>X|CAUd9Z@GK8f}4-dGP8$L~#`f+pyu+OJEDiA5NkYB)}IQ~)Cca?GE*@R-4O#~}bd@sv9Q$$O!QQ(T#hOc5+D'
    'l+?J?5hq@?u@e6bSfZ5@Tz|NV&Zd9gyk;5``};>H5y8sCiL3aXOkzId^RyH$@_Q{6m)7MOy0ec=HgY=vUf=X8tYONTM1AbZKRsMV'
    'j<-zYue>1*ZeF2P<bFO58_Enn&58$Hdg9NgI~K4AiI*0xp)(w4Um$KfU$rV)Bb^)ixuFPOmiQeS{hx6M=HL9=@)=uBJt+@f4&9-*'
    'C`_HyB%As^7mEfEDH%EhvlyBNrjNbnqyKYtyj82XwZ-EeISjghmPvO+uwbdJY2e#x?S&3|kqb+JQn$Jlq8_bmF7~#=DNig7KC$wa'
    'c;MFKAQ!?DJmx@vzya~K+_rsl7K{8{Mw%ZIpg3W<3}$awJ4qZ6n+6^nm40Rqmkk~zj!|_ChBt%C*&TWnI=UFoCPPw5CE|eQ7s$U0'
    'y6`fS6VJq1hprC~SzFi7|K21xWegWdURFWdW0;e0h;t0ZbWVa}UgF(gp}70%mrb&B$D8M$c(jND8zWf8ddexh?5d#3<BlWwS|M7N'
    'l|-R`1Oe6Qqcd@V$r!Wn5ptqW<szy<xrtHWw?wT&Yzb&cz<j^U3Zba;HH(+uIQowSC{Fp=gv?gL*9x!FHVHc-C2nhuElHceb9HA`'
    'u=%fcEfuoZJRE2oI!>A}ce$qNK@--%Q-Qtdh$5=49ASI;jRCO*A9yjHu<nB7ht7s8wQ)a;>!xGV>&$zt0;MbCY&OUxnljzLwmJ&x'
    '5f&$)_Qq`EL>Y(LPT3(<$6NOe!B43#N=$zb#wf_X`f6mCuuD&ln^-PZ7_mTFVkRb6_E0-b%qWj~-uC-|h5bR-TD%lezJDjFES(&W'
    '4R1aVe)s29UZ1%Tr%%##i9BA0Y=J!|d!{fsuad!T&QK!OEM0yZLAe-buNmS+l$w>u`i2oX0Ne>qTYlENw3rNUI|%xmV}harPhCPb'
    '?-OE3N6ypK@+Lde=?ky2&Dj5mtpj$_8^$rbf?<|#cSM`Xqi-UPsDu44KdFL+ORM?1u#fWUFsQ`2Snci2<Ku?MYIR~LGfrA>HkZ!1'
    '+cDna+8m&|<NZsbrUMRS<S#yfg>0Gb<K)}#oe=dszOpx4cWy16izQR1p||OKdQgr>P-)$c4|0*l<Ve46BjoDGPnu+;y@@qvj99lR'
    'WPWa#{kXxt`NaBg5Cw(^@BLRW!~p}w>XCEyiy|P-v6OG+W;(9(gxpTy>Xx|J4N{<Ztow2O?r}Et(r5(BPPS-^Eh=v_03Kv@y4@-I'
    'EpEpQJEsB(b?ODh5fP9#iHSz^7f_##2ucDPV`Xes@#r7i=(l>S{-erHkhM7&<4TH~tkMd&gR?xkoc^~rwurjjvlqTp85@0VTo0;C'
    'S*OKHqsV!;u{Wn*LfYsdPI!iQEFCrN`&0ud=Zp{P{+`8Y)!Ih#i8)GZBXAqjV3pH^Q)9K86i9RSAsXuyZ{il5r3Y9n^^HWGhVO0F'
    'yw$M%pWk<;MH_o4LOx5sJdMWa=m}|D)lwI|f(kaU6B(=kx(L}N65MYQNA---eNZVl1w~y<cW%TN!m!U2*vu2xE-S310ST7qgASUe'
    'mrnT_O9N$I%T<`cN+ZlQRfhL>$+8=2sG$!9+xUdK_qh7c6_pThh`(Yz$V_NgAA^)VB$Xa5YIp;lG*W&zfz79=zzd*5lWdP<R*m9k'
    'XjD*VXS-6RLs2m~F5Gm`SieNPlW7gZMxH`XZay|S`}i8G8dSSc;ee(?$Bga$lr5bVM<crFw^-5^(|RZ<6Exr8Upl>nZ?<PUz)exg'
    'P%sH7_M^P5x0yez3=SCv2YyR?sL-r;%xB2kTMYab_jKP|dZ=D5l`P~J$|h33*>KwNCk*nZpw>zK#Z>?ptnhRU6GWfvASD#g9PyDv'
    '+rcH9*CEg~=<u>6cAuUmF3p$Vpb}6?xQ!dlhG&`|t2?HPeDS*PffVVqy($1=XN-=xtjZ>f>bQ>t4^!?nJzcVO0lw~a3t~<bz^G91'
    'TF%XT0qs3NywIxa;)iJnmMX9n9EHpGuXO4?+G;5Sn5ybC!|vu{<vj_20r(8BLmxGjH*Rwo#t#BlgJe!{T^Z>oL;Oayd{b|0XE|-W'
    '1;lOWMv-hn7_{m9%rv}<>dg_x+QAo6!44+4jR7)X45YwqXpCqAx>=#M9sz(Jqe%S)ffBi8n+5y`_VX%R$Iv}aH*iZ!vS24#qgQVF'
    '<X^6+F-Nj~qRW$cZ_+j{1C=7tm`^`fP56VNPZuTVDT~al+r%M7^GDeWU~O!s=Xl=V5MK8qSU|^MDfzMSK~cFYU>UA3vpaYP5r!6-'
    'UKkdYri<<2KaWtP4!orl%ZXXcNbNppr>MPsX)Y_KBZB(;vA{8|Air&rZD||I4N7S#j}2vSklaAIU#fcpCdzg+RJ7({tcqba$l{-}'
    '>o7qBYXC}2!hB~Sh_53Y_ST(WJ8GR*<~k?}U$^<dI@P+8>@2P2yhWKvC9L=ag*KWt=^dkteMAwFVpJy-?k0={D6+z+JDZr$BbepR'
    'DXs6Df}o{0mxnFXupctdE<4<OFQ|_S@a~r@Gp{FbsXoVpm8EcbjlJbG3m$#fWG1;WBjofVRq+`glWV>#=l&45H{zqxGa2^h?|ziF'
    'bY1@_cK-g6{)9MmFPJEC&N(c?H)*Y^G6U(8MvI{pA=(h}e#{??c!Lot?Y8~amk^KlEVD>1lOw|TMe6J=6|eWAWJQ4*5ye}Hc$<VU'
    'A40kRh@v##-QhyikGH{1SE3CVtZgC3XHq|Eb*U;oB0(>IzSR7If`Qf*l9e<s&1GF3npKXPbbf(={wdhMfZ^ci{`fxDnT`@cgW^)#'
    'cqp@8HALKNc($<G1<k^nB>aaT6{8^jC4^lsS(+ujL8@uI=;-Qfse^GOvJr(K0At3gXbQ!iL96ZR>1)usf;+QwhucnLwd8!#Y!fhm'
    '$qErR@r=Oq`RjU}P<di)pmKNu1WKE^;v^FPOFcTPYv%d5k+C28$$y@D84vPnjIL-@g?y*D-w&Nv{Gcl*6hr|5=vQNz6N4v~X%gmh'
    'skgDX47&rmLx^JLR=|giBS@&X7#^DSUV`Qk&gA~AFJMAISK893C790}t+cvRW$8cNp+%g=1PkJHxOIOQK`}<v--C}<=@0Wl;Yt)N'
    '!fEp}UfVg0hDs`(-as)kh@r0o<nXXHNujsKQ$v6E?-5-93ZEJf4Nsc6G(-D|$?e3`tlMnFYZpWB$0=i3yE*dWLZc|-|Ev;ZSZ^mz'
    'bsrycv4e$2frcDWItKbEL`s02{C*|m?dKs}77uxs!?1umsn5*pk0Z}61SGlCTUP%wKhq`5WkPp;&Ez0zD_md}s<Vom-QnMGCGw7s'
    'phYNhok(UWf7tAP6Xa^bw~NWTo6A+KBvUnYc*Aa^LTMLodAK<Qva65@vH#jy>#yAYxi;ddC*%l7NRAAf(TFPN8G*~9vDY6o1LVJi'
    '<bp(giu8w3N9Nv4i5vxI5=@*~b`pfh%Ey6B>Ywpy(##8UV-fb9b7{Ymp8(gkGBzp1&uG1K>2hBzx5*`izudETI5_^PM1~V|9+RtE'
    '2nA=F(BY(_WHZ%Z%Vx=Q!kM}iIk&wDGCq>tQ$24%-*><t6#Eku-7p)9Wz0ZAI$)h<rmK*SPnBHJ6^lwCSr1Dk=W;--VupV>8wNNe'
    '8=@7j<%(1bX0{Ez?=Ov0TYnCpv5pOhh+ar}tokE^x`v3c-9c@b{B;r0MG<$#UjD+wiBYBcrz_P5Rv8(G6y1Yp#F!!gaJ{lp@?&D1'
    'ZePlBvZKqaSJ8-&tFg9R-l{#Wfex9Dmzqk?p_vTa!?3lhC;lp^x;5iL_01!!$UoOXj-(YBzM9&;OoI6p)TQDDT!%NBBG(z(J@-3P'
    '3i2H7s|F|Y(WScb(@KrWp1Bv{r!D@lET#P(NDOKau!pS=12FE!B{Vkb>?v3Cr&bYH^T&bS%>Wz6cu12R2kP@x7;_3II`~Z+=VPh6'
    'PvB81GBAOkZ)XnTiuu}jmij%6u2`QV>hAXC-5vC%#cq{n=q|q{{(L$?C3e4JUZ*J2Bnm$WZ#F)ob;^0OE1toRv<OVL;HC#d&>Y%s'
    'QX#ev%wT%&V+7%?j*$-DUBRXJZk?>(0WU?x4)dU#n1Q#?RoiDekq`4ssU~2J+B}_f;s(IgnLy(i%nL(yWh^P<!k+&QmeHCsh?J#y'
    '^tLd`tjY8J7QqB0g8><iV=V7dI|Bc<dVLw&*z70>gC*Ey&W}ru&f77gjm`U+*am~7pFAlBxftkw{&`KDMLc)YgMXDjJ9k5SoLOs@'
    'mJQY!HEK<w!`q_2*TXh^-)5Zq?=FS#+Z<TUjZvT5WH%fLO!^fs<{R2<!djt3joSk87Ar1;68i+E*EmASny19xgfX5S0!Z(7_+LlE'
    'pL^xELCz9;U~C=UvyoZ1kf9!&F6A93{MX~X8Rz}six1-_kt(fNIQkRxg?#I3ts5yJrvImSAe6xO7GhJjTqw-hS=m<tkH2K$cGI0`'
    'n(%0hEHDL}m`Ec67MnvoBO=Bqi(EpSHNY6mXMF9a!YONMNw{BcF}?=K?PENuyh3CIdrsl%dDv8^%!`F0>@kghkc|aFiEsSguj&<L'
    'E{^-Mj?w-rLNwPvTTnPiePpaH$SrvLLc}Ml>g`#+FMx4Ft7b&Qk+EDfh3B|LTSNab?Q|TvW`4UU5%+x(hw~rLRAsa378hz{{uNw@'
    ')w@*>;ax`dHEau@F!$)J;EP9TYx%8ADCKS`MB(iw4=85u>vz%t4e~9Y0cw>dNXX-obBnfB^DKEM8!1;N*({3o(c~6{77}L$1bO_y'
    'fAcgoXDlW{O~@t1h!jS{Z)g|%?Gl@6Ox(|_a4S;c{02;;cP4YgYs|IQed4l_G#xYGv#-i1j1lX>l^epmpK`~oBV`Cnc^c1fh_l>L'
    'r+#5QSWSK}ua;;E7gKg;@ZV;yk0;UUUl6{@VX3t%{ca3%Q*f$$0v~1EV!YDY<R=j<9FT?bWKA*tY;@acaQTK14p`jEjwll=8dB>2'
    '$?qAhM1F?39aUsBgbb;{><2}OD%i;_uOIep+c|W{OQMH$)h(8J^(5`b3KN+(vFy?`r7LPQedhZ?|6>3-TIhm$RvZSI%7M#Gua#1S'
    '4#An&HsOoebyaC>i}LpTUSYAp2M#*a$5L1tZLRUjo@rRFpC$g_>#0EYTK|qQwXg!tAgcdzJ;s32WGQoI^s#&Mu1zkPGu{KQ04P%V'
    'nq#{|K8uRwNa_tY{mi{2<kVW}0+n~vSxXX?wJ2WSgcKr}_c}++dT;|T=6$=irMTZ7N6k*f;Z{k>8hB!x|Bf(|p>av>(<`=L5E3IQ'
    '66S8^(wP7s`|UiSX&;Lz=0M*GGLQzkg4UBdMIOKUSVp~0clhGN*l8Vll+ifW(IU~lzR><VyRi{hv}~3yb1mNnXdUNu0pPqMj;(*`'
    'TG?ZJ26`(ytNRBQ<fc;L6RGfGHMlMyBAFvKcTzU8%hedL^Kr~wyt<}%!b9eE-{xQ1rYsz9VRfhyHav6G(m=p-hcUw$;{mxY2tYu#'
    'IS1a|Kj)w)b3H(0<m$uXlt&ELZ|vdt=1>Z$xc)G?xYz*EOY+-rU!G{FqYb_Dq~=Fub-o3ag`|jh+&kuU>gLU-nFTybAqcs5y{^Ab'
    'J%yRsq5`Unn~cz+`Rpp|;O2(hOLQ3ACj<Wki%MYbz#b^tI0yVir-DWOY2QGUYKFB#U{(eJ!MCA<M6DKy#i{<KNW?0pz)&kCP)NJj'
    '$81n*8!?*7gJ&4HrgW)GPoghk>N6K2wOUvr_+Hlef+Yy)K{Z-vxei3Y$t-$Fq5v5Iw1H`!1=qZ29ci^Gn!eV{K?!m-yPc$iB{xoN'
    'kZY#Udv9Fpw%4XRAJl#xeQnE04*BX!@UNXCIJhd^;(?^~3UeU|rs>$O$vzGTTO=exCeJGN?F^?C1ltBJC5g+;70WeTvvN2Z@FLpW'
    '69w<E{zXQZk(2=xCc!&fuWWC>NmYr7sr-~^Oit!vWF-rj@8LFLK9B^{UxjBRsAFi+Y08y-5={24MU!kzem6T?qvl*xy=`VvL@_=?'
    '$rsQQb~32y-;f5;qmqv}64vIs2nFgDUeuF+h}V%L)1o+vAc>dBN5eQXMyVb7&1l)a0B8rDq5e6Dx)hN#hW0XVQ9I-7Lf)eSncESg'
    'WP5YS28TXtO%$LF_b)!~g*3M`<rHe}&LKf(rCr(c`M^$6=9Fn|S^3^0bQN^jK8TMUZ>(pKSj7#)RZ?OxF8uQx8UE-#=wt35C}ppl'
    'cnj!Pc5=@+!50%=_AHMnZF!fD46YY2E!j_u8Wy=-G&(Y9N`%SsY$qK%;b_N%&U8GNJY6c+L%@@y^&R|yPXuVy(3Rjf2xh3=(|=~2'
    'iv@%yxuY5{n>98iie7=0@U1T^w(CEz_oC0lKMN7OQaX)t(k|e1!9<#OsZ&VF48dx90B0^Tex^$cpOl_|P{iCybMQR4^eCeM!TKx8'
    'K<_yHv6GiYnf};1Z6S_I<QmL!gLY@IwU1Nexp&06dyWzc-R*yLr}#)CM2f<b-7&)UHVYTov#3gYFySyS`aba=u`In&mmL&zDhJ<)'
    'Xyd5Lfe<oDuUw4GQB;G;JTawwZ13XKUWC+PMMInnos^uZ18hL2$1Enae+WX3TLr{~Dgl;n&P5t1Xvgei=pl=#Y@dAUb_9Jwi9GIe'
    ';MkE1Q&ttewenmR%bW7t4_uP1Qh@tdk|?_(SQXQgQ&zC1x%4bejNO`|6pNJQ2cVNcFQ0@Dox&)~YwXs2rHQLE+Q#xBtEocaXj07*'
    'q+(wjz%Pi4Ni3&}=q~P!oopkTejTR^ZwLh)GU)J~!xVlYs?M*Vjs{;zxh6#&c4C!;`bO9@xw%|#--LNqwy;HxMpnIru$4H4kX+gg'
    'jEGQ#|BT4;bT^_K6^BDHk@p-`yBs=W(dT_qI2x9$!t5ASVo=ksUZl#iM6g#Mk`|^tiUgzN2+B%s=gUqx$*aVhb_Vj6A6VHkybZ4n'
    '#6#QJx?hoVoYi={$m~HwYc|mD4Hy;)_GF(^PZR3B9$>pNAbeFor$g|e9~q+)Qd?gRdV#VbnSFQxdla#yK9Gb>#yb9p7H2kw<&^_?'
    'PZlk>)}EFnJ1JZo+VerzgnDN5txm|zKWyXI<?73wJZPVmo8dxYbF-DsD}&x_<TxWtNzn+q%4-K|I{^+bW}0j*)Wxngd|Z!MBc_#3'
    '7}+F*u)Xe;Q|fic&y89kRG>s>8iN+M#n-L*T#!xzqeX$aE}KZED#`se@o5}HpxjUo&Wm3*5JxAr&&~|oy_NKM!f088eaM#Jx_~eV'
    ')=2X89<KDQEg6hQr1KhM&=U9X3~11%UY?2f;6f)9iQXqzL-aO3cok)OgO(u1t^U4swhP~`Veo2|K=l917mS7ez<*;;_K+tawT`uN'
    '%by}W=2z#m&C?VOr6cBi83)d+ihhZwv&e!~|4rB*TBmy0AoWrm0Z4DQz(b0)EzevHdmqnq2L;XnM2wla8Il~ouw1V?C`=*Ms(N1G'
    'FNE@EiR^=SOyQKH(@xiUGBZbz-fip~nSGQDU-~mCvB+7JZhm>XR1?!w(WbOT0ki$fZ`zD*F>Ma}LGhPh@GCh=-yhx*K<x4?WUoza'
    'sbg$_icI*akqfu-&n`$vvDpI0cY}Itt~)9r{xTL#1Sv@<?QU?4i9;<+LHQe!61_0Y?H-LF`(d(dXKIZexUd2xJlGQ~cnI-jZh4fE'
    'Wz+ve)bWN>GeAG01lmu;!_V|UY~9FZ<-wGXnKr{ZoGq{|*Lb)4N^>n3&8K8U?IkR-8Eg^;xu}bfKJ~kKJT_EKscT{B|6<J?gpo8I'
    'Nn?T#p{^l}(a5w86UMZn;10up$UXxZS^l6hnA(^f6OdfS(nZ07nzSxwR6wAm!^S>;^{Fpa0T82Lje1Q;=jsk9$DH7JlAt%YNh7+#'
    'YQY#@g$U=K5*aYl@>P5!DmRT)d~!0v-4#;JP+H=Mq*4kYhmELAdL<~KOMG-hIhZ=8Zj7p)0uX&b>uCuUR3_OyW{EF?P&YKezuyIW'
    '6U+uY)47Ns&zzuaQ$Y?a^^}`6XF@?tt6#VIM1k^TWsZxG=oaQ*<~;s}CCGc2$(zDij~XP1ZFZ^_-(M9jHyFv#{SJmhc1$yW1+>v}'
    'cz;EWK0$diV<fn3^OqN~j<8OXCC#z_`iIg&AuwvwDzltZL+)rUfVQEgegy5e{D>OcQtw7EFMlOSrJKG;vlD#8Ha1VRf&<S#BJ+#7'
    '@7SPxwHQ8x)WMA{nUiWg%d@zGm2Crz(wc8}I}LrpPz6Ub;Ly<snhyKN74_aSq{PYvZMDa<(8-}jyzIRkuPLkT$D9=T>{x;ad!eDm'
    'wts1jQ<%d^<TEZCYOAT(c9H%C&ln{7g+W5t3!>D(@0QYs@t76A>$K;)o9yd97vF@(E9%;nBrM1{y)<NLo4|FY1+>u&S)co<@)^E8'
    '5Y|Oub@})JLK0;jeDFRP=L6Rs1k^a4OVDfrCYAwilk^rHwmHOgM!uiIpqkjruwEjh9EM6s5e{EvMTrQ!d~^9F7AAH2+m{K`z>Y}T'
    ';l5~f-3o+MbI<Trey}6X@q4mzs$uVzLUJ7IYdSd!Swb{~5~d&Q&~|WUXAI3RzZaJ5a0X40oS0|4MmKr8(rMGQwqB^){!Nz~LP`tB'
    'ZS7DK9mx%yD$%xCEE3O-2oXL;G8+icJ9A&$66V9CJhdA5%my5SCuBlj@5yHRY^e^ig4KY9eSbkl;VC^3bm~;9i-E@{fc!DZqednL'
    '^Jj6MMa~rj55Fy8bGg3M$1+3~t=lrR*F`g!8RQ+&2s#aVzD;0Wq;Gf~Cnl^-b(p@atV)p<{vvedcI#7Ac!BN=#}9A@TT;#2@k81J'
    '@#`pBs!u7M4<^Ej>NJn4Y&f;by6zCO^4D@>zeRDRltBOZ90Ft1*mXv6eo1s2M^u}$v6hWXh-PC^8Xh=Fqv%LJB_vyWQx4ek`XGMk'
    'Smx-eZTkg9kPn@Rj=e0T@;%$GY?3ZOC1L)2NXn_Zl9;*mf?0QoJzcFUhheax;E0HPE5E|d$(!zg)hYbrK?%Pk`<bQ--{P6+Z8jAf'
    'l0)b~rn9~2F*LC4PlJQNT$TsNHTec0@64mWxV@j?6p38#*Gm8bMSy~!agh9h@v<Zxbd!OE2t<LpVIo%J!E~c#TigalO&ffT<+M)f'
    '++gj$VTVIh2aA_JY@Wi;b6!a52t{bL6r1@8<lE=J*d{mUt*a3Z&z5_v)02R#%rv&SE=1$b`I<}9*-|xClnXkA9PIQKzO`a!K=*yY'
    'gNT8=Td1WY%Wc=C6qL8n(l{Av<oRTZg)oW?%-Hd!ONUj1gOB#WW6gg82S?j+?}US!v}p1mS~(iQ-_Nki^FfwkB-P77w$f-~dpzUF'
    'qdL5OC?29ze~7A^9}foi-<VU$b6!DQiY)qwMbkes!7GoRcrggS!7c1ZgAb7}gFCE67(oqW7h!u!mrtl##_%4sGf+wXhCw#kCLzSM'
    'H3K%i8nFCWXhY%?)gA}I-}aTp`><`cX3fLz8FL?)(HlV@thIrmwc<o(I26pI-0k4^KG00p0Wbq^o@E7wYAhyd)l0=1nOvq!0>tS*'
    'aZI8WfUbv=tQzn@w2-zcK)|K5FdS1GA&>pn4i|ysF7-)vV-V6Qu-}~Vd0=Yv4!yTx$yxAoGp9E;ojZcRO^mzi!<lHiUZ^f`6OUWw'
    'q_I5~r!_9Xy)nW0QJn+V29nLU;f-`UM#JRZd2DOqZy^h<Y1C)y`?Y0$q2Bq!2(OBq@oZ%O=qgJTG6cS|IEH#j+!qKy31~ia<NHTc'
    '8G0`*K1~`jy9x#p(u}OUp4de2;5=$^`?u~PzW6u_Vlly9PcA{svGfwOMO=a<G)Fc|4YG)6hl2XehBt|};u|GQu7mCEk&uu`bT42l'
    'EUAW)|6S$Uo=YjI>cx6}meAzW?J@`^V0jBnB7im15eoqR`;88`pGO^)<nNIu+FB1sBcLn`NjZcDyvUljf~s8zsaRZegy6qep~d(6'
    'YR<!+$gKKrtaxXfW&e?y%rI%Mez@ObdpQig0J(brZYpQ?HpG>2-lTsc+$gjU8S8>GIuEg-Nn{oAHuNHY@!vBf`kM<3*ER<u`KFX5'
    'Ee^fwyWO*2yn%?G`<3Ll$rn?D{1#EECe9km1d+6q$39wU_*P~*o0G2Fd1c^T{B54pdUX#T0%n6}g0uq?;{-6H7S(+O$xSXaP*(B)'
    '8>M%-^||>p%GDRJD+LT-L6@anXqg16?7559UH|IXk!JfE*eWR#W3N1h=;+7X*QRcA0a#iVkPp0=&PDF$!Q$#10|oRdQyI38s)PwU'
    '48p0f5ufgx-r6bL_a_xUD{Peor-CZ`-iT|g4m2lW-9-DZwXl5%rZ`XPBjNzoGnjLNhWYB&r}eh#Q6d8Xj@WaEeDY(+h4pJlnO*iF'
    'qdPQFNf$WZuKwetSQ3+jlYOHOt^d^aF+Wh$4J1*Xo3@JPe>f{X*e7iK-DHh^zM(QU)ijA!Dg+!XVJesS0>i^k4@T16r(5k>Wj#vh'
    'i?7;9Z&}vzsAvc_#w1Q>3Vj_k4+F^hFKO8C-Gxw&@q0Ncb%K=?aKdv~bXGZH?|R6^IZHP2dIo*rcT9FT4~A0boVqKNC$Llcjjo4O'
    '+W`%K+j^f_6gvB3_$kh&)|%v84w(b1(8et%p0M+o8@qTDX97%5jF;4Ap+m0sc@?Itq}0`saQP!QL81o&cyX<?yi{MMZqL$|&lcK7'
    'n75af2o@)GZwI%ijJJ0joubz==A3RttL_8R><>j{Y9X674=Le(14n?2ui)<jcC2C^M@;F|F|dIlZ|=2_el{38Bw6cp-{wAq0+EEZ'
    '8Nvx!>J|pcDdhR>^7vmv4Di6Jem_9^%F+?yznIXf5YRA*T$W*;X4WHbS~Do8Zn{eySGsm>9HIfvOdACPB@B!36I}ci(s8IX9=0#_'
    ')Ek8RgsRv#!M|Lqp+6W+<=EeD`kuD^@>XD^bJP4yFDRt!#=`^sZ`B}pV^?Sg0>*|^k593;n1!^)QZ%%>s3twTY?Np8q64*8qA?Wq'
    'q7-TZ0s4TO%d53NGoXAIhS`qXsbXvY3FSzB?B$1I#BFZj!`hNz1ch-@%dx|xtJcwCFnNx=P20!!1V-E|VFy$Sjtw;K?mejyKQ=WB'
    '^j`HDm+Y~rp`N;hSW^qdt1lI5F~+56pN4w~^o4CILAATrf}R^dg4na?|FpmhGt0gQD!_Sv-hTmYc*s+BFTYUYxBu#O1DF38borD*'
    'xLD;NgRDq<zG};|l`PU%D}1}Om-%eS$oHNm##bm<OI`zd!)Xshu?8L{-;MzUAG|<WnzYWOT>Cw%;C0)t80YHA;OA!mF<c1N%1F53'
    'R#g_+eXtZ(4IcS>DhH*e^S6-QPu@7S*7%c+gsgjur_igqa1qo_b?3B)&?qc9cnEcy*BGtD-a+XE_tvVbZh7WaJyfsJ!KEY4=lJ?-'
    'F)R?wV9uo3zh3)Gcn={X-Vn_GzckfQ;W`Wrf!8$gz6i}8?evrdy^+{#IW6+;Hxt07>jyfCDV@t|pripErY?8+bNxW>qbU#GFUD17'
    'oo!3CgV5;@0He~5caEgHj%7$yJGcCSDy$lqHE=^+h$Oqu)oLcM(!kA0Sr6idxIGhs2MKj3kU&CKyx*;B5pK#d=WW8yWYl{e@9b~S'
    'FA{vzWaZspM<aot?NMop+M9{f#cDhf0>0_Ye3jIN0%2yzw4gQeTnr0>;CGV$L209mOo;kFLd<8tS>vv(XX3p9^+~l_(D?@$r_U2s'
    'CN8pZ%RxCMP_|xw$xdhH-bt^D$6nxM%UE5R4mN0@O57217;p|q0=u615biAytKiJDcLAp;;}*fUuXeO3eTDVFe4H{$N#NaN$p(lL'
    'G;K^HfuGa|nfDcG*gHC|X&-sr*d~GNh^N%Ru7)<2pn=Kt-&=qAl1*KbXBrgr&zn)+_~mE^f)yAebk+<ovI50_WGy8PRzf|{|EyNH'
    'Uqi|4?;+2!<1{aQlw>btRk8)@#h*HsdLmOu0?ar{Jj?oNIIK}KrQ$SrF88OYKh@!A_+Bx*L8W4aw&Z;l*B0a%0oX^xCqrcL@FoP('
    'y>@6>oLjQ#B4NbfhFNNhNzlFc7Y8MRks#^+SQ>NU`2OW%o&b~<&d;K$<Xj8gc~f56LUFv$(~PO*7%bsKn`MN&lwEW>gb8WtO^Ae%'
    'aV`({3~P^m?q|?Tt>&OO{u?CHFI~e$)2Dq=9YO<cD&RPVi0;h~p1Q?>>g2<=0?_>mn_mGqfguS3Ww1RD+`kF6C9Ayz`|W0c-7!Tf'
    'a3$!RU4ev=U^r66Ujop{27CZ63sP0q+<CFDBSrtWeYa?UzwahoTjP#|PgJcUiEO8Or&LyH0#gtVMI=j$)tDufH3ik^_2})?s>_(U'
    'pSf}Ja(9@9_2yxCyBZ@bI`IOBR=Dir^fPHSO_{JX8jThkSDyxz`{38~M^$O^P>`BYS4E%K@wl!{;r^>%#P|>6cyy6}=K2Sm0PFFe'
    'm9L+|2cdipP(?f^sw+!ESQ)4XCkw%*bC=b;)o-r~!GoB`;W0`;tHJakds0TJeP4=gYp0#E8qmfBu(dc(IlNRCGl=}z)qRQLrjMCn'
    '(+(1w%m56XXnv9E=W~|<$q@WupBy^w7ZHg=Kq*$DbowA3mCF8tb?rN#>GDA((4x-C(JWeXixnT1Zn3?H_uTP2%9EJprJ5(m)W<bH'
    'pHg;$PH6{9sEkKYc0VclNU@=Z*xj&X6`I)JyX29xUr_#cP1O&u3mbCv#A!FPhta3Xryz9L74JMAZ3Fpaf*aevxZOZR8<_YcHgg#z'
    'JWX06oubjk##{7MRFKl0R9&j&uV-#+3|A^&bW9w(V5QSl8u2Idxj4X8H}G)ww{hUaiZ8|;J00S;Vs2=(v+^0@GJ#=G6cr%Zo!17O'
    'qLPknK@pxmX0e;@Fuz{Hlhl2!iPhENqY+w^){d=_1E+7M1!z=b<61}Wvdr&xk07uwDfe5OiLlhYSxKl;>??l>7gtz7w%41h^q}ze'
    'X{q@g^VKaaO^QYoR$<1#cXtOqRF54QpDisVS{$J=<DV(+o1=Pd(1N_BZsBNacL66f%x=6huj*N;?wpBF|IOKl<&_SJWRs9AP7!lm'
    ')xKD|7&R^)enhecPb8yXz5Q|`RX!k|N?8M+$m;)@TM4f4I?;F~L?01;Sedhf5GZp15Dx(Z$*3oU#wR-mHEbE&&KSG$*wx6a^$Ig?'
    'LFCFB+6l}Sc+?tU`a6&q99v9P44iF<g-*&drJI*;>(Z>ztL1aZzV6=u&Yrh@LL@)W3LA|EYl2sht&CQl?Txp@*5JJhjui&O&@sv+'
    '?nj+K0JC~Q%IXP|H{#yDjEdD_OTQy%PW`SW>1Qb(^-=#NzqEM#u)~0?+Ct1l*5V2FdPum!p1`@lAG+7#{~kX;zupd8`6SUmQJGIu'
    'TvGglaZc>E<vop;c@ae~1ep<PU_b1v0xRUTjNof3q9=A6k=gnx__b+ek)eA+3XaBNaR?s;&u<gOicmYAl&AFfn8CfxzIs306hs%)'
    '>EV>MOwqBC=PaE#4y~KGF0l6-xyZY2qyl|4H3$X$#L0?8hIKSo0XM+&H^NvAHCH|61jPert6L`bScpN-7mR<YsY!2iFEEZQ8oO%@'
    'AmgSNI3l?eY>&W2a&GDV*<QFXM#q(QocGKV{PV~=;lw1UX@aT;MKgG6GD$3?syFaIf`7TrNL{(9F%Wt`tQQo@?4*6L1r7^kYbO$f'
    'PmHCf1kE!Bls5@sL#Mn*(oF7SvXNBgL92j`f~qC(asnBbbTn{qMA}?%{+^{q@i5RCBW4==95|}!0rGTGZrSUGixOoMF(2&DqX#Pi'
    'xhlwHw#~&k=j^-25j5J`P{jYX)XSu<C$Qu=lVnB!)y0wf?^|^Fa<59kbhllQ#c0ZMX>>CPQyOH+6??L@58nb>k)i9YJy5wKI|#lS'
    'zxNZ<JqMmo2YPq#kA2|#!5zq4_}^go#?Q&3-Ir*5ILMxyBTQ8Xz8<wm0Z5m!W5ylM(Z%zGMQ^_5O<x$VWME2xZSKq|?BMc+K&w1u'
    '_VFYt$oWOdYau!%ifqN_Hkf9`9|Z~RjSjZJ1GA!D9Z)eDSy|Y58ddswujnPwil-7udW&7cJpR&2efTh8;)|esHIF&myHfr9{j<Fh'
    '8>avmxdOqTpF|p2nSkmtc|}0Nk46Uh52l+smE7chTSUvKcM4!O^?W_*y$SkGKrSiT9kjVrooHgS9o=dnZ7?YdMC}~Qo~%IrqUs9>'
    'r9BL2qF!+McN*WLKrM#o1YDjUc;+FPLhPFHpe|D`SLF{M(w4L7M5chrY=pY5AvOBxdG2qxwRqHjy5bu<o63dEyyXLyZIm?MKg4GW'
    '%<CMSN;9vJ*Py-86CH4@Y-ca;qvh?F5n3JF@yxwUv+wLUOTM%60vt~UIS^CeE6v<k?Gf9e=OM)OzT0-Vl!^kPOh$xv&n~i4a}rY{'
    'Wm<6;5VmmN^P49w+E*2VZclJIRH!=I#25&>@Hgh5xYrxBUmLfKA;6$F#5ivS<DNIk(KqW7#q_D@#w@NBELN94qfGdd;H`JbGol%Q'
    'JHS2CqIcqN%sb=a$<nQ0nARB$-39t=Rx?(MZvxL8k^tgi;hP>v0DX9`5L~m7(W6fPN!Xc@<sA3{94@nm!FV0}W~Bp)3Q2tf8goJ<'
    'VV>@-sj<3q#-9yH6Ai3xB6LY|SJ&PEj8D%f<imE*)xS)1>iT~g9t+0&tQKz3Kkc3ip({!+;n}cDRORSRP=^Wv6fg++%Sh4Im5J?@'
    '(wjA<4ww&Qvlyo^x;@~S4ac~JpGw>kCwZ$f%Tw8<#=IGB#3g-Cjn8J)eb}THlI?H-7z2KIM9k}Q7@_h~&)$r*bgYBUQLu)C?_o@s'
    '?@hLOg??iWcUG+Enkwaks4{FmS85-=(}FivKOTqt_ZUTOE}P~7*84uI-)rY4W}^=#`$eaaK8|G=pqf%gJ8Wd*u*vdo4hXn^f6Ww_'
    'l2oM&OO!(iChuI!fKH+br*Je>aO^t^O_FQwz^A5<jiR-1W?f=Yu-Knjh7%mvZghQMX5Y(#+Jgrj8d%U-CbTae#>lKXAv#SE9HRnB'
    'M^ckrWl8*Z-hO)tP4tA&jP%`81PDws$WXkaoUnj%Lw;CL{l?`=%5cz2gLXJsF{nZq4U7efkFc|doQ7NY<X+2)9l9J2C^j?Xq}Goi'
    '{gaB~<`Y(=Y%LSN#YFtd12ikPTUynJLZ~d!{k{CWOwBFLyqz{$5{nXP{>ZHYy85!{;dwayE|3p~cRb0xEtubuNsukY_b%P6|Nd#Q'
    '06IwEki9HP@B?(AzT4z&UDjs&o{12$+AfB$6bQtzhC<F-Dg2~L$W8<f4(CM6$IG^NL1H%fiFTPXRml9BHQh3e>Utt<HCnJ8P);})'
    '-62iJZDxHJkx<Jd1f_TpGP0y?r|C>BGb&PuBz3t5Fov*%$HxdZ!pu`+>%KM+B!s;`2GRB8Odd`+12JNKPT1wsnHJAB%>uD>QkHQ5'
    'm%wk;abUhChCRa|>?*Jih_y7nbAHXu`bYSwbudSWd_(prR7Of}AX)h<!RBEey_f8yb?U=z)pogKZD=J~nPeDblT+tNWawVMk^lez'
    '_lN0;xhM^(00FCl1dxCQVU;jKvBYQl0ssI200dcD'
)

class SM3:
    def __init__(self, data=b""):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self._data = bytearray(data)

    def update(self, data):
        self._data.extend(data)

    def digest(self):
        # Chaquopy/FongMi 环境未必带 cryptography；保留纯 Python SM3 回退。
        if hashes is not None and hasattr(hashes, "SM3"):
            digest = hashes.Hash(hashes.SM3())
            digest.update(bytes(self._data))
            return digest.finalize()
        data = bytes(self._data)
        bit_len = len(data) * 8
        data += b"\x80"
        data += b"\x00" * ((56 - len(data) % 64) % 64)
        data += bit_len.to_bytes(8, "big")
        iv = [0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
              0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E]
        def rol32(v, n):
            return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF
        for off in range(0, len(data), 64):
            block = data[off:off + 64]
            w = [int.from_bytes(block[i:i + 4], "big") for i in range(0, 64, 4)]
            for j in range(16, 68):
                x = w[j - 16] ^ w[j - 9] ^ rol32(w[j - 3], 15)
                w.append((x ^ rol32(x, 15) ^ rol32(x, 23) ^ rol32(w[j - 13], 7) ^ w[j - 6]) & 0xFFFFFFFF)
            w1 = [w[j] ^ w[j + 4] for j in range(64)]
            a, b, c, d, e, f, g, h = iv
            for j in range(64):
                tj = 0x79CC4519 if j < 16 else 0x7A879D8A
                ss1 = rol32((rol32(a, 12) + e + rol32(tj, j % 32)) & 0xFFFFFFFF, 7)
                ss2 = ss1 ^ rol32(a, 12)
                ff = a ^ b ^ c if j < 16 else (a & b) | (a & c) | (b & c)
                gg = e ^ f ^ g if j < 16 else (e & f) | ((~e) & g)
                tt1 = (ff + d + ss2 + w1[j]) & 0xFFFFFFFF
                tt2 = (gg + h + ss1 + w[j]) & 0xFFFFFFFF
                d, c, b, a = c, rol32(b, 9), a, tt1
                h, g, f, e = g, rol32(f, 19), e, (tt2 ^ rol32(tt2, 9) ^ rol32(tt2, 17)) & 0xFFFFFFFF
            iv = [(x ^ y) & 0xFFFFFFFF for x, y in zip(iv, (a, b, c, d, e, f, g, h))]
        return b"".join(x.to_bytes(4, "big") for x in iv)

xtime = lambda a: (((a << 1) ^ 0x1B) & 0xFF) if (a & 0x80) else (a << 1)

def rol(num, shift):
    shift %= 32
    # Perform the left rotation
    return ((num << shift) | (num >> (32 - shift))) & 0xFFFFFFFF

def rl8(x: int, k: int) -> int:
    n = 8
    s = k & (n - 1)
    return ((x << s) | (x >> (n - s))) & 0xff

def ror32(value, count):
    count %= 32
    low = value << (32 - count)
    value >>= count
    value |= low
    value &= 0xFFFFFFFF
    return value

def ror(value, count):
    count %= 64
    low = value << (64 - count)
    value >>= count
    value |= low
    value &= 0xFFFFFFFFFFFFFFFF
    return value

def get_key_hash(key, rand):
    to_hash = bytearray(68)
    to_hash[:32] = key
    to_hash[32:36] = rand.to_bytes(4, byteorder='little')
    to_hash[36:] = key

    d1 = (rand >> 16) & 0x000000ff
    d2 = (d1 << 11) | (rand >> 24)
    d2 ^= (d1 >> 5) ^ d1
    d2 = ~d2 & 0xffffffff

    return SM3(to_hash).digest(), d2.to_bytes(4, "little")

def split_blocks(message, block_size=16, require_padding=True):
    assert len(message) % block_size == 0 or not require_padding
    return [message[i:i + 16] for i in range(0, len(message), block_size)]

def add_round_key(s, k):
    for i in range(4):
        for j in range(4):
            s[i][j] ^= k[i][j]

def add_round_key_con(s, k, con):
    for i in range(4):
        for j in range(4):
            s[i][j] ^= k[i][con[j]]

def bytes2matrix(text):
    """ Converts a 16-byte array into a 4x4 matrix.  """
    return [list(text[i:i + 4]) for i in range(0, len(text), 4)]

def xor_bytes(a, b):
    """ Returns a new byte array with the elements xor'ed. """
    return bytearray(i ^ j for i, j in zip(a, b))

def matrix2bytes(matrix):
    """ Converts a 4x4 matrix into a 16-byte array.  """
    return bytearray(sum(matrix, []))

def mix_single_column(a, i):
    t = a[0][i] ^ a[1][i] ^ a[2][i] ^ a[3][i]
    u = a[0][i]
    a[0][i] ^= t ^ xtime(a[0][i] ^ a[1][i])
    a[1][i] ^= t ^ xtime(a[1][i] ^ a[2][i])
    a[2][i] ^= t ^ xtime(a[2][i] ^ a[3][i])
    a[3][i] ^= t ^ xtime(a[3][i] ^ u)

def mix_columns(s):
    for i in range(4):
        mix_single_column(s, i)

def inv_mix_columns(s):
    for i in range(0, 4):
        inv_mix_single_column(s, i)

def inv_mix_single_column(a, i):
    u = xtime(xtime(a[0][i] ^ a[2][i]))
    v = xtime(xtime(a[1][i] ^ a[3][i]))
    a[0][i] ^= u
    a[1][i] ^= v
    a[2][i] ^= u
    a[3][i] ^= v

    mix_single_column(a, i)

s_box = b''.join([
    b'\xFA\x7D\x08\x6B\x9C\x59\xB3\x4B\x04\x5F\x39\xD0\x38\x4A\x91\x99',
    b'\x00\x67\xA6\x20\x9F\xF5\x4D\x82\x73\x26\xEE\xDF\x18\x66\x83\x33',
    b'\x80\x03\x19\xFB\xD9\xFE\xAE\xAA\xA9\xB0\x52\xC6\x0B\xF3\x79\x25',
    b'\x4E\x78\xB4\x36\xAC\x5D\x1A\x27\x9E\x88\xDB\xBD\x3C\x63\xEC\x49',
    b'\x15\xC1\x30\x1F\xDC\xB8\x56\xD4\x6C\xCD\xCA\x09\x43\xC8\x35\xA3',
    b'\xEF\x1E\xF4\x96\xD2\xFC\x0E\x72\x7B\x94\x84\xD1\xEA\x45\x5A\x62',
    b'\x02\x3F\xD3\x12\x81\x34\x2B\xDD\x7E\xE6\x28\xF2\xA5\x46\x13\x01',
    b'\x3B\x21\xF6\x61\x37\x29\x2A\x0D\xED\x8C\xAF\xBF\x9D\x5C\xBB\x24',
    b'\x76\x0F\x75\xE4\x53\x89\xE1\x98\x8D\xB1\x9A\x65\x70\x4F\x54\x4C',
    b'\x58\xAB\x6E\x6F\x8B\x23\xC4\x07\x11\x0C\xBA\xCF\xA0\xA4\x8E\xD8',
    b'\x05\x3D\x14\xB2\xDA\x74\xC3\xD7\xE7\xBE\xD6\x7F\xDE\x48\x16\x3E',
    b'\x85\x90\xA1\x55\xB7\x77\x42\x22\xC9\x86\x50\x2E\x17\xF9\x64\x31',
    b'\x2C\x9B\xF1\x6D\x1C\x44\x68\xE3\xE9\xA8\x93\x97\xCB\x32\x57\xEB',
    b'\xE5\x71\x6A\xAD\xC0\xCC\xC7\xC5\xFD\x60\x1D\xA2\x2D\x47\xA7\xE2',
    b'\x51\x69\x5E\x7A\xCE\x0A\x41\xB6\x95\x8F\xF7\xB9\x87\xE0\x3A\x06',
    b'\x10\x8A\xB5\xF8\x5B\xD5\xF0\xBC\x92\xFF\x7C\x2F\xC2\xE8\x1B\x40',
    b'\xEC\x1B\xDA\xBD\xBA\x98\x91\x0C\xB2\x2B\x83\x41\x34\x67\xFB\x0A',
    b'\xD8\x76\xB5\x46\x05\x59\x61\x23\x75\x90\x87\x2A\xE3\x50\x15\x4C',
    b'\xAC\xB1\x79\xEB\xAE\xE5\x95\x47\x04\x68\xF0\x86\x3D\x51\x8B\x0F',
    b'\xCA\x8E\xE4\xB9\x4E\xF2\x12\x82\xBC\x0E\xD5\xF7\xEF\x28\x25\xCF',
    b'\x5B\x5D\xE9\x6A\x55\x02\xE1\x33\xBE\x93\xE7\xF5\xAD\x9D\x3E\x39',
    b'\x24\xA8\xE2\xFA\x17\x57\xD0\x7A\x0D\x08\x30\xD6\xB8\xA3\x8D\xFD',
    b'\x07\x9A\xC4\x1E\x6E\x22\x64\x97\xD2\x1D\xB0\xBF\x45\x66\x3F\x6C',
    b'\xDD\xDB\x27\x80\xA7\x11\xDC\xA6\xC5\x52\xF8\xC0\xB6\xC8\x5C\x00',
    b'\x73\x60\x7B\xA0\x19\x13\xAA\xC9\x35\x48\x4B\xD3\xA4\xCD\x9F\x99',
    b'\xF3\x10\x44\x40\x54\x7E\x29\xF4\x06\x1F\xA2\xAB\xA1\x2F\x3C\xF6',
    b'\xAF\x85\x62\x36\x21\x7F\x5E\xDF\x20\x1A\xB3\xB4\xE6\xFF\x72\x84',
    b'\x8F\x65\x26\x94\x5A\x77\xEA\x43\x78\xC7\x4A\xCC\x2C\x14\x6B\xC6',
    b'\xE8\x74\x53\xFC\xD4\x1C\xCE\x31\x70\x03\x18\x8C\x96\x38\x32\x89',
    b'\xF1\x3A\x5F\xD7\xF9\xA9\x69\xB7\x63\x37\x58\xC2\x3B\xC3\x71\xCB',
    b'\x9E\x92\x01\x8A\x0B\x4D\x88\x9B\xBB\x4F\x6D\x6F\xE0\xFE\xA5\x49',
    b'\xDE\x56\x16\x09\xED\x9C\xC1\x2D\xEE\x81\x7D\xD9\x7C\xD1\x2E\x42',
    b'\x5B\x4D\xC1\xA6\x5D\xEA\x44\xFD\x45\x4E\x1B\xA1\x3F\xD1\x89\xE1',
    b'\x7D\x2F\xAA\xDB\xAB\xAD\x59\xCB\xB1\xCE\x9A\x28\xC9\xE0\xF6\x70',
    b'\x39\x4A\xD7\xFF\x30\xF5\xDD\xBC\x57\x3B\x11\x8D\xB2\xEE\x00\xB6',
    b'\xE6\x1A\x5A\x7C\xF9\xDE\xC4\xCD\x2E\x80\xBB\xB9\x4C\xA5\x9F\x84',
    b'\x08\xC6\x6F\x42\x6C\xF0\x27\xE7\x8B\x3A\x9C\x51\xFB\x67\x21\x75',
    b'\x41\x31\xA7\xCA\x20\x43\x2A\xB7\xBF\xD9\x7A\xF2\xB5\xF8\x8C\x2C',
    b'\x23\x83\x4F\x8F\x60\xA0\x04\x13\x37\x14\xE3\x01\xC5\x63\x66\x5C',
    b'\x74\x81\xDF\x58\xBD\x68\x90\x3D\xD2\xB3\x34\xF4\x19\x93\x32\x29',
    b'\xD6\x49\xAE\x0D\x4B\xD8\x07\x9E\xAC\x1E\x2D\x0B\x40\xB8\x72\xBA',
    b'\x76\x10\x71\xA8\xE4\x56\x1D\x48\xFE\xE5\xC2\x47\x91\xDA\x87\x26',
    b'\x9D\x1F\x88\x6B\xC0\x98\xBE\x25\x09\x97\x33\xA3\x85\x16\x5E\x7F',
    b'\xDC\x6E\x54\xE9\xF7\xA9\xC8\xE8\xC3\x77\xD0\x82\x2B\xEC\x02\x62',
    b'\x8A\x92\x0E\x3E\xB0\x0F\x05\xF3\xF1\x96\x78\x38\x86\x36\x18\x3C',
    b'\x24\xCF\x0A\xB4\x53\xCC\x61\x65\xA4\xC7\x94\xD5\x15\x7E\x6D\xEF',
    b'\x79\x22\x35\x12\x6A\x8E\x52\x06\x55\x7B\x46\x64\x50\x95\xE2\x0C',
    b'\xED\xD3\x17\x03\xA2\x9B\x99\xEB\x1C\xFC\xAF\xD4\x73\x69\xFA\x5F',
    b'\xF7\x2C\x1E\xBF\xC8\xE1\xF3\x9F\x76\x80\x71\x48\xAA\x94\xAD\x64',
    b'\xFB\x89\xC6\x60\xC3\x32\xB3\x4D\xD2\xE0\x44\xDD\x5F\xA8\xB1\xC7',
    b'\x68\x23\x34\xC9\x6D\x12\x7F\xB7\xEB\x15\xBE\xA9\xD1\x78\x93\xA0',
    b'\x0C\x92\xA4\xD7\x47\xE3\x8A\xC2\x70\xAB\x26\x41\x9A\x79\xA7\xD8',
    b'\x14\x85\x8F\xC0\x6F\x56\xD0\x8C\x11\xB9\x2E\x3C\xE2\x9D\xCF\x0E',
    b'\xDE\x03\x5D\x46\x3E\xCD\x38\x43\x0F\x33\x5A\xD9\x1A\x65\x6C\x22',
    b'\x3B\xFC\x30\xA6\x88\xEA\x37\xA2\xB4\x8D\x8E\x51\x9C\xD6\x40\xEE',
    b'\xF9\xF8\x84\xF4\xAE\x97\xE9\xCA\x0A\x45\x67\x57\x04\x2F\x83\x5C',
    b'\xD5\xC5\xC4\x82\xB6\xA3\x91\x98\x1F\x4A\xAC\x96\x81\x6E\xCB\x1B',
    b'\x09\x08\xAF\x18\x95\x49\x7D\x54\xED\xFA\x16\x31\x3A\xDA\xB8\x66',
    b'\xF5\xA5\xF1\xFE\x10\x01\x06\x74\xCC\x63\xDF\x7C\x28\x25\xF6\xCE',
    b'\xB2\x4F\x8B\xE5\xBC\x87\x69\xBB\x86\x21\x07\x00\x36\xE7\x0B\x50',
    b'\x59\x9B\x1C\xE8\x62\x58\x19\x61\xF2\xBD\x27\x5E\xBA\x1D\xE6\x99',
    b'\x42\x3D\x0D\x2A\xB5\xDC\x5B\x29\xF0\x2D\x4C\x53\x7B\x6A\x73\x4E',
    b'\x3F\x75\xFF\x4B\xA1\x35\x17\x55\x72\x39\x20\xD3\xB0\xFD\xEF\x02',
    b'\xEC\x77\x7E\xE4\x2B\xDB\x90\xC1\x05\x9E\x7A\xD4\x52\x6B\x24\x13'])

inv_s_box = bytearray(1024)

class AES_V3():
    r_con = [[1, 0, 2, 3], [1, 3, 0, 2], [0, 1, 3, 2], [1, 0, 2, 3]]
    r_con2 = [[1, 0, 2, 3], [2, 0, 3, 1], [0, 1, 3, 2], [1, 0, 2, 3]]
    r_orders = [[0, 9, 14, 11, 4, 13, 2, 7, 8, 1, 6, 15, 12, 5, 10, 3],
                [0, 9, 14, 15, 4, 13, 2, 7, 8, 1, 6, 3, 12, 5, 10, 11],
                [0, 9, 14, 7, 4, 13, 2, 11, 8, 1, 6, 3, 12, 5, 10, 15],
                [0, 9, 14, 11, 4, 13, 2, 7, 8, 1, 6, 15, 12, 5, 10, 3]]

    def __init__(self, aes_key, khronos):
        self.word_size = khronos & 3  # khronos - (khronos & -4)
        self.aes_key = aes_key

        self.s_box = s_box[self.word_size << 8:]
        self.inv_s_box = inv_s_box[self.word_size << 8:]

        self.master_key = self._expand_key()
        self._key_matrices = bytes2matrix(self.master_key)
        self.con = self.r_con[self.word_size]
        self.con2 = self.r_con2[self.word_size]

        self.order = self.r_orders[self.word_size]

    def _expand_key(self):
        init_values = [0xca025ddc, 0x823dc546, 0xc9420583, 0xc298225f]
        init_value = init_values[self.word_size]
        mk = bytearray(init_value.to_bytes(4, "little"))
        mk = mk * 4

        mk = xor_bytes(mk, self.aes_key)
        mk += bytearray(32)

        rounds = 8

        for i in range(4, 12):
            idx = 4 * (i - 1)
            k0, k1, k2, k3 = mk[idx], mk[idx + 1], mk[idx + 2], mk[idx + 3]

            if i & 3 == 0:
                k00 = (init_value >> (rounds & 24)) ^ self.s_box[k1]
                k1 = self.s_box[k2]
                k2 = self.s_box[k3]
                k3 = self.s_box[k0]
                k0 = k00 & 0xff
            rounds += 2

            mk[idx + 4] = k0 ^ mk[idx - 12]
            mk[idx + 5] = k1 ^ mk[idx - 11]
            mk[idx + 6] = k2 ^ mk[idx - 10]
            mk[idx + 7] = k3 ^ mk[idx - 9]
        return mk

    @staticmethod
    def sum_data(data):
        key = bytearray(32)
        for i in range(31):
            idx = i * 8
            n0 = (data[idx] >> 4) & 2
            n1 = n0 | data[idx + 1] & 64
            n2 = n1 | (data[idx + 2] >> 2) & 1
            n3 = n2 | (data[idx + 3] << 3) & -128
            n4 = n3 | (data[idx + 4] >> 1) & 4
            n5 = n4 | (data[idx + 5] << 3) & 16
            n6 = n5 | (data[idx + 6] << 5) & 32
            n7 = n6 | (data[idx + 7] >> 4) & 8
            key[i] = (n7 & 0xff)

        key[31] = 1
        return key

    @staticmethod
    def mix_columns(data, key):
        data = bytearray(data)

        for i in range(31):
            kk = key[i]
            idx = i * 8
            # print(k, data[idx + 1], (data[idx + 1] & -65) | (k & 64))
            data[idx + 0] = (data[idx + 0] & -33) | ((kk << 4) & 0xff & 32)
            data[idx + 1] = (data[idx + 1] & -65) | (kk & 64)
            data[idx + 2] = (data[idx + 2] & -5) | ((kk * 4) & 4)
            data[idx + 3] = (data[idx + 3] & -17) | ((kk >> 3) & 16)
            data[idx + 4] = (data[idx + 4] & -9) | ((kk + kk) & 8)
            data[idx + 5] = (data[idx + 5] & -3) | ((kk >> 3) & 2)
            data[idx + 6] = (data[idx + 6] & -2) | ((kk >> 5) & 1)
            data[idx + 7] = (data[idx + 7] & 127) | ((kk << 4) & 0xff & -128)

        return data

    def encrypt(self, data, iv):
        plaintext = self.sum_data(data)
        blocks = []
        previous = iv
        for plaintext_block in split_blocks(plaintext):
            x = xor_bytes(plaintext_block, previous)
            block = self.encrypt_block(x)
            blocks.append(block)
            previous = block

        key = b''.join(blocks)
        # key = bytes.fromhex('a22c23b05bb4a831d31bbdbd1327c5f84991bca3e7d8df24e52f58b7ac61f2e0')
        # print("sign_key", key.hex())
        data = self.mix_columns(data, key)
        return key[-1:] + data

    def encrypt_block(self, plaintext):
        # print("b000", plaintext.hex())
        plain_state = bytes2matrix(plaintext)

        add_round_key_con(plain_state, self._key_matrices[0:4], self.con2)
        # print("b001", matrix2bytes(plain_state).hex())

        for i in range(1, 3):
            self.sub_bytes(plain_state)
            # print("b003", matrix2bytes(plain_state).hex())
            self.shift_rows(plain_state)
            # print("b004", matrix2bytes(plain_state).hex())
            if i == 1:
                self.shift_rows_con(plain_state, self.con2)
                mix_columns(plain_state)

            add_round_key_con(plain_state, self._key_matrices[i * 4:], self.con2)

        add_round_key(plain_state, self._key_matrices[4:])

        return matrix2bytes(plain_state)

    def decrypt(self, ciphertext, iv, data):
        assert len(iv) == 16

        blocks = []
        previous = iv

        for ciphertext_block in split_blocks(ciphertext):
            dc = xor_bytes(previous, self.decrypt_block(ciphertext_block))
            # dc = matrix2bytes(dcm)
            blocks.append(dc)
            previous = ciphertext_block

        key = b''.join(blocks)
        # print("sign_key", key.hex())
        data = self.mix_columns(data, key)
        return data

    def decrypt_block(self, ciphertext):
        assert len(ciphertext) == 16
        cipher_state = bytes2matrix(ciphertext)

        # print("b000", matrix2bytes(cipher_state).hex())
        add_round_key(cipher_state, self._key_matrices[4:])
        #         print("b001", matrix2bytes(cipher_state).hex())

        for i in range(2, 0, -1):
            add_round_key_con(cipher_state, self._key_matrices[i * 4:], self.con2)
            #             print("b002", i, matrix2bytes(cipher_state).hex())

            if i == 1:
                inv_mix_columns(cipher_state)
                self.shift_rows_con(cipher_state, self.con)

            self.inv_shift_rows(cipher_state)
            #             print("b004", i, matrix2bytes(cipher_state).hex())
            self.inv_sub_bytes(cipher_state)
        #             print("b005", i, matrix2bytes(cipher_state).hex())

        add_round_key_con(cipher_state, self._key_matrices[0:4], self.con2)

        return matrix2bytes(cipher_state)

    def shift_rows_con(self, s, c):
        for i in range(4):
            # c = self.con
            s[i][0], s[i][1], s[i][2], s[i][3] = s[i][c[0]], s[i][c[1]], s[i][c[2]], s[i][c[3]]

    def shift_rows(self, s):
        bs = matrix2bytes(s)
        for i in range(4):
            for j in range(4):
                s[i][j] = bs[self.order[i * 4 + j]]

    def inv_shift_rows(self, s):
        order = bytearray(16)
        for i in range(16):
            order[self.order[i]] = i

        bs = matrix2bytes(s)
        for i in range(4):
            for j in range(4):
                s[i][j] = bs[order[i * 4 + j]]

    def sub_bytes(self, s):
        for i in range(4):
            for j in range(4):
                s[i][j] = self.s_box[s[i][j]]

        s[0], s[1], s[2], s[3] = s[self.con2[0]], s[self.con2[1]], s[self.con2[2]], s[self.con2[3]]

    def inv_sub_bytes(self, s):
        for i in range(4):
            for j in range(4):
                s[i][j] = self.inv_s_box[s[i][j]]
        s[0], s[1], s[2], s[3] = s[self.con[0]], s[self.con[1]], s[self.con[2]], s[self.con[3]]

def leftCircularShift(k, bits):
    bits = bits % 32
    k = k % (2 ** 32)
    upper = (k << bits) % (2 ** 32)
    result = upper | (k >> (32 - (bits)))
    return (result)

def blockDivide(block, chunks):
    result = []
    size = len(block) // chunks
    for i in range(0, chunks):
        result.append(int.from_bytes(block[i * size:(i + 1) * size], byteorder="little"))
    return (result)

def F(X, Y, Z):
    return ((X & Y) | ((~X) & Z))

def G(X, Y, Z):
    return ((X & Z) | (Y & (~Z)))

def H(X, Y, Z):
    return (X ^ Y ^ Z)

def I(X, Y, Z):
    return (Y ^ (X | (~Z))) & 0xffffffff

def FF(a, b, c, d, M, s, t):
    result = b + leftCircularShift((a + F(b, c, d) + M + t), s)

    return (result)

def GG(a, b, c, d, M, s, t):
    result = b + leftCircularShift((a + G(b, c, d) + M + t), s)
    return (result)

def HH(a, b, c, d, M, s, t):
    result = b + leftCircularShift((a + H(b, c, d) + M + t), s)
    return (result)

def II(a, b, c, d, M, s, t):
    result = b + leftCircularShift((a + I(b, c, d) + M + t), s)
    return (result)

def sum_md5(data):
    check_sum = 0x20220420
    for i in range(12):
        if i % 2 == 0:
            temp = (check_sum >> 3) ^ check_sum
            check_sum = data[i] ^ (check_sum << 7)
        else:
            temp = (check_sum >> 5) ^ check_sum
            check_sum = data[i] | (check_sum << 11)
            check_sum ^= 0xffffffff

        check_sum ^= temp
        check_sum &= 0xffffffff

    check_sum |= 4
    check_sum ^= 0x1000000
    return check_sum

SV2 = [0xa7aefe20, 0x7149f1d6, 0x47e4ca07, 0xe9b58f67, 0x93b924de, 0xc614d0f5, 0x38afe0ef, 0xb2bbad73,
       0xe24444c3, 0x9d3aec9b, 0xdf7b37e4, 0xd8b16d40, 0xf8ac31b8, 0x76b9a90b, 0x31d833ee, 0x953fce64,
       0x353595a4, 0x4609c13b, 0x36925008, 0x8c6d0925, 0x5df5c177, 0x1cfbf52b, 0x8a4fa7f0, 0x114ca35e,
       0x8193f984, 0x7a7a8733, 0x316ab4d5, 0x3c20cfc9, 0xa6d84453, 0x3a18500c, 0x798ec47a, 0x97a76b28,
       0x66c4ff96, 0x51716443, 0xdd2fc3b, 0xb5696da7, 0xbbeb3ac5, 0x5c53d204, 0xd32608ce, 0x7279b9ec,
       0xf4188ecf, 0xf7d793db, 0x332cc491, 0xab76ae15, 0x9bebe727, 0x18a01384, 0x5be9f8a7, 0x5f90a754,
       0x39b663c0, 0x36673c83, 0x7c92f514, 0x9d7d94d7, 0xe2e8d9aa, 0x5f7e9ea9, 0x7abd4551, 0x569e05da,
       0x40a25632, 0x3df5a9a5, 0xbab37d80, 0x454286dc, 0x3f5d4e78, 0x3d7b75d, 0xb1fe4af7, 0xa5ab26a3]

def md5sum_v3(msg, count_v2, orders, count_v1, n=0):
    count = count_v2 & 0xff

    sv = [0] * 64
    for i in range(64):
        sv[i] = ror32(SV2[i], count_v1)

    start = [
        ror32(0x79e0f2fb, count),
        ror32(0xc8b52570, count),
        ror32(0xebc2f8cd, count),
        ror32(0x7c104d93, count)
    ]

    count = (count_v2 + 6) & 0xff
    end = [
        ror32(0x19be4866, count),
        ror32(0xe85986b4, count),
        ror32(0xe19b326e, count),
        ror32(0x71d1d7d4, count)
    ]
    A = start[0]  # 0x79e0f2fb
    B = start[1]  # 0xc8b52570
    C = start[2]  # 0xebc2f8cd
    D = start[3]  # 0x7c104d93

    a = A
    b = B
    c = C
    d = D
    block = msg[:64]
    M = blockDivide(block, 16)

    order1 = orders[:16]
    order2 = orders[16:32]
    order3 = orders[32:48]
    order4 = orders[48:]
    # Rounds
    a = FF(a, b, c, d, M[order1[0]], 7, sv[0])
    d = FF(d, a, b, c, M[order1[1]], 12, sv[1])  # 0xb6bc6ddb
    c = FF(c, d, a, b, M[order1[2]], 17, sv[2])  # 0xf80b15d4
    b = FF(b, c, d, a, M[order1[3]], 22, sv[3])
    a = FF(a, b, c, d, M[order1[4]], 7, sv[4])
    d = FF(d, a, b, c, M[order1[5]], 12, sv[5])
    c = FF(c, d, a, b, M[order1[6]], 17, sv[6])
    b = FF(b, c, d, a, M[order1[7]], 22, sv[7])
    a = FF(a, b, c, d, M[order1[8]], 7, sv[8])
    d = FF(d, a, b, c, M[order1[9]], 12, sv[9])
    c = FF(c, d, a, b, M[order1[10]], 17, sv[10])
    b = FF(b, c, d, a, M[order1[11]], 22, sv[11])
    a = FF(a, b, c, d, M[order1[12]], 7, sv[12])
    d = FF(d, a, b, c, M[order1[13]], 12, sv[13])
    c = FF(c, d, a, b, M[order1[14]], 17, sv[14])
    b = FF(b, c, d, a, M[order1[15]], 22, sv[15])

    a = GG(a, b, c, d, M[order2[0]], 5, sv[16])
    d = GG(d, a, b, c, M[order2[1]], 9, sv[17])
    c = GG(c, d, a, b, M[order2[2]], 14, sv[18])
    b = GG(b, c, d, a, M[order2[3]], 20, sv[19])
    a = GG(a, b, c, d, M[order2[4]], 5, sv[20])
    d = GG(d, a, b, c, M[order2[5]], 9, sv[21])
    c = GG(c, d, a, b, M[order2[6]], 14, sv[22])
    b = GG(b, c, d, a, M[order2[7]], 20, sv[23])
    a = GG(a, b, c, d, M[order2[8]], 5, sv[24])
    d = GG(d, a, b, c, M[order2[9]], 9, sv[25])
    c = GG(c, d, a, b, M[order2[10]], 14, sv[26])
    b = GG(b, c, d, a, M[order2[11]], 20, sv[27])
    a = GG(a, b, c, d, M[order2[12]], 5, sv[28])
    d = GG(d, a, b, c, M[order2[13]], 9, sv[29])
    c = GG(c, d, a, b, M[order2[14]], 14, sv[30])
    b = GG(b, c, d, a, M[order2[15]], 20, sv[31])

    a = HH(a, b, c, d, M[order3[0]], 4, sv[32])
    d = HH(d, a, b, c, M[order3[1]], 11, sv[33])
    c = HH(c, d, a, b, M[order3[2]], 16, sv[34])
    b = HH(b, c, d, a, M[order3[3]], 23, sv[35])
    a = HH(a, b, c, d, M[order3[4]], 4, sv[36])
    d = HH(d, a, b, c, M[order3[5]], 11, sv[37])
    c = HH(c, d, a, b, M[order3[6]], 16, sv[38])
    b = HH(b, c, d, a, M[order3[7]], 23, sv[39])
    a = HH(a, b, c, d, M[order3[8]], 4, sv[40])
    d = HH(d, a, b, c, M[order3[9]], 11, sv[41])
    c = HH(c, d, a, b, M[order3[10]], 16, sv[42])
    b = HH(b, c, d, a, M[order3[11]], 23, sv[43])
    a = HH(a, b, c, d, M[order3[12]], 4, sv[44])
    d = HH(d, a, b, c, M[order3[13]], 11, sv[45])
    c = HH(c, d, a, b, M[order3[14]], 16, sv[46])
    b = HH(b, c, d, a, M[order3[15]], 23, sv[47])

    a = II(a, b, c, d, M[order4[0]], 6, sv[48])
    d = II(d, a, b, c, M[order4[1]], 10, sv[49])
    c = II(c, d, a, b, M[order4[2]], 15, sv[50])
    b = II(b, c, d, a, M[order4[3]], 21, sv[51])
    a = II(a, b, c, d, M[order4[4]], 6, sv[52])
    d = II(d, a, b, c, M[order4[5]], 10, sv[53])
    c = II(c, d, a, b, M[order4[6]], 15, sv[54])
    b = II(b, c, d, a, M[order4[7]], 21, sv[55])
    a = II(a, b, c, d, M[order4[8]], 6, sv[56])
    d = II(d, a, b, c, M[order4[9]], 10, sv[57])
    c = II(c, d, a, b, M[order4[10]], 15, sv[58])
    b = II(b, c, d, a, M[order4[11]], 21, sv[59])
    a = II(a, b, c, d, M[order4[12]], 6, sv[60])
    d = II(d, a, b, c, M[order4[13]], 10, sv[61])
    c = II(c, d, a, b, M[order4[14]], 15, sv[62])
    b = II(b, c, d, a, M[order4[15]], 21, sv[63])

    A = (A + a) % (2 ** 32) ^ end[0]
    B = (B + b) % (2 ** 32) ^ end[1]
    C = (C + c) % (2 ** 32) ^ end[2]
    D = (D + d) % (2 ** 32) ^ end[3]

    result = bytearray(
        A.to_bytes(4, "little") + B.to_bytes(4, "little") + C.to_bytes(4, "little") + D.to_bytes(4, "little"))

    result += sum_md5(result).to_bytes(4, "little")
    return result

def bxor(b1, b2):
    b3 = bytearray(len(b1))
    for i in range(len(b1)):
        b3[i] = b1[i] ^ b2[i]
    return b3

def get_iv(iv, data):
    for i in range(len(data)):
        if i & 1 == 0:
            iv = (iv >> 4) ^ iv ^ (iv << 6) ^ data[i]
        else:
            iv = ~((iv >> 7) ^ iv ^ (data[i] | iv << 12))
        iv = iv & 0xffffffff
    return iv

def hash_f13(query_sm3, body_md5_bytes, ts_bytes, khronos):
    iv = get_iv(0x20230928, query_sm3)
    iv = get_iv(iv, body_md5_bytes)
    iv = get_iv(iv, ts_bytes)

    iv_v0 = ((iv & 15) * 171) >> 9
    branch = (iv & 15) - ((iv_v0 * 3) & 0xff)
    if branch == 0:
        return branch_0(iv_v0, khronos, query_sm3, body_md5_bytes, ts_bytes)
    elif branch == 1:
        return branch_1(iv_v0, khronos, query_sm3, body_md5_bytes, ts_bytes)
    elif branch == 2:
        return branch_2(iv, khronos, query_sm3, body_md5_bytes, ts_bytes)
    else:
        raise Exception("no branch: " + str(branch))

def branch_0(iv_v0, khronos, query_sm3, body_md5_bytes, ts_bytes):
    tt01 = [0xc4a78580, 0xb3c0fd39, 0xc58c5686, 0xc9aa3ba7, 0xf5a7adf2, 0x963c2ed1]
    iv_v1 = tt01[iv_v0]

    count_v1 = (iv_v1 + khronos + 1) & 0xff
    count_v2 = (iv_v1 + khronos) & 0xffffffff

    tt02 = [0xebb64faf, 0x7aadcc2, 0xcf3187bf, 0xe01138ff, 0x6d0bfcff, 0x5a30a3be, 0xb41ad638, 0x34180eb8, 0xf233eb6f,
            0xb1a584cc, 0xccc30dc7, 0x47d1db51, 0xd55653de, 0x70a84fa1, 0x57473c12, 0xf76f0288, 0x2c077f0a, 0xda0dcad0,
            0xfbb86f6c, 0xfdc4cf00, 0x688a020d, 0xe676c6a6, 0x8cd6338b, 0x1a3c8d0e, 0xcce8b06b, 0x6ad0ed0b, 0xa0522717,
            0xdc71ac83, 0x2285db71, 0xd5b4dda6, 0x736f8650, 0x6560306c, 0x617ce2a6, 0xe423417e, 0xa40e143, 0x544e4032,
            0x88dffb2a, 0x716c1ae0, 0x4c467a88, 0x5b23bb3, 0xe1d0b866, 0xbaa3dcb8, 0xae3374d3, 0xc3381a50, 0x1702f75b,
            0xfe6da368, 0xf0b4cf48, 0x4e0ffbb8, 0x72aad10d, 0x26c53a3d, 0xf2bce0f6, 0xb4557581, 0x4a257fdd, 0x8c3182a2,
            0xab0b3b86, 0x3d5dfb14, 0x4f103634, 0xd37b52d7, 0x444eff16, 0xeb0a33d1, 0x6ca86f6e, 0x284ba7, 0x8387cfa,
            0x5fb37586]

    tt03 = [0] * 64
    for i in range(0, 64):
        tt03[i] = ror32(tt02[i], count_v1) & 0xffffffff

    n0 = (count_v2 + 2) & 7

    pad = bytearray(4)
    seed = bytes([0xfa, 0x45, 0x61, 0xd7])
    for i in range(4):
        v = int.from_bytes(bytes([seed[i], seed[i]]), 'little')
        v = v >> n0
        pad[i] = v & 0xff

    count_v2 = count_v2 & 0xff
    init_value = [
        ror32(0x7aba4fc8, count_v2), ror32(0x67166507, count_v2),
        ror32(0x6403fa00, count_v2), ror32(0x340f512f, count_v2),
        ror32(984304912, count_v2), ror32(3005047866, count_v2),
        ror32(2874125293, count_v2), ror32(2152413264, count_v2)
    ]

    data = query_sm3 + body_md5_bytes + ts_bytes + pad + bytes.fromhex(' 00 00 00 00 00 00 01 a0')
    di = [0] * (len(data) // 4)
    for i in range(len(data) // 4):
        di[i] = int.from_bytes(data[i * 4:i * 4 + 4], "big")

    di0 = di[0]
    for i in range(112):
        di1, di14 = di[i + 1], di[i + 14]
        r_di1 = rol(di1, 14) ^ rol(di1, 25) ^ (di1 >> 3)
        r_di2 = rol(di14, 13) ^ rol(di14, 15) ^ (di14 >> 10)
        di0 = di0 + di[i + 9] + r_di1 + r_di2
        di.append(di0 & 0xffffffff)
        di0 = di1

    if iv_v0 == 5:
        v_j = branch0_xor(init_value, iv_v1, di, tt03, 100, 2, 0, 3, 5, 4, 6, 7, 2, 1, 5)
    elif iv_v0 == 4:
        v_j = branch0_xor(init_value, iv_v1, di, tt03, 96, 0, 5, 6, 7, 3, 1, 2, 5, 4, 4)
    elif iv_v0 == 3:
        v_j = branch0_xor(init_value, iv_v1, di, tt03, 99, 3, 6, 2, 4, 5, 1, 0, 0, 7, 6)
    elif iv_v0 == 2:
        v_j = branch0_xor(init_value, iv_v1, di, tt03, 96, 7, 6, 2, 1, 4, 0, 5, 4, 3, 5)
    elif iv_v0 == 1:
        v_j = branch0_xor(init_value, iv_v1, di, tt03, 96, 0, 6, 7, 5, 3, 2, 1, 5, 4, 4)
    elif iv_v0 == 0:
        v_j = branch0_xor(init_value, iv_v1, di, tt03, 101, 5, 7, 6, 3, 2, 1, 0, 5, 4, 3)

    ret = bytearray(32)
    for i in range(8):
        ret[i * 4:i * 4 + 4] = ((v_j[i] + init_value[i]) & 0xffffffff).to_bytes(4, 'big')

    ret = bxor(ret[:16], ret[16:])
    sum = sum_md5(ret)
    ret += sum.to_bytes(4, "little")
    return ret

def swap_v0(src, src_xor, tt2, table_f, order1, typ=None):
    da0 = [0] * 8
    ha0 = src_xor[:]
    for i in range(8):
        da0[i] = src[order1[i]] ^ src_xor[i]

    for round in range(10):
        rr_0 = r00(ha0[0], ha0[1], ha0[2], ha0[3], ha0[4], ha0[5], ha0[6], ha0[7], 0, table_f)
        rr_1 = r00(ha0[1], ha0[2], ha0[3], ha0[4], ha0[5], ha0[6], ha0[7], ha0[0], 0, table_f)
        rr_2 = r00(ha0[2], ha0[3], ha0[4], ha0[5], ha0[6], ha0[7], ha0[0], ha0[1], 0, table_f)
        rr_3 = r00(ha0[3], ha0[4], ha0[5], ha0[6], ha0[7], ha0[0], ha0[1], ha0[2], 0, table_f)
        rr_4 = r00(ha0[4], ha0[5], ha0[6], ha0[7], ha0[0], ha0[1], ha0[2], ha0[3], 0, table_f)
        rr_5 = r00(ha0[5], ha0[6], ha0[7], ha0[0], ha0[1], ha0[2], ha0[3], ha0[4], 0, table_f)
        rr_6 = r00(ha0[6], ha0[7], ha0[0], ha0[1], ha0[2], ha0[3], ha0[4], ha0[5], 0, table_f)
        rr_7 = r00(ha0[7], ha0[0], ha0[1], ha0[2], ha0[3], ha0[4], ha0[5], ha0[6], 0, table_f)
        rr_7 = rr_7 ^ tt2[round + 1]

        d0, d1, d2, d3, d4, d5, d6, d7 = da0[0], da0[1], da0[2], da0[3], da0[4], da0[5], da0[6], da0[7]

        da0[0] = r00(d0, d1, d2, d3, d4, d5, d6, d7, rr_0, table_f)
        da0[1] = r00(d1, d2, d3, d4, d5, d6, d7, d0, rr_1, table_f)  # 0xd0a489b35ba678e8
        da0[2] = r00(d2, d3, d4, d5, d6, d7, d0, d1, rr_2, table_f)  # 0x3be5b7f9cfd44654
        da0[3] = r00(d3, d4, d5, d6, d7, d0, d1, d2, rr_3, table_f)
        da0[4] = r00(d4, d5, d6, d7, d0, d1, d2, d3, rr_4, table_f)
        da0[5] = r00(d5, d6, d7, d0, d1, d2, d3, d4, rr_5, table_f)
        da0[6] = r00(d6, d7, d0, d1, d2, d3, d4, d5, rr_6, table_f)
        da0[7] = r00(d7, d0, d1, d2, d3, d4, d5, d6, rr_7, table_f)

        ha0[0], ha0[1], ha0[2], ha0[3], ha0[4], ha0[5], ha0[6], ha0[7] = rr_0, rr_1, rr_2, rr_3, rr_4, rr_5, rr_6, rr_7

    if typ is None:
        src[0] = da0[0] ^ src_xor[0] ^ src[0]
        src[1] = da0[7] ^ src_xor[1] ^ src[1]
        src[2] = da0[6] ^ src_xor[2] ^ src[2]
        src[3] = da0[5] ^ src_xor[3] ^ src[3]
        src[4] = da0[4] ^ src_xor[4] ^ src[4]
        src[5] = da0[3] ^ src_xor[5] ^ src[5]
        src[6] = da0[2] ^ src_xor[6] ^ src[6]
        src[7] = da0[1] ^ src_xor[7] ^ src[7]
    else:
        src[0] = da0[7] ^ typ[1]
        src[1] = da0[6] ^ typ[2]
        src[2] = da0[5] ^ typ[3]
        src[3] = da0[4] ^ typ[4]
        src[4] = da0[3] ^ typ[5]
        src[5] = da0[2] ^ typ[6]
        src[6] = da0[1] ^ typ[7] ^ src[7]
        src[7] = da0[0] ^ typ[0]
    return src

def branch_1(iv_v0, khronos, query_sm3, body_md5_bytes, ts_bytes):
    tt1 = [0x808a9c79, 0xf079807e, 0xbadf79c5, 0xa785d3ff, 0x82d8438c]
    iv_v1 = tt1[iv_v0]

    c_v1 = (iv_v1 + khronos) & 0xff
    c_v1 = ror(khronos, c_v1)

    orders = bytes.fromhex('''05 07 01 02 04 00 06 03 00 05 02 04 01 03 07 06
    05 07 02 04 01 06 03 00 03 00 02 04 06 07 01 05
    04 05 00 03 06 02 01 07 00 00 00 00 00 00 00 00''')

    order1 = orders[iv_v0 * 8:iv_v0 * 8 + 8]

    iv_v1 = (iv_v1 + khronos + 1) & 63
    tt1 = [0x87aeea5dab37cd6b, 0x7ff48becb4f54087, 0xb0724c06706bbd5d, 0x1fe5dfb1143e328d,
           0x1a2331d00af4f1f2, 0xcaff7131bb1e71ba, 0x33385e1042752218, 0xff01ed65d4a441fb,
           0xadb1ec8828c80e8, 0x62475d12f4e06fe7, 0xbd0b238da4fe72]

    tt2 = [0] * 11
    for i in range(0, 11):
        tt2[i] = ror(tt1[i], iv_v1)

    to_sign = bytearray(query_sm3 + body_md5_bytes + ts_bytes + bytes([0x80, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]))

    src = [0] * (len(to_sign) // 8)
    for i in range(len(to_sign) // 8):
        src[i] = int.from_bytes(to_sign[i * 8:i * 8 + 8], 'big')

    src_xor = [c_v1, c_v1, c_v1, c_v1, c_v1, c_v1, c_v1, c_v1]

    table_f = get_branch_1_table_f(iv_v0)
    swap = swap_v0(src, src_xor, tt2, table_f, order1)
    data = [0] * 8
    data[7] = 416

    src_xor = [swap[4], swap[3], swap[2], swap[1], swap[0], swap[7], swap[6], swap[5]]
    swap = swap_v0(data, src_xor, tt2, table_f, order1, swap)

    ret = bytearray(32)
    n = 0
    for i in range(7, -1, -1):
        pp = swap[i].to_bytes(8, "little")
        ret[n + 0], ret[n + 1], ret[n + 2], ret[n + 3] = pp[1], pp[3], pp[5], pp[6]
        n += 4

    for i in range(16):
        ret[i] ^= ret[i + 16]
    ret = ret[:16]
    sum = sum_md5(ret)
    ret += sum.to_bytes(4, "little")
    return ret

def r00(r0, r1, r2, r3, r4, r5, r6, r7, tt, table_f, v=0):
    x = table_f(8 * (r0 >> 56))
    r1 = (r1 >> 45) & 2040

    if tt > 0:
        x = x ^ tt
    x = x ^ table_f(r1 + 2048)

    r2 = (r2 >> 37) & 2040
    x = x ^ table_f(r2 + 4096)

    r3 = (r3 >> 29) & 2040
    x = x ^ table_f(r3 + 6144)

    r4 = (r4 >> 21) & 2040
    x = x ^ table_f(r4 + 8192)

    r5 = (r5 >> 13) & 2040
    x = x ^ table_f(r5 + 10240)

    r6 = (r6 >> 8) & 255
    x = x ^ table_f(8 * r6 + 12288)

    r7 = r7 & 255
    x = x ^ table_f(8 * r7 + 14336)

    return x

branch_2_orders = bytes.fromhex('''
    0f 07 04 00 09 08 03 0a 06 0b 05 0d 0e 01 0c 02 0f 05 08 0c 00 09 02 01 03 07 0e 06 0b 0a 0d 04 06 05 00 07 0c 00 0a 04 08 0f 01 0b 0d 09 02 0e 06 0b 02 05 04 03 08 01 01 07 0a 00 0d 0c 09 0e
    0d 07 0e 0f 0b 02 08 03 0c 05 09 01 00 04 06 0a 0d 09 02 06 0f 0b 0a 04 08 07 00 0c 05 03 01 0e 0c 09 0f 07 06 0f 03 0e 02 0d 04 05 01 0b 0a 00 0c 05 0a 09 0e 08 02 04 04 07 03 0f 01 06 0b 00
    0b 0f 04 08 02 0a 07 00 09 0d 06 01 0e 03 05 0c 0b 06 0a 05 08 02 0c 03 07 0f 0e 09 0d 00 01 04 09 06 08 0f 05 08 00 04 0a 0b 03 0d 01 02 0c 0e 09 0d 0c 06 04 07 0a 03 03 0f 00 08 01 05 02 0e
    01 00 0d 0f 09 0a 0b 0e 04 02 08 07 03 06 0c 05 01 08 0a 0c 0f 09 05 06 0b 00 03 04 02 0e 07 0d 04 08 0f 00 0c 0f 0e 0d 0a 01 06 02 07 09 05 03 04 02 05 08 0d 0b 0a 06 06 00 0e 0f 07 0c 09 03
    0a 08 04 0f 00 0b 01 06 0d 0c 07 09 03 0e 05 02 0a 07 0b 05 0f 00 02 0e 01 08 03 0d 0c 06 09 04 0d 07 0f 08 05 0f 06 04 0b 0a 0e 0c 09 00 02 03 0d 0c 02 07 04 01 0b 0e 0e 08 06 0f 09 05 00 03
    ''')

def branch_2(iv, khronos, query_sm3, body_md5_bytes, ts_bytes):
    n0 = (iv & 15 - 2) * 86
    iv_v0 = (n0 >> 15 & 0xff) + (n0 >> 8 & 0xff)

    t001 = [0x8980f29b, 0xeb549c7f, 0xb08726db, 0xd40cb5e6, 0xe8f559e4]

    n1 = t001[iv_v0]
    count_v1 = (n1 + khronos + 1) & 0xff
    count_v2 = (n1 + khronos) & 0xffffffff

    n0 = (count_v2 + 5) & 7

    pad = bytearray(8)
    seed = bytes([0x84, 0x96, 0x77, 0x9d, 0xd4, 0x15, 0x0b, 0xf8])
    for i in range(8):
        v = int.from_bytes(bytes([seed[i], seed[i]]), 'little')
        v = v >> n0
        pad[i] = v & 0xff

    data = query_sm3 + body_md5_bytes + ts_bytes + pad + bytes.fromhex('a0 01 00 00')

    idx = iv_v0 << 6
    ret = md5sum_v3(data, count_v2, branch_2_orders[idx:idx + 64], count_v1)

    return ret

def branch0_xor(data, base, di, tt03, round, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10):
    d = data[:]

    for i in range(round):
        offset = base + i
        n0 = di[offset & 127]

        n1 = ((d[x3] ^ d[x4]) & d[x1]) ^ d[x3]

        n2 = rol(d[x1], 26) ^ rol(d[x1], 21) ^ rol(d[x1], 7)
        offset = offset & 63
        n3 = tt03[offset]

        n4 = (n0 + n1 + n2 + n3 + d[x5]) & 0xffffffff

        n5 = rol(d[x2], 30) ^ rol(d[x2], 19) ^ rol(d[x2], 10)
        n6 = (d[x2] & d[x6]) | ((d[x2] | d[x6]) & d[x7])
        n7 = n5 + n6

        o = d[x9]
        d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7] = d[7], d[0], d[1], d[2], d[3], d[4], d[5], d[6]
        d[x10] = (n7 + n4) & 0xffffffff
        d[x8] = (o + n4) & 0xffffffff
    return d

branch_1_table = None

def get_branch_1_table_f(iv_v0):
    global branch_1_table
    if branch_1_table is None:
        branch_1_table = _branch_one_bytes()

    table = branch_1_table[iv_v0 << 14:]
    def table_f(x):
        return int.from_bytes(table[x:x + 8], 'little')
    return table_f

def _varint(value: int) -> bytes:
    value = int(value)
    if value < 0:
        value &= (1 << 64) - 1
    result = bytearray()
    while value > 0x7F:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    result.append(value)
    return bytes(result)

def _sint(value: int, bits: int) -> int:
    # 正式 protobuf 编码规则：正数不先截断到有符号范围；
    # 这对 Medusa.rand 等可能大于 2**31 的 sint32 字段很重要。
    value = int(value)
    return (value << 1) if value >= 0 else (value << 1) ^ (~0)

def _proto_field(field: int, value: Any, kind: str) -> bytes:
    if value in (None, "", b"", 0, 0.0, False):
        return b""
    if kind == "sint32":
        return _varint((field << 3) | 0) + _varint(_sint(int(value), 32))
    if kind == "sint64":
        return _varint((field << 3) | 0) + _varint(_sint(int(value), 64))
    if kind == "float":
        return _varint((field << 3) | 5) + struct.pack("<f", float(value))
    if kind == "bytes":
        raw = bytes(value)
    elif kind == "string":
        raw = str(value).encode("utf-8")
    elif kind == "message":
        raw = bytes(value)
    else:
        raise ValueError(f"unknown protobuf field kind: {kind}")
    return _varint((field << 3) | 2) + _varint(len(raw)) + raw

def _proto(fields: list[tuple[int, Any, str]]) -> bytes:
    return b"".join(_proto_field(field, value, kind) for field, value, kind in fields)

def _encode_request() -> bytes:
    return _proto([
        (1, 111, "sint32"),
        (2, 10, "sint32"),
        (3, 694367, "sint32"),
        (5, 586952199, "sint32"),
    ])

def _encode_device(device: Mapping[str, Any]) -> bytes:
    fields = [
        (1, device.get("d1"), "sint32"), (2, device.get("collect_stat"), "sint32"),
        (3, device.get("aid"), "string"), (4, device.get("device_id"), "string"),
        (5, device.get("sec_device_token"), "string"), (6, device.get("app_version"), "string"),
        (7, device.get("battery"), "sint32"), (8, device.get("battery2"), "sint32"),
        (9, device.get("battery_health"), "sint32"), (10, device.get("battery_changed"), "sint32"),
        (11, device.get("network"), "string"), (12, device.get("tz"), "string"),
        (13, device.get("lan"), "string"), (14, device.get("cpu"), "sint32"),
        (15, device.get("resolution"), "string"), (16, device.get("sdcard"), "float"),
        (17, device.get("sdcard_used"), "float"), (18, device.get("memory"), "float"),
        (19, device.get("memory2"), "float"), (20, device.get("data"), "float"),
        (21, device.get("data_used"), "float"), (22, device.get("os_version"), "string"),
        (23, device.get("brightness"), "sint32"), (24, device.get("volume"), "sint32"),
        (25, device.get("ts"), "sint64"), (26, device.get("ts2"), "sint64"),
        (27, device.get("ts3"), "sint64"), (28, device.get("ts4"), "sint64"),
        (29, device.get("usb"), "sint32"), (30, device.get("hw_version"), "string"),
        (31, device.get("brand"), "string"), (32, device.get("board"), "string"),
        (33, device.get("product_name"), "string"), (34, device.get("product_device"), "string"),
        (35, device.get("product_manufacturer"), "string"), (36, device.get("hardware"), "string"),
        (38, device.get("unknown38"), "sint32"), (40, device.get("unknown40"), "sint32"),
    ]
    return _proto(fields)

def _encode_env(env: Mapping[str, Any]) -> bytes:
    fields = [
        (1, env.get("launch_time"), "sint32"), (2, env.get("unknown2"), "sint32"),
        (3, env.get("unknown3"), "sint32"), (5, env.get("unknown5"), "sint32"),
        (6, env.get("version"), "string"), (7, env.get("pid"), "sint32"),
        (12, _encode_device(env.get("device") or {}), "message"),
        (13, _proto([
            (1, (env.get("report") or {}).get("time"), "sint64"),
            (2, (env.get("report") or {}).get("state"), "sint32"),
            (4, (env.get("report") or {}).get("code"), "sint32"),
            (5, (env.get("report") or {}).get("times"), "sint32"),
            (6, (env.get("report") or {}).get("unknown6"), "sint32"),
        ]), "message"),
        (14, env.get("app_version"), "string"),
        (15, env.get("unknown15"), "sint32"), (16, env.get("unknown16"), "sint32"),
        (18, env.get("unknown18"), "sint32"), (19, env.get("unknown19"), "sint32"),
        (20, env.get("unknown20"), "sint32"), (21, env.get("unknown21"), "sint32"),
    ]
    return _proto(fields)

def _encode_medusa(values: Mapping[str, Any]) -> bytes:
    return _proto([
        (1, values.get("magic"), "bytes"), (2, values.get("version"), "sint32"),
        (3, values.get("rand"), "sint32"), (4, values.get("ms_app_id"), "string"),
        (5, values.get("device_id"), "string"), (6, values.get("license_id"), "string"),
        (7, values.get("app_version"), "string"), (8, values.get("sdk_version_str"), "string"),
        (9, values.get("sdk_version"), "sint32"), (10, values.get("xg_seed_bytes"), "bytes"),
        (12, values.get("time"), "sint32"), (13, values.get("query_body_ts_hash"), "bytes"),
        (14, values.get("query_sm3"), "bytes"), (15, _encode_request(), "message"),
        (16, values.get("sec_device_token"), "string"), (17, values.get("time2"), "sint32"),
        (18, values.get("lanusk_hash"), "bytes"), (19, values.get("query_body_hash_sm3"), "bytes"),
        (20, values.get("psk_version"), "string"), (21, values.get("call_type"), "sint32"),
        (23, _encode_env(values.get("env") or {}), "message"),
        (24, values.get("unknown24"), "string"), (26, values.get("original"), "string"),
    ])

def _json_body_md5(data: Any, data_type: str | None = None) -> str:
    if not data:
        return ""
    if isinstance(data, str):
        raw = data.encode("utf-8")
    elif isinstance(data, bytes):
        raw = data
    elif data_type == "application/json; charset=UTF-8":
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    else:
        raw = urlencode(data).encode("utf-8")
    return hashlib.md5(raw).hexdigest().upper()

def _url_encode(value: Mapping[str, Any]) -> str:
    return urlencode(value).replace("+", "%20").replace("%2A", "*")

def _get_params_encrypturl(url: str, params: Mapping[str, Any], devices: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    result = dict(params)
    for key, value in devices.items():
        if key in result:
            result[key] = value
        elif key == "device_id" and "did" in result:
            result["did"] = value
    result["ts"] = int(time.time())
    result["_rticket"] = int(time.time() * 1000)
    return url.split("?", 1)[0] + "?" + _url_encode(result), result

def _xg_rc4(data: bytes, key: bytes) -> bytearray:
    table = list(range(256))
    j = 0
    for i in range(256):
        j = (j + table[i] + key[i % len(key)]) % 256
        table[i] = table[j]
    i = j = 0
    result = bytearray(len(data))
    for index, value in enumerate(data):
        i = (i + 1) & 0xFF
        x = table[i]
        j = (j + x) & 0xFF
        y = table[j]
        # 保持正式基线的 RC4 变体：这里只覆盖 S[i]，不交换 S[j]。
        table[i] = y
        result[index] = value ^ table[(y + y) & 0xFF]
    return result

def _reverse_bits(value: int) -> int:
    return int(f"{value:08b}"[::-1], 2)

def _encrypt_gorgon(body: Any, query: str, khronos: int, xg_rand: int, data_type: str) -> str:
    body_md5 = _json_body_md5(body, data_type).lower() if body else ""
    data = bytearray(hashlib.md5(query.encode()).digest()[:4])
    data += bytes.fromhex(body_md5)[:4] if body_md5 else b"\0\0\0\0"
    data += b"\0\0\0\0" + (67503104).to_bytes(4, "little") + khronos.to_bytes(4, "big")
    key = bytes((0x4A, 320 & 0xFF, 0x16, (xg_rand >> 8) & 0xFF, 0x47, 0x6C, 1, xg_rand & 0xFF))
    result = _xg_rc4(data, key)
    for index, value in enumerate(result):
        value = ((value >> 4) | (value << 4)) & 0xFF
        following = result[index + 1] if index + 1 < len(result) else result[0]
        result[index] = (~(_reverse_bits(following ^ value) ^ 20)) & 0xFF
    return (b"\x84\x04" + xg_rand.to_bytes(2, "little") + (320).to_bytes(2, "little") + result).hex()

def _ror64(value: int, count: int) -> int:
    count %= 64
    return ((value >> count) | (value << (64 - count))) & 0xFFFFFFFFFFFFFFFF

def _encrypt_helios(khronos: int, rand_value: int = 0) -> str:
    value = rand_value or random.randint(0, 0xFFFFFFFF)
    seed = value.to_bytes(4, "little") + b"8662"
    digest = hashlib.md5(seed).digest()
    keys = b"".join(f"{item:02x}".encode() for item in digest)
    table = [int.from_bytes(keys[:8], "little")]
    words = [int.from_bytes(keys[i:i + 8], "little") for i in range(0, 32, 8)]
    first, second = words[0], words[1]
    words = words[2:]
    for index in range(0x22):
        value2 = _ror64(second, 8)
        value2 = (value2 + first) & 0xFFFFFFFFFFFFFFFF
        value2 = (value2 ^ index) & 0xFFFFFFFFFFFFFFFF
        words.append(value2)
        value2 ^= _ror64(first, 61)
        value2 &= 0xFFFFFFFFFFFFFFFF
        table.append(value2)
        first, second = value2, words.pop(0)
    raw = (f"{khronos}-1588093228-8662").encode()
    pad = 16 - len(raw) % 16
    raw += bytes([pad]) * pad
    output = bytearray()
    for offset in range(0, len(raw), 16):
        left = int.from_bytes(raw[offset:offset + 8], "little")
        right = int.from_bytes(raw[offset + 8:offset + 16], "little")
        for index in range(0x22):
            right = (table[index] ^ (left + _ror64(right, 8))) & 0xFFFFFFFFFFFFFFFF
            left = (right ^ _ror64(left, 61)) & 0xFFFFFFFFFFFFFFFF
        output += left.to_bytes(8, "little") + right.to_bytes(8, "little")
    return base64.b64encode(value.to_bytes(4, "little") + output).decode()

def _gen_medusa_proto(url: str, url_params: Mapping[str, Any], devices: Mapping[str, Any], data: Any, khronos: int, data_type: str) -> tuple[bytes, bytes, bytes]:
    body_md5 = _json_body_md5(data, data_type).lower() if data else ""
    body_md5_bytes = bytes.fromhex(body_md5) if body_md5 else bytes(16)
    ts_bytes = khronos.to_bytes(4, "little")
    query = url.split("?", 1)[1] if "?" in url else ""
    query_sm3 = SM3(query).digest()
    query_body_hash = SM3(query.encode() + body_md5_bytes + b"none").digest()
    device_id = str(devices.get("device_id", url_params.get("device_id", url_params.get("did", ""))))
    version_name = str(devices.get("version_name", url_params.get("version_name", "7.1.3.32")))
    device_model = str(devices.get("device_model", url_params.get("device_type", "")))
    brand = str(devices.get("device_brand", url_params.get("device_brand", "")))
    sec_device_token = str(devices.get("sec_device_token") or "")
    device_sec_device_token = str(devices.get("device_sec_device_token") or "")
    proto_rand = random.randint(0, 0xFFFFFFFF)
    launch_time = random.randint(100, 120)
    process_id = random.randint(10001, 12000)
    # 这些字段是正式签名实现中的固定环境采样值，不是用户设备标识。
    report_ts = 1728388016635
    report_time = int(time.time())
    device = {
        "d1": 1, "collect_stat": 2, "aid": "8662", "device_id": device_id,
        "sec_device_token": device_sec_device_token,
        "app_version": "!noperm!", "battery": -888888, "battery2": -888888,
        "battery_health": 3, "battery_changed": -888888, "network": "!notset!",
        "tz": "Asia/Shanghai,8", "lan": "zh_CN", "cpu": 4,
        "sdcard": 255.24993896484375, "sdcard_used": 35.58599090576172,
        "memory": 3.467449188232422, "memory2": 3.467449188232422,
        "data": 255.1754913330078, "data_used": 42.17544174194336,
        "os_version": str(devices.get("os_version", url_params.get("os_version", ""))),
        "brightness": 41, "volume": 36, "ts": report_ts, "ts2": report_ts,
        "ts3": report_ts, "ts4": report_ts + 2, "usb": -1, "hw_version": device_model,
        "brand": brand, "board": device_model, "product_name": device_model,
        "product_device": str(devices.get("device_manufacturer", brand)),
        "product_manufacturer": brand, "hardware": brand, "unknown38": 31,
    }
    env = {
        "launch_time": launch_time, "unknown2": 146331399,
        "unknown3": 146331396, "unknown5": 7, "version": "v04.06.04.03-bugfix",
        "pid": process_id, "device": device,
        "report": {"time": report_time, "state": -2, "code": 200, "times": 0, "unknown6": 0},
        "app_version": version_name,
    }
    values = {
        "magic": b"\xf7\xe8_\xfa\xd7\xd7\xdc;\xd6*\xc8pW\xcfa\x18",
        "version": 3, "rand": proto_rand, "ms_app_id": "8662",
        "device_id": device_id, "license_id": "1588093228", "app_version": version_name,
        "sdk_version_str": "v04.06.04-ml-android", "sdk_version": 67503104,
        "xg_seed_bytes": (320).to_bytes(8, "little"), "time": khronos,
        "query_body_ts_hash": hash_f13(query_sm3, body_md5_bytes, ts_bytes, khronos),
        "query_sm3": query_sm3[:6], "sec_device_token": sec_device_token, "time2": khronos,
        "lanusk_hash": b"", "query_body_hash_sm3": query_body_hash, "psk_version": "none",
        "call_type": 312, "env": env,
        "unknown24": '{"cmr":16777216,"cmr2":16777216,"un_h":1879194040,"vpn":0,"kd":0,"fkd":3672518972,"pd":-1872573247,"dyn":"","do":0,"tk":true}',
    }
    return _encode_medusa(values), query_sm3, hash_f13(query_sm3, body_md5_bytes, ts_bytes, khronos)

def _xmxor_two(data: bytes, key: bytes) -> bytearray:
    encoded = bytearray(len(data))
    for index, value in enumerate(data):
        position = (index * 4) & 28
        d0, d1 = key[position], key[position + 1]
        d2 = (rl8(value, 4) + d0) ^ d1
        d2 = rl8((~d2) & 0xFF, 3)
        d2 = ((d2 + d1) & 0xFF) ^ d0
        encoded[-index - 1] = (~d2) & 0xFF
    return encoded

def _xmxor(data: bytes, key: bytes) -> bytearray:
    value = _xmxor_two(data, key)
    last_flag = value[-1] ^ value[-2]
    data0 = value[0]
    value[0] = (~last_flag + value[0]) & 0xFF
    value[1] = ((value[0] ^ value[-1] ^ 254) + value[1]) & 0xFF
    value[2] = (value[2] + ((last_flag - data0) ^ rl8(value[1], 3) ^ 2)) & 0xFF
    for index in range(len(value) - 4):
        temp = rl8(value[index + 2], 3) ^ value[index + 1] ^ (index + 3)
        value[index + 3] = (~temp + value[index + 3]) & 0xFF
    value[-1] ^= value[-2]
    value[0] = ((value[0] ^ value[1]) + sum(value[1:])) & 0xFF
    return value

def _gen_medusa(url: str, url_params: Mapping[str, Any], devices: Mapping[str, Any], data: Any, khronos: int, data_type: str) -> str:
    config_key = b"\xf1Y3vvn\xa9\x8d4\xf3\x1b\x05z\x9d[\xe4"
    config_iv = b"\x1f\xe1\t\xa4\x12R\x83\xf4\x18\xde\x9e\x05\x1a\x96\x9e\x12"
    sign_key = b"\x8e\xbd\xfa8\x06\xec\xc5\xce\xe7\x94#\xe6\x02\x9e\xd8%@\xbc\"\x18\xbb~\xae\xf7\x1c\xb6\x91\xf7\xaa\x8a\xa2\xf5"
    proto, query_sm3, body_sm3 = _gen_medusa_proto(url, url_params, devices, data, khronos, data_type)
    hash_rand = random.randint(0, 0xFFFFFFFF)
    xm_rand = random.randint(0, 0xFFFFFFFF)
    key, seed = get_key_hash(sign_key, hash_rand)
    mixed = _xmxor(proto, key)
    mixed = (320).to_bytes(8, "little") + mixed
    mixed = bytearray(mixed[::-1])
    for index in range(len(mixed)):
        mixed[index] ^= seed[~index & 3]
    hash_bytes = hash_rand.to_bytes(4, "little")
    check_bit = ((query_sm3[0] & 63) << 14) | 0x18000001 | ((body_sm3[0] & 63) << 8)
    mixed = b"\x35" + xm_rand.to_bytes(4, "little") + check_bit.to_bytes(4, "little") + mixed + hash_bytes[2:]
    mixed = AES_V3(config_key, khronos).encrypt(mixed, config_iv)
    version = bytes.fromhex("03 00 00 00 f7 e8 5f fa d7 d7 dc 3b d6 2a c8 70 57 cf 61 18")
    version_or = b"".join((int.from_bytes(version[i:i + 4], "little") ^ khronos).to_bytes(4, "little") for i in range(0, 20, 4))
    return base64.b64encode(version_or + hash_bytes[:2] + (256).to_bytes(2, "little") + mixed).decode()

# ------------------------------------------------------- Argus / Ladon 真签名
# ★ 2026-11-11 定性（推翻此前全部推断）：播放接口真正校验的是 x-argus（551 封装）
#   与 x-ladon 的**真签名**。旧实现把 base64(khronos) 当占位值填进去，服务端就恒定
#   返回 HTTP 200 + Content-Length: 0，这才是"只有最低清晰度 / 只播 10 秒"的真正根因，
#   与 MedusaV5 改版、与本机出口 IP 风控都无关。
#   证据：雷电模拟器里 hongguoTV v0.11.1 正在正常播 1080P（时长 143 秒）。
#   用 MITM 抓到它的成功请求：x-argus 234 字符、x-ladon 44 字符；
#   而失败的三次 x-argus 只有 8 字符（base64(ts) 占位）。换成真签名后立即 200+24KB。
#   算法逐行移植自 hongguoTV 的 Argus.kt（Simon-64/96 + AES-CBC + protobuf）。
_ARGUS_SIGN_KEY = bytes.fromhex("fc78e0a9657a0c748ce51559903ccf03510e51d3cff232d71343e88a321c5304")
_ARGUS_AES_KEY = bytes.fromhex("d31e3718288a1027baab59f146a09a9c")
_ARGUS_AES_IV = bytes.fromhex("ea180a0336ed352fcd24e4d50018ae54")
_ARGUS_MAGIC = bytes([0xF2, 0xF7, 0xFC, 0xFF, 0xF2, 0xF7, 0xFC, 0xFF])
_ARGUS_TAIL = bytes([0xEA, 0xFB, 0x2C, 0xFE, 0x85, 0x68, 0x51, 0x91, 0x54])
_ARGUS_LICENSE_ID = 1611921764
_ARGUS_SIMON_Z = 0x3DC94C3A046D678B
_M64 = (1 << 64) - 1


def _aes_cbc_encrypt(key: bytes, iv: bytes, data: bytes) -> bytes:
    """AES/CBC/NoPadding 加密（Argus 551 末尾一步）。"""
    if not data:
        return b""
    if AES_BACKEND == "cryptography":
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        return encryptor.update(data) + encryptor.finalize()
    if AES_BACKEND == "pycryptodome":
        return CryptoAES.new(key, CryptoAES.MODE_CBC, iv).encrypt(data)
    raise HongguoPluginError("缺少 AES 实现：需要 cryptography 或 pycryptodome")


def _rol64(x: int, n: int) -> int:
    x &= _M64
    n &= 63
    return ((x << n) | (x >> (64 - n))) & _M64 if n else x


def _ror64(x: int, n: int) -> int:
    x &= _M64
    n &= 63
    return ((x >> n) | (x << (64 - n))) & _M64 if n else x


def _argus_sm3(raw: bytes) -> bytes:
    return SM3(raw).digest()


class _ArgusPb:
    """有序 protobuf 编码（字段顺序会影响签名，不能用 dict）。"""

    def __init__(self) -> None:
        self.fields: list[tuple[int, int, int, int]] = []
        self.blobs: list[bytes] = []

    def varint(self, tag: int, value: int) -> "_ArgusPb":
        self.fields.append((tag, 0, value & _M64, -1))
        return self

    def _blob(self, tag: int, raw: bytes) -> "_ArgusPb":
        self.blobs.append(raw)
        self.fields.append((tag, 2, 0, len(self.blobs) - 1))
        return self

    def utf8(self, tag: int, text: str) -> "_ArgusPb":
        return self._blob(tag, text.encode("utf-8"))

    def raw(self, tag: int, raw: bytes) -> "_ArgusPb":
        return self._blob(tag, raw)

    def nested(self, tag: int, child: "_ArgusPb") -> "_ArgusPb":
        return self._blob(tag, child.build())

    def build(self) -> bytes:
        out = bytearray()

        def put(v: int) -> None:
            v &= _M64
            while v >= 0x80:
                out.append((v & 0x7F) | 0x80)
                v >>= 7
            out.append(v)

        for tag, wire, value, index in self.fields:
            put((tag << 3) | wire)
            if wire == 0:
                put(value)
            else:
                blob = self.blobs[index]
                put(len(blob))
                out.extend(blob)
        return bytes(out)


def _simon_key_expansion(seed: list[int]) -> list[int]:
    key = list(seed) + [0] * 68
    for i in range(4, 72):
        tmp = _ror64(key[i - 1], 3) ^ key[i - 3]
        tmp ^= _ror64(tmp, 1)
        bit = (_ARGUS_SIMON_Z >> ((i - 4) % 62)) & 1
        key[i] = ((~key[i - 4]) & _M64) ^ tmp ^ bit ^ 3
    return key


def _simon_encrypt_block(x_in: int, y_in: int, key: list[int]) -> tuple[int, int]:
    x, y = x_in & _M64, y_in & _M64
    for round_key in key:
        prev = y
        f = _rol64(y, 1) & _rol64(y, 8)
        y = x ^ f ^ _rol64(y, 2) ^ round_key
        x = prev
    return x & _M64, y & _M64


def _argus_simon_encrypt(payload: bytes) -> bytes:
    seed = [int.from_bytes(_ARGUS_SIGN_KEY[i * 8:(i + 1) * 8], "little") for i in range(4)]
    key = _simon_key_expansion(seed)
    length = len(payload) // 16 * 16
    out = bytearray(length)
    for i in range(length // 16):
        block = payload[i * 16:(i + 1) * 16]
        x, y = _simon_encrypt_block(
            int.from_bytes(block[0:8], "little"),
            int.from_bytes(block[8:16], "little"), key)
        out[i * 16:i * 16 + 8] = (x & _M64).to_bytes(8, "little")
        out[i * 16 + 8:i * 16 + 16] = (y & _M64).to_bytes(8, "little")
    return bytes(out)


def _pkcs7_align(buf: bytearray) -> bytearray:
    pad = 16 - len(buf) % 16
    buf.extend(bytes([pad]) * pad)
    return buf


def _argus_sign(query: str, stub_hex: str, khronos: int, aid: int,
                device_id: str, install_id: str, rand_field: int) -> str:
    """生成 551 封装的 x-argus。"""
    body_hash = _argus_sm3(bytes(16))[:6] if not stub_hex else _argus_sm3(bytes.fromhex(stub_hex))[:6]
    query_bytes = query.encode("utf-8")
    query_hash = _argus_sm3(query_bytes)[:6] if query else _argus_sm3(bytes(16))[:6]

    bean = _ArgusPb()
    bean.varint(1, 1077940818)
    bean.varint(2, 2)
    bean.varint(3, rand_field & 0xFFFFFFFF)
    bean.utf8(4, str(aid or 1967))
    bean.utf8(5, device_id)
    bean.utf8(6, str(_ARGUS_LICENSE_ID))
    bean.utf8(7, _query_param(query, "version_name") or "")
    bean.utf8(8, "v04.04.05-ov-android")
    bean.varint(9, 134744640)
    bean.raw(10, bytes(8))
    bean.varint(11, 0)
    bean.varint(12, (khronos << 1) & 0xFFFFFFFF)
    bean.raw(13, body_hash)
    bean.raw(14, query_hash)
    bean.nested(15, _ArgusPb().varint(1, 1).varint(2, 1).varint(3, 1).varint(7, 0xC792ECCC))
    bean.utf8(16, install_id)
    bean.utf8(20, "none")
    bean.varint(21, 738)
    bean.nested(23, _ArgusPb().utf8(1, "NX551J").varint(2, 8196).varint(4, 0x80E0D800))
    bean.varint(25, 2)

    aligned = _pkcs7_align(bytearray(bean.build()))
    encrypted_pb = _argus_simon_encrypt(bytes(aligned))

    framed = _ARGUS_MAGIC + encrypted_pb + _ARGUS_TAIL
    mixed = bytearray(len(framed))
    mixed[0:8] = _ARGUS_MAGIC
    for i in range(8, len(framed)):
        mixed[i] = framed[i] ^ _ARGUS_MAGIC[i % 8]
    mixed.reverse()
    padded = _pkcs7_align(bytearray(mixed) + b"ao")
    cipher = _aes_cbc_encrypt(_ARGUS_AES_KEY, _ARGUS_AES_IV, bytes(padded))
    return base64.b64encode(bytes([0xF2, 0x81]) + cipher).decode()


def _ladon_expand_table(md5_hex: str) -> list[int]:
    table = bytearray(288)
    src = md5_hex.encode()
    table[0:min(32, len(src))] = src[0:min(32, len(src))]
    b0 = int.from_bytes(table[0:8], "little")
    b8 = int.from_bytes(table[8:16], "little")
    queue = [int.from_bytes(table[16:24], "little"), int.from_bytes(table[24:32], "little")]
    for i in range(34):
        x8 = (_ror64(b8, 8) + b0) & _M64
        x8 ^= i
        queue.append(x8)
        x8 ^= _rol64(b0, 3)
        for j in range(8):
            table[(i + 1) * 8 + j] = (x8 >> (j * 8)) & 0xFF
        b0 = x8
        b8 = queue.pop(0)
    return [int.from_bytes(table[i * 8:(i + 1) * 8], "little") for i in range(36)]


def _ladon_encrypt_block(table: list[int], data: bytes, at: int) -> bytes:
    d0 = int.from_bytes(data[at:at + 8], "little")
    d1 = int.from_bytes(data[at + 8:at + 16], "little")
    for i in range(34):
        d1 = (table[i] ^ ((d0 + _ror64(d1, 8)) & _M64)) & _M64
        d0 = (d1 ^ _rol64(d0, 3)) & _M64
    return (d0 & _M64).to_bytes(8, "little") + (d1 & _M64).to_bytes(8, "little")


def _ladon_encrypt(khronos: int, license_id: int, aid: int, random_bytes: bytes) -> str:
    """生成 x-ladon（34 轮 ARX 自定义分组密码）。"""
    plain = "%d-%d-%d" % (khronos, license_id, aid)
    md5_hex = hashlib.md5(random_bytes + str(aid).encode()).hexdigest()
    table = _ladon_expand_table(md5_hex)
    size = len(plain)
    new_size = size + (16 - size % 16)
    buf = bytearray([new_size - size]) * new_size
    buf[0:size] = plain.encode()
    out = bytearray(new_size)
    for i in range(new_size // 16):
        out[i * 16:i * 16 + 16] = _ladon_encrypt_block(table, bytes(buf), i * 16)
    return base64.b64encode(random_bytes + bytes(out)).decode()


def _query_param(query: str, name: str) -> str | None:
    """按 Go url.Values.Get 语义取 query 参数。"""
    for part in query.split("&"):
        eq = part.find("=")
        key = part if eq < 0 else part[:eq]
        if key == name:
            return "" if eq < 0 else part[eq + 1:]
    return None


def _signing_body_bytes(data: Any, data_type: str | None = None) -> bytes:
    """取出真正参与签名的请求体字节。"""
    if not data:
        return b""
    if isinstance(data, bytes):
        return data
    if isinstance(data, str):
        return data.encode("utf-8")
    if data_type and "json" in str(data_type).lower():
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _core_sixgod(url: str, params: Mapping[str, Any], devices: Mapping[str, Any], data: Any, header: Mapping[str, Any]) -> tuple[dict[str, str], str]:
    data_type = str(header.get("content-type", header.get("Content-Type", "")))
    xg_rand = random.randint(0, 0xFFFF)
    encrypted_url, url_params = _get_params_encrypturl(url, params, devices)
    khronos = int(time.time())
    encoded_query = _url_encode(url_params)
    # ★ 必须是真签名：占位值会让上游恒定回 HTTP 200 + 0 字节。
    try:
        _aid = int(str(devices.get("aid") or 8662))
    except (TypeError, ValueError):
        _aid = 8662
    _did = str(devices.get("device_id") or url_params.get("device_id") or "")
    _iid = str(devices.get("install_id") or devices.get("iid") or "")
    _body_raw = _signing_body_bytes(data, data_type)
    _stub_hex = hashlib.md5(_body_raw).hexdigest() if _body_raw else ""
    values = {
        "khronos": str(khronos),
        "ladon": _ladon_encrypt(khronos, _ARGUS_LICENSE_ID, _aid,
                                bytes(random.getrandbits(8) for _ in range(4))),
        # App 的 PlayerSigner 里 install_id 固定传空串，保持一致
        "argus": _argus_sign(encoded_query, _stub_hex, khronos, _aid, _did, "",
                             random.randint(0, 0x7FFFFFFF)),
        "gorgon": "",
        "helios": "",
        "medusa": "",
    }
    # ★ 播放取流只认 x-argus / x-ladon / x-ss-stub 三个头。
    #   2026-11-11 实测同一 query/body：去掉 medusa+gorgon+helios → 200 + 24KB；
    #   带上这三个 → 200 + 0 字节。此前"上游改版"的判断全是被这条掩盖的。
    _slim = ("/player/" in url) or ("video_model" in url)
    if not _slim:
        values["gorgon"] = _encrypt_gorgon(data, encoded_query, khronos, xg_rand, data_type)
        values["helios"] = _encrypt_helios(khronos, 0)
        values["medusa"] = _gen_medusa(encrypted_url, url_params, devices, data, khronos, data_type)
    signs = {
        "x-ladon": values["ladon"], "x-khronos": values["khronos"],
        "x-argus": values["argus"],
    }
    if not _slim:
        signs["x-gorgon"] = values["gorgon"]
        signs["x-helios"] = values["helios"]
        signs["x-medusa"] = values["medusa"]
    if data:
        signs["x-ss-stub"] = _json_body_md5(data, data_type)
    result_headers = {str(key).lower(): str(value) for key, value in header.items()}
    result_headers.update(signs)
    if devices.get("ua"):
        result_headers["user-agent"] = str(devices["ua"])
    result_headers["x-tt-dt"] = str(devices.get("x_tt_dt", ""))
    return result_headers, encrypted_url

# ---------------------------------------------------------------- 账号云数据
# 观看记录 / 收藏 / 预约：与取流同一套签名(x-argus/x-ladon/x-ss-stub)，只多一个 Cookie。
# 已实测：不带 Cookie 时三类接口都回 code=0 + 空列表（匿名态），
# 带登录 Cookie 才回真实数据 —— 所以"同步"的前提就是扫码登录成功。
def _acc_cache_clear() -> None:
    with _ACC_LOCK:
        _ACC_CACHE.clear()


def _acc_cached(key, ttl, fetch):
    """账号列表短缓存：云数据变化慢，来回切分类不该每次都打上游。空结果不缓存。"""
    now = time.time()
    with _ACC_LOCK:
        hit = _ACC_CACHE.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    value = fetch()
    if value:
        with _ACC_LOCK:
            _ACC_CACHE[key] = (time.time(), value)
            if len(_ACC_CACHE) > 24:
                for old in sorted(_ACC_CACHE, key=lambda k: _ACC_CACHE[k][0])[:8]:
                    _ACC_CACHE.pop(old, None)
    return value


def _acc_int(value) -> int:
    try:
        return int(float(value or 0))
    except (TypeError, ValueError):
        return 0


def _acc_stamp(value) -> int:
    """秒/毫秒混着来：小于 1e10 的当秒处理。"""
    number = _acc_int(value)
    if 1 <= number <= 9999999999:
        number *= 1000
    return max(number, 0)


def _acc_clock(ms: int) -> str:
    if not ms:
        return ""
    try:
        return time.strftime("%m-%d %H:%M", time.localtime(ms / 1000.0))
    except Exception:
        return ""


def _acc_clean_url(value) -> str:
    text = _text(value)
    if text.startswith("//"):
        text = "https:" + text
    elif text.startswith("http://"):
        text = "https://" + text[len("http://"):]
    return text


def _acc_badge(row) -> str:
    if not isinstance(row, Mapping):
        return ""
    for key in ("episode_cnt", "episode_count", "drama_chapter_number"):
        count = _acc_int(row.get(key))
        if count > 0:
            return "全 %d 集" % count
    return ""


def _acc_tags(row) -> str:
    schema = row.get("category_schema") if isinstance(row, Mapping) else None
    if isinstance(schema, str):
        try:
            schema = json.loads(schema)
        except Exception:
            return _text((row or {}).get("category"))
    if isinstance(schema, list):
        names = [_text(item.get("name")) for item in schema[:5] if isinstance(item, Mapping)]
        return " · ".join(name for name in names if name)
    return ""


def _acc_devices() -> dict[str, str]:
    """账号接口用的设备身份；cookie 必须来自扫码登录，否则上游只给匿名空列表。"""
    cookie = _LOGIN.cookie_header()
    if not cookie:
        raise HongguoPluginError("未登录")
    device_id, install_id = _current_device()
    if not device_id or not install_id:
        device_id, install_id = _random_identity()
    devices = _device_config({"device_id": device_id, "install_id": install_id})
    devices["cookie"] = cookie
    token = _LOGIN.app_token()
    if token:
        devices["x_tt_token"] = token
    return devices


def _acc_call(path, params=None, body=None, gzip_body=False, timeout=15):
    """带 Cookie + 真签名请求账号接口；空响应/网络错误换主机重试一次。"""
    devices = _acc_devices()
    query = _app_params(devices)
    for key, value in (params or {}).items():
        if value is not None:
            query[key] = value
    headers = _app_headers(devices, with_body=body is not None)
    payload = None
    if body is not None:
        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if gzip_body:
            payload = gzip.compress(raw)
            headers["Content-Encoding"] = "gzip"
        else:
            payload = raw
    last_error: BaseException | None = None
    for host in ACC_HOSTS:
        try:
            signed_headers, signed_url = _core_sixgod(host + path, query, devices,
                                                      payload, headers)
            if payload is None:
                response = _http().get(signed_url, headers=signed_headers, timeout=timeout)
            else:
                response = _http().post(signed_url, headers=signed_headers,
                                        data=payload, timeout=timeout)
            if response.status_code == 200 and not response.content:
                last_error = HongguoPluginError("账号接口返回空响应，请稍后重试或重新登录")
                continue
            result = _json_response(response)
        except HongguoPluginError as exc:
            last_error = exc
            continue
        except Exception as exc:
            last_error = exc
            continue
        if not isinstance(result, Mapping):
            last_error = HongguoPluginError("账号接口返回格式异常")
            continue
        code = result.get("code")
        if code not in (0, "0", None):
            raise HongguoPluginError("账号接口不可用(%s %s)，请重新登录或稍后重试"
                                     % (code, _text(result.get("message"))))
        return result
    if isinstance(last_error, HongguoPluginError):
        raise last_error
    raise HongguoPluginError("账号接口请求失败") from last_error


def _acc_multi_detail(ids) -> dict[str, dict]:
    """剧集资料批量补全（标题/封面/简介/集数）。失败不影响主列表。"""
    ids = [str(i) for i in (ids or []) if str(i).isdigit()]
    if not ids:
        return {}
    result = _acc_call("/reading/bookapi/multi-detail/v1/",
                       {"book_id": ",".join(ids), "book_type": "2"})
    rows = result.get("data")
    if isinstance(rows, Mapping):
        rows = rows.get("book_data") or rows.get("books") or []
    if not isinstance(rows, list):
        return {}
    out: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        sid = _text(row.get("book_id") or row.get("series_id"))
        if not sid.isdigit():
            continue
        out[sid] = {
            "title": _text(row.get("book_name") or row.get("series_title")),
            "cover": _acc_clean_url(row.get("thumb_url") or row.get("cover_url")),
            "intro": _text(row.get("abstract") or row.get("series_intro")),
            "badge": _acc_badge(row),
            "tags": _acc_tags(row),
        }
    return out


def _acc_profile() -> dict[str, str]:
    def fetch():
        result = _acc_call("/reading/user/info/v1/")
        data = result.get("data")
        if not isinstance(data, Mapping):
            return {}
        uid = _text(data.get("biz_user_id") or data.get("user_id") or data.get("uid"))
        name = _text(data.get("user_name") or data.get("name") or data.get("nickname"))
        if not uid and not name:
            return {}
        return {"uid": uid, "name": name or "红果用户",
                "avatar": _acc_clean_url(data.get("avatar_url") or data.get("avatar"))}
    return _acc_cached("profile", 300, fetch)


def _acc_history(limit=50):
    """观看记录：read_progress/list(book_types=2 视频) + multi-detail 补剧名。"""
    def fetch():
        result = _acc_call("/reading/bookapi/read_progress/list/v1/",
                           {"book_types": "2", "limit": str(limit)})
        rows = result.get("video_data")
        if not isinstance(rows, list):
            data = result.get("data")
            rows = data.get("video_data") if isinstance(data, Mapping) else None
        rows = rows if isinstance(rows, list) else []
        progress = []
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            sid = _text(row.get("series_id") or row.get("book_id"))
            if not sid.isdigit():
                continue
            index = max(_acc_int(row.get("vid_index")) - 1, 0)
            progress.append({
                "id": sid,
                "vid": _text(row.get("vid")),
                "index": index,
                "pos": _acc_int(row.get("current_play_time")),
                "total": _acc_int(row.get("current_total_time")),
                "at": _acc_stamp(row.get("last_watch_time")),
                "count": _acc_int(row.get("episode_count")),
            })
        progress.sort(key=lambda item: -item["at"])
        # 上游可能不给剧名，按 id 批量补一次（失败就用 id 兜底）
        meta = {}
        try:
            meta = _acc_multi_detail([item["id"] for item in progress])
        except Exception:
            meta = {}
        out = []
        for item in progress:
            info = meta.get(item["id"]) or {}
            item["title"] = info.get("title") or ""
            item["cover"] = info.get("cover") or ""
            item["intro"] = info.get("intro") or ""
            if info.get("badge") and not item["count"]:
                item["count"] = _acc_int(info["badge"].replace("全", "").replace("集", "").strip())
            out.append(item)
        return out
    return _acc_cached("history", _ACC_CACHE_TTL, fetch)


def _acc_favorites():
    """收藏：bookshelf/video/info（视频书架，与小说书架不是同一份数据）。"""
    def fetch():
        result = _acc_call("/reading/bookapi/bookshelf/video/info/v1/")
        data = result.get("data")
        if not isinstance(data, Mapping) or "video_shelf_info" not in data:
            return []
        rows = data.get("video_shelf_info") or []
        if not isinstance(rows, list):
            return []
        seen, out = set(), []
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            video = row.get("video_data")
            if not isinstance(video, Mapping):
                video = row
            sid = _text(video.get("series_id") or row.get("series_id") or row.get("book_id"))
            title = _text(row.get("series_title") or video.get("title") or row.get("book_name"))
            if not sid.isdigit() or not title or sid in seen:
                continue
            seen.add(sid)
            count = (_acc_int(video.get("episode_cnt")) or _acc_int(video.get("episode_count"))
                     or _acc_int(row.get("episode_cnt")))
            out.append({
                "id": sid,
                "title": title,
                "cover": _acc_clean_url(row.get("series_cover_url") or video.get("cover")
                                        or video.get("cover_url") or video.get("thumb_url")
                                        or row.get("thumb_url")),
                "intro": _text(row.get("series_intro") or video.get("video_desc")
                               or row.get("abstract")),
                "badge": ("全 %d 集" % count) if count > 0 else "",
                "tags": _acc_tags(row),
                "at": _acc_stamp(row.get("collect_time")),
            })
        out.sort(key=lambda item: -item["at"])
        return out
    return _acc_cached("favorites", _ACC_CACHE_TTL, fetch)


def _acc_reservations(online=True):
    """预约：subscribe/list/v0；is_online 区分已上线/待上线两栏（上游是两份数据）。"""
    def fetch():
        result = _acc_call("/reading/user/subscribe/list/v0/", {
            "offset": "0", "limit": "30",
            "is_online": "true" if online else "false",
            "tab_type": "13", "subscribe_order_type": "0",
            "swipe_type": "0", "need_calendar_schema": "false",
            "subscribe_offset": "0",
        })
        data = result.get("data")
        rows = (data.get("subscribe_items") if isinstance(data, Mapping) else None) or []
        if not isinstance(rows, list):
            return []
        seen, out = set(), []
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            video = row.get("subscribe_data")
            if not isinstance(video, Mapping):
                video = row.get("video_data")
            if not isinstance(video, Mapping):
                video = row
            sid = _text(video.get("series_id") or row.get("series_id") or row.get("book_id"))
            title = _text(row.get("series_title") or video.get("title") or row.get("book_name")
                          or row.get("name"))
            if not sid.isdigit() or not title or sid in seen:
                continue
            flag = row.get("is_online")
            if isinstance(flag, str):
                flag = flag.strip().lower() in ("1", "true", "yes")
            elif flag is not None:
                flag = bool(flag)
            if flag is not None and bool(flag) != bool(online):
                continue
            seen.add(sid)
            out.append({
                "id": sid,
                "title": title,
                "cover": _acc_clean_url(row.get("series_cover_url") or video.get("cover")
                                        or video.get("cover_url") or video.get("thumb_url")),
                "intro": _text(video.get("video_desc") or row.get("abstract")
                               or row.get("item_desc")),
                "badge": _acc_badge(video) or _acc_badge(row) or ("已上线" if online else "待上线"),
                "text": _text(row.get("expected_rec_text")),
                "at": _acc_stamp(row.get("schedule_publish_time")),
            })
        if online:
            # 集数缺失的用 multi-detail 补一次；失败就保留"已上线"
            ids = [item["id"] for item in out if item["badge"] == "已上线"][:30]
            if ids:
                try:
                    meta = _acc_multi_detail(ids)
                    for item in out:
                        badge = (meta.get(item["id"]) or {}).get("badge")
                        if badge:
                            item["badge"] = badge
                except Exception:
                    pass
        return out
    return _acc_cached("resv:%d" % (1 if online else 0), _ACC_CACHE_TTL, fetch)


# ---------------------------------------------------------------- 弹幕
# 红果的"弹幕"就是评论接口里带时间轴的那批评论(comment_type=20)。实测(2026-11-12):
#   POST https://api5-normal-lq.fqnovel.com/novel/commentapi/comment/list/<vid>/v1/?<设备参数>
#   body: business_param.book_id=<series_id> / start_offset_time=<毫秒窗口起点>
#         comment_source=601 / comment_type=20 / count<=90 / group_id=<vid> / group_type=30
#   返回 data.data_list[].comment.expand.offset_time(毫秒) + .common.content.text
#   extra.next_query_danmaku_list_time = 下一窗起点; 空窗且它 >0 说明已到片尾。
# 签名与取流同一套: x-argus(551) + x-ladon(34 轮 ARX) + x-ss-stub。
# 实测这个接口反而**不能**带 gorgon/medusa/helios(与播放取流同一条规律), 故手搓头,
# 不走 _core_sixgod 那套(免得被 _slim 判据漏掉而多带三个头)。
#
# 下发方式对齐壳子自身的内置源(runtime/sky/index.js 里 bilibili 源):
#   playerContent -> extra.danmaku = "http://127.0.0.1:<port>/hg_dm?...&fmt=xml"
# 另外同时给 TVBox 标准的顶层 danmaku 列表, 壳子 Dart 侧
# normalizePlayInfo -> parseDanmakuUrls 会递归收集所有 key 含 danmaku 的值。
_DM_ENABLED = True
_DM_HOST = "api5-normal-lq.fqnovel.com"
# 新版弹幕接口只认六神完整签名；老手搓 argus/ladon 恒回 Code 110001。
_DM_HOSTS = ("api5-normal-sinfonlinea.fqnovel.com", "api5-normal-sinfonlineb.fqnovel.com",
             "api5-normal-lq.fqnovel.com", "api5-normal-hl.fqnovel.com")
_DM_SIX = {"on": True}
_DM_MIN_GAP = 0.28          # 两次弹幕请求最小间隔，削峰防网关限流
_DM_POST_LOCK = threading.Lock()
_DM_POST_LAST = 0.0
_DM_WINDOW_MS = 30000       # 每个取数窗口(毫秒)
_DM_MAX_WINDOWS = 24        # 24 窗 = 12 分钟, 短剧整集足够
_DM_PAGE_SIZE = 90          # 上游单页上限, 再大不回更多
_DM_TTL = 1800              # 弹幕缓存有效期(秒)
_DM_WAIT = 12.0             # /hg_dm 最多等取数多久(秒), 超时先回已取到的
_DM_LOCK = threading.RLock()
_DM_CACHE: dict[str, dict] = {}
_DM_EVENTS: dict[str, threading.Event] = {}
_DM_ERR = [""]
_DM_HIT: dict[str, float] = {}
# vid -> series_id: 评论接口的 book_id 要的是 series_id, 播放 id 里只有 vid。
# 详情页走过 _remember_series 时顺手登记, 并且落盘 —— App 重启后从历史记录
# 直接续播也还能查到(这时 detailContent 没走过, 内存表是空的)。
_DM_SERIES: dict[str, str] = {}
_DM_SERIES_OK = [False]
_DM_SERIES_FILE = "hongguo_series_map.json"
_DM_SERIES_MAX = 6000
# ★ 壳子(无名影视)只在**首次进入播放页**解析一次 playerContent 里的
#   extra.danmaku / danmaku, 之后自动切集(无感切集)复用同一播放器与弹幕控制器,
#   每集虽会重新 GET 弹幕地址, 但地址仍是第一集那个 vid。实测日志:
#     play  23:04:34 -> vid A / cenc plan vid A
#     dm hit 23:05:24 -> vid 上一集 (URL 未变)
#   所以弹幕端点不能只信 URL 里的 vid, 要以「最近一次 /hg.mp4 实际起播的集」为准:
#   每集起播都会请求本机流且 query 带 vid, 这是最可靠的当前集信号。
#   重新进入播放页时 URL 会被重新解析成用户所点那一集, 与流 vid 相同, 不会误判。
_DM_STREAM: dict = {"vid": "", "t": 0.0, "warm": ""}
# 上一次 /hg_dm 请求 URL 里的 vid: 它变了就说明壳子**重新解析过弹幕地址**
# (新播放会话/换剧), 此时旧的流标记必须作废, 否则会把上次的集串过来。
_DM_LAST_REQ: dict = {"vid": ""}


def _dm_series_path() -> str:
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.getcwd()
    return os.path.join(base, _DM_SERIES_FILE)


def _dm_series_load() -> None:
    if _DM_SERIES_OK[0]:
        return
    _DM_SERIES_OK[0] = True
    try:
        with open(_dm_series_path(), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            for key, value in list(data.items())[:_DM_SERIES_MAX]:
                key, value = str(key), str(value)
                if key.isdigit() and value.isdigit():
                    _DM_SERIES[key] = value
    except Exception:
        pass


def _dm_series_save() -> None:
    try:
        rows = list(_DM_SERIES.items())[-_DM_SERIES_MAX:]
        with open(_dm_series_path(), "w", encoding="utf-8") as handle:
            json.dump(dict(rows), handle, ensure_ascii=False)
    except Exception:
        pass


def _dm_remember_series(sid: str, vids: list) -> None:
    """登记一批 vid 属于哪个 series_id(评论接口的 book_id)。"""
    sid = _text(sid).strip()
    if not sid.isdigit() or not vids:
        return
    _dm_series_load()
    changed = False
    with _DM_LOCK:
        for one in vids:
            vid = _text(one).strip()
            if vid.isdigit() and _DM_SERIES.get(vid) != sid:
                _DM_SERIES[vid] = sid
                changed = True
        if len(_DM_SERIES) > _DM_SERIES_MAX:
            for key in list(_DM_SERIES)[:-_DM_SERIES_MAX]:
                _DM_SERIES.pop(key, None)
    if changed:
        threading.Thread(target=_dm_series_save, daemon=True).start()


def _dm_series_of(vid: str) -> str:
    """vid -> series_id: 落盘表优先, 其次详情页刚记下的 _SERIES_EPS 反查。"""
    vid = _text(vid).strip()
    if not vid:
        return ""
    _dm_series_load()
    sid = _DM_SERIES.get(vid) or ""
    if sid:
        return sid
    try:
        with _SERIES_LOCK:
            for key, vids in _SERIES_EPS.items():
                if vid in vids:
                    return key
    except Exception:
        pass
    return ""


def _dm_mark_stream(vid: str) -> None:
    """本机 /hg.mp4 收到请求 = 这一集真正起播。记下当前集并后台预热它的弹幕。

    切集时弹幕 GET 通常比起播晚 20 秒左右, 这里提前把取数跑起来,
    等壳子来拉旧 URL 时基本已有数据, /hg_dm 只需等 1.5s 而不是 12s。
    """
    vid = _text(vid).strip()
    if not _DM_ENABLED or not vid.isdigit():
        return
    sid = _dm_series_of(vid)
    with _DM_LOCK:
        changed = _DM_STREAM.get("vid") != vid
        _DM_STREAM["vid"] = vid
        _DM_STREAM["t"] = time.time()
        do_warm = bool(changed and sid and _DM_STREAM.get("warm") != vid)
        if do_warm:
            _DM_STREAM["warm"] = vid
    if do_warm:
        try:
            _dm_get(vid, sid, _dm_device_id(), wait=0)
        except Exception:
            pass


def _dm_query(device_id: str) -> str:
    """评论接口的固定设备参数(对齐红果 App 7.3.9.32 / aid=8662)。"""
    return (
        "device_id=%s&ac=wifi&channel=xiaomi_8662_64&aid=8662"
        "&app_name=novelread&version_code=73932&version_name=7.3.9.32"
        "&device_platform=android&os=android&ssmix=a&device_type=23127PN0CC"
        "&device_brand=xiaomi&language=zh&os_api=34&os_version=14"
        "&manifest_version_code=73932&resolution=1200*2670&dpi=520"
        "&update_version_code=73932&host_abi=arm64-v8a&dragon_device_type=phone"
        "&pv_player=73932&compliance_status=0&need_personal_recommend=1"
        "&player_so_load=1&is_android_pad_screen=0"
    ) % device_id


def _dm_sign_headers(query: str, body: bytes, device_id: str) -> dict[str, str]:
    """手搓签名头: 只要 argus/ladon/khronos/stub, 多一个头都会被判空。"""
    ts = int(time.time())
    stub = hashlib.md5(body).hexdigest() if body else ""
    headers = {
        "x-ss-req-ticket": str(ts * 1000),
        "x-khronos": str(ts),
        "x-ladon": _ladon_encrypt(ts, _ARGUS_LICENSE_ID, 8662,
                                  bytes(random.getrandbits(8) for _ in range(4))),
        "x-argus": _argus_sign(query, stub, ts, 8662, device_id, "",
                               random.randint(1, 0x7FFFFFFF)),
    }
    if stub:
        headers["x-ss-stub"] = stub
    return headers


def _dm_device_id() -> str:
    """弹幕用它自己的设备号, 不跟取流的轮换表绑在一起。"""
    try:
        did = _current_device()[0]
    except Exception:
        did = ""
    if not did:
        try:
            did = _random_identity()[0]
        except Exception:
            did = ""
    return did


def _dm_parse_rows(data) -> tuple[list, dict]:
    """统一解析弹幕响应的 data_list / extra（六神与老签名共用）。"""
    block = data.get("data") if isinstance(data, Mapping) else None
    block = block if isinstance(block, Mapping) else {}
    items = []
    for row in block.get("data_list") or []:
        if not isinstance(row, Mapping):
            continue
        comment = row.get("comment")
        comment = comment if isinstance(comment, Mapping) else {}
        common = comment.get("common")
        common = common if isinstance(common, Mapping) else {}
        content = common.get("content")
        content = content if isinstance(content, Mapping) else {}
        text = _text(content.get("text")).strip()
        if not text:
            continue
        expand = comment.get("expand")
        expand = expand if isinstance(expand, Mapping) else {}
        offset = expand.get("offset_time")
        if offset is None:
            offset = expand.get("offset")
        try:
            ms = max(0, int(offset or 0))
        except (TypeError, ValueError):
            ms = 0
        items.append({"text": text, "ms": ms})
    extra = block.get("extra")
    return items, (extra if isinstance(extra, Mapping) else {})


def _dm_page_six(vid: str, sid: str, start_ms: int, device_id: str) -> tuple[list, dict]:
    """六神完整签名取一个时间窗弹幕（0.16.36 同源），失败返回空由调用方回落。"""
    did = str(device_id or "")
    iid = ""
    try:
        dev = _v51_dev()
        if not did.isdigit():
            did = str(dev.get("did") or "")
        iid = str(dev.get("iid") or "")
    except Exception:
        pass
    if not (did.isdigit() and iid.isdigit()):
        return [], {}
    payload = {
        "comment_source": 601, "server_channel": 1000,
        "group_id": str(vid), "group_type": 30, "comment_type": 20, "sort": 1,
        "business_param": {
            "book_id": str(sid), "start_offset_time": int(start_ms),
            "playlet_item_duration": 0, "need_danmaku_guide_type": [1, 3, 4, 2],
        },
        "count": _DM_PAGE_SIZE, "cursor": "", "aid": 8662, "compliance_status": 0,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    devices = {
        "device_id": did, "iid": iid, "install_id": iid,
        "device_brand": "Redmi", "device_model": "25053RT47C",
        "device_type": "25053RT47C", "device_manufacturer": "Xiaomi",
        "os_version": "16", "version_name": "7.4.3.32", "ua": APP_UA,
    }
    params = {
        "aid": "8662", "app_name": "novelread",
        "version_code": "74332", "version_name": "7.4.3.32",
        "manifest_version_code": "74332", "update_version_code": "74332",
        "channel": "update_64", "device_platform": "android", "os": "android",
        "ssmix": "a", "device_type": "25053RT47C", "device_brand": "Redmi",
        "language": "zh", "os_api": "36", "os_version": "16",
        "resolution": "1280*2772", "dpi": "520", "ac": "wifi",
        "device_id": did, "iid": iid,
        "_rticket": str(int(time.time() * 1000)),
    }
    headers = {
        "content-type": "application/json; charset=utf-8",
        "user-agent": APP_UA, "accept": "application/json",
        "comment-source": "601", "server-channel": "1000",
        "x-xs-from-web": "0", "sdk-version": "2",
    }
    sess = requests.Session()
    sess.trust_env = False
    global _DM_POST_LAST
    with _DM_POST_LOCK:
        _gap = _DM_MIN_GAP - (time.time() - _DM_POST_LAST)
        if _gap > 0:
            try:
                time.sleep(_gap)
            except Exception:
                pass
        _DM_POST_LAST = time.time()
    for host in _DM_HOSTS:
        try:
            base = "https://%s/novel/commentapi/comment/list/%s/v1/" % (host, vid)
            sh, su = _core_sixgod(base, params, devices, body, headers)
            response = sess.post(su, headers=sh, data=body, timeout=20)
            data = _json_response(response)
            if not isinstance(data, Mapping):
                continue
            # 上游错误码可能是大写 Code（老代码只读小写 code，把风控误当空数据）
            code = data.get("code", data.get("Code"))
            try:
                code = int(code or 0)
            except (TypeError, ValueError):
                continue
            if code != 0:
                continue
            return _dm_parse_rows(data)
        except Exception:
            continue
    return [], {}


def _dm_page(vid: str, sid: str, start_ms: int, device_id: str) -> tuple[list, dict]:
    """取一个 30s 窗口的弹幕, 返回 (items, extra)。六神优先，老签名兜底。"""
    if _DM_SIX.get("on"):
        try:
            items, extra = _dm_page_six(vid, sid, start_ms, device_id)
            if items:
                return items, extra
        except Exception:
            pass
    payload = {
        "business_param": {
            "book_id": str(sid),
            "playlet_item_duration": 0,
            "start_offset_time": int(start_ms),
        },
        "comment_source": 601,
        "comment_type": 20,
        "count": _DM_PAGE_SIZE,
        "group_id": str(vid),
        "group_type": 30,
        "server_channel": 1000,
        "sort": 1,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    query = _dm_query(device_id)
    headers = {
        "content-type": "application/json; charset=utf-8",
        "user-agent": "com.dragon.read",
        "accept": "application/json",
    }
    headers.update(_dm_sign_headers(query, body, device_id))
    url = "https://%s/novel/commentapi/comment/list/%s/v1/?%s" % (_DM_HOST, vid, query)
    session = requests.Session()
    session.trust_env = False
    response = session.post(url, data=body, headers=headers, timeout=15)
    data = _json_response(response)
    if not isinstance(data, Mapping):
        raise HongguoPluginError("弹幕接口返回非 JSON")
    # 上游拒绝时给的是大写 Code，老代码只读小写 code 会把风控误当"没弹幕"
    code = data.get("code", data.get("Code"))
    if code not in (0, "0", None):
        raise HongguoPluginError("弹幕接口 code=%s %s" % (code, data.get("message") or ""))
    return _dm_parse_rows(data)


def _dm_fetch(vid: str, sid: str, device_id: str) -> list:
    """按 30s 窗口把整集弹幕取完(4 路并发, 空窗且到片尾就停)。"""
    items: list = []
    seen: set = set()
    windows = [i * _DM_WINDOW_MS for i in range(_DM_MAX_WINDOWS)]
    empty_batches = 0
    stop = False
    try:
        import concurrent.futures as _cf
        pool = _cf.ThreadPoolExecutor(max_workers=4)
    except Exception:
        pool = None
    try:
        for base in range(0, len(windows), 4):
            if stop:
                break
            batch = windows[base:base + 4]
            if pool is None:
                results = []
                for start in batch:
                    try:
                        results.append(_dm_page(vid, sid, start, device_id))
                    except Exception as exc:
                        if not _DM_ERR[0]:
                            _DM_ERR[0] = str(exc)[:120]
                        results.append(([], {}))
            else:
                futures = [pool.submit(_dm_page, vid, sid, start, device_id)
                           for start in batch]
                results = []
                for future in futures:
                    try:
                        results.append(future.result(timeout=20))
                    except Exception as exc:
                        if not _DM_ERR[0]:
                            _DM_ERR[0] = str(exc)[:120]
                        results.append(([], {}))
            batch_empty = True
            for page, extra in results:
                if page:
                    batch_empty = False
                    for item in page:
                        key = (item["text"], item["ms"] // 500)
                        if key in seen:
                            continue
                        seen.add(key)
                        items.append(item)
                try:
                    next_ms = int(extra.get("next_query_danmaku_list_time") or 0)
                except (TypeError, ValueError):
                    next_ms = 0
                # 空窗 + 还给"下一窗起点" = 已经过了片尾, 后面的窗口不必再问
                if not page and next_ms > 0:
                    stop = True
            empty_batches = empty_batches + 1 if batch_empty else 0
            if empty_batches >= 2:
                break
    finally:
        if pool is not None:
            try:
                pool.shutdown(wait=False)
            except Exception:
                pass
    items.sort(key=lambda row: row["ms"])
    return items


def _dm_state(vid: str) -> dict:
    with _DM_LOCK:
        return dict(_DM_CACHE.get(vid) or {})


def _dm_set_state(vid: str, items: list, error: str = "") -> None:
    with _DM_LOCK:
        _DM_CACHE[vid] = {"t": time.time(), "items": items, "error": error}
        if len(_DM_CACHE) > 48:
            _DM_CACHE.pop(next(iter(_DM_CACHE)), None)
        event = _DM_EVENTS.get(vid)
    if event is not None:
        event.set()


def _dm_get(vid: str, sid: str = "", device_id: str = "", wait: float = 0.0) -> dict:
    """拿一集弹幕(缓存 + 后台单飞)。wait 秒内没取完就先回已取到的部分。"""
    vid = _text(vid).strip()
    if not vid:
        return {"items": [], "error": "missing vid"}
    sid = _text(sid).strip() or _dm_series_of(vid)
    if not sid:
        # 没有 series_id 时上游只会回 103001, 别浪费请求
        return {"items": [], "error": "no series_id"}
    with _DM_LOCK:
        state = dict(_DM_CACHE.get(vid) or {})
        if state and (time.time() - float(state.get("t") or 0)) < _DM_TTL:
            return state
        event = _DM_EVENTS.get(vid)
        need_spawn = event is None or event.is_set()
        if need_spawn:
            event = threading.Event()
            _DM_EVENTS[vid] = event
    if need_spawn:
        def _worker():
            _DM_ERR[0] = ""
            try:
                items = _dm_fetch(vid, sid, device_id or _dm_device_id())
                _dm_set_state(vid, items, "" if items else (_DM_ERR[0] or "empty"))
            except Exception as exc:
                _dm_set_state(vid, [], str(exc)[:120])
        threading.Thread(target=_worker, daemon=True).start()
    if wait > 0:
        try:
            event.wait(wait)
        except Exception:
            pass
    return _dm_state(vid)


def _dm_rows(items: list) -> list:
    """原始弹幕(毫秒) -> 播放器行(秒 + type/color/text)。"""
    rows = []
    for item in items or []:
        if not isinstance(item, Mapping):
            continue
        text = _text(item.get("text")).strip()
        if not text:
            continue
        try:
            ms = int(item.get("ms") or 0)
        except (TypeError, ValueError):
            ms = 0
        # 保留 3 位小数: 弹幕本来就按秒散开, 抹到 0.1s 会让同屏扎堆
        rows.append({"time": round(ms / 1000.0, 3), "type": 1,
                     "color": 16777215, "text": text})
    return rows


def _dm_xml_escape(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def _dm_to_xml(chat_id: str, rows: list) -> bytes:
    """B 站 XML 弹幕: 壳子 DanmakuApi._parseXml / DanUni 都认这个格式。"""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           "<i><chatserver>hongguo</chatserver><chatid>%s</chatid>"
           "<mission>0</mission><maxlimit>99999</maxlimit><state>0</state>"
           "<real_name>0</real_name><source>k-v</source>" % _dm_xml_escape(chat_id)]
    for row in rows:
        out.append('<d p="%.3f,1,25,%d,0,0,0,0">%s</d>'
                   % (float(row["time"]), int(row["color"]), _dm_xml_escape(row["text"])))
    out.append("</i>")
    return "".join(out).encode("utf-8")


def _dm_to_json(rows: list) -> bytes:
    return json.dumps(rows, ensure_ascii=False).encode("utf-8")


def _dm_url(port: int, vid: str, sid: str) -> str:
    query = urlencode({"vid": vid, "sid": sid, "fmt": "xml"})
    return "http://127.0.0.1:%d/hg_dm?%s" % (port, query)


def _dm_payload(port: int, vid: str) -> dict:
    """给 playerContent 挂弹幕: 顶层 danmaku(TVBox 标准) + extra.danmaku(壳内置源同款)。"""
    if not _DM_ENABLED or not port or not str(vid).isdigit():
        return {}
    sid = _dm_series_of(vid)
    if not sid:
        return {}
    url = _dm_url(port, vid, sid)
    # 起播瞬间就把取数跑起来: 播放器来要弹幕时通常已经有前几窗了
    try:
        _dm_get(vid, sid, _dm_device_id(), wait=0)
    except Exception:
        pass
    return {"danmaku": [{"name": "红果弹幕", "url": url}],
            "extra": {"danmaku": url}}


def _dm_attach(result: dict, dm: dict) -> dict:
    """把弹幕字段并进 playerContent 的返回值(不覆盖源里已有的同名键)。"""
    if dm:
        result.setdefault("danmaku", dm.get("danmaku"))
        result.setdefault("extra", dm.get("extra"))
    return result


# ---------------------------------------------------------------- 设备号轮换
# 实测(2026-11-08): multi_video_model 对同一个 device_id 只放行一次取流,
# 第二次起恒定 HTTP 200 + Content-Length: 0(空 body), 且不是几分钟能恢复的限流
# —— 同一设备号 10 分钟后仍返回空, 换个全新随机设备号立刻正常。
# 这正是"播放只有 10 秒"的根因: 详情页 _probe_tiers 已经把该设备的额度用掉,
# 播放时 _stream_session 再取流就被判空 -> 回落到官网 /video/public/<vid>/360p.mp4,
# 而那条链接本身就是 10 秒试看片段。
# 对策: 一旦取流被空 body 拒绝, 立刻轮换一个新的匿名设备号并落盘复用, 再重试。
_DEVICE_LOCK = threading.RLock()
_DEVICE_STATE = {"burned": [], "current": ["", ""], "rotations": []}
_DEVICE_BURN_MAX = 32
# 轮换预算: 一小时最多换 8 个设备号。无节制地造新设备号会被上游当成异常流量,
# 连带把整个 IP 的取流接口封掉(实测封掉后连全新设备号也一直回空 body), 得不偿失。
_DEVICE_ROTATE_LIMIT = 8
_DEVICE_ROTATE_WINDOW = 3600
_REQUEST_GAP = 0.15             # 取流请求之间的最小间隔(秒)。
# 历史上因 x-argus 占位值必然回空, 才把间隔拉到 0.8s 试图规避; 真签名打通后无需再等。
_THROTTLE_UNTIL = [0.0]         # 上游回空后的全局冷却时间点
_THROTTLE_PENALTY = 2.0         # 判空一次 -> 全局冷却再加长的秒数(上限 _THROTTLE_MAX)
_THROTTLE_MAX = 12.0
_LAST_REQUEST_AT = [0.0]
# 连续判空计数: 连续换了几个设备号都还是空 body, 说明不是"设备号用尽"而是整条
# 取流接口对本机 IP 做了封禁 —— 这时候继续重试只会把封禁续期, 必须停手。
_BAN_STATE = {"streak": 0, "until": 0.0}
_BAN_STREAK_LIMIT = 4
_BAN_COOLDOWN = 600.0           # 判定被封后静默的秒数, 期间直接走试看兜底


class _DeviceThrottled(HongguoPluginError):
    """上游以空 body 拒绝该 device_id(该设备号取流额度已用尽)。"""

    def __init__(self, message: str, device_id: str = "") -> None:
        super().__init__(message)
        self.device_id = device_id




def _throttle_blocked() -> bool:
    """当前是否处于取流冷却/受限中(上一次取流被判空, 或连续判空判定为封禁)。"""
    with _DEVICE_LOCK:
        return time.time() < max(_THROTTLE_UNTIL[0], _BAN_STATE["until"])


_LOG_LOCK = threading.Lock()


def _play_log(line: str) -> None:
    """取流结果落盘: 线上排查"只播 10 秒"时直接看 hongguo_play.log。"""
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.getcwd()
    path = os.path.join(base, "hongguo_play.log")
    try:
        with _LOG_LOCK:
            if os.path.exists(path) and os.path.getsize(path) > 200 * 1024:
                os.remove(path)
            with open(path, "a", encoding="utf-8") as handle:
                handle.write("%s %s\n" % (time.strftime("%m-%d %H:%M:%S"), line))
    except Exception:
        pass


def _random_identity() -> tuple[str, str]:
    return (str(random.randint(10 ** 18, 10 ** 19 - 1)),
            str(random.randint(10 ** 18, 10 ** 19 - 1)))


def _persist_identity(device_id: str, install_id: str) -> None:
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.getcwd()
    with _DEVICE_LOCK:
        burned = list(_DEVICE_STATE["burned"])[-_DEVICE_BURN_MAX:]
    try:
        with open(os.path.join(base, DEVICE_FILE), "w", encoding="utf-8") as handle:
            # burned 一起落盘: 重启后就不必拿已用尽的设备号白撞一次空响应
            json.dump({"device_id": device_id, "install_id": install_id,
                       "burned": burned}, handle)
    except Exception:
        pass


def _current_device() -> tuple[str, str]:
    with _DEVICE_LOCK:
        return _DEVICE_STATE["current"][0], _DEVICE_STATE["current"][1]


def _is_burned(device_id: str) -> bool:
    with _DEVICE_LOCK:
        return bool(device_id) and device_id in _DEVICE_STATE["burned"]






def _pace_request() -> None:
    """取流请求之间留间隔 + 遵守全局冷却: 连发只会让上游继续回空 body。"""
    with _DEVICE_LOCK:
        now = time.time()
        wait = max(_REQUEST_GAP - (now - _LAST_REQUEST_AT[0]), _THROTTLE_UNTIL[0] - now)
        if wait > 0:
            time.sleep(min(wait, 20.0))
        _LAST_REQUEST_AT[0] = time.time()




def _device_config(config: Mapping[str, Any]) -> dict[str, str]:
    device_id = _text(config.get("device_id"))
    install_id = _text(config.get("install_id"))
    if not device_id or _is_burned(device_id):
        # 传进来的设备号已经被判空 -> 用轮换后的当前设备号
        current_id, current_iid = _current_device()
        if current_id:
            device_id, install_id = current_id, current_iid
    if not device_id or not install_id:
        raise HongguoPluginError("缺少红果 device_id/install_id 配置")
    # 登录态: 站点 ext 显式指定优先, 否则用扫码登录落盘的凭证
    cookie = _text(config.get("cookie")) or _LOGIN.cookie_header()
    token = _text(config.get("x_tt_token")) or _LOGIN.app_token()
    return {
        "device_id": device_id, "iid": install_id, "install_id": install_id,
        "device_brand": "Redmi", "device_model": "25053RT47C", "device_type": "25053RT47C",
        "device_manufacturer": "Xiaomi", "os_version": "16", "version_name": "7.1.3.32",
        "x_tt_dt": _text(config.get("x_tt_dt")),
        "sec_device_token": _text(config.get("sec_device_token")),
        "device_sec_device_token": _text(config.get("device_sec_device_token")),
        "cookie": cookie,
        "x_tt_token": token,
        "ua": APP_UA,
    }

# 取流端点 multi_video_model/v1 的空 body 有两个来源:
#   1) 路径/参数写错: 旧的 /novel/player/video_model/v1/ 已下线, 恒定 200 + 空 body;
#      多带 iid 也会被判风控, 同样空 body —— 这两种属于代码错, 重试无用;
#   2) device_id 取流额度用尽: 换新设备号即可恢复(见上面的设备号轮换)。
# 所以重试分两类: 空 body 走"换设备号", 其余(网络抖动/5xx)走短退避。
_VIDEO_MODEL_ATTEMPTS = 1        # 签名层内部已按轮次重试, 外层再叠一轮会让播放器干等
_VIDEO_MODEL_BACKOFF = 0.4
# 一次 playerContent 里"取流"允许花的时间(秒)。超过就不再试旧实现,
# 直接失败让播放器走兜底/让用户重试 —— 否则黑屏时间不可控。
_START_BUDGET = 5.0
_VIDEO_MODEL_ROTATIONS = 3      # 单次取流最多换几次设备号
# 判空后的等待序列: 上游按"短时间内的取流次数"记冷却, 立刻重发只会继续回空,
# 所以换号后按递增间隔耐心等(整个播放最多多等 ~26s, 但换来的是整集而不是 10 秒试看)。
_THROTTLE_WAITS = (3.0, 8.0, 15.0)
# 取流模型缓存: 详情页探测成功后就存下来, 播放时直接复用,
# 免掉切集/换线路时重复请求上游(还顺带省掉一次签名与握手的耗时)。
_MODEL_CACHE: dict[str, tuple] = {}
# 缓存久一点: 每多打一次上游就多烧一个设备号, 且同集重复播放不该再请求
_MODEL_CACHE_TTL = 900
_MODEL_CACHE_MAX = 32
# 分类/搜索列表缓存: 打开源和翻页会重复请求同一批数据, 短 TTL 足够省掉一半等待。
_LIST_CACHE: dict[str, tuple] = {}
_LIST_CACHE_TTL = 180
_LIST_CACHE_MAX = 64
_LIST_LOCK = threading.Lock()
# ★每页条数: 上游 landpage 的 limit 实测 18→200 耗时几乎不变(0.5~0.7s, 瓶颈在查询不在响应体),
# 直接要 36 条 —— 一屏内容翻倍, 用户实际翻页次数减半, 体感比"每次少拿一点"快得多。
_LIST_PAGE_SIZE = 36
# ★同 key 在途请求合并(singleflight): 预取线程与用户请求撞车时只打一次上游。
_LIST_INFLIGHT: dict[str, list] = {}
_LIST_INFLIGHT_LOCK = threading.Lock()
# ★翻页预取: 拿到第 N 页后后台把 N+1 页也取好, 用户点"下一页"就是 0 毫秒。
_LIST_PREFETCHING: set = set()
_LIST_PREFETCH_LOCK = threading.Lock()


def _list_cache_get(key):
    with _LIST_LOCK:
        hit = _LIST_CACHE.get(key)
        if hit and time.time() - hit[0] < _LIST_CACHE_TTL:
            return hit[1]
    return None


def _list_cache_put(key, result):
    if result is None:
        return
    with _LIST_LOCK:
        if len(_LIST_CACHE) >= _LIST_CACHE_MAX:
            _LIST_CACHE.pop(next(iter(_LIST_CACHE)), None)
        _LIST_CACHE[key] = (time.time(), result)


def _list_single(key, producer, wait=20.0):
    """同 key 并发只打一次上游：在途时后来者直接等第一批结果。

    预取线程和用户请求很容易在同一个 key 上撞车，不合并的话就是双倍上游请求、
    双倍风控风险，而且等的一方还是要等满一个 RTT。
    """
    while True:
        with _LIST_INFLIGHT_LOCK:
            slot = _LIST_INFLIGHT.get(key)
            owner = slot is None
            if owner:
                slot = [threading.Event(), None]
                _LIST_INFLIGHT[key] = slot
        if not owner:
            slot[0].wait(wait)
            if slot[1] is not None:
                return slot[1]
            # 占位的那一方失败了 -> 自己接手再来一次
            with _LIST_INFLIGHT_LOCK:
                if _LIST_INFLIGHT.get(key) is slot:
                    _LIST_INFLIGHT.pop(key, None)
            continue
        try:
            result = producer()
        except Exception:
            with _LIST_INFLIGHT_LOCK:
                _LIST_INFLIGHT.pop(key, None)
            slot[0].set()
            raise
        slot[1] = result
        with _LIST_INFLIGHT_LOCK:
            _LIST_INFLIGHT.pop(key, None)
        slot[0].set()
        return result


def _prefetch_list_page(key, producer, delay=0.25):
    """后台把下一页取好（命中缓存则跳过），用户点「下一页」就是 0 毫秒。

    和播放的「预取下一集」同一思路：把 RTT 藏在用户翻页/选片的时间里。
    """
    with _LIST_PREFETCH_LOCK:
        if key in _LIST_PREFETCHING:
            return
        _LIST_PREFETCHING.add(key)

    def run():
        try:
            if delay:
                time.sleep(delay)
            if _list_cache_get(key) is None:
                _list_cache_put(key, _list_single(key, producer))
        except Exception:
            pass
        finally:
            with _LIST_PREFETCH_LOCK:
                _LIST_PREFETCHING.discard(key)

    threading.Thread(target=run, daemon=True).start()


def _cat_cache_key(genre, page, sort, gender, theme, epoch, role, online):
    """分类页缓存键：categoryContent 与首页预热必须算出同一个 key，否则预热白做。"""
    return json.dumps(["cat", genre, page, sort, gender, theme, epoch, role, online],
                      ensure_ascii=False, sort_keys=True)


def _rank_cache_key(board, page):
    """榜单缓存键（同上：_rank_category 与 _warm_ranks 必须一致）。"""
    return json.dumps(["rank", board, page], ensure_ascii=False)


_CONN_WARMED = [False]
_CONN_WARM_LOCK = threading.Lock()


def _warm_conn():
    """后台先把官网 / 上游的 TLS 连接建立好。

    冷启动的第一次请求要现做 DNS + TLS 握手（0.2~0.4s，网络差时 1s+），
    而 bridge 在 load 模块之后、home 之前还有一小段空档，正好拿来握手。
    """
    with _CONN_WARM_LOCK:
        if _CONN_WARMED[0]:
            return
        _CONN_WARMED[0] = True

    def run():
        # 官网首页走 _http_static(无浏览器 UA), 这个连接才是首页真正要用的
        try:
            _http_static().head(SITE + "/", timeout=6)
        except Exception:
            pass
        for url in (SITE + "/", API_HOST + "/"):
            try:
                _http().head(url, headers={"User-Agent": UA}, timeout=6)
            except Exception:
                pass

    threading.Thread(target=run, daemon=True).start()


# 官网首页 SSR 的「热播」区块：一个请求 0.2~0.3s 就能铺满首页。
# 打开源时壳会先要首页，过去这里的兜底是「拿第一个分类再拉一页」——
# 那一下要多花 0.8s（最新排序是所有排序里最慢的），是「打开源慢」的主因。
_HOME_SSR_TTL = 120
_HOME_SSR_STATE: list = []
_HOME_SSR_LOCK = threading.Lock()


def _home_hot_list():
    with _HOME_SSR_LOCK:
        if _HOME_SSR_STATE and time.time() - _HOME_SSR_STATE[0] < _HOME_SSR_TTL:
            return list(_HOME_SSR_STATE[1])
    rows, seen = [], set()
    try:
        page = ((_data_static(SITE + "/").get("loaderData") or {}).get("page") or {})
        for sec in (page.get("homeSections") or []):
            for x in (sec.get("video_list") or []):
                sid = _text(x.get("series_id"))
                if not sid or sid in seen:
                    continue
                seen.add(sid)
                item = _item(x)
                if item.get("vod_id"):
                    rows.append(item)
    except Exception:
        rows = []
    if rows:
        with _HOME_SSR_LOCK:
            _HOME_SSR_STATE[:] = [time.time(), rows]
    return list(rows)
# 剧集表: 详情页把每部剧的 vid 顺序记下来, 播放时才能"边看这集边把下集取好"。
# 上游对同一 IP 的取流有 3 秒级间隔窗口, 用户连播时必然踩到 ——
# 提前在后台取好下集, 切集就是 0 毫秒命中缓存。
_SERIES_EPS: dict[str, list] = {}
_SERIES_LOCK = threading.Lock()
_PREFETCHING: set = set()
# 预取时点：太早（<5s）会跟"当前集正在供流"抢窗口 —— 历史上就是这一发把下一集
# 真正开播的那次挤成 200+空 body。改成当前集播了 18 秒后再取，那时上游早已
# 为当前集建好会话，多一发压力很小；而短剧一集 40~80s，18 秒取回还来得及。
_PREFETCH_DELAY = 18.0
# 2026-11-13 起启用：配合 `_video_model_direct` 的梯度重试，即使预取这一发被挤，
# 切集时的 7 发梯度重试也能兜住，不再是"预取反而害了切集"的旧局面。
_PREFETCH_ENABLED = True


def _remember_series(sid: str, vids: list) -> None:
    key = _text(sid).strip()
    if not key or not vids:
        return
    with _SERIES_LOCK:
        _SERIES_EPS[key] = list(vids)
        if len(_SERIES_EPS) > 24:
            _SERIES_EPS.pop(next(iter(_SERIES_EPS)), None)
    # 顺带登记弹幕映射(vid -> series_id): 评论接口的 book_id 要的是 series_id,
    # 而播放 id 里只有 vid。落盘后 App 重启续播也还查得到。
    try:
        _dm_remember_series(key, vids)
    except Exception:
        pass


def _series_neighbour(vid: str) -> str:
    """按详情页顺序找下一集（找不到返回空串）。"""
    with _SERIES_LOCK:
        for vids in _SERIES_EPS.values():
            if vid in vids:
                index = vids.index(vid)
                if index + 1 < len(vids):
                    return vids[index + 1]
                return ""
    return ""


def _prefetch_next(vid: str, config: Mapping[str, Any]) -> None:
    """后台把下一集的 video_model 先取回来（用户还在看这一集，时间充裕）。

    切集时壳子会重新来要 playerContent，命中 `_MODEL_CACHE` 就是 0 网络、
    0 秒返回 —— 这是消除"切集停顿"最直接的一招。

    两条纪律：
      1. **只打直连、只试 3 发**，不碰签名服务（已死）、不叠加 7 发梯度；
      2. 失败**绝不**写 `_DIRECT_FAIL_AT` / `_sig_breaker`，否则预取失败会把
         "马上要来的真正切集"一起拖下水。
    """
    if not _PREFETCH_ENABLED:
        return
    target = _series_neighbour(vid)
    if not target:
        return
    if _MODEL_CACHE.get(target) and time.time() - _MODEL_CACHE[target][0] < _MODEL_CACHE_TTL:
        return
    with _SERIES_LOCK:
        if target in _PREFETCHING:
            return
        _PREFETCHING.add(target)

    def worker():
        try:
            # 等当前这集的请求彻底发完，再错开窗口去取下一集
            time.sleep(_PREFETCH_DELAY)
            if _MODEL_CACHE.get(target):
                return
            model = _video_model_direct(target, config,
                                        ct_hint=_EP_CT.get(target) or 0, tries=3)
            if len(_MODEL_CACHE) >= _MODEL_CACHE_MAX:
                _MODEL_CACHE.clear()
            _MODEL_CACHE[target] = (time.time(), dict(model))
            _play_log("prefetch %s ok" % target)
            # 取回 model 顺手把 CENC 计划也建掉（切集首包直接命中）
            try:
                one = _cenc_tracks(model)
                if one:
                    _warm_plan(dict(one[0][1], vid=target))
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001 - 预取失败不影响当前播放
            _play_log("prefetch %s skip(%s)" % (target, str(exc)[:50]))
        finally:
            with _SERIES_LOCK:
                _PREFETCHING.discard(target)

    threading.Thread(target=worker, daemon=True).start()


# ---------------------------------------------------------------- 签名服务
# 内置 node 源（16_manjuhongguo.js）取流的真正姿势不是"自己拼请求"，
# 而是让**签名服务下发一个已经签好名的请求包**（url + headers + body），
# 客户端只负责执行这一跳。请求体内是官方 App 的设备令牌，所以不会被判风控。
#
#   注册：POST /device/v1/hongguo/prepare  -> {registration_token, request(签名包)}
#         执行 request -> 得到 device_register 响应
#         POST /device/v1/hongguo/complete {registration_token,status_code,response_base64}
#         -> {profile_token}
#   取流：POST /sign/v1/hongguo/play {vid, content_type, profile_token}
#         -> {data:{method,url,headers,body_base64,expires_at_ms}}  执行即可
#
# 实测结论（内置 node 源的策略同此）：
#   · 一个 profile_token 只放行约 1~2 次取流，之后恒回 200 + 0 字节；
#   · 判空后重新注册设备，新的令牌通常立刻可用；
#   · 但短时间内频繁"注册+取流"会把整条 IP 打进分钟级冷却（此时换令牌也空）。
#   所以只做 2 轮（与 node 源 executeHongguoPlay 的 2 次循环一致），失败就快速退回，
#   别把配额和冷却都浪费在无谓重试上。
HG_SIGN_API = "http://211.101.237.42:8788"
HG_SIGN_CLIENT = "java-client"
# 一次取流允许花的总时长(秒)。每次"换令牌"都要重新注册设备(约 1.5s),
# 不设预算时实测会滚到 17~19s, 用户看到的就是"点开半天不动"。
_SIGNED_PLAY_BUDGET = 4.0
HG_SIGN_SECRET = "7683cfa39c6fc5e700b34ffc022eea016a85c6ff641b70cc1c9f1bd09b0b6f92"
HG_PROFILE_FILE = "hongguo_profile.json"
HG_SIGN_TIMEOUT = 10
HG_PLAY_ROUNDS = 2
HG_PLAY_WAITS = (0.0, 3.0)
_HG_PROFILE = {"token": "", "expires": 0, "spent": False}
_HG_LOCK = threading.RLock()
_HG_FAIL_AT = [0.0]              # 上次取流彻底失败的时间（用于详情页提示）
# 直连的健康度：3 发都回空才算"直连坏了"，熔断只是防止每集白等 0.5s。
# 2026-11-10 晚起新路径基本不再整段失效，所以冷却从 180s 缩到 20s。
# 2026-11-11 上游换签名（MedusaV5）后旧签名全被拒：连续 2 次整轮失败就进
# 15 分钟静默期，期间直接走试看兜底，避免播放器反复黑屏 + 给上游刷无效请求。
_DIRECT_FAIL_AT = [0.0]
_DIRECT_COOLDOWN = 20.0
# 2026-11-13：直连的"回空"是**成簇**出现的 —— 单发约 1/5 空，但"连打 3 发全空"
# 实测占 273 次播放里的 70 次（26%），远高于独立事件的概率，说明撞上的是一段
# 几百毫秒到几秒的风控/调度窗口。3 发全部挤在 2 秒内打完，正好整段落在窗口里。
# 改成「快打 3 发 + 拉开间隔补 4 发」的梯度重试：偶发靠快打，窗口靠等。
# 每发前等待（秒），按 attempt 取；最坏总耗时约 5.2s，仍远好于回落 10 秒试看。
_DIRECT_TRIES = 7
_DIRECT_WAITS = (0.0, 0.12, 0.25, 1.2, 0.6, 2.0, 0.8)
# 签名服务（8788）2026-11-11 起恒回 HTTP 400，实测 46 次失败里 13 次是纯超时、
# 每次都白等 1~2 秒。连续失败 2 次就静默 30 分钟，别再让它拖慢每一集。
_SIG_BREAKER = {"until": 0.0, "strikes": 0}
_SIG_BREAKER_STRIKES = 2
_SIG_BREAKER_SECONDS = 1800.0
# 签名服务的"限频探测"：直连已经重试 7 发（约 5s）之后，再让它超时一次
# （`_SIGNED_PLAY_BUDGET=4s`，两轮最多 8s）会把一集的黑屏拖到 9~13 秒。
# 既然 8788 恒回 400，就 30 分钟只探测一次 —— 保留"服务恢复"的可能，
# 又不会让每一集都为它买单。
_SIGNED_PROBE = {"at": 0.0}
_SIGNED_PROBE_GAP = 1800.0


def _sig_breaker_active() -> bool:
    return time.time() < _SIG_BREAKER["until"]


def _sig_breaker_strike() -> None:
    _SIG_BREAKER["strikes"] += 1
    if _SIG_BREAKER["strikes"] >= _SIG_BREAKER_STRIKES and not _sig_breaker_active():
        _SIG_BREAKER["until"] = time.time() + _SIG_BREAKER_SECONDS
        _play_log("取流连续 %d 轮全失败 -> 静默 %d 分钟, 期间直接走兜底"
                  % (_SIG_BREAKER["strikes"], int(_SIG_BREAKER_SECONDS // 60)))


def _sig_breaker_reset() -> None:
    _SIG_BREAKER["strikes"] = 0
    _SIG_BREAKER["until"] = 0.0
    # 有成功就打开探测闸门：下次直连失败时仍会试一次签名，别把它永久关死
    _SIGNED_PROBE["at"] = 0.0


def _direct_healthy() -> bool:
    """直连最近是否刚整轮失败过。

    **注意语义**：这里只用来决定"要不要加重试力度"，不再是"跳过直连"。
    以前冷却期直接跳过直连去撞签名服务，而签名服务已下线 → 100% FAIL，
    这才是"切集停顿很久"的主因（20 秒窗口内所有播放请求必失败）。
    """
    at = _DIRECT_FAIL_AT[0]
    return not at or (time.time() - at) > _DIRECT_COOLDOWN

_EP_CT: dict[str, int] = {}      # vid -> content_type（详情接口带回来，播放时透传）
_EP_CT_FILE = "hongguo_ct.json"  # 落盘：宿主重载进程后仍知道哪集是漫剧(1001)
_EP_CT_READY = [False]
_HG_SEARCH_CTX: dict[str, tuple] = {}   # 关键词 -> (search_id, passback) 搜索翻页上下文


def _ep_ct_load() -> None:
    if _EP_CT_READY[0]:
        return
    _EP_CT_READY[0] = True
    try:
        with open(_hg_profile_path().replace(HG_PROFILE_FILE, _EP_CT_FILE),
                  "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, Mapping):
            for key, value in data.items():
                try:
                    _EP_CT[str(key)] = int(value)
                except (TypeError, ValueError):
                    pass
    except Exception:
        pass


def _ep_ct_save() -> None:
    try:
        with open(_hg_profile_path().replace(HG_PROFILE_FILE, _EP_CT_FILE),
                  "w", encoding="utf-8") as handle:
            json.dump(_EP_CT, handle)
    except Exception:
        pass


class _HgSignUnavailable(HongguoPluginError):
    """签名服务本身不可用（网络/5xx/协议变更），此时才值得退回旧的直连实现。"""


class _HgExpiredEnvelope(HongguoPluginError):
    """签名包已过期（expires_at_ms 已到），重新签一次即可。"""


def _hg_sign(path: str, payload: Any) -> dict[str, Any]:
    """调用签名服务。签名串：POST\\n{path}\\n\\n{sha256(body)}\\n{ts}\\n{nonce}\\n{client}"""
    body = json.dumps(payload if payload is not None else {},
                      ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ts = str(int(time.time() * 1000))
    nonce = binascii.hexlify(os.urandom(16)).decode("ascii")
    raw = "POST\n%s\n\n%s\n%s\n%s\n%s" % (
        path, hashlib.sha256(body).hexdigest(), ts, nonce, HG_SIGN_CLIENT)
    sign = hmac.new(HG_SIGN_SECRET.encode("utf-8"), raw.encode("utf-8"),
                    hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Huolong-Client": HG_SIGN_CLIENT,
        "X-Huolong-Time": ts,
        "X-Huolong-Nonce": nonce,
        "X-Huolong-Sign": sign,
    }
    # 签名调用不消耗取流额度，偶发 403/连接抖动值得短退避重试 ——
    # 直接掉到兜底就是用户看到的"有时能播有时不能"。
    resp = None
    reason = ""
    for attempt in range(3):
        if attempt:
            time.sleep(0.5 * attempt)
        try:
            resp = _http().post(HG_SIGN_API + path, data=body, headers=headers,
                                timeout=HG_SIGN_TIMEOUT)
        except Exception as exc:  # noqa: BLE001 - 网络层全部按可重试处理
            reason = "签名服务不可达: %s" % exc
            continue
        if resp.status_code == 200:
            break
        reason = "签名服务 HTTP %s" % resp.status_code
        if resp.status_code not in (403, 429, 500, 502, 503, 504):
            break
        resp = None
    if resp is None or resp.status_code != 200:
        raise _HgSignUnavailable(reason or "签名服务不可用")
    try:
        data = resp.json()
    except ValueError as exc:
        raise _HgSignUnavailable("签名服务返回非 JSON") from exc
    if str(data.get("code")) != "0":
        raise HongguoPluginError("签名服务拒绝: %s"
                                 % (data.get("message") or data.get("code")))
    return data


def _hg_decode_body(body: bytes, encoding: str) -> bytes:
    """上游/签名包可能带 content-encoding，node 源也是手动解的。"""
    label = _text(encoding).lower()
    if not body:
        return body
    try:
        if "br" in label:
            try:
                import brotli  # type: ignore
                return brotli.decompress(body)
            except Exception:
                return body
        if "gzip" in label or (len(body) > 2 and body[0] == 0x1F and body[1] == 0x8B):
            return gzip.decompress(body)
        if "deflate" in label:
            return zlib.decompress(body)
    except Exception:
        return body
    return body


_HG_REQ_LOCK = threading.Lock()
_HG_REG_GUARD = threading.Lock()
_HG_LAST_REQ = [0.0]# 实测：上游对同一 IP 的请求有 ~3 秒级的自适应间隔窗口。
# 1.5s 内连发必回 HTTP 200 + 0 字节，而 3.3s 后同一枚令牌又能成功。
# 所以所有打红果的请求都要串行 + 拉开间隔，否则重试只会把窗口撞得更死。
_HG_MIN_GAP = 1.8


def _hg_throttle(min_gap: float = None) -> None:
    """串行化上游请求，并保证两次请求之间至少 min_gap 秒。"""
    gap = _HG_MIN_GAP if min_gap is None else min_gap
    with _HG_REQ_LOCK:
        wait = _HG_LAST_REQ[0] + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _HG_LAST_REQ[0] = time.time()


def _hg_execute(env: Mapping[str, Any], timeout: int = 25) -> tuple:
    """执行签名包里的真实上游请求，返回 (状态码, 解压后的 body)。"""
    method = str(env.get("method") or "GET").upper()
    url = _text(env.get("url"))
    if not url:
        raise HongguoPluginError("签名包缺少上游地址")
    headers = dict(env.get("headers") or {})
    data = None
    if method == "POST":
        if env.get("body_base64"):
            try:
                data = base64.b64decode(str(env["body_base64"]))
            except Exception as exc:
                raise HongguoPluginError("签名包 body 解码失败") from exc
        else:
            data = _text(env.get("body")).encode("utf-8")
    _hg_throttle()
    resp = _http().request(method, url, headers=headers, data=data, timeout=timeout)
    body = _hg_decode_body(resp.content or b"",
                           str(resp.headers.get("content-encoding") or ""))
    return resp.status_code, body


def _hg_ensure_fresh(env: Mapping[str, Any]) -> None:
    try:
        expires = int(env.get("expires_at_ms") or 0)
    except (TypeError, ValueError):
        expires = 0
    if expires and expires <= int(time.time() * 1000) + 500:
        raise _HgExpiredEnvelope("签名包已过期")


def _hg_is_profile_err(exc: BaseException | None) -> bool:
    text = str(exc or "").lower()
    return ("profile token" in text or "device token" in text
            or "token expired" in text)


def _hg_auth_loss(status: int, body: bytes) -> bool:
    """与 node 源一致的判据：空 body 或 401/403 视为令牌失效。"""
    return (not body) or status in (401, 403)


def _hg_profile_path() -> str:
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.getcwd()
    return os.path.join(base, HG_PROFILE_FILE)


def _hg_profile_load() -> tuple:
    """读缓存令牌 + 过期时间 + 是否已被用掉。"""
    try:
        with open(_hg_profile_path(), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        return "", 0, False
    if not isinstance(data, Mapping):
        return "", 0, False
    token = _text(data.get("profile_token"))
    try:
        expires = int(data.get("expires_at") or 0)
    except (TypeError, ValueError):
        expires = 0
    return token, expires, bool(data.get("spent"))


def _hg_profile_save(token: str, expires: int = 0, spent: bool = False) -> None:
    try:
        with open(_hg_profile_path(), "w", encoding="utf-8") as handle:
            json.dump({"profile_token": token, "expires_at": int(expires or 0),
                       "spent": bool(spent), "at": int(time.time())}, handle)
    except Exception:
        pass


def _hg_profile_clear(expected: str = "") -> None:
    """清令牌。带 expected 时只在仍是那枚令牌时才清（对齐 node 的 clearHongguoProfile）。"""
    with _HG_LOCK:
        if expected and _HG_PROFILE["token"] and expected != _HG_PROFILE["token"]:
            return
        _HG_PROFILE["token"] = ""
        _HG_PROFILE["expires"] = 0
        _HG_PROFILE["spent"] = False
    try:
        os.remove(_hg_profile_path())
    except Exception:
        pass


def _hg_mark_spent() -> None:
    """标记当前令牌已被上游用掉。

    实测：拿"上一集用过的令牌"再去取流，上游会回 HTTP 200 + 0 字节，而这一次
    空请求是有代价的 —— 它会把这个 IP 打进短时窗口，导致紧跟着的重试也全空。
    日志里"第一集能播、第二集只剩 10 秒"就是这个链条：
    旧令牌 -> 空 -> 重注册 -> 还是空。所以取流成功后立刻标记，下次直接换新令牌。
    """
    with _HG_LOCK:
        token = _HG_PROFILE["token"]
        expires = int(_HG_PROFILE.get("expires") or 0)
        if not token or _HG_PROFILE["spent"]:
            return
        _HG_PROFILE["spent"] = True
    _hg_profile_save(token, expires, True)


def _hg_register() -> str:
    """注册一个 App 设备，拿到 profile_token（取流额度随设备走）。"""
    # 单飞 + 入口复查：并发/连环调用只真正注册一次。
    # 上游每注册一次会让旧令牌作废，连环注册等于自己踩自己（对齐 node 的 registerPromise）。
    with _HG_REG_GUARD:
        with _HG_LOCK:
            alive = _HG_PROFILE["token"]
            alive_exp = int(_HG_PROFILE.get("expires") or 0)
            alive_spent = bool(_HG_PROFILE.get("spent"))
        if alive and not alive_spent and alive_exp > int(time.time() * 1000) + 60000:
            return alive
        return _hg_register_inner()


def _hg_register_inner() -> str:
    last: Exception | None = None
    for _ in range(2):
        try:
            prepared = _hg_sign("/device/v1/hongguo/prepare", {})
            data = prepared.get("data") or {}
            reg_token = _text(data.get("registration_token"))
            env = data.get("request") or {}
            if not reg_token or not isinstance(env, Mapping):
                raise HongguoPluginError("设备注册准备数据为空")
            _hg_ensure_fresh(env)
            status, body = _hg_execute(env)
            if not (200 <= status < 300) or not body:
                raise HongguoPluginError("设备注册请求失败(HTTP %s)" % status)
            done = _hg_sign("/device/v1/hongguo/complete", {
                "registration_token": reg_token,
                "status_code": status,
                "content_encoding": "",
                "response_base64": base64.b64encode(body).decode("ascii"),
            })
            entry = done.get("data") or {}
            token = _text(entry.get("profile_token"))
            if not token:
                raise HongguoPluginError("设备注册未返回 profile_token")
            try:
                expires = int(entry.get("expires_at_ms") or 0)
            except (TypeError, ValueError):
                expires = 0
            with _HG_LOCK:
                _HG_PROFILE["token"] = token
                _HG_PROFILE["expires"] = expires
                _HG_PROFILE["spent"] = False
            _hg_profile_save(token, expires, False)
            _play_log("register ok token=%s..." % token[:8])
            return token
        except _HgExpiredEnvelope as exc:
            last = exc
            continue
        except Exception as exc:
            last = exc
    raise last or HongguoPluginError("红果设备注册失败")


def _hg_profile_token(force: bool = False) -> str:
    """令牌可复用；但一旦被上游用掉（spent）就直接换新的，绝不再拿它去试探。

    只剩 60 秒寿命时同样提前换新（node 源同样逻辑）。
    """
    if force:
        _hg_profile_clear()
        return _hg_register()
    with _HG_LOCK:
        token = _HG_PROFILE["token"]
        expires = int(_HG_PROFILE.get("expires") or 0)
        spent = bool(_HG_PROFILE.get("spent"))
    if not token:
        token, expires, spent = _hg_profile_load()
        with _HG_LOCK:
            _HG_PROFILE["token"] = token
            _HG_PROFILE["expires"] = expires
            _HG_PROFILE["spent"] = bool(spent)
    if token and not spent and not (expires and expires <= int(time.time() * 1000) + 60000):
        return token
    if token:
        _hg_profile_clear(token)
    return _hg_register()


def _hg_execute_signed(provider: str, action: str, payload: Mapping[str, Any],
                       deadline: float = 0.0) -> tuple:
    """对齐 node 的 hgSigner.execute：判空/401 就换令牌重来，最多 2 轮 × 2 次。

    deadline（绝对时间戳）非 0 时，每轮/每次执行前都先看表：到点就走人。
    取流链路的重试组合起来能滚到十几秒，光靠外层判超时是拦不住的
    （一轮内部自带 2 次注册，一次注册 1.5s）。
    """
    needs = provider in ("hongguo", "hongguobook")
    rounds = 2 if needs else 1
    last: Exception | None = None
    for outer in range(rounds):
        if deadline and time.time() > deadline:
            raise last or HongguoPluginError("签名请求超时")
        token = _hg_profile_token() if needs else ""
        retry = False
        for _ in range(2):
            if deadline and time.time() > deadline:
                raise last or HongguoPluginError("签名请求超时")
            try:
                body_in = dict(payload or {})
                if needs:
                    body_in["profile_token"] = token
                signed = _hg_sign("/sign/v1/%s/%s" % (provider, action), body_in)
                env = signed.get("data") or {}
                if not isinstance(env, Mapping) or not env.get("url"):
                    raise HongguoPluginError("签名服务未返回请求包")
                _hg_ensure_fresh(env)
                status, body = _hg_execute(env)
                if needs and _hg_auth_loss(status, body) and outer == 0:
                    retry = True
                    break
                if needs and not _hg_auth_loss(status, body):
                    # 上游吃掉了这枚令牌：立刻标记，别让下一集拿它去撞空响应
                    _hg_mark_spent()
                return status, body
            except _HgExpiredEnvelope as exc:
                last = exc
                continue
            except Exception as exc:
                last = exc
                if needs and outer == 0 and _hg_is_profile_err(exc):
                    retry = True
                    break
                raise
        if retry:
            _play_log("token 失效 -> 换令牌重试")
            _hg_profile_clear(token)
            continue
    raise last or HongguoPluginError("签名请求失败")


def _hg_content_type(video_id: str, hint: int = 0) -> int:
    """content_type 必须**原样透传**（实测有 1 / 1001 / 1004 …）。

    曾经这里加了 `ct in (1, 1001)` 白名单，把 1004（真人短剧）压成 1，
    结果取流恒回 HTTP 200 + 0 字节，播放回落官网 10 秒试看 ——
    "第一集能播、第二集只剩 10 秒"就是这么来的。node 源是 `hgPage(ct,1)` 直传。

    hint 来自 play id 里内嵌的类型（对齐 node 的 hgPlayId），优先级最高。
    """
    try:
        if hint and int(hint) > 0:
            return int(hint)
    except (TypeError, ValueError):
        pass
    _ep_ct_load()
    raw = _EP_CT.get(_text(video_id).split("@")[0].strip())
    try:
        ct = int(raw)
    except (TypeError, ValueError):
        return 1
    return ct if ct > 0 else 1


def _hg_play_id(vid: str, ct: int = 0) -> str:
    """对齐 node 的 hgPlayId：把 {vid, content_type} 一起 base64 进播放 id。

    这样播放时永远带着详情页给的原始类型，不依赖进程内的 content_type 表
    （表在 App 重载后可能缺项，缺项就会退化成 1 → 1004 那类剧必空响应）。
    """
    payload = {"vid": _text(vid).strip()}
    try:
        value = int(ct or 0)
    except (TypeError, ValueError):
        value = 0
    if value > 0:
        payload["content_type"] = value
    return base64.b64encode(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")


def _hg_parse_play_id(text: str) -> tuple:
    """解析播放 id。返回 (vid, content_type)。

    node 的 play id 是 base64(JSON)；老版本的纯 vid（纯数字）也照旧兼容。
    """
    raw = _text(text).strip()
    if not raw:
        return "", 0
    if "{" in raw or raw.endswith("=") or len(raw) > 20:
        try:
            blob = base64.b64decode(raw + "=" * (-len(raw) % 4))
            obj = json.loads(blob.decode("utf-8"))
            if isinstance(obj, Mapping) and _text(obj.get("vid")):
                try:
                    ct = int(obj.get("content_type") or 0)
                except (TypeError, ValueError):
                    ct = 0
                return _text(obj.get("vid")).strip(), (ct if ct > 0 else 0)
        except Exception:  # noqa: BLE001 - 不是 base64 JSON 就当纯 vid
            pass
    return raw, 0


def _hg_play_ok(status: int, body: bytes) -> bool:
    if not (200 <= status < 300) or not body:
        return False
    try:
        payload = json.loads(body.decode("utf-8", "replace"))
    except ValueError:
        return False
    if str(payload.get("code", -1)) != "0":
        return False
    entry = payload.get("data") or {}
    return isinstance(entry, Mapping) and bool(entry.get("video_model"))


def _hg_signed_play(video_id: str, ct_hint: int = 0) -> dict[str, Any]:
    """对齐 node 的 executeHongguoPlay，但**最多只打 1 发取流**。

    2026-11-10 实测：上游把"取流"压到了「每条 IP 每分钟左右只放一次」——
    上一发成功后紧跟着换新令牌再取，一样回 HTTP 200 + 0 字节。
    旧实现为此叠了外层 2 轮 × 内层 2 轮重试，一次起播能滚到 17~19 秒黑屏，
    最后还是回落 360p 试看。现在一次空就直接失败，让播放器尽快走兜底。
    """
    vid = _text(video_id).split("@")[0].strip()
    if not vid:
        raise HongguoPluginError("缺少 vid")
    content_type = _hg_content_type(vid, ct_hint)
    last = ""
    started = time.time()
    # 第 1 发：_hg_execute_signed 内部已含"空响应/401 -> 换令牌再取"的两轮
    for attempt in range(2):
        if attempt and time.time() - started > _SIGNED_PLAY_BUDGET:
            # 已经烧了太久: 继续换令牌只会让播放器黑屏更久(实测能到 19s),
            # 快速失败让壳去走兜底/重试更划算
            _play_log("play %s 超预算(%.1fs), 停止重试" % (vid, time.time() - started))
            break
        try:
            status, body = _hg_execute_signed(
                "hongguo", "play", {"vid": vid, "content_type": content_type},
                deadline=started + _SIGNED_PLAY_BUDGET)
        except Exception as exc:
            if not _hg_is_profile_err(exc):
                raise
            last = str(exc)
            _hg_profile_clear()
            time.sleep(0.6)
            continue
        if _hg_play_ok(status, body):
            payload = json.loads(body.decode("utf-8", "replace"))
            entry = payload.get("data") or {}
            model = entry.get("video_model")
            if isinstance(model, str):
                try:
                    model = json.loads(model)
                except ValueError:
                    model = None
            if isinstance(model, Mapping):
                _HG_FAIL_AT[0] = 0.0
                _play_log("play %s -> signed ok (ct=%d, 第%d发)"
                          % (vid, content_type, attempt + 1))
                return dict(model)
        last = "HTTP %s, %d 字节" % (status, len(body or b""))
        _hg_profile_clear()
        # 200 + 空 body = 上游对这条 IP 的短时冷却（实测：同一枚令牌、刚注册的新令牌，
        # 紧跟其后全部回空；隔 40~60s 再取就正常）。这时候再撞一发只会把冷却拖长，
        # 还让播放器多黑屏 3~5s，所以第一次空就收手，交给壳走兜底/让用户重试。
        _play_log("play %s 空响(%s) -> 直接失败(取流冷却期)" % (vid, last))
        break
    _HG_FAIL_AT[0] = time.time()
    raise HongguoPluginError("签名取流失败(%s)" % (last or "unknown"))


# ------------------------------------------------------------ 签名数据链路
# TV 盒(Chaquopy)网络直连 fqnovel.com 常被 CDN 拦截，而 8788 签名服务出网正常。
# category/detail/search 优先走签名链路，签名服务不可用时回退本地直连。
def _hg_data(action: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    """走签名服务取数据接口，返回上游 JSON(已校验 code==0)。"""
    status, body = _hg_execute_signed("hongguo", action, payload)
    if not (200 <= status < 300) or not body:
        raise HongguoPluginError("签名数据接口 HTTP %s 空响应" % status)
    try:
        j = json.loads(body.decode("utf-8", "replace"))
    except ValueError as exc:
        raise HongguoPluginError("签名数据接口返回非 JSON") from exc
    if str(j.get("code", -1)) != "0":
        raise HongguoPluginError("签名数据接口拒绝: %s"
                                 % (j.get("message") or j.get("code")))
    return j


def _hg_signed_category(genre: str, page: int,
                        filters: Mapping[str, Any]) -> list:
    """8788 签名分类列表。递归收集(与 node 版 hgCollect 一致)，返回 vod 卡片。"""
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    j = _hg_data("category", {
        "scene": genre, "page": page, "offset": (page - 1) * _LIST_PAGE_SIZE,
        "limit": _LIST_PAGE_SIZE, "session_id": "",
        "filters": {k: v for k, v in dict(filters or {}).items() if v},
    })
    out = []
    seen = set()

    def walk(x):
        if isinstance(x, list):
            for c in x:
                walk(c)
        elif isinstance(x, dict):
            sid = _text(x.get("series_id") or x.get("series_id_str"))
            if sid and sid not in seen:
                title = _text(x.get("title") or x.get("series_title"))
                if title:
                    seen.add(sid)
                    cnt = x.get("episode_cnt") or 0
                    out.append({
                        "vod_id": sid,
                        "vod_name": title,
                        "vod_pic": _text(x.get("cover") or x.get("series_cover")
                                         or x.get("thumb_url")),
                        "vod_remarks": "全%s集" % cnt if cnt else _text(x.get("score")),
                    })
            for v in x.values():
                walk(v)

    walk(j.get("data") or {})
    return out


# ===================== 分季（显季） =====================
# 红果的连续剧会把每一季做成一个独立的 series_id，但它们在同一个
# 「专辑」下（详情里的 related_album_id / 官网的 season_info.series_group_id），
# 剧名则形如「某某剧第二季」。默认点进来只看得到当前那一季，
# 分季就是把同专辑的每一季各做成一条线路，按季号从低到高排。
_HG_SEASON_RE = re.compile(u"第\\s*([0-9]{1,3}|[一二三四五六七八九十]{1,3})\\s*[季部]")
_HG_CN_NUM = u"零一二三四五六七八九十"
_SEASON_CACHE: dict = {}          # album_id -> (ts, seasons)
_SEASON_CACHE_TTL = 1800          # 内存 30 分钟
_SEASON_DISK_TTL = 12 * 3600      # 磁盘 12 小时
_SEASON_LOCK = threading.Lock()
SEASON_FILE = "hongguo_seasons.json"


def _hg_cn(n) -> str:
    """数字转中文（季号命名用）。"""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return str(n)
    if n <= 10:
        return _HG_CN_NUM[n]
    if n < 20:
        return u"十" + _HG_CN_NUM[n % 10]
    if n < 100:
        return _HG_CN_NUM[n // 10] + u"十" + (_HG_CN_NUM[n % 10] if n % 10 else u"")
    return str(n)


def _hg_season_no(name) -> int:
    """从剧名解析季号：「第二季」->2，「第3部」->3，解析不到返回 0。"""
    match = _HG_SEASON_RE.search(_text(name))
    if not match:
        return 0
    token = match.group(1)
    if token.isdigit():
        return int(token)
    if token == u"十":
        return 10
    if token.startswith(u"十"):
        return 10 + (_HG_CN_NUM.index(token[1]) if len(token) > 1 else 0)
    if u"十" in token:
        head, _, tail = token.partition(u"十")
        return (_HG_CN_NUM.index(head) * 10 if head in _HG_CN_NUM else 0) + (
            _HG_CN_NUM.index(tail) if tail in _HG_CN_NUM else 0)
    return _HG_CN_NUM.index(token) if token in _HG_CN_NUM else 0


def _hg_base_name(name) -> str:
    """去掉季号后的基名，用于站内搜索其它季。"""
    return _HG_SEASON_RE.sub(u"", _text(name)).strip(u"：:·-—_ 　")


def _fill_season_meta(meta: dict, video_data: Mapping) -> None:
    """把「季号 + 专辑 id」写进 meta。两条详情通道(App 直连 / 8788 签名)都带这两个字段。"""
    if not isinstance(meta, dict) or not isinstance(video_data, Mapping):
        return
    album = _text(video_data.get("related_album_id"))
    if not album:
        info = video_data.get("season_info")
        if isinstance(info, Mapping):
            album = _text(info.get("series_group_id"))
    if album:
        meta["album_id"] = album
    try:
        index = int(video_data.get("season_index") or 0)
    except (TypeError, ValueError):
        index = 0
    if index > 0:
        meta["season_no"] = index


def _season_disk_path() -> str:
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.getcwd()
    return os.path.join(base, SEASON_FILE)


def _season_disk_load() -> dict:
    try:
        with open(_season_disk_path(), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _season_disk_save(data: dict) -> None:
    try:
        if len(data) > 40:
            # 只留最新的 20 组，避免缓存文件无限长
            keys = sorted(data, key=lambda k: float((data.get(k) or {}).get("ts") or 0))
            for key in keys[: len(data) - 20]:
                data.pop(key, None)
        with open(_season_disk_path(), "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
    except Exception:
        pass


def _hg_search_candidates(keyword, pages=1) -> list:
    """站内搜索候选 [(series_id, 剧名), ...]，只用于分季，失败返回 []。"""
    out = []
    seen = set()
    try:
        for page in range(1, max(1, int(pages)) + 1):
            data = _search_api(keyword, page) or {}
            for item in (data.get("searchList") or []):
                if not isinstance(item, Mapping):
                    continue
                vd = item.get("video_data") if isinstance(item.get("video_data"), Mapping) else {}
                csid = _text(vd.get("series_id") or item.get("series_id"))
                if not csid.isdigit() or csid in seen:
                    continue
                seen.add(csid)
                out.append((csid, _text(item.get("name") or vd.get("series_title"))))
            if not data.get("hasMore"):
                break
    except Exception:
        pass
    return out


def _season_fetch(sid: str) -> dict:
    """拉一季的详情（独立设备号），返回 {sid,no,title,vids,ct,...}，失败 None。

    只打详情接口，不碰取流接口，所以不消耗播放额度；每季用新设备号，
    避免同一设备短时间内连续打同一个后端。
    """
    try:
        did, iid = _random_identity()
        config = _device_config({"device_id": did, "install_id": iid})
        meta, eps = _app_episode_detail(sid, config)
        if not eps:
            return None
        vids = []
        cts = {}
        for item in eps:
            _, _, ep = str(item).partition("$")
            vid = ep.replace(EPISODE_PREFIX, "")
            if not vid:
                continue
            vids.append(vid)
            cts[vid] = _EP_CT.get(vid) or 0
        if not vids:
            return None
        return {
            "sid": _text(sid),
            "no": int(meta.get("season_no") or 0) if isinstance(meta, Mapping) else 0,
            "title": _text((meta or {}).get("title")),
            "vids": vids,
            "cts": cts,
            "ct": cts.get(vids[0]) or 0,
            "album": _text((meta or {}).get("album_id")),
            "cover": _text((meta or {}).get("cover")),
            "intro": _text((meta or {}).get("intro")),
            "actors": _text((meta or {}).get("actors")),
            "remarks": _text((meta or {}).get("remarks")),
        }
    except Exception:
        return None






def _hg_signed_detail(sid: str) -> tuple:
    """8788 签名剧集详情。返回与 _app_episode_detail 对齐的 (meta, eps)。"""
    j = _hg_data("detail", {"series_id": str(sid)})
    vd = (j.get("data") or {}).get("video_data") or {}
    if not vd:
        return None, []
    meta = {
        "title": _text(vd.get("series_title") or vd.get("title")),
        "cover": _text(vd.get("series_cover") or vd.get("cover")),
        "intro": _text(vd.get("series_intro") or vd.get("video_desc")),
        "remarks": ("全%s集" % vd.get("episode_cnt")) if vd.get("episode_cnt") else "",
    }
    _fill_season_meta(meta, vd)
    actors = [str(c.get("nickname")) for c in (vd.get("celebrities") or [])
              if isinstance(c, dict) and c.get("nickname")]
    meta["actors"] = ",".join(actors)
    eps = []
    for e in (vd.get("video_list") or []):
        vid = _text(e.get("vid"))
        if not vid:
            continue
        try:
            idx = int(e.get("vid_index") or 0)
        except (TypeError, ValueError):
            idx = 0
        title = "第%d集" % (idx if idx else len(eps) + 1)
        # 记下每集的 content_type(1=短剧, 1001=漫剧), 播放走签名接口时要原样带上
        try:
            _EP_CT[vid] = int(e.get("content_type") or vd.get("content_type") or 1)
        except (TypeError, ValueError):
            _EP_CT[vid] = 1
        eps.append((idx, "%s$%s%s" % (title, EPISODE_PREFIX, vid)))
    eps.sort(key=lambda x: x[0] if x[0] else 0)
    if eps:
        _ep_ct_save()
    return meta, [s for _, s in eps]


def _hg_signed_search(kw: str, page: int) -> dict[str, Any]:
    """8788 签名搜索。返回与 _search_api 兼容的
    {searchList, totalCount, totalPages}，卡片结构对齐 _search_item 的输入。

    翻页靠上游回传的 search_id/passback：第 1 页拿回后缓存，后续页带回。"""
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    cached = _HG_SEARCH_CTX.get(kw) if page > 1 else None
    j = _hg_data("search", {
        "keyword": kw, "page": page, "offset": (page - 1) * 18,
        "count": 18,
        "search_id": cached[0] if cached else "",
        "passback": cached[1] if cached else "",
    })
    rows = []
    seen = set()

    def walk(x):
        if isinstance(x, list):
            for c in x:
                walk(c)
        elif isinstance(x, dict):
            sid = _text(x.get("series_id") or x.get("series_id_str"))
            if sid and sid not in seen:
                title = _text(x.get("title") or x.get("series_title")
                              or x.get("series_name"))
                if title:
                    seen.add(sid)
                    rows.append({
                        "keyword": sid,
                        "video_data": {
                            "series_id": sid,
                            "series_title": title,
                            "series_cover": _text(x.get("cover") or x.get("series_cover")
                                                   or x.get("thumb_url")),
                            "series_intro": _text(x.get("series_intro")
                                                  or x.get("sub_title")),
                            "episode_cnt": x.get("episode_cnt") or 0,
                        },
                    })
            for v in x.values():
                walk(v)

    walk(j)
    # 缓存本响应带回的翻页上下文，供下一页使用
    new_sid = _find_first_str(j, "search_id")
    new_pb = _find_first_str(j, "passback")
    if page == 1:
        _HG_SEARCH_CTX[kw] = (new_sid, new_pb)
        if len(_HG_SEARCH_CTX) > 32:
            _HG_SEARCH_CTX.clear()
    elif new_sid or new_pb:
        old_sid, old_pb = _HG_SEARCH_CTX.get(kw, ("", ""))
        _HG_SEARCH_CTX[kw] = (new_sid or old_sid, new_pb or old_pb)
    return {"searchList": rows, "totalCount": len(rows),
            "totalPages": 1 if rows else 0}


def _find_first_str(x: Any, key: str) -> str:
    """在嵌套 JSON 里取第一个非空字符串值（search_id/passback 位置不固定）。"""
    if isinstance(x, list):
        for c in x:
            v = _find_first_str(c, key)
            if v:
                return v
    elif isinstance(x, dict):
        v = x.get(key)
        if isinstance(v, str) and v:
            return v
        for val in x.values():
            v = _find_first_str(val, key)
            if v:
                return v
    return ""


def _hg_blocked(seconds: float = 300.0) -> bool:
    """刚才取流是否彻底失败（上游限流），用于详情页提前提示。"""
    at = _HG_FAIL_AT[0]
    return bool(at) and (time.time() - at) < seconds


def _video_model(video_id: str, config: Mapping[str, Any],
                 attempts: int = _VIDEO_MODEL_ATTEMPTS,
                 backoff: float = _VIDEO_MODEL_BACKOFF,
                 ct_hint: int = 0) -> dict[str, Any]:
    key = _text(video_id).split("@")[0].strip()
    hit = _MODEL_CACHE.get(key)
    if hit and time.time() - hit[0] < _MODEL_CACHE_TTL:
        return dict(hit[1])
    last: Exception | None = None
    if int(ct_hint or 0) == 1001:
        attempts = 1
    for attempt in range(max(1, attempts)):
        try:
            model = _video_model_once(video_id, config, ct_hint)
        except Exception as exc:   # 网络抖动/JSON 异常都短退避重试一次
            last = exc
            if attempt + 1 < attempts:
                time.sleep(backoff * (attempt + 1))
            continue
        if len(_MODEL_CACHE) >= _MODEL_CACHE_MAX:
            _MODEL_CACHE.clear()
        _MODEL_CACHE[key] = (time.time(), dict(model))
        return model
    raise HongguoPluginError("video_model 取流失败: %s" % (last or "unknown")) from last


def _video_model_once(video_id: str, config: Mapping[str, Any],
                      ct_hint: int = 0) -> dict[str, Any]:
    """直连优先（每次换新设备号 + 换机器重打 3 发），签名服务兜底。

    2026-11-08：直连 6/6 全成功，拿它当主力最划算。
    2026-11-10 白天：老路径 multi_video_model/v1 下线，直连恒回 200+0 字节，
      只能靠签名服务（注册真机 1.5s、一枚令牌一次、整条 IP 40~60s 冷却）。
    2026-11-10 晚：换成新路径 multi_video_model/player/v1 后直连复活，
      而且不再有"一个设备号一次"的额度 —— 同一个 vid 连打 4 发全中。
      回空是偶发（约 1/5），重打一发只要 0.15s，所以直连试 3 次、换主机，
      签名服务退回纯兜底（只有 3 发都空才动它）。
    """
    started = time.time()
    # 2026-12-24: 创作者合集分集(content_type=1001) 只认官方专辑子剧三路线，不回落普通剧/官网。
    if int(ct_hint or 0) == 1001:
        _album_model = _v51_album(_text(video_id).split("@")[0].strip())
        if _album_model:
            _DIRECT_FAIL_AT[0] = 0.0
            return _album_model
        raise HongguoPluginError("合集分集取流失败(ct=1001)")
    # 2026-11-16: v0.16.5 MedusaV5 真签名已打通（medusa 字段6=license 修复，真网 6/6 成功）。
    # 它是当前唯一确认可用、且能拿到 5 档的取流路径；置于直连之前作为主力，避免直连
    # 7 发白等约 5s。V5 失败才回落到下面的直连/签名服务/legacy（保留原逻辑兜底）。
    # ===== V51-CALL-MARK =====
    # 2026-12-24: hongguo-drama 10.2.9 官方 App 动态策略 + 多节点竞速（含 1080P 全档位）。
    try:
        _race_ct = str(int(ct_hint)) if int(ct_hint or 0) > 0 else "1004"
        _race_model = _p1029_race_model(video_id, _race_ct)
        if _race_model:
            try:
                _DIRECT_FAIL_AT[0] = 0.0
            except Exception:
                pass
            return _race_model
    except Exception as _race_err:
        if getattr(_race_err, "code", "") == "NO_COMPATIBLE_SOURCE":
            raise HongguoPluginError("官方 App 动态策略已关闭全部取源入口(NO_COMPATIBLE_SOURCE)")
        try:
            _play_log("1029 race fail: %s -> v51 preload" % str(_race_err)[:70])
        except Exception:
            pass
    # 2026-12-12: v0.16.36 对齐链路（74732 + video_model/v1/ + field21=369 + flags 全零）。
    try:
        _v51_model = _v51_preload(_text(video_id).split("@")[0].strip())
        if _v51_model:
            try:
                _DIRECT_FAIL_AT[0] = 0.0
            except Exception:
                pass
            return _v51_model
    except Exception as _v51e:
        try:
            _play_log("v51 preload fail: %s" % str(_v51e)[:50])
        except Exception:
            pass
    try:
        model = _video_model_v5(video_id, config, ct_hint)
        _DIRECT_FAIL_AT[0] = 0.0
        return model
    except Exception as exc:  # noqa: BLE001
        _play_log("v5 signed fail: %s -> tab fallback" % str(exc)[:60])

    # 2026-11-21: v0.16.11 同款 GET video_tab 严格兜底。v5 POST player/v1 上游已恒回
    # 200+0 字节, 这条 GET 路径真网稳定出 5 档 h265_hvc1(正片 75s), 置于直连之前。
    try:
        model = _video_model_v5_tab(video_id, ct_hint)
        _DIRECT_FAIL_AT[0] = 0.0
        return model
    except Exception as exc:  # noqa: BLE001
        _play_log("v5 tab fail: %s -> remote signer fallback" % str(exc)[:60])

    # 2026-11-26: 本地签名(v5/v5-tab)已确认失败 -> 立刻走远程签名服务兜底。
    # 实测 1.2s 拿到完整 5 档 model（含1080p），比继续撞 7 发直连 + 30min
    # 限频探测快得多，且 profile_token 缓存 20 天后几乎零开销。
    try:
        _rm = _rs_video_model(_text(video_id).split("@")[0].strip())
        if _rm:
            _DIRECT_FAIL_AT[0] = 0.0
            _play_log("play %s -> remote signer model %d tiers"
                      % (video_id, len(_rm.get("video_list") or [])))
            return _rm
    except Exception as _rme:
        _play_log("remote signer fail: %s" % str(_rme)[:60])

    # **直连是当前唯一可用的取流路径**（8788 签名服务 2026-11-11 起恒回 HTTP 400）。
    # 以前这里会因 `_sig_breaker_active()`（15 分钟静默）或 `_direct_healthy()`
    # （失败后 20 秒冷却）**跳过直连**，直接去撞已死的签名服务 → 必 FAIL →
    # 回落 10 秒试看。这就是"切集有时停顿很久"的主因：一次三发全空之后，
    # 接下来 20 秒内的每一次播放请求都被推进这条死路。
    # 现在无论如何都先打直连，冷却期只用来**加重试力度**，不再跳过。
    tries = _DIRECT_TRIES if _direct_healthy() else _DIRECT_TRIES + 1
    try:
        model = _video_model_direct(video_id, config, ct_hint, tries=tries)
        _sig_breaker_reset()
        return model
    except _VideoModelEmpty as exc:
        _DIRECT_FAIL_AT[0] = time.time()
        _play_log("direct empty(%d发/%.1fs): %s -> signed"
                  % (tries, time.time() - started, str(exc)[:50]))
    except Exception as exc:  # noqa: BLE001 - 直连异常也退回签名
        _DIRECT_FAIL_AT[0] = time.time()
        _play_log("direct fail: %s -> signed" % str(exc)[:60])
    if _sig_breaker_active():
        # 签名服务已在静默期：再打只是多等一次超时（实测单次 1~2s，13 次纯超时）。
        raise HongguoPluginError("video_model 取流失败: 签名服务不可用(静默中)")
    if time.time() - _SIGNED_PROBE["at"] < _SIGNED_PROBE_GAP:
        # 30 分钟内已探测过并失败 —— 直连已经打了 7 发，别再叠加 4~8 秒超时。
        raise HongguoPluginError("video_model 取流失败: 签名服务已停用(限频探测)")
    _SIGNED_PROBE["at"] = time.time()
    try:
        model = _hg_signed_play(video_id, ct_hint)
        _sig_breaker_reset()
        return model
    except Exception as exc:  # noqa: BLE001 - 签名不可用/超预算都退到旧实现
        _play_log("signed fail: %s" % str(exc)[:60])
        _sig_breaker_strike()
        spent = time.time() - started
        if _sig_breaker_active():
            # 本轮正好踩到熔断线：旧实现还要先吃 _pace_request 的冷却，
            # 直接抛回去让上层立刻走兜底，别再让用户盯着黑屏。
            raise HongguoPluginError("video_model 取流失败: %s" % str(exc)[:60]) from exc
        if spent > _START_BUDGET:
            # 已经等了这么久, 旧实现前面还有 _pace_request(最长 12s 的冷却),
            # 再往下走播放器就是几十秒黑屏 —— 直接把失败抛回去。
            raise HongguoPluginError("video_model 取流失败: %s" % str(exc)[:60]) from exc
    return _video_model_legacy(video_id, config)


class _VideoModelEmpty(HongguoPluginError):
    """直连返回 HTTP 200 + 0 字节（设备号额度用尽/被判风控）。"""


def _video_model_direct(video_id: str, config: Mapping[str, Any],
                        ct_hint: int = 0, tries: int = _DIRECT_TRIES) -> dict[str, Any]:
    """直连 multi_video_model/player/v1，每次换新设备号 + 换一台接入机器。

    回空是这条接口的偶发行为，而且是**成簇**的（连打 3 发全空占 26%），
    所以按 `_DIRECT_WAITS` 做梯度重试：前几发快打覆盖偶发，后几发拉开
    间隔覆盖"风控窗口"，最后几发每发还能换到没试过的接入机器。
    """
    bare = _text(video_id).split("@")[0].strip()
    if not bare:
        raise HongguoPluginError("缺少 vid")
    content_type = _hg_content_type(bare, ct_hint)
    last = ""
    for attempt in range(max(1, tries)):
        # 梯度等待：偶发空响应靠快打，成簇的风控窗口靠拉开间隔
        if attempt:
            time.sleep(_DIRECT_WAITS[min(attempt, len(_DIRECT_WAITS) - 1)])
        device_id, install_id = _random_identity()
        try:
            _persist_identity(device_id, install_id)
        except Exception:
            pass
        devices = _device_config({"device_id": device_id, "install_id": install_id})
        # 注意：query 里绝不能出现 iid，上游见到就回空 body
        params = {
            "device_id": device_id,
            "ac": "wifi", "channel": "update_64", "aid": "8662",
            "app_name": "novelread", "version_code": "71332",
            "version_name": "7.1.3.32", "device_platform": "android",
            "os": "android", "ssmix": "a", "device_type": "25053RT47C",
            "device_brand": "Redmi", "language": "zh", "os_api": "36",
            "os_version": "16", "manifest_version_code": "71332",
            "resolution": "1280*2772", "dpi": "520",
            "update_version_code": "71332", "host_abi": "arm64-v8a",
            "dragon_device_type": "phone", "pv_player": "71332",
            "compliance_status": "0", "need_personal_recommend": "1",
            "player_so_load": "1", "is_android_pad_screen": "0",
        }
        payload = {
            "biz_param": {
                "detail_page_version": 0, "device_level": 3,
                "disable_digg_stat": False, "need_all_video_definition": True,
                "need_mp4_align": False, "use_os_player": False,
                "use_server_dns": False, "video_platform": 1024,
            },
            "mixed_video_id_map": {str(content_type): [bare]},
        }
        request_headers = {
            "User-Agent": APP_UA,
            "Accept": "application/json; charset=utf-8,application/x-protobuf",
            "Content-Type": "application/json; charset=UTF-8",
            "x-xs-from-web": "0",
            "x-ss-req-ticket": str(int(time.time() * 1000)),
            "x-tt-request-tag": "t=0;n=0",
            "sdk-version": "2", "passport-sdk-version": "50561",
            "x-vc-bdturing-sdk-version": "3.7.2.cn",
        }
        if devices.get("cookie"):
            request_headers["Cookie"] = devices["cookie"]
        if devices.get("x_tt_token"):
            request_headers["x-tt-token"] = devices["x_tt_token"]
        body = json.dumps(payload, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
        try:
            host = VIDEO_HOSTS[attempt % len(VIDEO_HOSTS)]
            headers, url = _core_sixgod("https://" + host + VIDEO_PATH, params,
                                        devices, payload, request_headers)
            response = _http().post(url, headers=headers, data=body, timeout=20)
        except Exception as exc:  # noqa: BLE001
            last = "网络异常: %s" % exc
            continue
        if response.status_code == 200 and response.content:
            model = _model_from_response(response, bare)
            if model:
                _DIRECT_FAIL_AT[0] = 0.0
                _play_log("direct %s ok (ct=%d, 设备%s, %s, 第%d发)"
                          % (bare, content_type, device_id[:8], host, attempt + 1))
                return model
            last = "video_model 为空"
        else:
            last = "HTTP %s, %d 字节" % (response.status_code,
                                         len(response.content or b""))
        _play_log("direct %s 第%d发空(%s), 换机器重试" % (bare, attempt + 1, last))
    raise _VideoModelEmpty("直连取流失败(%s)" % (last or "unknown"))


def _model_from_response(response: Any, bare: str) -> dict | None:
    """从 multi_video_model 响应里挖出 video_model（新旧两种结构都认）。"""
    try:
        payload = _json_response(response)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(payload, Mapping):
        return None
    data = payload.get("data") or {}
    if not isinstance(data, Mapping):
        return None
    raw_model: Any = data.get("video_model")
    if raw_model is None:
        entry: Any = data.get(bare)
        if entry is None:
            for value in data.values():
                if isinstance(value, Mapping) and value.get("video_model"):
                    entry = value
                    break
                if isinstance(value, list) and value and isinstance(value[0], Mapping):
                    entry = value[0]
                    break
        raw_model = entry.get("video_model") if isinstance(entry, Mapping) else None
    if isinstance(raw_model, str):
        try:
            raw_model = json.loads(raw_model)
        except ValueError:
            return None
    return dict(raw_model) if isinstance(raw_model, Mapping) else None


def _video_model_legacy(video_id: str, config: Mapping[str, Any]) -> dict[str, Any]:
    """旧实现：自己拼 App 请求裸打上游。受"设备号一次额度 + IP 限流"限制，
    只在签名服务不可达时兜底（签名可用时不要走这里，否则又只剩 10 秒试看）。"""
    with _DEVICE_LOCK:
        banned_until = _BAN_STATE["until"]
    if banned_until > time.time():
        raise _DeviceThrottled("取流接口受限(冷却中, %ds 后自动重试)"
                               % int(banned_until - time.time()), "")
    devices = _device_config(config)
    # 关键: 这里不带 iid。实测 query 里只要出现 iid(哪怕 iid==device_id),
    # 上游就判风控并回 200 + 空 body; 只带 device_id 才正常返回。
    params = {
        "device_id": devices["device_id"],
        "ac": "wifi",
        "channel": "update_64",
        "aid": "8662",
        "app_name": "novelread",
        "version_code": "71332",
        "version_name": "7.1.3.32",
        "device_platform": "android",
        "os": "android",
        "ssmix": "a",
        "device_type": "25053RT47C",
        "device_brand": "Redmi",
        "language": "zh",
        "os_api": "36",
        "os_version": "16",
        "manifest_version_code": "71332",
        "resolution": "1280*2772",
        "dpi": "520",
        "update_version_code": "71332",
        "host_abi": "arm64-v8a",
        "dragon_device_type": "phone",
        "pv_player": "71332",
        "compliance_status": "0",
        "need_personal_recommend": "1",
        "player_so_load": "1",
        "is_android_pad_screen": "0",
    }
    bare_id = _text(video_id).split("@")[0].strip()
    payload = {
        "video_id": bare_id,
        "biz_param": {
            "detail_page_version": 0,
            "device_level": 3,
            "disable_digg_stat": False,
            "need_all_video_definition": True,
            "need_mp4_align": False,
            "use_os_player": False,
            "use_server_dns": False,
            "video_platform": 1024,
        },
    }
    request_headers = {
        "User-Agent": APP_UA,
        "Accept": "application/json; charset=utf-8,application/x-protobuf",
        "Content-Type": "application/json; charset=UTF-8",
        "x-xs-from-web": "0",
        "x-ss-req-ticket": str(int(time.time() * 1000)),
        "x-tt-request-tag": "t=0;n=0",
        "sdk-version": "2",
        "passport-sdk-version": "50561",
        "x-vc-bdturing-sdk-version": "3.7.2.cn",
    }
    if devices.get("cookie"):
        request_headers["Cookie"] = devices["cookie"]
    if devices.get("x_tt_token"):
        request_headers["x-tt-token"] = devices["x_tt_token"]
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    # 这条接口当前不校验签名: 直接裸 POST 即可。
    # 先走无签名(与官方 H5 一致、最快), 万一上游重新收紧再用 x-gorgon/x-medusa 签名兜一次。
    response = None
    last_hint = ""
    empty_body = False
    for signed in (False, True):
        if signed:
            headers, url = _core_sixgod(VIDEO_URL, params, devices, payload, request_headers)
        else:
            headers, url = dict(request_headers), VIDEO_URL + "?" + _url_encode(params)
        _pace_request()
        try:
            response = _http().post(url, headers=headers, data=body, timeout=15)
        except Exception as exc:
            last_hint = "网络异常: %s" % exc
            response = None
            continue
        if response.status_code == 200 and response.content:
            break
        if response.status_code == 200 and not response.content:
            # 空 body 是"该设备号取流额度用尽/请求被判空", 换签名方式重发同样是空,
            # 白烧一次请求只会让冷却更久 —— 直接交给上层轮换设备号。
            empty_body = True
            last_hint = "HTTP 200, 0 字节"
            response = None
            break
        # 非 200(比如 4xx)才值得换签名方式再试一次
        last_hint = "HTTP %s, %d 字节" % (response.status_code, len(response.content))
        response = None
    if response is None:
        message = ("取流接口空响应(%s): 检查 device_id 是否合法、query 是否误带 iid"
                   % (last_hint or "unknown"))
        if empty_body:
            # 该设备号的取流额度已用尽 -> 交给上层换设备号重试
            raise _DeviceThrottled(message, devices.get("device_id", ""))
        raise HongguoPluginError(message)
    response_data = _json_response(response)
    data = response_data.get("data") or {}
    if not isinstance(data, Mapping):
        raise HongguoPluginError("video_model 数据为空")
    # 新端点 data = {"video_model": "<json str>", "video_width": 720, "video_height": 1280, ...}
    # 先按新结构取; 取不到再兼容旧的 map 结构。
    raw_model = data.get("video_model")
    if raw_model is None:
        entry: Any = data.get(_text(video_id).split("@")[0].strip())
        if entry is None:
            for value in data.values():
                if isinstance(value, Mapping):
                    entry = value
                    break
                if isinstance(value, list) and value and isinstance(value[0], Mapping):
                    entry = value[0]
                    break
        raw_model = entry.get("video_model") if isinstance(entry, Mapping) else None
    if isinstance(raw_model, str):
        try:
            raw_model = json.loads(raw_model)
        except ValueError as exc:
            raise HongguoPluginError("video_model JSON 无效") from exc
    if not isinstance(raw_model, Mapping):
        raise HongguoPluginError("video_model 为空")
    return dict(raw_model)

def _video_list_from_model(model: Mapping[str, Any]) -> Any:
    for key in ("video_list", "dynamic_video_list"):
        if model.get(key) is not None:
            return model[key]
    dynamic = model.get("dynamic_video")
    if isinstance(dynamic, Mapping):
        for key in ("dynamic_video_list", "video_list", "list"):
            if dynamic.get(key) is not None:
                return dynamic[key]
    video_info = model.get("video_info")
    if isinstance(video_info, Mapping):
        data = video_info.get("data")
        if isinstance(data, Mapping):
            return _video_list_from_model(data)
    data = model.get("data")
    if isinstance(data, Mapping):
        return _video_list_from_model(data)
    return None


_QUALITY_ORDER = ("2160", "1440", "1080", "720", "576", "540", "480", "360")

_PROBE_LOCK = threading.RLock()
_PROBE_STATE = {"until": 0.0, "tiers": []}
_PROBE_COOLDOWN = 90            # 探测失败后的冷却(秒); 上游取流接口常瞬时抽风, 冷太久会一直卡在 360p


def _iter_tracks(value: Any):
    """摊平 video_model 里所有含直链的轨道条目。"""
    if isinstance(value, Mapping):
        if any(k in value for k in ("main_url", "backup_url", "backup_url_1",
                                    "play_addr", "spade_a", "encrypt_info")):
            yield dict(value)
            return
        for item in value.values():
            for row in _iter_tracks(item):
                yield row
    elif isinstance(value, list):
        for item in value:
            for row in _iter_tracks(item):
                yield row


def _definition_of(item: Mapping[str, Any]) -> str:
    meta = item.get("video_meta") if isinstance(item.get("video_meta"), Mapping) else {}
    raw = _text(item.get("definition") or meta.get("definition") or "")
    m = re.search(r"(2160|1440|1080|720|576|540|480|360)", raw)
    return m.group(1) if m else ""


def _height_of(meta: Mapping[str, Any]) -> int:
    """对齐 node 的 hgHeight: 从 definition/resolution 里挑最小的合理数值。"""
    raw = "%s %s" % (_text(meta.get("definition")), _text(meta.get("resolution")))
    best = 0
    for match in re.finditer(r"(\d{3,4})", raw):
        value = int(match.group(1))
        if 240 <= value <= 4320 and (not best or value < best):
            best = value
    if best:
        return best
    try:
        width = int(meta.get("vwidth") or meta.get("width") or 0)
        height = int(meta.get("vheight") or meta.get("height") or 0)
    except (TypeError, ValueError):
        return 0
    if width > 0 and height > 0:
        return min(width, height)
    return height if height > 0 else 0


def _gear_height(value: Any) -> int:
    """从 `gear_des_key` 里取分辨率。

    形如 `0:MP4|1:encrypt|2:bytevc2|4:1080p|5:normal|...`，第 4 段就是清晰度。
    少数 CDN 响应的 video_meta 是空的（没有 definition/vwidth），但这一段一定在，
    所以它是比 video_meta 更稳的判据。
    """
    for part in _text(value).split("|"):
        key, sep, val = part.partition(":")
        if not sep or key.strip() != "4":
            continue
        matched = re.search(r"(2160|1440|1080|720|576|540|480|360)", val)
        if matched:
            return int(matched.group(1))
    return 0


# ---------------------------------------------------------------- v5: ByteVC2 兼容（加固）
# 同一部剧不同集可能用不同视频编码：老集 2:h265_hvc1，新集 2:bytevc2。
# bytevc2 是字节自研编码，通用壳子解不了 -> 视频轨黑屏、AAC 音频正常，
# 表现就是「只有声音没图像」。原实现把加密视轨统一标成 hvc1，等于错标。
# 官方 236 参考源 / h127.exe(1.2.27) 的 CompatVideoModel+compatFallbackURL
# 三方一致的修法：fallback_api 的 codec_type 改成 1，拿同档
# 1:normal + h265_hvc1 的未加密直链。
HG_CODEC_V5 = True
_QTYPE_HEIGHT = {0: 2160, 2: 1440, 1: 1080, 10: 720, 20: 540, 30: 480, 40: 360}
_PLAIN_FB: dict = {}          # vid -> fallback_api；App 重启后从 query 也能拿到


def _hg_codec_verdict(model) -> str:
    # 'bytevc2' = 确认出现私有编码；'unknown' = 全部档位没有编码标记；
    # 'normal'  = 明确的 h265_hvc1 / h264。
    # ★ 不能用 fallback_api 的 codec_type 当判据：实测第16集 5 档全
    #   h265_hvc1 却也是 codec_type=4；第2集 gear 全空却是 codec_type=3。
    rows = []
    try:
        vl = model.get("video_list") if isinstance(model, Mapping) else None
        if isinstance(vl, Mapping):
            rows = list(vl.values())
        elif isinstance(vl, (list, tuple)):
            rows = list(vl)
    except Exception:
        rows = []
    rows = [x for x in rows if isinstance(x, Mapping)]
    if not rows:
        return "unknown"
    plain = 0
    for x in rows:
        gk = str(x.get("gear_des_key") or "")
        if "bytevc2" in gk:
            return "bytevc2"
        if any(k in gk for k in ("h265_hvc1", "h264", "avc", "hvc1")):
            plain += 1
    return "normal" if plain else "unknown"




def _hg_plain_model(fb: str, timeout: int = 8, force_h264: bool = False) -> list:
    # 调 fallback_api(codec_type=1)，解析出标准 hvc1 未加密直链档位。
    # v5.1: hongguoTV-kotlin 0.16.4 实证——全档 bytevc2 时单改 codec_type=1
    # 仍返回 bytevc2，必须再带 force_codec=h264 才切到 h265_hvc1（43集 5/5 档）。
    if not fb:
        return []
    api = re.sub(r"codec_type=[0-9]+", "codec_type=1", fb)
    if "codec_type=" not in api:
        api += ("&" if "?" in api else "?") + "codec_type=1"
    if force_h264:
        if "force_codec=" in api:
            api = re.sub(r"force_codec=[^&]*", "force_codec=h264", api)
        else:
            api += ("&" if "?" in api else "?") + "force_codec=h264"
    try:
        r = _http().get(api, headers={"User-Agent": APP_UA}, timeout=timeout)
        j = r.json() if r.status_code == 200 else None
    except Exception as exc:
        _play_log("plain model FAIL %s" % str(exc)[:80])
        return []
    if not isinstance(j, Mapping):
        return []
    data = j
    for key in ("video_info", "data"):
        if isinstance(data.get(key), Mapping):
            data = data[key]
    if isinstance(data.get("data"), Mapping):
        data = data["data"]
    seed = _key_seed_from_model(j)
    raw_list = data.get("video_list") or {}
    items = list(raw_list.values()) if isinstance(raw_list, Mapping) else [
        x for x in (raw_list or []) if isinstance(x, Mapping)]
    all_bvc2 = bool(items) and all(
        "bytevc2" in str(it.get("gear_des_key") or "")
        for it in items if isinstance(it, Mapping))

    def collect(strict):
        out, seen = [], set()
        for it in items:
            gk = str(it.get("gear_des_key") or "")
            if "bytevc2" in gk or "1:encrypt" in gk:
                continue
            if strict and not any(k in gk for k in ("h265_hvc1", "h264", "avc", "hvc1")):
                continue
            raw_url = _text(it.get("main_url"))
            if not raw_url:
                continue
            url = raw_url
            if not url.startswith("http"):
                if not seed:
                    continue
                try:
                    url = _decrypt_spade_url(raw_url, seed)
                except Exception:
                    continue
            if not url.startswith("http") or url in seen:
                continue
            seen.add(url)
            qtype = _int(it.get("quality_type"))
            height = _QTYPE_HEIGHT.get(qtype, 0) or _gear_height(gk)
            name = ("%dP" % height) if height else "红果"
            out.append((name, {"src": url, "kid": "", "spade": "", "fb": fb,
                               "height": height, "alts": [],
                               "size": _int(it.get("size")),
                               "bitrate": _int(it.get("bitrate")),
                               "qtype": qtype}))
        out.sort(key=lambda pair: pair[1]["height"], reverse=True)
        return out

    found = collect(True)
    if not found:
        # 放宽：备用接口偶尔不给 gear 编码段，只要未加密且不含 bytevc2 就收
        found = collect(False)
        if found:
            _play_log("plain model relaxed -> %d 档" % len(found))
    if not found and all_bvc2 and not force_h264:
        # Kotlin 版同款兼容路径：只对「全档 bytevc2 且普通备用取不到」重试，
        # 正常集不受影响。43集实测拿到 5 档 h265_hvc1。
        _play_log("plain model all bytevc2 -> retry force_codec=h264")
        return _hg_plain_model(fb, timeout, True)
    return found




def _hg_force_api(fb: str) -> str:
    # Kotlin 0.16.4 同款：codec_type=1 + force_codec=h264。
    api = re.sub(r"codec_type=[0-9]+", "codec_type=1", fb)
    if "codec_type=" not in api:
        api += ("&" if "?" in api else "?") + "codec_type=1"
    if "force_codec=" in api:
        api = re.sub(r"force_codec=[^&]*", "force_codec=h264", api)
    else:
        api += ("&" if "?" in api else "?") + "force_codec=h264"
    return api


def _hg_compat_cenc_tracks(model, fb: str, timeout: int = 8) -> list:
    # 43 集实证：force_codec=h264 给的是 1:encrypt + h265_hvc1 的标准加密档，
    # 没有 encrypt_info，但 kid/spade_a 与原 bytevc2 档一致。
    # 因此用兼容接口取 URL，配原模型的 kid/spade 走既有 CENC 解密链。
    if not fb or not isinstance(model, Mapping):
        return []
    try:
        r = _http().get(_hg_force_api(fb), headers={"User-Agent": APP_UA}, timeout=timeout)
        j = r.json() if r.status_code == 200 else None
    except Exception as exc:
        _play_log("compat cenc model FAIL %s" % str(exc)[:80])
        return []
    if not isinstance(j, Mapping):
        return []
    data = j
    for key in ("video_info", "data"):
        if isinstance(data.get(key), Mapping):
            data = data[key]
    if isinstance(data.get("data"), Mapping):
        data = data["data"]
    seed = _key_seed_from_model(j)
    raw_list = data.get("video_list") or {}
    items = list(raw_list.values()) if isinstance(raw_list, Mapping) else [
        x for x in (raw_list or []) if isinstance(x, Mapping)]
    # 原模型按档位收集 kid/spade；全档共用时退到第一条。
    keys, any_key = {}, None
    orig = model.get("video_list") or {}
    orig_rows = list(orig.values()) if isinstance(orig, Mapping) else [
        x for x in (orig or []) if isinstance(x, Mapping)]
    for it in orig_rows:
        info = it.get("encrypt_info") if isinstance(it.get("encrypt_info"), Mapping) else {}
        kid, spade = _text(info.get("kid")), _text(info.get("spade_a"))
        if kid and spade:
            keys[_int(it.get("quality_type"))] = (kid, spade)
            any_key = any_key or (kid, spade)
    found, seen = [], set()
    for it in items:
        gk = str(it.get("gear_des_key") or "")
        if "bytevc2" in gk or not any(k in gk for k in ("h265", "hvc1", "h264", "avc")):
            continue
        raw = _text(it.get("main_url"))
        if not raw:
            continue
        url = raw
        if not url.startswith("http"):
            if not seed:
                continue
            try:
                url = _decrypt_spade_url(raw, seed)
            except Exception:
                continue
        if not url.startswith("http") or url in seen:
            continue
        qtype = _int(it.get("quality_type"))
        pair = keys.get(qtype) or any_key
        if not pair:
            continue
        seen.add(url)
        height = _QTYPE_HEIGHT.get(qtype, 0) or _gear_height(gk)
        name = ("%dP" % height) if height else "红果"
        found.append((name, {"src": url, "kid": pair[0], "spade": pair[1],
                             "height": height, "alts": [],
                             "size": _int(it.get("size")),
                             "bitrate": _int(it.get("bitrate")),
                             "qtype": qtype}))
    found.sort(key=lambda pair: pair[1]["height"], reverse=True)
    if found:
        _play_log("compat cenc model -> %d 档 h265 (force_codec=h264)" % len(found))
    return found


def _hg_plain_refresh(fb: str, name: str = "", timeout: int = 8) -> str:
    # 直链 url_expire（约 68s）过期时重新调备用接口，取同档（或最高档）新 URL。
    tracks = _hg_plain_model(fb, timeout)
    if not tracks:
        return ""
    for n, item in tracks:
        if not name or n == name:
            return item.get("src") or ""
    return tracks[0][1].get("src") or ""


def _cenc_tracks(model: Any) -> list:
    """从 video_model 收集所有可播放档位（对齐 node 的 hgVideos）。

    video_model 里每个可播放条目自带 main_url + encrypt_info.kid/spade_a，
    一次取流即可拿到全部分辨率，播放时按档位直接走本机解密代理，
    不再为"切档/换集"重复请求上游。
    """
    found = []
    seen = set()

    def walk(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                walk(item)
            return
        if not isinstance(value, Mapping):
            return
        info = value.get("encrypt_info") if isinstance(value.get("encrypt_info"), Mapping) else {}
        src = _media_url(value)
        spade = _spade_value(value)
        kid = _first(info.get("kid"), value.get("kid"))
        if src and spade and kid:
            meta = value.get("video_meta") if isinstance(value.get("video_meta"), Mapping) else {}
            height = _height_of(meta) or _gear_height(value.get("gear_des_key"))
            name = ("%dP" % height) if height else _first(
                meta.get("definition"), meta.get("quality"), "红果")
            if src not in seen:
                seen.add(src)
                found.append((name, {"src": src, "kid": kid,
                                     "spade": spade, "height": height,
                                     "alts": _media_alts(value),
                                     "size": _int(meta.get("size")),
                                     "bitrate": _int(meta.get("bitrate")),
                                     "qtype": _int(value.get("quality_type"))}))
            return
        for item in value.values():
            walk(item)

    walk(model)
    if found and all(not item.get("height") for _, item in found):
        # 少数 CDN 响应整个 video_meta 是空的（没有 definition/vwidth），
        # 此时不能靠字段定档 —— 而 video_list 的原顺序是 360→1080 **升序**，
        # 照原顺序会变成"线路写 1080P、实际播 360p"。依次用
        # 体积/码率、再退到 quality_type（1=1080、40=360，越小越清晰）排序。
        ordered = sorted(found, key=lambda p: (int(p[1].get("size") or 0),
                                              int(p[1].get("bitrate") or 0),
                                              -int(p[1].get("qtype") or 0)),
                         reverse=True)
        rescaled = []
        for index, (name, item) in enumerate(ordered):
            tier = QUALITY_TIERS[index][1] if index < len(QUALITY_TIERS) else ""
            if not tier:
                rescaled.append((name or "档%d" % (index + 1), item))
                continue
            rescaled.append(("%sP" % tier, dict(item, height=int(tier))))
        found = rescaled
    found.sort(key=lambda pair: pair[1]["height"], reverse=True)
    return found


def _album_plain_tracks(model: Any) -> list:
    """创作者合集分集(1001) 的档位：未加密(1:normal) 直链，无 kid/spade。

    对齐 0.9.4 AlbumRoute 响应：video_list 每项只有 main_url + gear_des_key/quality_type，
    spade 留空交给 /hg.mp4 直通转发。按高度降序返回 [(名, item), ...]。
    """
    found = []
    seen = set()
    def walk(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                walk(item)
            return
        if not isinstance(value, Mapping):
            return
        src = _media_url(value)
        if src and src.startswith(("http://", "https://")) and "video_list" not in value and "video_model" not in value:
            height = _gear_height(value.get("gear_des_key"))
            if not height:
                try:
                    height = int(_QTYPE_HEIGHT.get(int(value.get("quality_type") or -1), 0))
                except (TypeError, ValueError):
                    height = 0
            meta = value.get("video_meta") if isinstance(value.get("video_meta"), Mapping) else {}
            height = height or _height_of(meta)
            name = ("%dP" % height) if height else "红果"
            if src not in seen:
                seen.add(src)
                found.append((name, {"src": src, "kid": "", "spade": "",
                                     "height": height,
                                     "alts": _media_alts(value),
                                     "size": _int(meta.get("size")),
                                     "bitrate": _int(value.get("bitrate") or meta.get("bitrate")),
                                     "qtype": _int(value.get("quality_type"))}))
            return
        for item in value.values():
            walk(item)
    walk(model)
    found.sort(key=lambda pair: pair[1]["height"], reverse=True)
    return found


def _pick_track(tracks: list, want: str = "") -> tuple:
    """按清晰度挑一档：精确命中优先，否则取最接近的（同距时取高的那档）。

    tracks 已是按高度降序的 [(名字, item), ...]，want 是 `1080` 这种档位串。
    """
    if not tracks:
        return "", {}
    try:
        target = int(want)
    except (TypeError, ValueError):
        target = 0
    if target <= 0:
        return tracks[0]
    best = None
    best_gap = -1
    for name, item in tracks:
        try:
            height = int(item.get("height") or 0)
        except (TypeError, ValueError):
            height = 0
        gap = abs(height - target)
        if gap == 0:
            return name, item
        # 差距更小，或差距相同但这一档更高（宁可清晰一点也别糊）
        if best is None or gap < best_gap or (gap == best_gap and height > int(best[1].get("height") or 0)):
            best, best_gap = (name, item), gap
    return best or tracks[0]




def _quality_lines() -> list:
    """线路栏用的清晰度列表：[(显示名, 档位), ...]，从高到低。"""
    return [("%sP" % tier, tier) for _, tier in QUALITY_TIERS]


def _build_play(pairs: list, tiers: Any) -> tuple:
    """生成 vod_play_from / vod_play_url。

    pairs: [(标题, vid), ...]
      tiers 非空    -> 每档一条线路（线路栏显示清晰度），播放 id 带 `@档位`，
                       playerContent 只返回那一档地址。
      tiers is None -> 单线路 "红果┃短剧"：播放时**一次取流**带回全部清晰度，
                       由 playerContent 以 url 数组形式给出（对齐内置 node 源）。
      空列表        -> 官网 360p 试看单线路。
    """
    if tiers is None:
        play_from = PLAY_LINE
        play_url = "#".join("%s$%s%s" % (title, EPISODE_PREFIX, vid)
                            for title, vid in pairs)
    elif tiers:
        play_from = "$$$".join(name for name, _ in tiers)
        play_url = "$$$".join(
            "#".join("%s$%s%s@%s" % (title, EPISODE_PREFIX, vid, tier)
                     for title, vid in pairs)
            for _, tier in tiers)
    else:
        play_from = PLAY_LINE_PREVIEW
        play_url = "#".join("%s$%s%s" % (title, EPISODE_PREFIX, vid)
                            for title, vid in pairs)
    return play_from, play_url


def _int(value: Any) -> int:
    match = re.search(r"\d+", _text(value))
    return int(match.group()) if match else 0

def _quality(value: Any) -> str:
    text = _text(value).lower()
    match = re.search(r"(2160|1440|1080|720|576|540|480|360)", text)
    return match.group(1) if match else "1080"

def _select_quality(video_list: Any, wanted: str = "1080") -> tuple[str, dict[str, Any]]:
    def rows_from(value: Any, hinted_quality: str = "") -> list[tuple[str, dict[str, Any]]]:
        if isinstance(value, list):
            result: list[tuple[str, dict[str, Any]]] = []
            for item in value:
                result.extend(rows_from(item, hinted_quality))
            return result
        if not isinstance(value, Mapping):
            return []
        if any(
            key in value
            for key in (
                "main_url",
                "backup_url",
                "backup_url_1",
                "play_addr",
                "spade_a",
                "encrypt_info",
            )
        ):
            return [(hinted_quality, dict(value))]
        result = []
        for key, item in value.items():
            if key in {"dynamic_video", "video_info", "data"} and isinstance(item, Mapping):
                result.extend(rows_from(item, hinted_quality))
                continue
            if key in {"video_list", "dynamic_video_list", "list"}:
                result.extend(rows_from(item, _quality(key)))
                continue
            if isinstance(item, (Mapping, list)):
                result.extend(rows_from(item, _quality(key)))
        return result

    candidates = rows_from(video_list)
    rows: dict[str, dict[str, Any]] = {}
    for hinted_quality, item in candidates:
        definition = _quality(
            item.get("definition")
            or item.get("vheight")
            or (item.get("video_meta") or {}).get("definition")
            or hinted_quality
        )
        rows[definition] = item
    if not rows:
        raise HongguoPluginError("播放模型没有清晰度")
    requested = _quality(wanted)
    order = [requested] + [item for item in _QUALITY_ORDER if item != requested]
    for definition in order:
        if definition in rows:
            return definition, rows[definition]
    definition = max(rows, key=lambda item: _int(item))
    return definition, rows[definition]

def _fallback_api_value(value: Any) -> str:
    if isinstance(value, Mapping):
        return _first(
            value.get("fallback_api"),
            value.get("url"),
            value.get("api"),
            value.get("data"),
        )
    if isinstance(value, (list, tuple)):
        for item in value:
            result = _fallback_api_value(item)
            if result:
                return result
        return ""
    text = _text(value)
    if text.startswith("{"):
        try:
            decoded = json.loads(text)
        except ValueError:
            decoded = {}
        if decoded:
            return _fallback_api_value(decoded)
    return text if len(text) > 10 else ""

def _decrypt_spade_url(value: str, key_seed: bytes) -> str:
    raw = _b64(value)
    if len(raw) < 20 or raw[0] != 0xA8 or raw[2:4] != b"\x01\x00":
        raise HongguoPluginError("spade URL 头无效")
    cipher_data = raw[4 : len(raw) - (len(raw) - 4) % 16]
    if not cipher_data:
        raise HongguoPluginError("spade URL 密文为空")
    constants = bytes.fromhex(
        "4dd4c2e6b83162090e52b3c7a6733ba4"
        "1cb2462b829ab58a196b39db57177524"
        "f49baf7f08e8d68d26a72e37c1a95a2f"
        "1f05a51892aef2949732b62a38aadd58"
    )
    first = hashlib.sha512(key_seed).digest()
    second = hashlib.sha512(first + constants).digest()
    plaintext = _aes_cbc_decrypt(second[:16], second[16:32], cipher_data)
    if plaintext:
        padding = plaintext[-1]
        if 1 <= padding <= 16 and padding <= len(plaintext):
            plaintext = plaintext[:-padding]
    return plaintext.rstrip(b"\0").decode("utf-8", errors="replace")


def _key_seed_from_model(model: Mapping[str, Any]) -> bytes:
    value = _text(model.get("key_seed"))
    if value:
        return _b64(value)
    for key in ("dynamic_video", "video_info", "data"):
        nested = model.get(key)
        if isinstance(nested, Mapping):
            result = _key_seed_from_model(nested)
            if result:
                return result
    return b""
def _page(url):
    r = _http().get(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}, timeout=12)
    r.raise_for_status()
    return r.text

def _data(url):
    html = _page(url)
    m = re.search(r"(?:window\.)?_ROUTER_DATA\s*=\s*", html)
    if not m:
        return {}
    try:
        return json.JSONDecoder().raw_decode(html[m.end():])[0]
    except (ValueError, TypeError):
        return {}


def _page_static(url):
    """抓官网 SSR, 不发浏览器 UA —— 走 CDN 静态缓存, 见 _http_static 说明。"""
    r = _http_static().get(url, headers={"Accept-Language": "zh-CN,zh;q=0.9"}, timeout=12)
    r.raise_for_status()
    return r.text


def _data_static(url):
    html = _page_static(url)
    m = re.search(r"(?:window\.)?_ROUTER_DATA\s*=\s*", html)
    if not m:
        return {}
    try:
        return json.JSONDecoder().raw_decode(html[m.end():])[0]
    except (ValueError, TypeError):
        return {}

# ---------------------------------------------------------------- 搜索
# 官网 /search/<kw> 是纯前端渲染的 SPA: SSR 里只有壳, 没有 _ROUTER_DATA,
# 所以老写法(_data(SITE+"/search/"+kw))必然拿到空列表 —— 这是搜索失效的根因。
# 页面自身真正取数走的是一个免签名/免登录的 XHR 接口:
#   GET /api/search/result/?query=<kw>&page=<n>
# 返回: {"searchList":[...], "totalCount":107, "totalPages":11, "pageNum":1, "hasMore":true}
# 实测: 每页固定 10 条, 参数名就是 query + page(offset/pageNum/cursor 都无效);
#       query 超过 30 字直接 400; 页码越界/上游异常时返回 502 或退化空壳数据。
SEARCH_API = "/api/search/result/"
SEARCH_MAX_KEY = 30      # 上游对 query 长度的硬限制(超长 -> 400 invalid_query)
SEARCH_PAGE_SIZE = 10    # 上游固定每页 10 条
_SEARCH_PAGES: dict[str, int] = {}   # 关键词 -> 已见过的最大页数(上游 totalCount 会抖)


def _search_pages_hint(kw, pages):
    """同一关键词翻页时记住最大页数: 上游第 2 页的 totalCount 会莫名变小(107 -> 30),
    不兜底的话壳会以为只有 3 页而提前停止加载。"""
    old = _SEARCH_PAGES.get(kw) or 0
    pages = max(old, pages)
    if len(_SEARCH_PAGES) > 64:
        _SEARCH_PAGES.clear()
    _SEARCH_PAGES[kw] = pages
    return pages


def _search_api(keyword, page=1):
    """调用官网搜索接口, 失败/非 200 都降级成 {}。

    上游偶发 502 {"code":"upstream_unavailable"}, 实测重试一次就通, 故做 3 次尝试。
    """
    kw = _text(keyword)[:SEARCH_MAX_KEY]
    if not kw:
        return {}
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    url = "%s%s?%s" % (SITE, SEARCH_API, urlencode({"query": kw, "page": page}))
    # v0.16.24: 搜索接口拒绝缩写浏览器 UA(403 search_rejected)，必须用完整客户端 UA(VIDEO_UA)。
    headers = {
        "User-Agent": APP_UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": SITE + "/search/" + quote(kw, safe=""),
    }
    for attempt in range(3):
        try:
            r = _http().get(url, headers=headers, timeout=12)
        except Exception:
            r = None
        if r is not None and r.status_code == 200:
            try:
                data = r.json()
            except ValueError:
                return {}
            return data if isinstance(data, dict) else {}
        if r is not None and r.status_code not in (500, 502, 503, 504):
            return {}
        if attempt < 2:
            time.sleep(0.5 * (attempt + 1))
    return {}


def _search_item(x):
    """搜索结果卡片。正常项带完整 video_data; 越界页会返回 video_data 为空壳,
    此时用 keyword(= series_id)兜底, 保证点进去仍能拿到详情。"""
    x = x or {}
    vd = x.get("video_data") if isinstance(x.get("video_data"), dict) else {}
    sid = _text(vd.get("series_id")) or _text(x.get("keyword"))
    if not sid.isdigit():
        return None
    cnt = vd.get("episode_cnt") or 0
    remarks = _text(vd.get("episode_right_text")) or ("全%s集" % cnt if cnt else "")
    return {
        "vod_id": sid,
        "vod_name": _text(vd.get("series_title")) or _text(x.get("name")) or "未命名",
        "vod_pic": _text(vd.get("series_cover")) or _text(x.get("cover")) or _text(x.get("pic")),
        "vod_remarks": remarks,
        "vod_content": _text(vd.get("series_intro")),
    }


def _item(x):
    x = x or {}
    vd = x.get("video_data") if isinstance(x.get("video_data"), dict) else x
    sid = str(vd.get("series_id") or x.get("keyword") or "")
    name = str(vd.get("series_title") or vd.get("series_name") or x.get("name") or "未命名")
    count = vd.get("episode_cnt") or 0
    return {"vod_id": sid, "vod_name": name, "vod_pic": str(vd.get("series_cover") or ""),
            "vod_remarks": "全%s集" % count if count else "", "vod_content": str(vd.get("series_intro") or "")}




def _app_params(devices):
    """App 接口的公共设备参数（POST / GET 共用，缺一个上游就回 PARAM_INVALID）。"""
    return {
        "iid": devices["install_id"], "device_id": devices["device_id"], "ac": "wifi",
        "channel": "update_64", "aid": "8662", "app_name": "novelread",
        "version_code": "71332", "version_name": "7.1.3.32", "device_platform": "android",
        "os": "android", "ssmix": "a", "device_type": "25053RT47C", "device_brand": "Redmi",
        "language": "zh", "os_api": "36", "os_version": "16", "manifest_version_code": "71332",
        "resolution": "1280*2772", "dpi": "520", "update_version_code": "71332",
        "host_abi": "arm64-v8a", "dragon_device_type": "phone", "pv_player": "71332",
        "compliance_status": "0", "need_personal_recommend": "1", "player_so_load": "1",
        "is_android_pad_screen": "0",
    }


def _app_headers(devices, with_body=False):
    headers = {
        "User-Agent": APP_UA,
        "Accept": "application/json; charset=utf-8,application/x-protobuf",
        "x-xs-from-web": "0",
        "x-ss-req-ticket": str(int(time.time() * 1000)),
        "x-tt-request-tag": "t=0;n=0",
        "sdk-version": "2",
        "passport-sdk-version": "50561",
        "x-vc-bdturing-sdk-version": "3.7.2.cn",
    }
    if with_body:
        headers["Content-Type"] = "application/json; charset=UTF-8"
    if devices.get("cookie"):
        headers["Cookie"] = devices["cookie"]
    if devices.get("x_tt_token"):
        headers["x-tt-token"] = devices["x_tt_token"]
    return headers


def _api_post(path, body, config):
    """带签名的红果/番茄 App 后端 POST (与 _video_model 同套签名)。"""
    devices = _device_config(config)
    params = _app_params(devices)
    request_headers = _app_headers(devices, with_body=True)
    url = API_HOST + path
    signed_headers, signed_url = _core_sixgod(url, params, devices, body, request_headers)
    data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    response = _http().post(signed_url, headers=signed_headers, data=data, timeout=15)
    return _json_response(response)


def _api_get(path, params, config):
    """带签名的 App 后端 GET（榜单 cell/change 只吃 GET）。

    业务参数必须和公共设备参数一起进 query —— 只用设备参数会回 PARAM_INVALID，
    只带业务参数又不会返回内容，两者缺一不可。
    """
    devices = _device_config(config)
    query = _app_params(devices)
    for key, value in (params or {}).items():
        if value is not None:
            query[key] = value
    request_headers = _app_headers(devices)
    url = API_HOST + path
    signed_headers, signed_url = _core_sixgod(url, query, devices, None, request_headers)
    response = _http().get(signed_url, headers=signed_headers, timeout=15)
    return _json_response(response)



_DIR_CACHE = {}
_DIR_TTL = 600


def _directory_episodes(sid, expected=0, config=None):
    """官网详情只给 3 个试看 ID 时，用 App 匿名签名从目录接口取完整分集。

    对齐 hongguoTV v0.16.24 EpisodeDirectory：GET /reading/bookapi/directory/all_items/v/，
    code=0 + item_data_list 全数字无重复，数量不少于期望值。失败返回空列表。
    """
    sid = _text(sid)
    if not sid.isdigit():
        return []
    _hit = _DIR_CACHE.get(sid)
    if _hit and time.time() - _hit[0] < _DIR_TTL:
        return _hit[1]
    try:
        expected = int(expected or 0)
    except (TypeError, ValueError):
        expected = 0
    try:
        j = _api_get("/reading/bookapi/directory/all_items/v/",
                     {"book_id": sid, "need_version": "true"}, config or {})
        try:
            _code = int(j.get("code", j.get("Code", -1)))
        except (TypeError, ValueError):
            _code = -1
        if _code != 0:
            return []
        data = j.get("data") or {}
        rows = data.get("item_data_list") or []
        ids = [_text(x.get("item_id")) for x in rows if isinstance(x, dict)]
        if not ids or not all(x.isdigit() for x in ids) or len(set(ids)) != len(ids):
            return []
        if expected and len(ids) < expected:
            return []
        _DIR_CACHE[sid] = (time.time(), ids)
        return ids
    except Exception:
        return []


def _app_category_list(genre, page, config, sort=None, gender=None,
                       theme=None, epoch=None, role=None, online_time=None):
    """App 分类列表 (genre: short_play/comic_series/ai_series)。

    支持排序与筛选维度 (已对线上接口逐一验证):
    - sort:        ["hot_score"] 热门 / ["newest"] 最新
    - gender:      [] 全部 / ["1"] 男频 / ["0"] 女频
    - theme:       主题, 如 ["cate_1021"] (现言)
    - epoch:       背景, 如 ["cate_758"] (古代)
    - role:        设定, 如 ["cate_36"] (重生)
    - online_time: 上新时间, ["1"]/["7"]/["14"]/["30"]/["90"] (天)
    返回 vod 卡片列表。
    """
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    body = {
        "filter_ids": "", "req_scene": genre, "offset": (page - 1) * _LIST_PAGE_SIZE,
        "need_selector_panel": False, "limit": _LIST_PAGE_SIZE,
        "select_items": {
            "category_dim_epoch": epoch or [],
            "online_time": online_time or [],
            "gender": gender or [],
            "category_dim_role": role or [],
            "genre": [genre],
            "sort": sort or ["hot_score"],
            "category_dim_theme": theme or [],
        },
        "session_id": "", "req_type": "only_content", "client_req_type": 3,
    }
    j = _api_post("/reading/distribution/category/landpage/v", body, config)
    items = ((j.get("data") or {}).get("video_data")) or []
    out = []
    for it in items:
        cnt = it.get("episode_cnt") or 0
        out.append({
            "vod_id": str(it.get("series_id")),
            "vod_name": it.get("title") or "未命名",
            "vod_pic": it.get("cover") or "",
            "vod_remarks": "全%s集" % cnt if cnt else "",
        })
    return out


# ---------------------------------------------------------------- 推荐流
# 官方 App 首页「找剧」tab 的个性化推荐流 = 书城 cell/change 的一个推荐 cell：
#   tab_type=8 + cell_id=<tab8 主推荐 cell>（use_recommend=True, show_type=506）
# 卡片在 cell_view.cell_data[i].video_data[0]，带 title/cover/video_desc/
# episode_cnt/score/series_id，另有 recommend_info（JSON 串）里的算法队列 rank /
# queue_names / final_queue_name —— 这是推荐队列的铁证，不是榜单也不是分类排序。
# 2026-11-13 实测事实（都是踩过的坑）：
#   1) **Cookie 才是个性化开关**：带登录 Cookie 的两次请求彼此重合 5~6/6，
#      匿名彼此 4/6，而「登录 vs 匿名」只有 0~1/6；user_is_login 参数毫无影响。
#   2) 每页固定 6 条，limit/count/page_size 都改不了条数。
#   3) 串行带 session_id 翻 8 页 = 48 条零重复但要 6.5s；同一 session_id 并发
#      不同 offset 只要 1.4s，但页间会重复 —— 首页要一屏，用「并发 + 去重」划算。
#   4) 响应里混着「双列图文贴」(show_type 557) 和空 cell，没有 series_id 的一律丢掉。
HG_REC_PATH = "/reading/bookapi/bookmall/cell/change/v1/"
HG_REC_TAB_PATH = "/reading/bookapi/bookmall/tab/v1/"
HG_REC_CELL = "6952850996422770718"   # 常量兜底；运行时优先从 tab 接口动态取
HG_REC_TAB = "8"
HG_REC_PAGE = 6                       # 上游写死每页 6 条
# 首屏并发页数：实测 7 页只去重出 13 条、9 页 19~27 条、11 页 25 条且更稳，
# 再多不会变多（服务端窗口本来就重叠）。11 页约 2.6s。
HG_REC_FANOUT = 11
HG_REC_FILL = 30                      # 首屏目标条数（壳子 _LIST_PAGE_SIZE=36，凑一屏稍欠即可）
HG_REC_MIN = 20                       # 首屏少于这个数就再从游标后面补一批（并发去重波动大）
HG_REC_PAGE_MIN = 10                  # 翻页少于这个数就从更后面再补一批（推荐队列尾部重叠）
HG_REC_TTL = 180.0                    # 推荐流带画像 + 时间，缓存别太长
HG_REC_CELL_TTL = 21600.0             # cell_id 是运营配置，6 小时刷一次足够
REC_TID = "rec"                       # 首页分类栏第一项「推荐」：登录后走个性化流
_HG_REC_CACHE = {"t": 0.0, "rows": []}
_HG_REC_LOCK = threading.Lock()
_HG_REC_EVENT = [None]        # 在途那一批的完成信号，后到的请求直接等它
_HG_REC_CELL_STATE = {"id": HG_REC_CELL, "t": 0.0, "busy": False}
# 翻页游标 + 全局去重：并发 offset 之间会重复，靠 series_id 全局去重保证
# 「翻页不会再看到上一页的剧」；游标保证每次从那之后继续要，不会原地打转。
_HG_REC_NEXT = [0]
_HG_REC_HOME_END = [HG_REC_FANOUT * HG_REC_PAGE]   # 首页实际吃掉的 offset 上限（补批后会更大）
_HG_REC_SEEN: set = set()
_HG_REC_SEEN_MAX = 3000


def _rec_cell_refresh(config):
    """后台校准 tab8 主推荐 cell_id。

    运营会改 cell 配置，写死迟早失效；但把它放在首屏同步链上要白等 1.9s
    （tab 接口本身也是一次签名请求），所以改成「常量先顶上，后台校准」。
    """
    with _HG_REC_LOCK:
        if _HG_REC_CELL_STATE["busy"]:
            return
        _HG_REC_CELL_STATE["busy"] = True
    cell = ""
    try:
        j = _api_get(HG_REC_TAB_PATH, {}, config)
        for tab in (((j.get("data") or {}).get("tab_item")) or []):
            if str(tab.get("tab_type")) != HG_REC_TAB:
                continue
            for one in (tab.get("cell_data") or []):
                if not one.get("use_recommend"):
                    continue
                cell = _text(one.get("cell_id") or one.get("cell_id_str"))
                if cell:
                    break
            if cell:
                break
    except Exception:
        cell = ""
    with _HG_REC_LOCK:
        _HG_REC_CELL_STATE["busy"] = False
        if cell:
            if cell != _HG_REC_CELL_STATE["id"]:
                _play_log("rec cell -> %s" % cell)
            _HG_REC_CELL_STATE["id"] = cell
            _HG_REC_CELL_STATE["t"] = time.time()
        else:
            # 校准失败就 10 分钟后再试，别每次首页都打一遍
            _HG_REC_CELL_STATE["t"] = time.time() - HG_REC_CELL_TTL + 600


def _rec_cell_id(config):
    """tab8（找剧）主推荐 cell：常量立即返回，过期时丢后台校准，绝不阻塞首屏。"""
    with _HG_REC_LOCK:
        cell = _HG_REC_CELL_STATE["id"] or HG_REC_CELL
        stale = time.time() - _HG_REC_CELL_STATE["t"] > HG_REC_CELL_TTL
        busy = _HG_REC_CELL_STATE["busy"]
    if stale and not busy:
        try:
            threading.Thread(target=_rec_cell_refresh, args=(config,), daemon=True).start()
        except Exception:
            pass
    return cell


def _rec_rank(it):
    """recommend_info 里的算法 rank。解析失败排到最后，不影响出片。"""
    raw = it.get("recommend_info")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except Exception:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    try:
        return int(raw.get("rank") or 9999)
    except (TypeError, ValueError):
        return 9999


def _rec_item(it):
    """推荐卡片 → vod。封面同样是 .heic，和榜单同款，壳子本来就能显示。"""
    cnt = it.get("episode_cnt") or 0
    score = _text(it.get("score"))
    bits = []
    if score:
        bits.append("%s分" % score)
    if cnt:
        bits.append("全%s集" % cnt)
    return {"vod_id": _text(it.get("series_id")),
            "vod_name": _text(it.get("title")) or "未命名",
            "vod_pic": _text(it.get("cover")),
            "vod_remarks": " · ".join(bits),
            "vod_content": _text(it.get("video_desc") or "")}


def _rec_page(config, cell, offset, session_id):
    """推荐流一页 → (rows, next_offset, session_id, has_more)。

    offset 必须显式传，并且配合同一个 session_id 才能并发：
    不带 session_id 并发不同 offset 会大量重复（实测 22 条只去重出 11 条）。
    """
    params = {"tab_type": HG_REC_TAB, "cell_id": cell, "offset": str(offset)}
    if session_id:
        params["session_id"] = session_id
    j = _api_get(HG_REC_PATH, params, config)
    data = j.get("data") or {}
    cv = data.get("cell_view") or {}
    rows = []
    for one in (cv.get("cell_data") or []):
        for it in (one.get("video_data") or []):
            item = _rec_item(it)
            if not item.get("vod_id"):
                continue          # 图文贴 / 空 cell，没有 series_id
            item["_rank"] = _rec_rank(it)
            rows.append(item)
    try:
        nxt = int(data.get("next_offset") or 0)
    except (TypeError, ValueError):
        nxt = 0
    if nxt <= offset:
        nxt = offset + HG_REC_PAGE
    return rows, nxt, _text(data.get("session_id")) or session_id, bool(data.get("has_more"))


def _rec_collect(config, cell, fill, start=0, pages=None, exclude=None):
    """取一批推荐：所有页一次性并发，再去重 + 按算法 rank 排序。

    为什么不让第一页串行去拿 session_id：那要白等一个 RTT（实测 1.3s），而
    「带 session_id 并发」和「不带 session_id 并发」去重后的条数几乎一样
    （前者 24→12，后者 22→11），干脆全部并发，首屏从 2.9s 降到 1.6s。
    页间重复靠 series_id 去重，顺序靠 recommend_info.rank 重排 ——
    并发拿到的仍然是算法队列里的位置，所以排完还是推荐顺序。

    start/exclude 是给翻页用的：翻页从游标 start 往后要，并排除已经展示过的
    （推荐流不同 offset 之间会重叠，全局去重才能保证翻页不重复）。
    """
    pages = pages or HG_REC_FANOUT
    offsets = [start + k * HG_REC_PAGE for k in range(max(1, pages))]
    rows = []
    import concurrent.futures as _cf
    with _cf.ThreadPoolExecutor(max_workers=min(9, len(offsets))) as pool:
        futs = [pool.submit(_rec_page, config, cell, off, "") for off in offsets]
        for fut in futs:
            try:
                rows.extend(fut.result(timeout=20)[0])
            except Exception:
                pass
    seen, out = set(), []
    for item in rows:
        sid_one = item.get("vod_id")
        if not sid_one or sid_one in seen:
            continue
        if exclude and sid_one in exclude:
            continue
        seen.add(sid_one)
        out.append(item)
    out.sort(key=lambda x: x.get("_rank", 9999))
    clean = []
    for item in out[:max(1, fill)]:
        item.pop("_rank", None)
        clean.append(item)
    return clean


def _rec_notify(rows):
    """记下已经给过用户的剧：翻页时排除，保证翻页不会重样。"""
    ids = [r.get("vod_id") for r in rows if r.get("vod_id")]
    if not ids:
        return
    with _HG_REC_LOCK:
        _HG_REC_SEEN.update(ids)
        if len(_HG_REC_SEEN) > _HG_REC_SEEN_MAX:
            _HG_REC_SEEN.clear()
            _HG_REC_SEEN.update(ids)


def _rec_reset_session():
    """进源 = 新会话：翻页游标归零（seen 保留，仍能挡住重复）。"""
    with _HG_REC_LOCK:
        _HG_REC_NEXT[0] = 0


def _rec_home_list(config):
    """首页推荐位：登录后走官方 App 个性化推荐流，未登录/失败返回 [] 让调用方回落。

    - 缓存 180s：二次进首页 0ms；
    - 单飞：并发进首页只打一遍上游，后到的请求等第一批结果（最多 3s），
      拿不到才回落 SSR —— 绝不会为了「不重复请求」而返回空。
    - 任何异常都只记日志并返回 []，绝不白屏。
    """
    if not config or not _LOGIN.logged_in():
        return []
    with _HG_REC_LOCK:
        if _HG_REC_CACHE["rows"] and time.time() - _HG_REC_CACHE["t"] < HG_REC_TTL:
            cached = list(_HG_REC_CACHE["rows"])
        else:
            cached = None
    if cached is not None:
        # 注意：_rec_notify 自己也要拿 _HG_REC_LOCK，不能在上面那个 with 里调（死锁）
        _rec_notify(cached)
        return cached
    with _HG_REC_LOCK:
        stale = list(_HG_REC_CACHE["rows"])
        event = _HG_REC_EVENT[0]
        owner = event is None
        if owner:
            event = threading.Event()
            _HG_REC_EVENT[0] = event
    if not owner:
        event.wait(3.0)
        with _HG_REC_LOCK:
            rows = list(_HG_REC_CACHE["rows"])
        rows = rows or stale
        _rec_notify(rows)
        return rows
    rows = []
    try:
        t0 = time.time()
        cell = _rec_cell_id(config)
        rows = _rec_collect(config, cell, HG_REC_FILL)
        # 并发翻页的页间重叠是服务端行为，波动很大（7 页只 13 条、9 页 27 条）。
        # 不足一屏就再从游标后面补一批，保证首页稳定有 20+ 条。
        if len(rows) < HG_REC_MIN:
            extra = _rec_collect(config, cell, HG_REC_FILL,
                                 start=HG_REC_FANOUT * HG_REC_PAGE,
                                 exclude={r.get("vod_id") for r in rows})
            if extra:
                rows = rows + extra
                with _HG_REC_LOCK:
                    _HG_REC_HOME_END[0] = 2 * HG_REC_FANOUT * HG_REC_PAGE
        if rows:
            _play_log("rec home ok rows=%d %.2fs cell=%s"
                      % (len(rows), time.time() - t0, _HG_REC_CELL_STATE["id"]))
        else:
            _play_log("rec home empty cell=%s" % _HG_REC_CELL_STATE["id"])
    except Exception as exc:
        _play_log("rec home FAIL %s: %s" % (type(exc).__name__, str(exc)[:120]))
        rows = []
    finally:
        with _HG_REC_LOCK:
            if _HG_REC_EVENT[0] is event:
                _HG_REC_EVENT[0] = None
        event.set()
    if rows:
        with _HG_REC_LOCK:
            _HG_REC_CACHE["rows"] = list(rows)
            _HG_REC_CACHE["t"] = time.time()
        _rec_notify(rows)
        return list(rows)
    _rec_notify(stale)
    return stale


def _rec_category(page, config):
    """分类栏「推荐」：第 1 页吃首页缓存，之后从游标接着并发要新的一批。

    壳子翻页是顺着的，所以用「游标 + 全局 series_id 去重」就够了：
    并发不同 offset 之间本来就有重叠，去重后每页仍有 20+ 条新内容，且不会重样。
    未登录时不打推荐接口，第 1 页直接给官网热播位（和改之前完全一致）。
    """
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    if page <= 1:
        rows = _rec_home_list(config)
        if not rows:
            try:
                rows = _home_hot_list()
            except Exception:
                rows = []
        with _HG_REC_LOCK:
            if _HG_REC_NEXT[0] == 0:
                _HG_REC_NEXT[0] = _HG_REC_HOME_END[0]
        return {"list": rows, "page": 1, "pagecount": 9999 if rows else 1,
                "limit": len(rows), "total": 999999 if rows else 0}
    if not _LOGIN.logged_in():
        return {"list": [], "page": page, "pagecount": 1, "limit": 0, "total": 0}
    with _HG_REC_LOCK:
        start = _HG_REC_NEXT[0]
        seen = set(_HG_REC_SEEN)
    rows = []
    try:
        cell = _rec_cell_id(config)
        rows = _rec_collect(config, cell, HG_REC_FILL, start=start, exclude=seen)
        # 推荐队列的尾部窗口高度重叠（offset 越大重复越多），一页捞到的常常只有
        # 三五条新的。不够就再往后补一批，别让用户翻页看到半屏空。
        if len(rows) < HG_REC_PAGE_MIN:
            more_start = start + HG_REC_FANOUT * HG_REC_PAGE
            extra = _rec_collect(config, cell, HG_REC_FILL, start=more_start,
                                 exclude=seen | {r.get("vod_id") for r in rows})
            if extra:
                rows = rows + extra
                start = more_start
    except Exception as exc:
        _play_log("rec cat FAIL %s: %s" % (type(exc).__name__, str(exc)[:120]))
        rows = []
    if rows:
        with _HG_REC_LOCK:
            _HG_REC_NEXT[0] = start + HG_REC_FANOUT * HG_REC_PAGE
        _rec_notify(rows)
    else:
        # 队列尾部（或这一段全看过了）：游标回头，下次从新的推荐会话开始
        with _HG_REC_LOCK:
            _HG_REC_NEXT[0] = 0
    _play_log("rec cat p%d start=%d rows=%d" % (page, start, len(rows)))
    return {"list": rows, "page": page, "pagecount": 9999 if rows else 1,
            "limit": len(rows), "total": 0}


# ---------------------------------------------------------------- 榜单
# 红果 App 的「短剧榜单」页 = 书城一个 cell 的换一批（tab_type=26）：
#   目录  = 响应里的 cell_selector.outer_row.items（全部榜单都在这）
#   切换  = selected_items=<内容层> + sub_selected_items=<榜单 id>
# 两个坑：
#   1. 预约榜就是「不传 sub_selected_items」时的默认页 ——
#      显式传 sub_selected_items=ranklist_subscribe 反而回空数据；
#   2. offset 每页固定 10 条（limit 传 0），翻页不重复。
# 该接口只吃 GET，且业务参数必须和设备参数一起进 query（缺任一半都拿不到内容）。
HG_RANK_CELL = "7470092475068071998"
HG_RANK_PAGE = 10
HG_RANK_PATH = "/reading/bookapi/bookmall/cell/change/v1/"
HG_RANK_DEFAULT_BOARD = "ranklist_subscribe"
HG_RANK_BOARDS = [
    ("推荐榜", "ranklist_hot_sc"),
    ("热播榜", "ranklist_hot_play_sc"),
    ("臻果榜", "ranklist_prestige"),
    ("新剧榜", "ranklist_new_rank_sc"),
    ("热搜榜", "ranklist_hot_search_sc"),
    ("必看榜", "ranklist_must_watch"),
    ("收藏榜", "ranklist_followed"),
    ("预约榜", HG_RANK_DEFAULT_BOARD),
]
HG_RANK_TID = "rank:"          # 分类 tid 前缀：rank:<board_id>


def _rank_item(it, no):
    """榜单条目 → vod 卡片。名次放最前面，榜单里名次比集数重要。"""
    sid = _text(it.get("series_id"))
    name = _text(it.get("title") or it.get("series_title"))
    cnt = it.get("episode_cnt") or 0
    score = _text(it.get("score"))
    remark = "No.%d" % no
    if score:
        remark += " · %s分" % score
    elif cnt:
        remark += " · 全%s集" % cnt
    return {"vod_id": sid, "vod_name": name or "未命名",
            "vod_pic": _text(it.get("cover")), "vod_remarks": remark,
            "vod_content": _text(it.get("video_desc") or it.get("series_intro"))}


def _hg_rank_page(board, page, config):
    """榜单某一页，返回 (vod 卡片列表, 是否还有下一页)。"""
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    params = {
        "cell_id": HG_RANK_CELL, "tab_type": "26", "selected_items": "all",
        "offset": str((page - 1) * HG_RANK_PAGE), "limit": "0",
        "client_req_type": "2", "client_template": "2",
        "unlimited_selector_change_type": "1", "user_is_login": "0",
    }
    if board and board != HG_RANK_DEFAULT_BOARD:
        params["sub_selected_items"] = board
    j = _api_get(HG_RANK_PATH, params, config)
    cv = (j.get("data") or {}).get("cell_view") or {}
    rows, seen = [], set()
    base = (page - 1) * HG_RANK_PAGE
    for cell in (cv.get("cell_data") or []):
        for it in (cell.get("video_data") or []):
            sid = _text(it.get("series_id"))
            if not sid or sid in seen:
                continue
            seen.add(sid)
            rows.append(_rank_item(it, base + len(rows) + 1))
    return rows, bool(cv.get("has_more"))


def _album_episode_detail(sid, vd, config):
    """创作者合集(1003) 展开：POST /novel/player/album_detail/v1/（对齐 0.9.4 CreatorAlbum）。

    合集自身没有视频，每一集是独立 1001 子剧，可播 vid = 子剧 series_id（album 列表里 vid 为空）。
    返回 (meta, eps)；失败 (None, [])。
    """
    sid = _text(sid)
    try:
        j = _api_post("/novel/player/album_detail/v1/",
                      {"album_id": sid, "series_ids": [],
                       "need_video_detail_info": True,
                       "biz_param": {"video_platform": 3}}, config)
    except Exception:
        return None, []
    if not isinstance(j, Mapping) or str(j.get("code", j.get("Code", -1))) != "0":
        return None, []
    data = j.get("data") if isinstance(j.get("data"), Mapping) else {}
    album = data.get("album_data") if isinstance(data.get("album_data"), Mapping) else {}
    if not album:
        return None, []
    aid = _text(album.get("album_id_str")) or _text(album.get("album_id"))
    if aid and aid != sid:
        return None, []
    rows = album.get("video_detail_list") or []
    eps = []
    seen = set()
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        if row.get("disable_play") or row.get("is_private"):
            continue
        try:
            rct = int(row.get("content_type") or 0)
        except (TypeError, ValueError):
            rct = 0
        if rct != 1001:
            continue
        child = _text(row.get("series_id_str")) or _text(row.get("series_id"))
        if not child.isdigit() or child == sid or child in seen:
            continue
        vlist = row.get("video_list") or []
        if not isinstance(vlist, (list, tuple)) or len(vlist) != 1 or not isinstance(vlist[0], Mapping):
            continue
        try:
            idx = int(vlist[0].get("vid_index") or 0)
        except (TypeError, ValueError):
            idx = 0
        if idx <= 0:
            continue
        v = _text(vlist[0].get("vid"))
        if v and v != child:
            continue
        seen.add(child)
        eps.append((idx, child))
    if not eps:
        return None, []
    eps.sort(key=lambda t: t[0])
    for _, child in eps:
        _EP_CT[child] = 1001
    _ep_ct_save()
    author = ""
    try:
        author = _text(((album.get("ugc_user_info") or {}).get("base_info") or {}).get("user_name"))
    except Exception:
        author = ""
    meta = {
        "title": _text(album.get("title")) or _text(vd.get("series_title")),
        "cover": _text(album.get("cover")) or _text(vd.get("series_cover")),
        "intro": _text(album.get("intro")) or _text(vd.get("series_intro")),
        "remarks": "合集·全%d集" % len(eps),
        "actors": author,
    }
    out = ["第%d集$%s%s" % (i + 1, EPISODE_PREFIX, child)
           for i, (_, child) in enumerate(eps)]
    return meta, out


def _app_episode_detail(sid, config):
    """App 剧集详情 (multi_video_detail)。返回 (meta, eps)。eps = ["标题$vid", ...] 已按集数排序。"""
    body = {
        "biz_param": {"detail_page_version": 0, "disable_digg_stat": False,
                      "disable_video_relate_book": False, "need_all_video_definition": False,
                      "need_mp4_align": False, "screen_width_px": "900", "source": 7,
                      "use_os_player": False, "use_server_dns": False},
        "series_id": str(sid),
    }
    j = _api_post("/novel/player/multi_video_detail/v1/", body, config)
    vd = ((j.get("data") or {}).get(str(sid)) or {}).get("video_data") or {}
    if not vd:
        return None, []
    # 创作者合集(1003)：multi_video_detail 的 video_list 恒为空，要走 album_detail 展开子剧
    if _text(vd.get("content_type")) == "1003":
        return _album_episode_detail(sid, vd, config)
    meta = {
        "title": vd.get("series_title") or "",
        "cover": vd.get("series_cover") or "",
        "intro": vd.get("series_intro") or "",
        "remarks": ("全%s集" % vd.get("episode_cnt")) if vd.get("episode_cnt") else "",
    }
    _fill_season_meta(meta, vd)
    actors = [str(c.get("nickname")) for c in (vd.get("celebrities") or [])
              if isinstance(c, dict) and c.get("nickname")]
    eps = []
    for e in (vd.get("video_list") or []):
        vid = e.get("vid")
        if vid is None:
            continue
        idx = e.get("vid_index") or 0
        title = "第%d集" % (idx if idx else len(eps) + 1)
        # 记下每集的 content_type(1=短剧, 1001=漫剧), 播放走签名接口时要原样带上
        try:
            _EP_CT[str(vid)] = int(e.get("content_type") or vd.get("content_type") or 1)
        except (TypeError, ValueError):
            _EP_CT[str(vid)] = 1
        eps.append((idx, f"{title}${EPISODE_PREFIX}{vid}"))
    eps.sort(key=lambda x: x[0] if x[0] else 0)
    meta["actors"] = ",".join(actors)
    if eps:
        _ep_ct_save()
    return meta, [s for _, s in eps]

DEVICE_FILE = "hongguo_device.json"


def _device_identity() -> tuple[str, str]:
    """稳定的匿名设备标识: 首次随机生成后落盘, 后续复用。

    上游把"设备身份短时间内跳变"当异常流量处理(取流接口直接回 200 + 空 body),
    所以 device_id 必须跨进程稳定; 目录只读导致落盘失败时退化为进程内随机。
    """
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.getcwd()
    path = os.path.join(base, DEVICE_FILE)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        device_id = _text(data.get("device_id"))
        install_id = _text(data.get("install_id"))
        burned = data.get("burned")
        if isinstance(burned, list):
            with _DEVICE_LOCK:
                for item in burned[-_DEVICE_BURN_MAX:]:
                    item = _text(item)
                    if item and item not in _DEVICE_STATE["burned"]:
                        _DEVICE_STATE["burned"].append(item)
        if device_id.isdigit() and len(device_id) >= 10 and not _is_burned(device_id):
            return device_id, install_id if install_id.isdigit() else device_id
    except Exception:
        pass
    # 没有可用设备号(或落盘的那个额度已用尽) -> 换一个并落盘
    device_id, install_id = _random_identity()
    with _DEVICE_LOCK:
        _DEVICE_STATE["current"] = [device_id, install_id]
    _persist_identity(device_id, install_id)
    return device_id, install_id


class Spider(Spider):
    def __init__(self):
        self.device_id, self.install_id = _device_identity()

    def init(self, extend=""):
        # 默认随机合法设备标识; 也允许通过 ext 指定 (device_id/install_id/cookie/x_tt_dt),
        # 若上游要求登录态, 可在站点 ext 里注入真机抓包的凭证后再试回退线路。
        cfg = {}
        if isinstance(extend, str) and extend:
            try:
                cfg = json.loads(extend)
            except Exception:
                cfg = {}
        if not isinstance(cfg, dict):
            cfg = {}
        if _text(cfg.get("device_id")):
            self.device_id = _text(cfg.get("device_id"))
        if _text(cfg.get("install_id")):
            self.install_id = _text(cfg.get("install_id"))
        self._extra_config = cfg
        # 冷启动先在后台把 TLS 握好，省掉首屏那次握手
        try:
            _warm_conn()
        except Exception:
            pass
        return None

    def _cfg(self):
        device_id, install_id = self.device_id, self.install_id
        current_id, current_iid = _current_device()
        # 设备号被上游判空后 _rotate_device 会换号, 这里跟上, 别再拿旧号去撞空响应
        if current_id and (not device_id or _is_burned(device_id)):
            device_id, install_id = current_id, current_iid
        cfg = {"device_id": device_id, "install_id": install_id}
        extra = getattr(self, "_extra_config", None)
        if isinstance(extra, dict):
            for key in ("cookie", "x_tt_token", "x_tt_dt", "sec_device_token",
                        "device_sec_device_token"):
                if _text(extra.get(key)):
                    cfg[key] = _text(extra.get(key))
        return cfg

    def homeContent(self, filter):
        # 顺手把本机流/登录服务拉起来: 首页是必然被访问到的入口，
        # 这样用户想直接开 http://127.0.0.1:<port>/login/qr.png 时端口已经在了。
        try:
            _start_stream_server()
        except Exception as _exc:
            _play_log("stream server start FAIL: %r" % (_exc,))
        # 进源 = 新会话：推荐流翻页游标归零，别接着上一次的位置继续
        try:
            _rec_reset_session()
        except Exception:
            pass
        class_list = [
            # 「推荐」放第一位：壳子默认选中第一个分类，放这里 = 打开源就落在推荐。
            # 登录后是官方 App 个性化推荐流，未登录就是官网首页热播位（和以前一样）。
            {"type_id": REC_TID, "type_name": "推荐"},
            {"type_id": "latest", "type_name": "最新"},
            {"type_id": "all", "type_name": "短剧"},
            {"type_id": "comic", "type_name": "漫剧"},
            {"type_id": "ai", "type_name": "AI短剧"},
            {"type_id": "hot", "type_name": "最热"},
            {"type_id": "male", "type_name": "男频"},
            {"type_id": "female", "type_name": "女频"},
        ]
        # 账号区：登录后从云端同步观看记录 / 收藏 / 预约（未登录时条目内自带登录入口）
        class_list += [
            {"type_id": MINE_TID, "type_name": "我的"},
            {"type_id": HIST_TID, "type_name": "历史"},
            {"type_id": FAV_TID, "type_name": "收藏"},
            {"type_id": RESV_TID, "type_name": "预约"},
        ]
        # 榜单：走官方「短剧榜单」页（书城榜单 cell），是真正的官方排名，
        # 和分类的 sort=newest/hot_score 不是同一份数据。
        class_list += [{"type_id": HG_RANK_TID + bid, "type_name": name}
                       for name, bid in HG_RANK_BOARDS]
        groups = [
            {"key": "topic", "name": "主题", "value": [
                {"n": "全部", "v": ""}, {"n": "现言", "v": "cate_1021"}, {"n": "女性成长", "v": "cate_1048"},
                {"n": "脑洞", "v": "cate_262"}, {"n": "奇幻", "v": "cate_1020"}, {"n": "玄幻", "v": "cate_1019"},
                {"n": "古言", "v": "cate_439"}, {"n": "战神", "v": "cate_1038"}, {"n": "宫斗", "v": "cate_246"},
                {"n": "仙侠", "v": "cate_1013"}, {"n": "权谋", "v": "cate_1047"}, {"n": "种田", "v": "cate_1180"},
                {"n": "年代爱情", "v": "cate_1022"}, {"n": "悬疑", "v": "cate_165"}, {"n": "喜剧", "v": "cate_303"},
                {"n": "青春", "v": "cate_297"}, {"n": "志怪", "v": "cate_1027"}, {"n": "民国爱情", "v": "cate_1025"},
                {"n": "灵异", "v": "cate_751"}, {"n": "家国情怀", "v": "cate_1235"}, {"n": "法律", "v": "cate_1136"},
                {"n": "刑侦", "v": "cate_1148"}, {"n": "抗战", "v": "cate_504"}, {"n": "武侠", "v": "cate_1172"},
                {"n": "民国传奇", "v": "cate_1240"}, {"n": "求生", "v": "cate_1168"}, {"n": "动作", "v": "cate_302"},
                {"n": "科幻", "v": "cate_1092"}, {"n": "恐怖", "v": "cate_1219"}, {"n": "商战", "v": "cate_1225"},
            ]},
            {"key": "background", "name": "背景", "value": [
                {"n": "全部", "v": ""}, {"n": "现代", "v": "cate_757"}, {"n": "都市", "v": "cate_1"},
                {"n": "古代", "v": "cate_758"}, {"n": "乡村", "v": "cate_11"}, {"n": "年代", "v": "cate_79"},
                {"n": "架空", "v": "cate_452"}, {"n": "职场", "v": "cate_127"}, {"n": "民国", "v": "cate_390"},
                {"n": "校园", "v": "cate_4"}, {"n": "宫廷", "v": "cate_1153"}, {"n": "荒岛", "v": "cate_1162"},
            ]},
            {"key": "setting", "name": "设定", "value": [
                {"n": "全部", "v": ""}, {"n": "打脸虐渣", "v": "cate_1051"}, {"n": "大男主", "v": "cate_1207"},
                {"n": "大女主", "v": "cate_760"}, {"n": "马甲", "v": "cate_266"}, {"n": "重生", "v": "cate_36"},
                {"n": "穿越", "v": "cate_37"}, {"n": "系统", "v": "cate_19"}, {"n": "先婚后爱", "v": "cate_265"},
                {"n": "家长里短", "v": "cate_862"}, {"n": "小人物", "v": "cate_1010"}, {"n": "破镜重圆", "v": "cate_475"},
                {"n": "神豪", "v": "cate_20"}, {"n": "豪门", "v": "cate_936"}, {"n": "强者回归", "v": "cate_1045"},
                {"n": "异能", "v": "cate_598"}, {"n": "虐恋", "v": "cate_1008"}, {"n": "传承觉醒", "v": "cate_1007"},
                {"n": "医生", "v": "cate_487"}, {"n": "强强联合", "v": "cate_1049"}, {"n": "赘婿逆袭", "v": "cate_1044"},
                {"n": "甜宠", "v": "cate_96"}, {"n": "娱乐圈", "v": "cate_43"}, {"n": "神医", "v": "cate_26"},
                {"n": "青梅竹马", "v": "cate_387"}, {"n": "姐弟恋", "v": "cate_762"}, {"n": "玄学", "v": "cate_929"},
                {"n": "追妻火葬场", "v": "cate_616"}, {"n": "业界精英", "v": "cate_1293"}, {"n": "一见钟情", "v": "cate_477"},
                {"n": "福宝", "v": "cate_1291"}, {"n": "捞偏门", "v": "cate_1287"}, {"n": "反派主角", "v": "cate_1042"},
                {"n": "萌宠", "v": "cate_428"}, {"n": "双向救赎", "v": "cate_1200"}, {"n": "方言", "v": "cate_1255"},
                {"n": "白月光", "v": "cate_615"}, {"n": "灵魂互换", "v": "cate_831"}, {"n": "病娇", "v": "cate_380"},
                {"n": "暴富", "v": "cate_1191"}, {"n": "黑道", "v": "cate_826"}, {"n": "丧尸", "v": "cate_582"},
                {"n": "特种兵", "v": "cate_375"},
            ]},
            {"key": "time", "name": "时间", "value": [
                {"n": "全部", "v": ""}, {"n": "7天内上新", "v": "1"}, {"n": "14天内上新", "v": "2"},
                {"n": "30天内上新", "v": "3"}, {"n": "90天内上新", "v": "4"},
            ]},
        ]
        # 榜单没有可用的筛选维度（分类那套主题/背景/设定对榜单无效），不挂筛选面板；
        # 推荐流同理 —— 它是算法队列，不接受筛选条件。
        filter_dict = {c["type_id"]: groups for c in class_list
                       if not str(c["type_id"]).startswith(HG_RANK_TID)
                       and c["type_id"] not in (MINE_TID, HIST_TID, FAV_TID, RESV_TID, REC_TID)}
        # 预约分「已上线 / 待上线」两栏（上游是两份数据）
        filter_dict[RESV_TID] = [{"key": "state", "name": "状态", "value": [
            {"n": "已上线", "v": "1"}, {"n": "待上线", "v": "0"}]}]
        return {"class": class_list, "filters": filter_dict}
    def _warm_latest(self):
        """后台把「最新」第一页取好：首页展示的这段时间足够它跑完，
        用户点进「最新」分类就是 0 毫秒（newest 是所有排序里最慢的一个，约 0.8s）。"""
        if _list_cache_get(_cat_cache_key("short_play", 1, ["newest"], None, None,
                                          None, None, None)) is not None:
            return
        config = self._cfg()

        def fetch():
            items = []
            try:
                items = _app_category_list("short_play", 1, config, sort=["newest"])
            except Exception:
                items = []
            finished = len(items) < _LIST_PAGE_SIZE
            return {"page": 1, "pagecount": 1 if finished else 9999,
                    "limit": len(items), "total": 999999 if items else 0, "list": items}

        _prefetch_list_page(_cat_cache_key("short_play", 1, ["newest"], None, None,
                                           None, None, None), fetch, delay=0.0)

    def _warm_ranks(self):
        """后台把 8 个榜单的第一页取好。

        榜单冷启动 0.44~0.81s（推荐榜 / 预约榜最慢，约 0.8s），而用户看完首页
        再点榜单通常隔 1~3 秒 —— 这点时间足够并发取完，点进任意榜单就是 0 毫秒。
        错开 delay 发起，避免 8 个请求同时打上游。
        """
        todo = []
        for _name, board in HG_RANK_BOARDS:
            ck = _rank_cache_key(board, 1)
            if _list_cache_get(ck) is None:
                todo.append((ck, board))
        if not todo:
            return
        config = self._cfg()

        def make(board):
            def fetch():
                rows, more = _hg_rank_page(board, 1, config)
                return {"page": 1, "pagecount": 1 if not more else 9999,
                        "limit": len(rows), "total": 999999 if rows else 0, "list": rows}
            return fetch

        for i, (ck, board) in enumerate(todo):
            _prefetch_list_page(ck, make(board), delay=0.05 * i)

    def homeVideoContent(self):
        """首页推荐位。

        登录后走官方 App 的个性化推荐流（tab8 主推荐 cell，带登录画像）；
        未登录 / 取数失败 / 取空 一律回落官网首页 SSR 的热播区块 ——
        老路径一个字符都没改，所以匿名体验和以前完全一样。
        """
        rows = []
        try:
            rows = _rec_home_list(self._cfg())
        except Exception:
            rows = []
        if not rows:
            try:
                rows = _home_hot_list()
            except Exception:
                rows = []
        if not rows:
            return {"list": []}
        try:
            self._warm_latest()
        except Exception:
            pass
        try:
            self._warm_ranks()
        except Exception:
            pass
        return {"list": rows}

    def _query(self, pg, q=None):
        try: pg = max(1, int(pg))
        except (TypeError, ValueError): pg = 1
        if q is None:
            q = {"tab": "1", "sort_type": "1"}
        p = (_data(SITE + "/category?" + urlencode(q)).get("loaderData") or {}).get("category_page") or {}
        return p

    # ---------------------------------------------------------------- 登录页
    def _login_pic(self):
        """详情页 vod_pic: 优先走本机流服务的二维码端点, 起不来再退化到外网图床。"""
        try:
            port = _start_stream_server()
        except Exception:
            port = 0
        if port:
            # 带上码的生成时间: 换码后 URL 会变, 免得宿主用缓存里的旧二维码
            return "http://127.0.0.1:%d/login/qr.png?v=%d" % (port, int(_LOGIN.created or 0))
        link = _LOGIN.qr_url
        if link:
            return ("https://api.qrserver.com/v1/create-qr-code/?size=360x360&margin=8&data="
                    + quote(link, safe=""))
        return ""

    def _login_ok_item(self, vod_id):
        user = _LOGIN.display()
        name = str(user.get("name") or "已登录")
        uid = str(user.get("uid") or "")
        return {
            "vod_id": vod_id, "vod_name": "账号: " + name,
            "vod_pic": str(user.get("avatar") or ""), "vod_year": "", "vod_area": "",
            "vod_director": "", "vod_actor": "",
            "vod_content": (
                "已登录" + (("（ID " + uid + "）") if uid else "") + "。\n"
                "「历史 / 收藏 / 预约」三个分类现在会从这个账号的云端同步，"
                "和手机 App 上看到的是同一份数据。\n\n"
                "换号请先退出登录，再重新扫码。"
            ),
            "vod_remarks": "已登录",
            "vod_play_from": "", "vod_play_url": "",
        }

    def _login_category(self):
        user = _LOGIN.display()
        name = str(user.get("name") or "")
        logged = _LOGIN.logged_in()
        state = ("已登录: " + name) if (logged and name) else ("已登录" if logged else "未登录")
        items = [
            {"vod_id": LOGIN_QR, "vod_name": "扫码登录", "vod_pic": self._login_pic(),
             "vod_remarks": state},
            {"vod_id": LOGIN_APP, "vod_name": "跳转 APP 登录确认", "vod_pic": "",
             "vod_remarks": "手机打开链接" if not logged else state},
        ]
        if logged:
            items.append({"vod_id": LOGIN_LOGOUT, "vod_name": "退出登录", "vod_pic": "",
                          "vod_remarks": ""})
        return {"page": 1, "pagecount": 1, "limit": len(items),
                "total": len(items), "list": items}

    def _login_detail(self, vod_id):
        if vod_id == LOGIN_LOGOUT:
            _LOGIN.logout()
            return {"list": [{
                "vod_id": LOGIN_LOGOUT, "vod_name": "已退出登录", "vod_pic": "",
                "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
                "vod_content": "登录凭证已清除, 播放回退到官网 360p 公开直链。",
                "vod_remarks": "未登录", "vod_play_from": "", "vod_play_url": "",
            }]}

        if _LOGIN.logged_in():
            return {"list": [self._login_ok_item(vod_id)]}

        # 未登录: 先在宿主里弹原生扫码小窗（电视上二维码够大，确认后自动关窗）
        if vod_id == LOGIN_QR:
            try:
                _ui_qr_window(force=False)
            except Exception:
                pass

        # 再生成(或复用)二维码，详情页本身也留一份图与链接兜底
        error = ""
        try:
            _LOGIN.new_qrcode(force=False)
        except Exception as exc:
            error = str(exc)[:100]

        status = "none"
        if not error:
            try:
                status = str(_LOGIN.check().get("status"))
            except Exception:
                status = "none"
            # 已扫码待确认时才继续等(提升一次进入就成功的概率); 没扫就直接返回, 免得详情页干等
            if status and status not in ("new", "confirmed", "expired", "none", "error"):
                for _ in range(_QR_POLL_ROUNDS):
                    time.sleep(_QR_POLL_INTERVAL)
                    try:
                        status = str(_LOGIN.check().get("status"))
                    except Exception:
                        break
                    if status in ("confirmed", "expired", "none"):
                        break

        if _LOGIN.logged_in():
            return {"list": [self._login_ok_item(vod_id)]}

        prompt = _LOGIN.prompt_text or "请用「红果短剧」App 扫一扫"
        if error:
            head = "二维码获取失败: " + error
        elif status == "expired":
            head = "二维码已过期, 请返回列表重新进入本页获取新码。"
        elif status in ("error",):
            head = "状态查询超时, 请返回列表重新进入本页重试。"
        elif status and status != "new":
            head = "已扫码, 请在手机上点「确认登录」, 然后返回列表重新进入本页即可生效。"
        else:
            head = prompt + "(用手机红果短剧 App 扫)"

        link = _LOGIN.qr_url or ""
        pic = self._login_pic()
        # 同一个端点在浏览器里打开是"会自己换码"的页面, 拿不到图时这就是救命的入口
        page_url = pic.split("?", 1)[0] if pic else ""
        content = (
            head + "\n\n"
            "操作步骤:\n"
            "1. 手机打开「红果短剧」App 的扫一扫, 扫描上方二维码;\n"
            "2. 手机上点「确认登录」;\n"
            "3. 返回列表并重新进入本页, 显示「已登录」即完成。\n\n"
            "二维码约 1 分钟自动换新, 过期会自动补一张; 已经扫过但还没确认时不会换码。\n"
            "如果上方没显示二维码, 把下面地址粘到电脑浏览器打开, 页面会自动换码并显示实时状态:\n"
            + (page_url or "(本机端口未就绪)")
            + "\n\n也可以把下面这条链接发到手机浏览器打开:\n"
            + (link if link else "(本次未取到链接, 直接用二维码)")
        )
        name = "扫码登录" if vod_id == LOGIN_QR else "跳转 APP 登录确认"
        return {"list": [{
            "vod_id": vod_id, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
            "vod_content": content, "vod_remarks": "未登录",
            "vod_play_from": "", "vod_play_url": "",
        }]}

    # ---------------------------------------------------------------- 我的 / 账号同步
    def _login_prompt_card(self, what, message=""):
        """未登录(或出错)时给一张可点的卡：点开就是扫码登录页。"""
        return {
            "vod_id": LOGIN_QR,
            "vod_name": ("扫码登录后同步" + what) if not message else message,
            "vod_pic": self._login_pic(),
            "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
            "vod_content": (
                "这一栏的数据来自红果账号云端。\n"
                "点开本项会弹出登录二维码：用手机「红果短剧」App 扫码，"
                "并在手机上点「确认登录」，登录成功后回来刷新本页即可看到" + what + "。"
            ),
            "vod_remarks": "未登录", "vod_play_from": "", "vod_play_url": "",
        }

    def _mine_category(self):
        logged = _LOGIN.logged_in()
        user = _LOGIN.display()
        name = str(user.get("name") or "")
        state = ("已登录: " + name) if (logged and name) else ("已登录" if logged else "未登录")
        items = [{
            "vod_id": LOGIN_QR, "vod_name": "扫码登录", "vod_pic": self._login_pic(),
            "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
            "vod_content": (
                "登录后可同步：观看记录、收藏、预约。\n"
                "点开本项会弹出二维码，手机扫码确认即可；不会上传任何本地数据。"
            ),
            "vod_remarks": state, "vod_play_from": "", "vod_play_url": "",
        }]
        if logged:
            items.insert(0, {
                "vod_id": LOGIN_QR, "vod_name": "账号: " + (name or "红果用户"),
                "vod_pic": str(user.get("avatar") or self._login_pic()),
                "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
                "vod_content": ("已登录，观看记录 / 收藏 / 预约会从云端同步到对应分类。\n"
                                "换号请先退出登录，再重新扫码。"),
                "vod_remarks": "已登录", "vod_play_from": "", "vod_play_url": "",
            })
            items.append({"vod_id": LOGIN_LOGOUT, "vod_name": "退出登录", "vod_pic": "",
                          "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
                          "vod_content": "清除本机登录凭证，并清空观看记录 / 收藏 / 预约的缓存。",
                          "vod_remarks": "", "vod_play_from": "", "vod_play_url": ""})
        return {"page": 1, "pagecount": 1, "limit": len(items),
                "total": len(items), "list": items}

    @staticmethod
    def _account_card(rows, kind):
        cards = []
        for row in rows:
            sid = _text(row.get("id"))
            if not sid.isdigit():
                continue
            title = _text(row.get("title")) or ("剧集 " + sid)
            remarks = []
            if kind == "hist":
                if row.get("index"):
                    remarks.append("看到第 %d 集" % (int(row["index"]) + 1))
                played, total = _acc_int(row.get("pos")), _acc_int(row.get("total"))
                if played > 0:
                    clock = "%d:%02d" % (played // 60, played % 60)
                    remarks.append(clock + (" / %d:%02d" % (total // 60, total % 60) if total else ""))
                if row.get("count"):
                    remarks.append("全 %d 集" % int(row["count"]))
                when = _acc_clock(row.get("at"))
                if when:
                    remarks.append(when)
            elif kind == "fav":
                if row.get("badge"):
                    remarks.append(str(row["badge"]))
                if row.get("tags"):
                    remarks.append(str(row["tags"]))
                when = _acc_clock(row.get("at"))
                if when:
                    remarks.append("收藏于 " + when)
            else:
                if row.get("badge"):
                    remarks.append(str(row["badge"]))
                if row.get("text"):
                    remarks.append(str(row["text"]))
                when = _acc_clock(row.get("at"))
                if when:
                    remarks.append("预计 " + when)
            cards.append({
                "vod_id": sid, "vod_name": title,
                "vod_pic": _text(row.get("cover")), "vod_year": "", "vod_area": "",
                "vod_director": "", "vod_actor": "",
                "vod_content": _text(row.get("intro")),
                "vod_remarks": " · ".join(remarks), "vod_play_from": "", "vod_play_url": "",
            })
        return cards

    @staticmethod
    def _account_kind(tid):
        """分类 id -> 短 kind（hg_hist -> hist），避免把 tid 直接当 kind 用。"""
        return {HIST_TID: "hist", FAV_TID: "fav", RESV_TID: "resv"}.get(str(tid), "")

    def _account_category(self, tid, extend):
        kind = self._account_kind(tid)
        if not kind:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0, "list": []}
        if not _LOGIN.logged_in():
            what = {"hist": "观看记录", "fav": "收藏", "resv": "预约"}.get(kind, "账号数据")
            return {"page": 1, "pagecount": 1, "limit": 1, "total": 1,
                    "list": [self._login_prompt_card(what)]}
        online = True
        if kind == "resv":
            if isinstance(extend, str) and extend:
                try:
                    extend = json.loads(extend)
                except Exception:
                    extend = {}
            if isinstance(extend, Mapping):
                online = str(extend.get("state") or "1") not in ("0", "false", "False")
        try:
            if kind == "hist":
                rows = _acc_history()
            elif kind == "fav":
                rows = _acc_favorites()
            else:
                rows = _acc_reservations(online)
        except Exception as exc:
            what = {"hist": "观看记录", "fav": "收藏", "resv": "预约"}.get(kind, "账号数据")
            return {"page": 1, "pagecount": 1, "limit": 1, "total": 1,
                    "list": [self._login_prompt_card(what, what + "读取失败: " + str(exc)[:40])]}
        cards = self._account_card(rows, kind)
        if not cards:
            what = {"hist": "观看记录", "fav": "收藏", "resv": "预约"}.get(kind, "账号数据")
            empty = {
                "vod_id": LOGIN_QR, "vod_name": what + "还是空的",
                "vod_pic": "", "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": "",
                "vod_content": ("账号云端没有" + what + "。\n"
                                + ("先在手机上用同一个账号看几集，或重新扫码登录后刷新本页。"
                                   if kind == "hist" else
                                   "先在手机上用同一个账号操作后，回到这里刷新本页。")),
                "vod_remarks": "空", "vod_play_from": "", "vod_play_url": "",
            }
            return {"page": 1, "pagecount": 1, "limit": 1, "total": 1, "list": [empty]}
        return {"page": 1, "pagecount": 1, "limit": len(cards),
                "total": len(cards), "list": cards}

    def _rank_category(self, board, page):
        """榜单分类：走官方榜单 cell（每页 10 条，服务端 has_more 决定到底）。"""
        def key(p):
            return _rank_cache_key(board, p)

        def fetch(p):
            config = self._cfg()
            rows, more = _hg_rank_page(board, p, config)
            return {"page": p, "pagecount": p if not more else 9999,
                    "limit": len(rows), "total": 999999 if rows else 0, "list": rows}

        cache_key = key(page)
        hit = _list_cache_get(cache_key)
        if hit is not None:
            return hit
        try:
            result = _list_single(cache_key, lambda: fetch(page))
        except Exception:
            return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}
        if result.get("list"):
            _list_cache_put(cache_key, result)
            if result.get("pagecount", 1) != page:
                _prefetch_list_page(key(page + 1), lambda p=page + 1: fetch(p))
        return result

    def categoryContent(self, tid, pg, filter, extend):
        if str(tid) == REC_TID:
            return _rec_category(pg, self._cfg())
        if str(tid) == LOGIN_TID:
            return self._login_category()
        if str(tid) == MINE_TID:
            return self._mine_category()
        if str(tid) in (HIST_TID, FAV_TID, RESV_TID):
            return self._account_category(str(tid), extend)
        try: page = max(1, int(pg))
        except (TypeError, ValueError): page = 1
        if str(tid).startswith(HG_RANK_TID):
            return self._rank_category(str(tid)[len(HG_RANK_TID):], page)
        if isinstance(extend, str) and extend:
            try: extend = json.loads(extend)
            except Exception: extend = {}
        if not isinstance(extend, dict):
            extend = {}
        # 筛选组取值 (官网 cate_xxx / 天数), 已验证可透传 App 接口对应维度
        theme = [extend["topic"]] if extend.get("topic") else None
        epoch = [extend["background"]] if extend.get("background") else None
        role = [extend["setting"]] if extend.get("setting") else None
        online = [extend["time"]] if str(extend.get("time") or "") not in ("", "0") else None
        # 全部短剧分类统一走 App 后端接口 (官网 SSR /category 对部分分类返回空列表, 已废弃)
        genre = {"comic": "comic_series", "ai": "ai_series"}.get(tid, "short_play")
        config = self._cfg()
        sort = ["newest"] if tid == "latest" else ["hot_score"]
        if tid == "male":
            gender = ["1"]
        elif tid == "female":
            gender = ["0"]
        else:
            gender = None
        # 8788 签名链路优先（TV 盒直连上游常被 CDN 拦截）；服务不可用或返回空时回退本地直连。
        # filters 维度与 node 版对齐：theme→category_dim_theme / background→category_dim_epoch /
        # setting→category_dim_role / time→online_time / 受众→gender，sort 原样透传。
        signed = {"sort": sort}
        if theme:
            signed["category_dim_theme"] = [theme[0]]
        if epoch:
            signed["category_dim_epoch"] = [epoch[0]]
        if role:
            signed["category_dim_role"] = [role[0]]
        if online:
            signed["online_time"] = [online[0]]
        if gender:
            signed["gender"] = gender
        # 本地直连优先（0.3~0.5s）：8788 签名链路每次都要先注册 profile_token
        # （1~2s，还可能撞 IP 窗口），只在直连拿不到数据时才兜底。
        def cat_key(p):
            return _cat_cache_key(genre, p, sort, gender, theme, epoch, role, online)

        def fetch(p):
            items = []
            try:
                items = _app_category_list(genre, p, config, sort=sort, gender=gender,
                                           theme=theme, epoch=epoch, role=role,
                                           online_time=online)
            except Exception:
                items = []
            if not items:
                try:
                    items = _hg_signed_category(genre, p, signed)
                except Exception:
                    items = []
            # 不满一页 = 到底了，给个真页码，别让壳无限翻页
            finished = len(items) < _LIST_PAGE_SIZE
            return {"page": p, "pagecount": p if finished else 9999,
                    "limit": len(items), "total": 999999 if items else 0, "list": items}

        cache_key = cat_key(page)
        hit = _list_cache_get(cache_key)
        if hit is not None:
            return hit
        try:
            result = _list_single(cache_key, lambda: fetch(page))
        except Exception:
            return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}
        if result.get("list"):
            _list_cache_put(cache_key, result)
            # 有下一页就把下一页先取好：翻页 0 毫秒，用户感知就是"列表秒开"
            if result.get("pagecount", 1) != page:
                _prefetch_list_page(cat_key(page + 1), lambda p=page + 1: fetch(p))
        return result

    def searchContent(self, key, quick=False, pg="1"):
        try: page = max(1, int(pg))
        except (TypeError, ValueError): page = 1
        kw = _text(key)[:SEARCH_MAX_KEY]
        if not kw:
            return {"page": page, "pagecount": 1, "limit": 0, "total": 0, "list": []}
        # v0.9.3-beta.5 App 搜索优先：官网 /api/search/result 已失效。
        try:
            _items, _more = _app_search_v093(kw, page)
            if _items:
                return {"page": page, "pagecount": page + 1 if _more else page,
                        "limit": len(_items), "total": len(_items) * page, "list": _items}
        except Exception:
            pass
        def search_key(p):
            return json.dumps(["kw", kw, p], ensure_ascii=False)

        def fetch(p):
            # 直连搜索优先（官网接口 0.2~0.5s，无需令牌），8788 签名只作兜底。
            j = {}
            try:
                j = _search_api(kw, p)
            except Exception:
                j = {}
            if not (j.get("searchList")):
                try:
                    j = _hg_signed_search(kw, p)
                except Exception:
                    j = {}
            rows = j.get("searchList") or []
            try: total = int(j.get("totalCount") or 0)
            except (TypeError, ValueError): total = 0
            try: pages = int(j.get("totalPages") or 0)
            except (TypeError, ValueError): pages = 0
            # 上游 totalPages 偶发不稳, 以 totalCount 推算为准; 两者都没有就退化成单页
            if total > 0:
                pages = max(1, (total + SEARCH_PAGE_SIZE - 1) // SEARCH_PAGE_SIZE)
            elif pages <= 0:
                pages = p
            # 越界页: 上游会给 502 或退化的空壳数据, 一律按"到底了"处理, 避免壳无限翻页
            rows = rows[:SEARCH_PAGE_SIZE]
            items = [it for it in (_search_item(x) for x in rows) if it]
            if items:
                pages = _search_pages_hint(kw, pages)
                if p > pages:
                    items = []
            else:
                pages = max(1, min(p, _SEARCH_PAGES.get(kw) or p))
            return {"page": p, "pagecount": pages, "limit": len(items),
                    "total": total or len(items), "list": items}

        cache_key = search_key(page)
        hit = _list_cache_get(cache_key)
        if hit is not None:
            return hit
        try:
            result = _list_single(cache_key, lambda: fetch(page))
        except Exception:
            return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}
        if result.get("list"):
            _list_cache_put(cache_key, result)
            if page < int(result.get("pagecount") or 1):
                _prefetch_list_page(search_key(page + 1), lambda p=page + 1: fetch(p))
        return result

    def detailContent(self, ids):
        sid = str(ids[0] if isinstance(ids, (list, tuple)) else ids)
        sid = sid.replace("hg-series-v1:", "")
        if sid in (LOGIN_QR, LOGIN_APP, LOGIN_LOGOUT):
            return self._login_detail(sid)
        config = self._cfg()
        # App 直连优先：详情接口不消耗取流额度、也不需要注册 profile_token，
        # 单次 0.3~0.8s；签名服务要注册设备（1~2s），只在直连失败时兜底。
        # 8788 签名接口同时保留：「TV 盒直连上游常被 CDN 拦截」的场景仍然能走通。
        meta, eps = None, []
        try:
            meta, eps = _app_episode_detail(sid, config)
        except Exception:
            meta, eps = None, []
        if not eps:
            try:
                meta, eps = _hg_signed_detail(sid)
            except Exception:
                meta, eps = None, []
        if eps:
            # eps 元素形如 "第N集$hg-episode-v1:<vid>"，拆成 (标题, 播放id)。
            # 播放 id 里带上该集真实的 content_type（对齐 node 的 hgPlayId），
            # 否则进程重载后表里缺项会退化成 1，1004 那类剧取流必空。
            pairs = []
            order = []
            for e in eps:
                title, _, ep = str(e).partition("$")
                vid = ep.replace(EPISODE_PREFIX, "")
                order.append(vid)
                pairs.append((title, _hg_play_id(vid, _EP_CT.get(vid) or 0)))
            _remember_series(sid, order)
            # App 取流不区分免费/会员集, 不再标注(会员)
            marked = [(title, vid) for title, vid in pairs]
            # 线路栏显示清晰度（1·1080P / 2·720P / …），每档一条线路。
            # 详情页绝不预取：一次取流就带回全部档位，真正请求只在播放那一刻发生。
            # 大剧集(>200集)用单线路 tiers=None：一次取流由 playerContent 给出多档 url 数组，
            # 避免 档位×集数 撑爆壳导致详情页卡死（如"灵葫仙缘"1000集×7档）。
            _tiers = _quality_lines() if marked and len(marked) <= 200 else (None if marked else [])
            play_from, play_url = _build_play(marked, _tiers)
            remarks = meta.get("remarks") or ""
            intro = meta.get("intro") or ""
            notes = []
            if pairs and (_throttle_blocked() or _hg_blocked()):
                notes.append("上游刚限流, 若这集只有 10 秒就结束, 等 1~2 分钟再点播放"
                             "(不会消耗次数, 稍后会自动恢复)。")
            if notes:
                intro = (intro + "\n\n" if intro else "") + "\n".join("提示: " + n for n in notes)
            return {"list": [{
                "vod_id": sid, "vod_name": meta.get("title") or sid,
                "vod_pic": meta.get("cover") or "", "vod_year": "", "vod_area": "",
                "vod_director": "", "vod_actor": meta.get("actors") or "",
                "vod_content": intro, "vod_remarks": remarks,
                "vod_play_from": play_from, "vod_play_url": play_url
            }]}
        # 兜底: 官网详情
        p = ((_data(SITE + "/detail?series_id=" + quote(sid, safe="")).get("loaderData") or {}).get("detail_page") or {})
        s = p.get("seriesDetail") or {}
        vids = s.get("vid_list") or []
        # 2026-11-27 起官网详情只给 3 个混淆试看 ID（episode_cnt 仍是全量），
        # 对齐 v0.16.24 EpisodeDirectory：集数不足时用 App 匿名签名取完整目录。
        try:
            cnt = int(s.get("episode_cnt") or 0)
            if cnt and len(vids) < cnt:
                full = _directory_episodes(sid, cnt, config)
                if full and len(full) > len(vids):
                    vids = full
        except Exception:
            pass
        actors = [str(x.get("nickname")) for x in (s.get("celebrities") or []) if isinstance(x, dict) and x.get("nickname")]
        # 官网详情同样带 series 级 content_type，逐集记进表里，别让播放退化成 1
        try:
            series_ct = int(s.get("content_type") or 0)
        except (TypeError, ValueError):
            series_ct = 0
        pairs = []
        order = []
        for i, v in enumerate(vids):
            vid = str(v)
            order.append(vid)
            if series_ct > 0:
                _EP_CT[vid] = series_ct
            pairs.append(("第%d集" % (i + 1), _hg_play_id(vid, series_ct)))
        if series_ct > 0:
            _ep_ct_save()
        _remember_series(sid, order)
        marked = [(title, vid) for title, vid in pairs]
        # 线路栏显示清晰度（与 App 直连分支一致），不再分季
        # 大剧集(>200集)用单线路 tiers=None：一次取流由 playerContent 给出多档 url 数组，
        # 避免 档位×集数 撑爆壳导致详情页卡死（如"灵葫仙缘"1000集×7档）。
        _tiers = _quality_lines() if marked and len(marked) <= 200 else (None if marked else [])
        play_from, play_url = _build_play(marked, _tiers)
        remarks = str(s.get("episode_right_text") or "")
        return {"list": [{"vod_id": sid, "vod_name": str(s.get("series_name") or ""), "vod_pic": str(s.get("series_cover") or ""), "vod_year": "", "vod_area": "", "vod_director": "", "vod_actor": ",".join(actors), "vod_content": str(s.get("series_intro") or ""), "vod_remarks": remarks, "vod_play_from": play_from, "vod_play_url": play_url}]}

    def playerContent(self, flag, id, vipFlags=None):
        raw = str(id).replace(EPISODE_PREFIX, "")
        # 登录相关条目被误点时, 交给播放器打开登录页(不至于黑屏报错)
        if raw.startswith("hg_login"):
            return {"parse": 1, "jx": 0, "playUrl": "",
                    "url": _LOGIN.qr_url or (SITE + "/"), "header": {"User-Agent": UA}}
        # 播放 id 形如 base64({vid,content_type}) + "@1080"（后者是线路栏选的档位）
        body, _, tier_hint = raw.partition("@")
        tier_hint = tier_hint.strip()
        if not tier_hint.isdigit():
            tier_hint = ""
        vid, ct_hint = _hg_parse_play_id(body.strip())
        header = {"User-Agent": UA, "Referer": PUBLIC_SITE + "/"}

        # 正片只有一条路: App 取流(CENC) + 本机解密串流。官网
        # /video/public/<vid>/360p.mp4 只是给搜索引擎看的 10 秒试看, 最后才用。
        #
        # 与内置 node 源（16_manjuhongguo.js）对齐的两点关键差异:
        #   1. **一次取流拿到全部清晰度**（video_model 里每档自带 main_url +
        #      encrypt_info.kid/spade_a），播放时不再按档位重复打上游 ——
        #      旧实现每切一档/每播一集都多烧一次额度, 于是"这集能播下集不行"。
        #   2. 交给 playerContent 的是一个 [档位名, 地址, 档位名, 地址, ...] 数组,
        #      播放器自己列线路, 与 node 源返回多路 url 的行为一致。
        try:
            port = _start_stream_server()
        except Exception:
            port = 0
        public_url = _public_media_url(vid)
        # 弹幕: 详情页记过 vid->series_id 才挂(缺 series_id 时评论接口恒定回 103001)
        try:
            dm = _dm_payload(port, vid)
        except Exception:
            dm = {}
        if port and vid.isdigit():
            tracks = []
            error = ""
            try:
                model = _video_model(vid, self._cfg(), ct_hint=ct_hint)
                fb = _fallback_api_value(model.get("fallback_api"))
                tracks = []
                if _hg_content_type(vid, ct_hint) == 1001:
                    # 创作者合集分集：未加密直链（h264 360p / h265_hvc1 720p），
                    # 不走 CENC 也不走 bytevc2 备用接口。
                    tracks = _album_plain_tracks(model)
                    if not tracks:
                        raise HongguoPluginError("合集分集没有可用档位")
                    _play_log("play %s -> 合集分集直链 %d 档" % (vid, len(tracks)))
                else:
                    # v5: 按集判定视频编码。bytevc2 通用壳子解不了，走原 CENC
                    # 会「只有声音没图像」；改走 fallback_api 的 codec_type=1
                    # 拿同档标准 hvc1 未加密直链。
                    verdict = _hg_codec_verdict(model)
                    if verdict in ("bytevc2", "unknown"):
                        tracks = _hg_plain_model(fb)
                        if not tracks and verdict == "bytevc2":
                            # ④ 自愈：备用接口偶发失败 -> 作废模型缓存重取一次再试
                            _MODEL_CACHE.pop(vid, None)
                            try:
                                model = _video_model(vid, self._cfg(), ct_hint=ct_hint)
                                fb = _fallback_api_value(model.get("fallback_api"))
                                tracks = _hg_plain_model(fb)
                            except Exception:
                                tracks = []
                        if not tracks and verdict == "bytevc2":
                            # v5.1/43集：兼容接口 force_codec=h264 给加密 h265，
                            # 配原模型 kid/spade 走既有 CENC 解密链（实测 hvc1 无 encv）。
                            tracks = _hg_compat_cenc_tracks(model, fb)
                        if tracks:
                            _play_log("play %s -> %s 转标准 hvc1 %s %d 档"
                                      % (vid, verdict,
                                         "加密" if tracks[0][1].get("spade") else "直链",
                                         len(tracks)))
                        elif verdict == "bytevc2":
                            # ② 绝不静默回落原 bytevc2 CENC：那必然只有声音没图像。
                            # 明确报错让播放器换线路/重试，日志里也能直接看到。
                            raise HongguoPluginError("bytevc2 且无可用标准 H.265 档位")
                        else:
                            # ① gear 全空只是「不确定」，回落原路径不算退化
                            tracks = _cenc_tracks(model)
                    else:
                        tracks = _cenc_tracks(model)
                if fb and tracks and not tracks[0][1].get("spade"):
                    _PLAIN_FB[vid] = fb
            except Exception as exc:
                error = str(exc)[:70]
                tracks = []
            if tracks:
                if tier_hint:
                    # 线路栏选的是清晰度 → 只给这一档（命中不了的档位就退到最接近的）
                    name, item = _pick_track(tracks, tier_hint)
                    item = dict(item, vid=vid)
                    query = urlencode({
                        "src": item.get("src") or "",
                        "kid": item.get("kid") or "",
                        "spade": item.get("spade") or "",
                        "fb": item.get("fb") or "",
                        "name": name,
                        # 带上 vid：流服务端写日志、以及"媒体地址全线失败时作废
                        # model 缓存"都要用到，不能只靠进程内的映射表
                        # （App 重启后从播放器缓存直接续播时表是空的）。
                        "vid": vid,
                    })
                    # 播放器真正发请求前先把 CENC 计划建好：1080P 计划要 1.2s，
                    # 不预热的话这段时间全是黑屏等待。
                    _warm_plan(item)
                    # 顺手把下一集的取流在后台做掉：切集时就是 0 秒起播
                    try:
                        _prefetch_next(vid, self._cfg())
                    except Exception:
                        pass
                    _play_log("play %s -> %s 单档 %dP (ct=%d)"
                              % (vid, name, int(item.get("height") or 0),
                                 _hg_content_type(vid, ct_hint)))
                    return _dm_attach({"parse": 0, "jx": 0, "playUrl": "",
                                       "url": "http://127.0.0.1:%d/hg.mp4?%s" % (port, query),
                                       "header": {"User-Agent": UA}}, dm)
                pairs = []
                for name, item in tracks:
                    # 每档都登记备用节点：播放器可能直接选非首选档，
                    # 那一档 403 时也得能就地换 CDN。
                    _media_register(item.get("src"), item.get("alts"), vid)
                    query = urlencode({
                        "src": item["src"],
                        "kid": item["kid"],
                        "spade": item["spade"],
                        "fb": item.get("fb") or "",
                        "name": name,
                        "vid": vid,
                    })
                    pairs.append(name)
                    pairs.append("http://127.0.0.1:%d/hg.mp4?%s" % (port, query))
                if tracks:
                    _warm_plan(dict(tracks[0][1], vid=vid))
                try:
                    _prefetch_next(vid, self._cfg())
                except Exception:
                    pass
                _play_log("play %s -> %d 档 (ct=%d)"
                          % (vid, len(tracks), _hg_content_type(vid, ct_hint)))
                return _dm_attach({"parse": 0, "jx": 0, "playUrl": "",
                                   "url": pairs, "header": {"User-Agent": UA}}, dm)
            _play_log("play %s -> app-stream FAIL(%s), fallback preview(10s)"
                      % (vid, error or "无可用档位"))
        # 2026-11-23: App 取流全链路回空前, 先试官网完整公开兜底片源
        # (/api/video/protected/fallback-play-info) —— 返回整集 360p H.264 MP4,
        # 不是下面 /video/public 的 10 秒 SEO 试看。公开 CDN 直链无需解密/特殊头。
        if vid.isdigit():
            web_full = _web_fallback_url(vid)
            if web_full:
                _play_log("play %s -> web full fallback (360p 完整片源)" % vid)
                return _dm_attach({"parse": 0, "jx": 0, "playUrl": "",
                                   "url": web_full,
                                   "header": {"User-Agent": _WEBFB_UA,
                                              "Referer": _WEBFB_ORIGIN + "/"}}, dm)
        # 兜底: 官网公开直链(仅 10 秒试看片段)
        if public_url and _public_ok(public_url):
            return {"parse": 0, "jx": 0, "playUrl": "", "url": public_url, "header": header}
        if public_url:
            # HEAD 未确认也直接给, 让播放器自行决定
            return {"parse": 0, "jx": 0, "playUrl": "", "url": public_url, "header": header}
        proxy = self.getProxyUrl() if hasattr(self, "getProxyUrl") else ""
        if proxy:
            sep = "&" if "?" in proxy else "?"
            url = proxy + sep + "do=hg_cenc&vid=" + quote(vid, safe="")
            return {"parse": 0, "jx": 0, "playUrl": "", "url": url,
                    "header": {"User-Agent": UA}}
        return {"parse": 1, "jx": 0, "playUrl": "", "url": SITE + "/", "header": {"User-Agent": UA}}

    def localProxy(self, param):
        raw = str((param or {}).get("vid") or (param or {}).get("id") or "")
        if not raw:
            return [400, "text/plain", b"missing vid"]
        wanted = "1080"
        vid = raw
        if "@" in raw:
            vid, tier = raw.rsplit("@", 1)
            if tier.isdigit():
                wanted = tier
        try:
            model = _video_model(vid, self._cfg())
            _, item = _select_quality(_video_list_from_model(model), wanted)
            url = _media_url(item)
            spade = _spade_value(item)
            if not url or not spade:
                return [502, "text/plain", b"video model unavailable"]
            try:
                key_seed = _key_seed_from_model(model)
                if key_seed:
                    url = _decrypt_spade_url(url, key_seed)
            except Exception:
                pass
            r = _http().get(url, headers={"User-Agent": MEDIA_UA, "Referer": "https://novel.snssdk.com/"}, timeout=90)
            r.raise_for_status()
            plain = decrypt_mp4_cenc(r.content, derive_content_key(spade))
            return [200, "video/mp4", plain]
        except Exception:
            return [502, "text/plain", b"media resolve failed"]

# ===== v0.9.3-beta.5 App 搜索：GET /reading/bookapi/search/tab/v =====
# 上游规则：未注册设备恒回 HTTP 200 + 0 字节；注册过的设备回 code=0 + search_tabs。
# 每页 10 条请求、过滤后通常 6 条短剧；翻页靠 next_offset / passback / search_id。
_APP_SEARCH_CTX: dict = {}

def _app_search_v093(keyword, page=1):
    """返回 (TVBox vod 卡片列表, has_more)。失败返回 ([], False) 由旧链兜底。"""
    kw = _text(keyword)[:30]
    if not kw:
        return [], False
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    dev = _v51_dev()
    if dev.get("reg") != 1:
        return [], False
    devices = {
        "device_id": _text(dev.get("did")), "iid": _text(dev.get("iid")),
        "install_id": _text(dev.get("iid")),
        "device_brand": "Redmi", "device_model": "25053RT47C",
        "device_type": "25053RT47C", "os_version": "16",
        "version_name": "7.4.7.32", "ua": APP_UA,
    }
    if not devices["device_id"].isdigit() or not devices["iid"].isdigit():
        return [], False
    ctx = _APP_SEARCH_CTX.get(kw) if page > 1 else None
    params = _app_params(devices)
    params.update({
        "version_code": "74732", "manifest_version_code": "74732",
        "update_version_code": "74732", "pv_player": "74732",
        "query": kw, "tab_name": "feed", "search_source": "1",
        "offset": "0", "count": "10", "use_correct": "true",
    })
    if ctx:
        params["offset"] = str(ctx.get("offset") or (page - 1) * 6)
        if ctx.get("passback"):
            params["passback"] = ctx["passback"]
        if ctx.get("search_id"):
            params["search_id"] = ctx["search_id"]
    signed_headers, signed_url = _core_sixgod(
        API_HOST + "/reading/bookapi/search/tab/v",
        params, devices, None, _app_headers(devices))
    r = _http().get(signed_url, headers=signed_headers, timeout=15)
    if r.status_code != 200 or not r.content:
        return [], False
    j = r.json()
    if str(j.get("code", -1)) != "0":
        return [], False
    tabs = j.get("search_tabs") or []
    tab = tabs[0] if tabs and isinstance(tabs[0], dict) else {}
    rows = tab.get("data") or []
    out, seen = [], set()
    for cell in rows:
        if not isinstance(cell, dict):
            continue
        sid = _text(cell.get("book_id") or cell.get("search_result_id")
                    or cell.get("series_id"))
        if not sid.isdigit() or sid in seen:
            continue
        vd = cell.get("video_data")
        vd = vd[0] if isinstance(vd, list) and vd else (vd if isinstance(vd, dict) else {})
        detail = cell.get("video_detail") if isinstance(cell.get("video_detail"), dict) else {}
        inner = vd.get("video_detail") if isinstance(vd.get("video_detail"), dict) else {}
        # 创作者合集(1003)：搜索卡自身没有 episode_cnt，信息都在 album_info 里
        # （对齐 hongguo-android 0.9.4 CreatorAlbum.searchCard）。
        if _text(vd.get("content_type")) == "1003":
            alb = vd.get("album_info") if isinstance(vd.get("album_info"), dict) else {}
            try:
                acnt = int(alb.get("episode_cnt") or 0)
            except (TypeError, ValueError):
                acnt = 0
            atitle = re.sub(r"<[^>]+>", "", _text(alb.get("title"))).strip()
            aid = _text(alb.get("album_id_str")) or _text(alb.get("album_id"))
            if alb and acnt > 0 and atitle and (not aid or aid == sid) and not (
                    alb.get("disable_play") or alb.get("is_private")):
                aauthor = ""
                try:
                    aauthor = _text(((alb.get("ugc_user_info") or {}).get("base_info") or {}).get("user_name"))
                except Exception:
                    aauthor = ""
                seen.add(sid)
                out.append({
                    "vod_id": sid, "vod_name": atitle,
                    "vod_pic": _text(alb.get("cover")) or _text(vd.get("cover")),
                    "vod_remarks": "合集·全%d集" % acnt,
                    "vod_content": re.sub(r"<[^>]+>", "", _text(alb.get("intro"))).strip() or aauthor,
                })
                continue
        cnt = detail.get("episode_cnt") or vd.get("episode_cnt") or inner.get("episode_cnt") or 0
        try:
            cnt = int(cnt)
        except (TypeError, ValueError):
            cnt = 0
        if cnt <= 0:  # 新版只保留短剧（有集数）
            continue
        hl = cell.get("search_high_light")
        title = _text(hl.get("title").get("text")) if isinstance(hl, dict) and isinstance(hl.get("title"), dict) else ""
        title = title or _text(detail.get("series_title")) or _text(vd.get("title")) or _text(inner.get("series_title"))
        if not title:
            continue
        cover = _text(vd.get("cover")) or _text(inner.get("series_cover")) or _text(detail.get("series_cover"))
        seen.add(sid)
        out.append({
            "vod_id": sid, "vod_name": title, "vod_pic": cover,
            "vod_remarks": "全%s集" % cnt,
            "vod_content": _text(vd.get("series_intro") or inner.get("series_intro")
                                 or detail.get("series_intro")),
        })
    has_more = bool(tab.get("has_more")) and bool(rows)
    try:
        nxt = int(tab.get("next_offset") or 0)
    except (TypeError, ValueError):
        nxt = 0
    if nxt <= 0 and ctx:
        nxt = int(ctx.get("offset") or 0) + len(rows)
    if has_more:
        _APP_SEARCH_CTX[kw] = {
            "offset": nxt, "passback": _text(tab.get("passback")),
            "search_id": _text(tab.get("search_id")),
        }
        if len(_APP_SEARCH_CTX) > 32:
            _APP_SEARCH_CTX.clear()
    return out, has_more
