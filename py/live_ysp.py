# -*- coding: utf-8 -*-
"""
全能直播 · 纯 Python 版（TVBox / 无名影视 / mo-webhtv 通用）
============================================================
零 DLL、零 ctypes：央视/卫视走纯 Python TEA 算 cKey -> bkliveinfo.ysp.cctv.cn
拿明流 m3u8；第三方直连频道输出裸 URL。写法与 live_ysp.py 一致，两端可用。

用法（当直播源 api 填）：
    https://gitee.com/ghtxhe/sky/raw/master/qnzb.py
"""
import sys
import os
import time
import json
import random
import struct
import binascii
import hashlib
import base64
import requests
import threading
from datetime import datetime
from urllib.parse import urlparse, urljoin
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from urllib3.exceptions import InsecureRequestWarning

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        def getProxyUrl(self):
            return "http://127.0.0.1:9978/proxy?do=py&"
        def init(self, extend): pass
        def getName(self): return "全能直播"
        def liveContent(self, url): return ""
        def localProxy(self, params): return []
        def destroy(self): return ""

CHANNELS = {
    'cctv1':     {'name': 'CCTV1',     'cnlid': '2024078201', 'livepid': '600001859', 'defn': 'fhd'},
    'cctv2':     {'name': 'CCTV2',     'cnlid': '2024075401', 'livepid': '600001800', 'defn': 'fhd'},
    'cctv3':     {'name': 'CCTV3',     'cnlid': '2024068501', 'livepid': '600001801', 'defn': 'fhd'},
    'cctv4':     {'name': 'CCTV4',     'cnlid': '2029797101', 'livepid': '600001814', 'defn': 'fhd'},
    'cctv5':     {'name': 'CCTV5',     'cnlid': '2024078401', 'livepid': '600001818', 'defn': 'fhd'},
    'cctv5p':    {'name': 'CCTV5+',    'cnlid': '2024078001', 'livepid': '600001817', 'defn': 'fhd'},
    'cctv6':     {'name': 'CCTV6',     'cnlid': '2013693901', 'livepid': '600108442', 'defn': 'fhd'},
    'cctv7':     {'name': 'CCTV7',     'cnlid': '2024072001', 'livepid': '600004092', 'defn': 'fhd'},
    'cctv8':     {'name': 'CCTV8',     'cnlid': '2029793001', 'livepid': '600001803', 'defn': 'fhd'},
    'cctv9':     {'name': 'CCTV9',     'cnlid': '2024078601', 'livepid': '600004078', 'defn': 'fhd'},
    'cctv10':    {'name': 'CCTV10',    'cnlid': '2024078701', 'livepid': '600001805', 'defn': 'fhd'},
    'cctv11':    {'name': 'CCTV11',    'cnlid': '2027248701', 'livepid': '600001806', 'defn': 'fhd'},
    'cctv12':    {'name': 'CCTV12',    'cnlid': '2027248801', 'livepid': '600001807', 'defn': 'fhd'},
    'cctv13':    {'name': 'CCTV13',    'cnlid': '2029797201', 'livepid': '600001811', 'defn': 'fhd'},
    'cctv14':    {'name': 'CCTV14',    'cnlid': '2027248901', 'livepid': '600001809', 'defn': 'fhd'},
    'cctv15':    {'name': 'CCTV15',    'cnlid': '2027249001', 'livepid': '600001815', 'defn': 'fhd'},
    'cctv16':    {'name': 'CCTV16',    'cnlid': '2027249101', 'livepid': '600098637', 'defn': 'fhd'},
    'cctv164k':  {'name': 'CCTV16(4K)',    'cnlid': '2027249301', 'livepid': '600099502', 'defn': 'fhd'},
    'cctv17':    {'name': 'CCTV17',    'cnlid': '2027249401', 'livepid': '600001810', 'defn': 'fhd'},
    'cctv4k':    {'name': 'CCTV4K',        'cnlid': '2029810301', 'livepid': '600002264', 'defn': 'fhd'},
    'cctv8k':    {'name': 'CCTV8K',        'cnlid': '2026774101', 'livepid': '600156816', 'defn': 'fhd'},
    'cgtn':      {'name': 'CGTN',           'cnlid': '2024181701', 'livepid': '600014550', 'defn': 'fhd'},
    'cgtnfy':    {'name': 'CGTN法语频道',   'cnlid': '2024181801', 'livepid': '600084704', 'defn': 'fhd'},
    'cgtney':    {'name': 'CGTN俄语频道',   'cnlid': '2024181901', 'livepid': '600084758', 'defn': 'fhd'},
    'cgtnalby':  {'name': 'CGTN阿拉伯语频道','cnlid': '2024182001', 'livepid': '600084782', 'defn': 'fhd'},
    'cgtnxby':   {'name': 'CGTN西班牙语频道','cnlid': '2024182101', 'livepid': '600084744', 'defn': 'fhd'},
    'cgtnwyjl':  {'name': 'CGTN外语纪录频道','cnlid': '2024182301', 'livepid': '600084781', 'defn': 'fhd'},
    'cctvfyjc':  {'name': '风云剧场',   'cnlid': '2025637103', 'livepid': '600099658', 'defn': 'shd'},
    'cctvdyjc':  {'name': '第一剧场',   'cnlid': '2026874203', 'livepid': '600099655', 'defn': 'shd'},
    'cctvhjjc':  {'name': '怀旧剧场',   'cnlid': '2026874303', 'livepid': '600099620', 'defn': 'shd'},
    'bjws':      {'name': '北京卫视',       'cnlid': '2024052703', 'livepid': '600002309', 'defn': 'fhd'},
    'jsws':      {'name': '江苏卫视',       'cnlid': '2024171103', 'livepid': '600002521', 'defn': 'fhd'},
    'dfws':      {'name': '东方卫视',       'cnlid': '2024054503', 'livepid': '600002483', 'defn': 'fhd'},
    'zjws':      {'name': '浙江卫视',       'cnlid': '2024054703', 'livepid': '600002520', 'defn': 'fhd'},
    'hnws':      {'name': '湖南卫视',       'cnlid': '2024054803', 'livepid': '600002475', 'defn': 'fhd'},
    'hbws':      {'name': '湖北卫视',       'cnlid': '2024171203', 'livepid': '600002508', 'defn': 'fhd'},
    'gdws':      {'name': '广东卫视',       'cnlid': '2024060903', 'livepid': '600002485', 'defn': 'fhd'},
    'gxws':      {'name': '广西卫视',       'cnlid': '2024060703', 'livepid': '600002509', 'defn': 'fhd'},
    'hljws':     {'name': '黑龙江卫视',     'cnlid': '2029797003', 'livepid': '600002498', 'defn': 'fhd'},
    'hnws2':     {'name': '海南卫视',       'cnlid': '2024055603', 'livepid': '600002506', 'defn': 'fhd'},
    'cqws':      {'name': '重庆卫视',       'cnlid': '2024061103', 'livepid': '600002531', 'defn': 'fhd'},
    'szws':      {'name': '深圳卫视',       'cnlid': '2024061303', 'livepid': '600002481', 'defn': 'fhd'},
    'scws':      {'name': '四川卫视',       'cnlid': '2024061403', 'livepid': '600002516', 'defn': 'fhd'},
    'henanws':   {'name': '河南卫视',       'cnlid': '2029797303', 'livepid': '600002525', 'defn': 'fhd'},
    'fjdnhz':    {'name': '东南卫视',       'cnlid': '2024061503', 'livepid': '600002484', 'defn': 'fhd'},
    'gzhws':     {'name': '贵州卫视',       'cnlid': '2024061603', 'livepid': '600002490', 'defn': 'fhd'},
    'jxws':      {'name': '江西卫视',       'cnlid': '2024061703', 'livepid': '600002503', 'defn': 'fhd'},
    'lnws':      {'name': '辽宁卫视',       'cnlid': '2024171303', 'livepid': '600002505', 'defn': 'fhd'},
    'ahws':      {'name': '安徽卫视',       'cnlid': '2024171403', 'livepid': '600002532', 'defn': 'fhd'},
    'hbws2':     {'name': '河北卫视',       'cnlid': '2024171503', 'livepid': '600002493', 'defn': 'fhd'},
    'sdws':      {'name': '山东卫视',       'cnlid': '2029787903', 'livepid': '600002513', 'defn': 'fhd'},
    'tjws':      {'name': '天津卫视',       'cnlid': '2019927003', 'livepid': '600152137', 'defn': 'fhd'},
    'jlws':      {'name': '吉林卫视',       'cnlid': '2025561503', 'livepid': '600190405', 'defn': 'fhd'},
    'shanxiws':  {'name': '陕西卫视',       'cnlid': '2029795103', 'livepid': '600190400', 'defn': 'fhd'},
    'nxws':      {'name': '宁夏卫视',       'cnlid': '2025608503', 'livepid': '600190737', 'defn': 'fhd'},
    'nmgws':     {'name': '内蒙古卫视',     'cnlid': '2025561203', 'livepid': '600190401', 'defn': 'fhd'},
    'ynws':      {'name': '云南卫视',       'cnlid': '2025561303', 'livepid': '600190402', 'defn': 'fhd'},
    'shanxiws2': {'name': '山西卫视',       'cnlid': '2025560803', 'livepid': '600190407', 'defn': 'fhd'},
    'qhws':      {'name': '青海卫视',       'cnlid': '2025559103', 'livepid': '600190406', 'defn': 'fhd'},
    'xzws':      {'name': '西藏卫视',       'cnlid': '2025558003', 'livepid': '600190403', 'defn': 'fhd'},
    'xjws':      {'name': '新疆卫视',       'cnlid': '2019927403', 'livepid': '600152138', 'defn': 'fhd'}
}

CHANNEL_GROUPS = {
    '央视': [
        'cctv1', 'cctv2', 'cctv3', 'cctv4', 'cctv5', 'cctv5p', 'cctv6', 'cctv7',
        'cctv8', 'cctv9', 'cctv10', 'cctv11', 'cctv12', 'cctv13', 'cctv14',
        'cctv15', 'cctv16', 'cctv164k', 'cctv17', 'cctv4k', 'cctv8k',
        'cgtn', 'cgtnfy', 'cgtney', 'cgtnalby', 'cgtnxby', 'cgtnwyjl', 'cctvfyjc', 'cctvdyjc', 'cctvhjjc'
    ],
    '卫视': [
        'bjws', 'jsws', 'dfws', 'zjws', 'hnws', 'hbws', 'gdws', 'gxws',
        'hljws', 'hnws2', 'cqws', 'szws', 'scws', 'henanws', 'fjdnhz',
        'gzhws', 'jxws', 'lnws', 'ahws', 'hbws2', 'sdws', 'tjws', 'jlws',
        'shanxiws', 'nxws', 'nmgws', 'ynws', 'shanxiws2', 'qhws', 'xzws',
        'xjws'
    ]
}

DIRECT_GROUPS = {
    '河南频道': [
        ('河南卫视', 'https://tv1288.xyz/hntv.php?id=hnws'),
        ('河南都市', 'https://tv1288.xyz/hntv.php?id=hnds'),
        ('河南民生', 'https://tv1288.xyz/hntv.php?id=hnms'),
        ('河南法治', 'https://tv1288.xyz/hntv.php?id=hmfz'),
        ('河南电视剧', 'https://tv1288.xyz/hntv.php?id=hndsj'),
        ('河南新闻', 'https://tv1288.xyz/hntv.php?id=hnxw'),
        ('河南公共', 'https://tv1288.xyz/hntv.php?id=hngg'),
        ('河南乡村', 'https://tv1288.xyz/hntv.php?id=hnxc'),
    ],
    '浙江频道': [
        ('浙江卫视', 'https://ali-m-l.cztv.com/channels/lantian/channel001/1080p.m3u8'),
        ('浙江公共新闻', 'https://ali-m-l.cztv.com/channels/lantian/channel007/1080p.m3u8'),
        ('浙江国际', 'https://ali-m-l.cztv.com/channels/lantian/channel010/1080p.m3u8'),
        ('浙江少儿', 'https://ali-m-l.cztv.com/channels/lantian/channel008/1080p.m3u8'),
        ('浙江教科影视', 'https://ali-m-l.cztv.com/channels/lantian/channel004/1080p.m3u8'),
        ('之江纪录', 'https://ali-m-l.cztv.com/channels/lantian/channel012/1080p.m3u8'),
        ('浙江民生休闲', 'https://ali-m-l.cztv.com/channels/lantian/channel006/1080p.m3u8'),
        ('浙江经视', 'https://ali-m-l.cztv.com/channels/lantian/channel003/1080p.m3u8'),
        ('浙江钱江都市', 'https://ali-m-l.cztv.com/channels/lantian/channel002/1080p.m3u8'),
    ],
    '电影轮播': [
        ('周星驰', 'https://live.metshop.top/huya/11342412'),
        ('林正英', 'https://live.metshop.top/huya/11342421'),
        ('周润发', 'https://live.metshop.top/huya/11342387'),
        ('成龙', 'https://live.metshop.top/huya/11342386'),
        ('李连杰', 'https://live.metshop.top/huya/11342390'),
        ('刘德华', 'https://live.metshop.top/huya/11342424'),
        ('古天乐', 'https://live.metshop.top/huya/29982675'),
        ('黄渤', 'https://live.metshop.top/huya/11352876'),
        ('甄子丹', 'https://live.metshop.top/huya/11352935'),
        ('贾玲', 'https://live.metshop.top/huya/30080235'),
        ('沈腾', 'https://live.metshop.top/huya/11601968'),
        ('王宝强', 'https://live.metshop.top/huya/30080251'),
        ('周星星', 'https://live.metshop.top/huya/11336587'),
        ('王晶', 'https://live.metshop.top/huya/11602058'),
        ('洪金宝', 'https://live.metshop.top/huya/11279251'),
        ('梁家辉', 'https://live.metshop.top/huya/11342429'),
        ('许冠英', 'https://live.metshop.top/huya/11601972'),
        ('宫崎骏', 'https://live.metshop.top/huya/21059614'),
        ('星爷-电影解读', 'https://live.metshop.top/huya/21136378'),
        ('电影_强森', 'https://live.metshop.top/huya/21059581'),
        ('电影_斯坦森', 'https://live.metshop.top/huya/21059588'),
        ('电影_漫威', 'https://live.metshop.top/huya/11602034'),
        ('电影_宇宙', 'https://live.metshop.top/huya/11342428'),
        ('电影_怪兽', 'https://live.metshop.top/huya/21059577'),
        ('惊悚-解说', 'https://live.metshop.top/huya/16865726'),
        ('电影_玄幻', 'https://live.metshop.top/huya/11342414'),
        ('电影_谍战', 'https://live.metshop.top/huya/21059585'),
        ('电影_战争', 'https://live.metshop.top/huya/21059592'),
        ('电影_喜剧', 'https://live.metshop.top/huya/11352877'),
        ('电影_港片', 'https://live.metshop.top/huya/11602043'),
        ('电影_国产', 'https://live.metshop.top/huya/11352973'),
        ('电影_贺岁', 'https://live.metshop.top/huya/11601971'),
        ('电影_贺岁片', 'https://live.metshop.top/huya/11601986'),
        ('电影_贺岁海外', 'https://live.metshop.top/huya/29982623'),
        ('电影_功夫片', 'https://live.metshop.top/huya/11352941'),
        ('电影_黑帮片', 'https://live.metshop.top/huya/11336719'),
        ('电影_丧尸片', 'https://live.metshop.top/huya/21059578'),
        ('电影_灾难片', 'https://live.metshop.top/huya/11602075'),
        ('电影_战争片', 'https://live.metshop.top/huya/21059574'),
        ('电影_古装片', 'https://live.metshop.top/huya/11336590'),
        ('电影_无名影院', 'https://live.metshop.top/huya/11602041'),
        ('电影_高分动作', 'https://live.metshop.top/huya/11352884'),
        ('电影_搞笑喜剧', 'https://live.metshop.top/huya/11342423'),
        ('电影_喜剧专场', 'https://live.metshop.top/huya/11602044'),
        ('电影_欢笑影院', 'https://live.metshop.top/huya/11352894'),
        ('电影_不挤影院', 'https://live.metshop.top/huya/11352897'),
        ('电影_国产悬疑', 'https://live.metshop.top/huya/11342395'),
        ('电影_快意江湖', 'https://live.metshop.top/huya/11342435'),
        ('电影_黑帮斗争', 'https://live.metshop.top/huya/11342419'),
        ('电影_古墓系列', 'https://live.metshop.top/huya/11352913'),
        ('电影_嫣然影厅', 'https://live.metshop.top/huya/11601977'),
        ('电影_女神系列', 'https://live.metshop.top/huya/11336571'),
        ('电影_经典女神', 'https://live.metshop.top/huya/11352909'),
        ('电影_经典港片', 'https://live.metshop.top/huya/11352965'),
        ('电影_喜乐影院', 'https://live.metshop.top/huya/21059580'),
        ('电影_蘑菇影厅', 'https://live.metshop.top/huya/11601981'),
        ('电影_搞笑恐怖', 'https://live.metshop.top/huya/11601960'),
        ('电影_死神来了', 'https://live.metshop.top/huya/11352903'),
        ('电影_怪兽系列', 'https://live.metshop.top/huya/21059554'),
        ('电影_国产动画系列', 'https://live.metshop.top/huya/30080188'),
        ('电影_红色经典系列', 'https://live.metshop.top/huya/11602076'),
        ('电影_狄仁杰系列', 'https://live.metshop.top/huya/30080229'),
        ('电影_倩女幽魂系列', 'https://live.metshop.top/huya/30627334'),
        ('电影_陆小凤系列系列', 'https://live.metshop.top/huya/11342427'),
        ('电影_黄飞鸿方世玉系列', 'https://live.metshop.top/huya/11602055'),
        ('电影_最佳拍档系列', 'https://live.metshop.top/huya/11342423'),
        ('电影_古惑仔系列', 'https://live.metshop.top/huya/30569079'),
        ('电影_超级英雄系列', 'https://live.metshop.top/huya/11352950'),
        ('电影_哈利波特系列', 'https://live.metshop.top/huya/29982669'),
        ('动漫-茶啊二中[216]', 'https://live.metshop.top/huya/11213191'),
        ('动漫-斗罗大陆', 'https://live.metshop.top/huya/11352906'),
        ('动漫-斗破苍穹', 'https://live.metshop.top/huya/11336572'),
        ('动漫_火影忍者', 'https://live.metshop.top/huya/11352974'),
        ('动漫_柯南国语版', 'https://live.metshop.top/huya/30080148'),
        ('动漫_百变小樱', 'https://live.metshop.top/huya/21059587'),
        ('动漫-猫和老鼠[106]', 'https://live.metshop.top/huya/11352879'),
        ('动漫-哆啦A梦', 'https://live.metshop.top/huya/30649359'),
        ('动漫-海绵宝宝', 'https://live.metshop.top/huya/11352919'),
        ('剧集-西游记86版', 'https://live.metshop.top/huya/26355861'),
        ('剧集-三国演义', 'https://live.metshop.top/huya/11602081'),
        ('剧集-新三国', 'https://live.metshop.top/huya/11352944'),
        ('易中天品三国', 'https://live.metshop.top/huya/11602032'),
        ('剧集-新水浒', 'https://live.metshop.top/huya/11342384'),
        ('剧集-水浒传', 'https://live.metshop.top/huya/26355860'),
        ('剧集-红楼梦', 'https://live.metshop.top/huya/30080221'),
        ('剧集-康熙王朝', 'https://live.metshop.top/huya/11352940'),
        ('剧集-雍正王朝', 'https://live.metshop.top/huya/11342439'),
        ('剧集-大秦帝国', 'https://live.metshop.top/huya/11602077'),
        ('剧集-汉武大帝', 'https://live.metshop.top/huya/26355859'),
        ('剧集-大宋提刑官', 'https://live.metshop.top/huya/26355856'),
        ('剧集-庆余年', 'https://live.metshop.top/huya/11352960'),
        ('剧集-芈月传', 'https://live.metshop.top/huya/11352975'),
        ('剧集-还珠格格', 'https://live.metshop.top/huya/30080241'),
        ('剧集-封神榜yy', 'https://live.metshop.top/yy/1353426319'),
        ('剧集-封神榜', 'https://live.metshop.top/huya/20432237'),
        ('剧集-包青天', 'https://live.metshop.top/huya/20985820'),
        ('剧集-新白娘子传奇', 'https://live.metshop.top/yy/1354490667'),
        ('剧集-白蛇传', 'https://live.metshop.top/huya/21241798'),
        ('剧集-亮剑', 'https://live.metshop.top/yy/1356043643'),
        ('剧集-士兵突击', 'https://live.metshop.top/huya/11342430'),
        ('剧集-征服', 'https://live.metshop.top/huya/30311494'),
        ('剧集-乡村爱情系列', 'https://live.metshop.top/huya/30080255'),
        ('剧集-葛二蛋', 'https://live.metshop.top/huya/11602072'),
        ('剧集-爱情公寓', 'https://live.metshop.top/huya/11336726'),
        ('剧集-神探狄仁杰-高清', 'https://live.metshop.top/huya/11352958'),
        ('剧集-神探狄仁杰', 'https://live.metshop.top/huya/11342425'),
        ('剧集-铁齿铜牙纪晓岚[8]', 'https://live.metshop.top/huya/11342396'),
        ('剧集-康熙微服私访', 'https://live.metshop.top/huya/11342418'),
        ('剧集-铁齿铜牙纪晓岚', 'https://live.metshop.top/huya/11342396'),
        ('剧集-鹿鼎记-陈小春版', 'https://live.metshop.top/huya/11342412'),
        ('剧集-神雕侠侣-古天乐版', 'https://live.metshop.top/yy/1351762426'),
        ('剧集-神雕侠侣-古天乐版', 'https://live.ottiptv.cc/yy/1351762426'),
        ('剧集-神貂侠侣-陈晓版', 'https://live.metshop.top/huya/11352964'),
        ('剧集-天龙八部03版', 'https://live.metshop.top/huya/20985816'),
        ('剧集-倚天屠龙记', 'https://live.metshop.top/huya/11342403'),
        ('剧集-笑傲江湖-李亚鹏版', 'https://live.metshop.top/huya/26355790'),
        ('剧集-鬼吹灯', 'https://live.metshop.top/huya/11352871'),
        ('剧集-地下交通站', 'https://live.metshop.top/huya/11342433'),
        ('剧集-家有儿女', 'https://live.metshop.top/huya/11352872'),
        ('剧集-神医喜来乐', 'https://live.metshop.top/huya/11601978'),
        ('剧集-宰相刘罗锅', 'https://live.metshop.top/yy/1353892468'),
        ('剧集-宰相刘罗锅', 'https://live.ottiptv.cc/yy/1353892468'),
        ('剧集-济公', 'https://live.metshop.top/yy/1355265814'),
        ('小品', 'https://live.metshop.top/huya/11352938'),
        ('小品-重温经典', 'https://live.metshop.top/huya/29982631'),
        ('小品-开心麻花', 'https://live.metshop.top/huya/30080154'),
        ('小品-宋小宝', 'https://live.metshop.top/huya/30080192'),
        ('喜剧大赛', 'https://alicoccdncmnet-hd.inter.71edge.com/tslive/l1/c51_lb_728_300_t10/S2SosBg_68g057-zBj7nmfrgs91iP37_pf6vxKx85ogguLIU3CU8SW_Y7H-1PHvyi99Ii2JFYijxYOei6iZner8QzyvFSNdDHH4HKjClgQKWGTbBdcHKOCHdsU3b1N-BrKiw3S7j3SCX6dyCTs7rcy64zcIPximAOEVgehMq3yBKfCmtJcbxGNJTLBalpWxFnS9TqEPfTjxnpz6YXBKxsqktgAuvSZh0YMwgtqXXpGW4Acf6eDoCMetaXupxvOjeXiYwJ8PWE2EHCz8E5RUSVIkgzqdr0H_UCDMLBgDOxh9Fx5wQklSuDVjds1N736MIdknpyHFEh4FV_aYUv-nsSA/1dd9185f7c7a34c902ab9b23bf6e849c8/c51_lb_728_300_t10.m3u8?key=0baa5db205ac0d2962788b935d5dc8a5c&dis_t=1752408293&random=1&rand_hash=0&uuid=6f1d53dc-6873a0e5-454&qdpv=3&qd_bid=1&qd_sft=0&pv=0.1&cpt=0'),
        ('周星驰', 'https://iptv.catvod.com/huya/11342412'),
        ('林正英', 'https://iptv.catvod.com/huya/11342421'),
        ('周润发', 'https://iptv.catvod.com/huya/11342387'),
        ('成龙', 'https://iptv.catvod.com/huya/11342386'),
        ('李连杰', 'https://iptv.catvod.com/huya/11342390'),
        ('刘德华', 'https://iptv.catvod.com/huya/11342424'),
        ('古天乐', 'https://iptv.catvod.com/huya/29982675'),
        ('黄渤', 'https://iptv.catvod.com/huya/11352876'),
        ('甄子丹', 'https://iptv.catvod.com/huya/11352935'),
        ('贾玲', 'https://iptv.catvod.com/huya/30080235'),
        ('沈腾', 'https://iptv.catvod.com/huya/11601968'),
        ('王宝强', 'https://iptv.catvod.com/huya/30080251'),
        ('周星星', 'https://iptv.catvod.com/huya/11336587'),
        ('王晶', 'https://iptv.catvod.com/huya/11602058'),
        ('洪金宝', 'https://iptv.catvod.com/huya/11279251'),
        ('梁家辉', 'https://iptv.catvod.com/huya/11342429'),
        ('许冠英', 'https://iptv.catvod.com/huya/11601972'),
        ('星爷-电影解读', 'https://iptv.catvod.com/huya/21136378'),
        ('电影_强森', 'https://iptv.catvod.com/huya/21059581'),
        ('电影_斯坦森', 'https://iptv.catvod.com/huya/21059588'),
        ('电影_漫威', 'https://iptv.catvod.com/huya/11602034'),
        ('电影_宇宙', 'https://iptv.catvod.com/huya/11342428'),
        ('电影_怪兽', 'https://iptv.catvod.com/huya/21059577'),
        ('惊悚-解说', 'https://iptv.catvod.com/huya/16865726'),
        ('电影_玄幻', 'https://iptv.catvod.com/huya/11342414'),
        ('电影_谍战', 'https://iptv.catvod.com/huya/21059585'),
        ('电影_战争', 'https://iptv.catvod.com/huya/21059592'),
        ('电影_喜剧', 'https://iptv.catvod.com/huya/11352877'),
        ('电影_港片', 'https://iptv.catvod.com/huya/11602043'),
        ('电影_国产', 'https://iptv.catvod.com/huya/11352973'),
        ('电影_贺岁', 'https://iptv.catvod.com/huya/11601971'),
        ('电影_贺岁片', 'https://iptv.catvod.com/huya/11601986'),
        ('电影_贺岁海外', 'https://iptv.catvod.com/huya/29982623'),
        ('电影_功夫片', 'https://iptv.catvod.com/huya/11352941'),
        ('电影_黑帮片', 'https://iptv.catvod.com/huya/11336719'),
        ('电影_丧尸片', 'https://iptv.catvod.com/huya/21059578'),
        ('电影_灾难片', 'https://iptv.catvod.com/huya/11602075'),
        ('电影_战争片', 'https://iptv.catvod.com/huya/21059574'),
        ('电影_古装片', 'https://iptv.catvod.com/huya/11336590'),
        ('电影_无名影院', 'https://iptv.catvod.com/huya/11602041'),
        ('电影_高分动作', 'https://iptv.catvod.com/huya/11352884'),
        ('电影_搞笑喜剧', 'https://iptv.catvod.com/huya/11342423'),
        ('电影_喜剧专场', 'https://iptv.catvod.com/huya/11602044'),
        ('电影_欢笑影院', 'https://iptv.catvod.com/huya/11352894'),
        ('电影_不挤影院', 'https://iptv.catvod.com/huya/11352897'),
        ('电影_国产悬疑', 'https://iptv.catvod.com/huya/11342395'),
        ('电影_快意江湖', 'https://iptv.catvod.com/huya/11342435'),
        ('电影_黑帮斗争', 'https://iptv.catvod.com/huya/11342419'),
        ('电影_古墓系列', 'https://iptv.catvod.com/huya/11352913'),
        ('电影_嫣然影厅', 'https://iptv.catvod.com/huya/11601977'),
        ('电影_女神系列', 'https://iptv.catvod.com/huya/11336571'),
        ('电影_经典女神', 'https://iptv.catvod.com/huya/11352909'),
        ('电影_经典港片', 'https://iptv.catvod.com/huya/11352965'),
        ('电影_喜乐影院', 'https://iptv.catvod.com/huya/21059580'),
        ('电影_蘑菇影厅', 'https://iptv.catvod.com/huya/11601981'),
        ('电影_搞笑恐怖', 'https://iptv.catvod.com/huya/11601960'),
        ('电影_死神来了', 'https://iptv.catvod.com/huya/11352903'),
        ('电影_怪兽系列', 'https://iptv.catvod.com/huya/21059554'),
        ('电影_国产动画系列', 'https://iptv.catvod.com/huya/30080188'),
        ('电影_红色经典系列', 'https://iptv.catvod.com/huya/11602076'),
        ('电影_狄仁杰系列', 'https://iptv.catvod.com/huya/30080229'),
        ('电影_倩女幽魂系列', 'https://iptv.catvod.com/huya/30627334'),
        ('电影_陆小凤系列系列', 'https://iptv.catvod.com/huya/11342427'),
        ('电影_黄飞鸿方世玉系列', 'https://iptv.catvod.com/huya/11602055'),
        ('电影_最佳拍档系列', 'https://iptv.catvod.com/huya/11342423'),
        ('电影_古惑仔系列', 'https://iptv.catvod.com/huya/30569079'),
        ('电影_超级英雄系列', 'https://iptv.catvod.com/huya/11352950'),
        ('电影_哈利波特系列', 'https://iptv.catvod.com/huya/29982669'),
        ('动漫-茶啊二中[216]', 'https://iptv.catvod.com/huya/11213191'),
        ('动漫-斗罗大陆', 'https://iptv.catvod.com/huya/11352906'),
        ('动漫-斗破苍穹', 'https://iptv.catvod.com/huya/11336572'),
        ('动漫_火影忍者', 'https://iptv.catvod.com/huya/11352974'),
        ('动漫_柯南国语版', 'https://iptv.catvod.com/huya/30080148'),
        ('动漫_百变小樱', 'https://iptv.catvod.com/huya/21059587'),
        ('动漫-猫和老鼠[106]', 'https://iptv.catvod.com/huya/11352879'),
        ('动漫-哆啦A梦', 'https://iptv.catvod.com/huya/30649359'),
        ('动漫-海绵宝宝', 'https://iptv.catvod.com/huya/11352919'),
        ('剧集-西游记86版', 'https://iptv.catvod.com/huya/26355861'),
        ('剧集-三国演义', 'https://iptv.catvod.com/huya/11602081'),
        ('剧集-新三国', 'https://iptv.catvod.com/huya/11352944'),
        ('易中天品三国', 'https://iptv.catvod.com/huya/11602032'),
        ('剧集-新水浒', 'https://iptv.catvod.com/huya/11342384'),
        ('剧集-水浒传', 'https://iptv.catvod.com/huya/26355860'),
        ('剧集-红楼梦', 'https://iptv.catvod.com/huya/30080221'),
        ('剧集-康熙王朝', 'https://iptv.catvod.com/huya/11352940'),
        ('剧集-雍正王朝', 'https://iptv.catvod.com/huya/11342439'),
        ('剧集-大秦帝国', 'https://iptv.catvod.com/huya/11602077'),
        ('剧集-汉武大帝', 'https://iptv.catvod.com/huya/26355859'),
        ('剧集-大宋提刑官', 'https://iptv.catvod.com/huya/26355856'),
        ('剧集-庆余年', 'https://iptv.catvod.com/huya/11352960'),
        ('剧集-芈月传', 'https://iptv.catvod.com/huya/11352975'),
        ('剧集-还珠格格', 'https://iptv.catvod.com/huya/30080241'),
        ('剧集-新白娘子传奇', 'https://iptv.catvod.com/huya/26355768'),
        ('剧集-亮剑', 'https://iptv.catvod.com/huya/30080238'),
        ('剧集-士兵突击', 'https://iptv.catvod.com/huya/11342430'),
        ('剧集-征服', 'https://iptv.catvod.com/huya/30311494'),
        ('剧集-乡村爱情系列', 'https://iptv.catvod.com/huya/30080255'),
        ('剧集-葛二蛋', 'https://iptv.catvod.com/huya/11602072'),
        ('剧集-爱情公寓', 'https://iptv.catvod.com/huya/11336726'),
        ('剧集-神探狄仁杰-高清', 'https://iptv.catvod.com/huya/11352958'),
        ('剧集-神探狄仁杰', 'https://iptv.catvod.com/huya/11342425'),
        ('剧集-铁齿铜牙纪晓岚[8]', 'https://iptv.catvod.com/huya/11342396'),
        ('剧集-康熙微服私访', 'https://iptv.catvod.com/huya/11342418'),
        ('剧集-铁齿铜牙纪晓岚', 'https://iptv.catvod.com/huya/11342396'),
        ('剧集-神貂侠侣-陈晓版', 'https://iptv.catvod.com/huya/11352964'),
        ('剧集-天龙八部03版', 'https://iptv.catvod.com/huya/20985816'),
        ('剧集-倚天屠龙记', 'https://iptv.catvod.com/huya/11342403'),
        ('剧集-笑傲江湖-李亚鹏版', 'https://iptv.catvod.com/huya/26355790'),
        ('剧集-鬼吹灯', 'https://iptv.catvod.com/huya/11352871'),
        ('剧集-地下交通站', 'https://iptv.catvod.com/huya/11342433'),
        ('剧集-家有儿女', 'https://iptv.catvod.com/huya/11352872'),
        ('剧集-神医喜来乐', 'https://iptv.catvod.com/huya/11601978'),
        ('小品', 'https://iptv.catvod.com/huya/11352938'),
        ('小品-重温经典', 'https://iptv.catvod.com/huya/29982631'),
        ('小品-开心麻花', 'https://iptv.catvod.com/huya/30080154'),
        ('小品-宋小宝', 'https://iptv.catvod.com/huya/30080192'),
        ('周星驰', 'https://mursor.ottiptv.cc/huya/11342412'),
        ('林正英', 'https://mursor.ottiptv.cc/huya/11342421'),
        ('周润发', 'https://mursor.ottiptv.cc/huya/11342387'),
        ('成龙', 'https://mursor.ottiptv.cc/huya/11342386'),
        ('李连杰', 'https://mursor.ottiptv.cc/huya/11342390'),
        ('刘德华', 'https://mursor.ottiptv.cc/huya/11342424'),
        ('古天乐', 'https://mursor.ottiptv.cc/huya/29982675'),
        ('黄渤', 'https://mursor.ottiptv.cc/huya/11352876'),
        ('甄子丹', 'https://mursor.ottiptv.cc/huya/11352935'),
        ('贾玲', 'https://mursor.ottiptv.cc/huya/30080235'),
        ('沈腾', 'https://mursor.ottiptv.cc/huya/11601968'),
        ('王宝强', 'https://mursor.ottiptv.cc/huya/30080251'),
        ('周星星', 'https://mursor.ottiptv.cc/huya/11336587'),
        ('王晶', 'https://mursor.ottiptv.cc/huya/11602058'),
        ('洪金宝', 'https://mursor.ottiptv.cc/huya/11279251'),
        ('梁家辉', 'https://mursor.ottiptv.cc/huya/11342429'),
        ('许冠英', 'https://mursor.ottiptv.cc/huya/11601972'),
        ('星爷-电影解读', 'https://mursor.ottiptv.cc/huya/21136378'),
        ('电影_强森', 'https://mursor.ottiptv.cc/huya/21059581'),
        ('电影_斯坦森', 'https://mursor.ottiptv.cc/huya/21059588'),
        ('电影_漫威', 'https://mursor.ottiptv.cc/huya/11602034'),
        ('电影_宇宙', 'https://mursor.ottiptv.cc/huya/11342428'),
        ('电影_怪兽', 'https://mursor.ottiptv.cc/huya/21059577'),
        ('惊悚-解说', 'https://mursor.ottiptv.cc/huya/16865726'),
        ('电影_玄幻', 'https://mursor.ottiptv.cc/huya/11342414'),
        ('电影_谍战', 'https://mursor.ottiptv.cc/huya/21059585'),
        ('电影_战争', 'https://mursor.ottiptv.cc/huya/21059592'),
        ('电影_喜剧', 'https://mursor.ottiptv.cc/huya/11352877'),
        ('电影_港片', 'https://mursor.ottiptv.cc/huya/11602043'),
        ('电影_国产', 'https://mursor.ottiptv.cc/huya/11352973'),
        ('电影_贺岁', 'https://mursor.ottiptv.cc/huya/11601971'),
        ('电影_贺岁片', 'https://mursor.ottiptv.cc/huya/11601986'),
        ('电影_贺岁海外', 'https://mursor.ottiptv.cc/huya/29982623'),
        ('电影_功夫片', 'https://mursor.ottiptv.cc/huya/11352941'),
        ('电影_黑帮片', 'https://mursor.ottiptv.cc/huya/11336719'),
        ('电影_丧尸片', 'https://mursor.ottiptv.cc/huya/21059578'),
        ('电影_灾难片', 'https://mursor.ottiptv.cc/huya/11602075'),
        ('电影_战争片', 'https://mursor.ottiptv.cc/huya/21059574'),
        ('电影_古装片', 'https://mursor.ottiptv.cc/huya/11336590'),
        ('电影_无名影院', 'https://mursor.ottiptv.cc/huya/11602041'),
        ('电影_高分动作', 'https://mursor.ottiptv.cc/huya/11352884'),
        ('电影_搞笑喜剧', 'https://mursor.ottiptv.cc/huya/11342423'),
        ('电影_喜剧专场', 'https://mursor.ottiptv.cc/huya/11602044'),
        ('电影_欢笑影院', 'https://mursor.ottiptv.cc/huya/11352894'),
        ('电影_不挤影院', 'https://mursor.ottiptv.cc/huya/11352897'),
        ('电影_国产悬疑', 'https://mursor.ottiptv.cc/huya/11342395'),
        ('电影_快意江湖', 'https://mursor.ottiptv.cc/huya/11342435'),
        ('电影_黑帮斗争', 'https://mursor.ottiptv.cc/huya/11342419'),
        ('电影_古墓系列', 'https://mursor.ottiptv.cc/huya/11352913'),
        ('电影_嫣然影厅', 'https://mursor.ottiptv.cc/huya/11601977'),
        ('电影_女神系列', 'https://mursor.ottiptv.cc/huya/11336571'),
        ('电影_经典女神', 'https://mursor.ottiptv.cc/huya/11352909'),
        ('电影_经典港片', 'https://mursor.ottiptv.cc/huya/11352965'),
        ('电影_喜乐影院', 'https://mursor.ottiptv.cc/huya/21059580'),
        ('电影_蘑菇影厅', 'https://mursor.ottiptv.cc/huya/11601981'),
        ('电影_搞笑恐怖', 'https://mursor.ottiptv.cc/huya/11601960'),
        ('电影_死神来了', 'https://mursor.ottiptv.cc/huya/11352903'),
        ('电影_怪兽系列', 'https://mursor.ottiptv.cc/huya/21059554'),
        ('电影_国产动画系列', 'https://mursor.ottiptv.cc/huya/30080188'),
        ('电影_红色经典系列', 'https://mursor.ottiptv.cc/huya/11602076'),
        ('电影_狄仁杰系列', 'https://mursor.ottiptv.cc/huya/30080229'),
        ('电影_倩女幽魂系列', 'https://mursor.ottiptv.cc/huya/30627334'),
        ('电影_陆小凤系列系列', 'https://mursor.ottiptv.cc/huya/11342427'),
        ('电影_黄飞鸿方世玉系列', 'https://mursor.ottiptv.cc/huya/11602055'),
        ('电影_最佳拍档系列', 'https://mursor.ottiptv.cc/huya/11342423'),
        ('电影_古惑仔系列', 'https://mursor.ottiptv.cc/huya/30569079'),
        ('电影_超级英雄系列', 'https://mursor.ottiptv.cc/huya/11352950'),
        ('电影_哈利波特系列', 'https://mursor.ottiptv.cc/huya/29982669'),
        ('动漫-茶啊二中[216]', 'https://mursor.ottiptv.cc/huya/11213191'),
        ('动漫-斗罗大陆', 'https://mursor.ottiptv.cc/huya/11352906'),
        ('动漫-斗破苍穹', 'https://mursor.ottiptv.cc/huya/11336572'),
        ('动漫_火影忍者', 'https://mursor.ottiptv.cc/huya/11352974'),
        ('动漫_柯南国语版', 'https://mursor.ottiptv.cc/huya/30080148'),
        ('动漫_百变小樱', 'https://mursor.ottiptv.cc/huya/21059587'),
        ('动漫-猫和老鼠[106]', 'https://mursor.ottiptv.cc/huya/11352879'),
        ('动漫-哆啦A梦', 'https://mursor.ottiptv.cc/huya/30649359'),
        ('动漫-海绵宝宝', 'https://mursor.ottiptv.cc/huya/11352919'),
        ('剧集-西游记86版', 'https://mursor.ottiptv.cc/huya/26355861'),
        ('剧集-三国演义', 'https://mursor.ottiptv.cc/huya/11602081'),
        ('剧集-新三国', 'https://mursor.ottiptv.cc/huya/11352944'),
        ('易中天品三国', 'https://mursor.ottiptv.cc/huya/11602032'),
        ('剧集-新水浒', 'https://mursor.ottiptv.cc/huya/11342384'),
        ('剧集-水浒传', 'https://mursor.ottiptv.cc/huya/26355860'),
        ('剧集-红楼梦', 'https://mursor.ottiptv.cc/huya/30080221'),
        ('剧集-康熙王朝', 'https://mursor.ottiptv.cc/huya/11352940'),
        ('剧集-雍正王朝', 'https://mursor.ottiptv.cc/huya/11342439'),
        ('剧集-大秦帝国', 'https://mursor.ottiptv.cc/huya/11602077'),
        ('剧集-汉武大帝', 'https://mursor.ottiptv.cc/huya/26355859'),
        ('剧集-大宋提刑官', 'https://mursor.ottiptv.cc/huya/26355856'),
        ('剧集-庆余年', 'https://mursor.ottiptv.cc/huya/11352960'),
        ('剧集-芈月传', 'https://mursor.ottiptv.cc/huya/11352975'),
        ('剧集-还珠格格', 'https://mursor.ottiptv.cc/huya/30080241'),
        ('剧集-新白娘子传奇', 'https://mursor.ottiptv.cc/huya/26355768'),
        ('剧集-亮剑', 'https://mursor.ottiptv.cc/huya/30080238'),
        ('剧集-士兵突击', 'https://mursor.ottiptv.cc/huya/11342430'),
        ('剧集-征服', 'https://mursor.ottiptv.cc/huya/30311494'),
        ('剧集-乡村爱情系列', 'https://mursor.ottiptv.cc/huya/30080255'),
        ('剧集-葛二蛋', 'https://mursor.ottiptv.cc/huya/11602072'),
        ('剧集-爱情公寓', 'https://mursor.ottiptv.cc/huya/11336726'),
        ('剧集-神探狄仁杰-高清', 'https://mursor.ottiptv.cc/huya/11352958'),
        ('剧集-神探狄仁杰', 'https://mursor.ottiptv.cc/huya/11342425'),
        ('剧集-铁齿铜牙纪晓岚[8]', 'https://mursor.ottiptv.cc/huya/11342396'),
        ('剧集-康熙微服私访', 'https://mursor.ottiptv.cc/huya/11342418'),
        ('剧集-铁齿铜牙纪晓岚', 'https://mursor.ottiptv.cc/huya/11342396'),
        ('剧集-神貂侠侣-陈晓版', 'https://mursor.ottiptv.cc/huya/11352964'),
        ('剧集-天龙八部03版', 'https://mursor.ottiptv.cc/huya/20985816'),
        ('剧集-倚天屠龙记', 'https://mursor.ottiptv.cc/huya/11342403'),
        ('剧集-笑傲江湖-李亚鹏版', 'https://mursor.ottiptv.cc/huya/26355790'),
        ('剧集-鬼吹灯', 'https://mursor.ottiptv.cc/huya/11352871'),
        ('剧集-地下交通站', 'https://mursor.ottiptv.cc/huya/11342433'),
        ('剧集-家有儿女', 'https://mursor.ottiptv.cc/huya/11352872'),
        ('剧集-神医喜来乐', 'https://mursor.ottiptv.cc/huya/11601978'),
        ('小品', 'https://mursor.ottiptv.cc/huya/11352938'),
        ('小品-重温经典', 'https://mursor.ottiptv.cc/huya/29982631'),
        ('小品-开心麻花', 'https://mursor.ottiptv.cc/huya/30080154'),
        ('小品-宋小宝', 'https://mursor.ottiptv.cc/huya/30080192'),
    ],
    '纪  录  片': [
        ('李子柒', 'https://live.metshop.top/huya/21969336'),
        ('舌尖上的中国第一季', 'https://live.metshop.top/yy/1354930952'),
        ('舌尖上的中国第一季', 'https://live.ottiptv.cc/yy/1354930952'),
        ('舌尖上的中国第二季', 'https://live.metshop.top/yy/1354930943'),
        ('舌尖上的中国第二季', 'https://live.ottiptv.cc/yy/1354930943'),
        ('贝爷', 'https://live.metshop.top/huya/20969143'),
        ('幻海航行', 'https://live.metshop.top/huya/17105786'),
        ('生存记', 'https://live.metshop.top/huya/20985861'),
        ('碎片记', 'https://iptv.catvod.com/douyu.php?id=9412981'),
        ('宇宙视界', 'https://iptv.catvod.com/douyu.php?id=9498354'),
        ('宇宙探索飞船', 'https://iptv.catvod.com/douyu.php?id=9456028'),
        ('世界未解之谜', 'https://iptv.catvod.com/douyu.php?id=9369468'),
        ('航拍中国专场', 'https://live.metshop.top/huya/22414123'),
        ('中国通史', 'https://live.metshop.top/huya/20985822'),
        ('云游故宫1', 'https://live.metshop.top/huya/19743457'),
        ('云游故宫2', 'https://live.metshop.top/huya/19743452'),
    ],
    '游戏竞技': [
        ('端游-英雄联盟专场', 'https://live.metshop.top/huya/660000'),
        ('端游-无畏契约专场', 'https://live.metshop.top/huya/660679'),
        ('端游-云顶之弈专场', 'https://live.metshop.top/huya/24423598'),
        ('端游-穿越火线专场', 'https://live.metshop.top/huya/660101'),
        ('端游-炉石传说专场', 'https://live.metshop.top/huya/21103932'),
        ('端游-永劫无间专场', 'https://live.metshop.top/huya/660115'),
        ('端游-DOTA2专场', 'https://live.metshop.top/huya/476318'),
        ('端游-地下城与勇士专场', 'https://live.metshop.top/huya/21103948'),
        ('端游-QQ飞车专场', 'https://live.metshop.top/huya/660219'),
        ('手游-王者荣耀专场', 'https://live.metshop.top/huya/660002'),
        ('手游-天天吃鸡专场', 'https://live.metshop.top/huya/660004'),
        ('手游-三角洲行动专场', 'https://live.metshop.top/huya/29701539'),
        ('手游-和平精英专场', 'https://live.metshop.top/huya/660135'),
        ('手游-英雄联盟专场', 'https://live.metshop.top/huya/24318577'),
        ('手游-CF专场', 'https://live.metshop.top/huya/660102'),
        ('手游-DNF专场', 'https://live.metshop.top/huya/29886331'),
        ('手游-火影忍者专场', 'https://live.metshop.top/huya/25567648'),
        ('手游-第5人格专场', 'https://live.metshop.top/huya/461698'),
        ('手游-原神专场', 'https://live.metshop.top/huya/25567635'),
        ('手游-QQ飞车专场', 'https://live.metshop.top/huya/660117'),
        ('手游-JJ斗地主专场', 'https://live.metshop.top/huya/30814433'),
        ('手游-欢乐斗地主专场', 'https://live.metshop.top/huya/21103928'),
        ('单机-我的世界专场', 'https://live.metshop.top/huya/667788'),
        ('单机-拳皇专场', 'https://live.metshop.top/huya/17167271'),
        ('单机-小霸王专场', 'https://live.metshop.top/huya/24723731'),
        ('单机-植物大战僵尸专场', 'https://live.metshop.top/huya/29386152'),
        ('单机-三国战记', 'http://live.nctv.top/douyu1.php?id=6122419'),
        ('李子柒', 'https://iptv.catvod.com/huya/21969336'),
        ('贝爷', 'https://iptv.catvod.com/huya/20969143'),
        ('幻海航行', 'https://iptv.catvod.com/huya/17105786'),
        ('生存记', 'https://iptv.catvod.com/huya/20985861'),
        ('碎片记', 'https://iptv.catvod.com/douyu.php?id=9412981'),
        ('宇宙视界', 'https://iptv.catvod.com/douyu.php?id=9498354'),
        ('宇宙探索飞船', 'https://iptv.catvod.com/douyu.php?id=9456028'),
        ('世界未解之谜', 'https://iptv.catvod.com/douyu.php?id=9369468'),
        ('航拍中国专场', 'https://iptv.catvod.com/huya/22414123'),
        ('中国通史', 'https://iptv.catvod.com/huya/20985822'),
        ('云游故宫1', 'https://iptv.catvod.com/huya/19743457'),
        ('李子柒', 'https://mursor.ottiptv.cc/huya/21969336'),
        ('贝爷', 'https://mursor.ottiptv.cc/huya/20969143'),
        ('幻海航行', 'https://mursor.ottiptv.cc/huya/17105786'),
        ('生存记', 'https://mursor.ottiptv.cc/huya/20985861'),
        ('碎片记', 'https://iptv.catvod.com/douyu.php?id=9412981'),
        ('宇宙视界', 'https://iptv.catvod.com/douyu.php?id=9498354'),
        ('宇宙探索飞船', 'https://iptv.catvod.com/douyu.php?id=9456028'),
        ('世界未解之谜', 'https://iptv.catvod.com/douyu.php?id=9369468'),
        ('航拍中国专场', 'https://mursor.ottiptv.cc/huya/22414123'),
        ('中国通史', 'https://mursor.ottiptv.cc/huya/20985822'),
        ('云游故宫1', 'https://mursor.ottiptv.cc/huya/19743457'),
        ('云游故宫2', 'https://mursor.ottiptv.cc/huya/19743452'),
    ],
    '历届春晚': [
        ('春晚1983', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/15/BMjAyMjAxMzExNTU5MTRfNDAzMDAxOTlfNjYyNzMxNjcwMjBfMF8z_b_Beb3bda599f76c60c463c433ca7460153.mp4'),
        ('春晚1984', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/15/BMjAyMjAxMzExNTU5NTRfNDAzMDAxOTlfNjYyNzMyMzg3MTRfMF8z_b_B192356dadbc90d207ba16964d4c2914c.mp4'),
        ('春晚1985', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMDFfNDAzMDAxOTlfNjYyNzMyNTAwMzJfMF8z_b_Be73c5abcbc0eeb2ec9fce6842e1362a4.mp4'),
        ('春晚1986', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMDRfNDAzMDAxOTlfNjYyNzMyNTU0OTRfMF8z_b_B24f7d19f1132fa5d7f502f8377ad5567.mp4'),
        ('春晚1987', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMDhfNDAzMDAxOTlfNjYyNzMyNjMyMDNfMF8z_b_B570493ed8f7200d4013a66b2d21b2de9.mp4'),
        ('春晚1988', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMTJfNDAzMDAxOTlfNjYyNzMyNjkxNjBfMF8z_b_B8c835b83a92d25bde81ba22c5cd9521e.mp4'),
        ('春晚1989', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMTVfNDAzMDAxOTlfNjYyNzMyNzQ2OTlfMF8z_b_Be477b27b9ce655d2372df56a5a3d96ef.mp4'),
        ('春晚1990', 'https://cdn8.yzzy-online.com/20220704/597_e0d90c37/1000k/hls/index.m3u8'),
        ('春晚1991', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjI2MTVfNDAzMDAxOTlfNjYyNzYwNjUxNjVfMF8z_b_B8feb7b85888678d71bf37a259c6850f6.mp4'),
        ('春晚1992', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5256826755663896297_hlshd15.m3u8'),
        ('春晚1993', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/22/BMjAyMzAxMTMyMjEwMDNfNDAzMDAxOTlfOTM1MTIzMzYwODJfMF8z_b_B647d10e431b4cc5e48e6c77347d69021.mp4'),
        ('春晚1994', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/22/BMjAyMzAxMTMyMjEwMDNfNDAzMDAxOTlfOTM1MTIzMzYxMjNfMF8z_b_B3dde97f36273f04403d4dc5eec611a35.mp4'),
        ('春晚1995', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQwNzVfMF8z_b_B811c0dec6b9a3d3074a18522c185010a.mp4'),
        ('春晚1996', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/22/BMjAyMzAxMTMyMjEwMDNfNDAzMDAxOTlfOTM1MTIzMzYxNTJfMF8z_b_Bd841eae10ab1c9955ef55fbedfae6c45.mp4'),
        ('春晚1997', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5230649583590411879_hlshd15.m3u8'),
        ('春晚1998', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5225864507896315430_hlshd15.m3u8'),
        ('春晚1999', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQxNTRfMF8z_b_B0b5e52bc003285ef66ec0cbb2be08556.mp4'),
        ('春晚2000', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/21/BMjAyMzAxMTMyMTE4MzRfNDAzMDAxOTlfOTM1MDY4ODIxMTNfMF8z_b_Bdddf4e7ef0ff6cfd477857bb40e78419.mp4'),
        ('春晚2001', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQyMDFfMF8z_b_B70592cb7c4054e9cabb675e849bbf4bd.mp4'),
        ('春晚2002', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/21/BMjAyMzAxMTMyMTE4MzRfNDAzMDAxOTlfOTM1MDY4ODIxNDdfMF8z_b_Ba6271d10b7e6cfae83759033a091f257.mp4'),
        ('春晚2003', 'https://alimov2.a.kwimgs.com/upic/2023/01/14/23/BMjAyMzAxMTQyMzQxNDdfNDAzMDAxOTlfOTM2MTU0MTk1NDFfMF8z_b_B182749d2cd2ea9323639254af385f24b.mp4'),
        ('春晚2004', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/21/BMjAyMzAxMTMyMTE4MzRfNDAzMDAxOTlfOTM1MDY4ODIxOTVfMF8z_b_B86c4430b82ff5a7f4e8132f6ee558536.mp4'),
        ('春晚2005', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQyMzhfMF8z_b_B35ad7cc86aec8fc9e5ddfb31fc7bed63.mp4'),
        ('春晚2006', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQyNzlfMF8z_b_Bbc3703fc331dc994c50859c19aad28ff.mp4'),
        ('春晚2007', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQzMjNfMF8z_b_B00b069c7899976459ceeaa99353dfefe.mp4'),
        ('春晚2008', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQzNTNfMF8z_b_Bd7346962e61bd7b84e11a1fa6e4616f9.mp4'),
        ('春晚2009', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQzOTBfMF8z_b_B29a36a85e0277f6c2a1f033ef7c10708.mp4'),
        ('春晚2010', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ0MjlfMF8z_b_B8818807a00eed329a69fb494f405bd43.mp4'),
        ('春晚2011', 'https://alimov2.a.kwimgs.com/upic/2023/01/16/11/BMjAyMzAxMTYxMTA3MjFfNDAzMDAxOTlfOTM3MjcyMjA3ODhfMF8z_b_B8214200efc869dc6fcf99dad619fa4c1.mp4'),
        ('春晚2012', 'https://cdn8.yzzy-online.com/20220704/591_82b72f82/1000k/hls/index.m3u8'),
        ('春晚2013', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ1NjNfMF8z_b_B4fea55408dca4471a68a963ae096be59.mp4'),
        ('春晚2014', 'https://alimov2.a.kwimgs.com/upic/2023/01/06/16/BMjAyMzAxMDYxNjMxMTNfNDAzMDAxOTlfOTI4OTY2ODAzNjlfMF8z_b_Bdee65c77f9e7b2120a185c919dad81d2.mp4'),
        ('春晚2015', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ2MTZfMF8z_b_B4851f43f5a2bc2871a9b0ec87294a6e7.mp4'),
        ('春晚2016', 'https://cdn8.yzzy-online.com/20220704/577_cda9c8d1/1000k/hls/index.m3u8'),
        ('春晚2017', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ2NDhfMF8z_b_B6527b0c2ce3dda1d9b3f34edd4fdb9aa.mp4'),
        ('春晚2018', 'https://alimov2.a.kwimgs.com/upic/2023/01/06/16/BMjAyMzAxMDYxNjMxMTRfNDAzMDAxOTlfOTI4OTY2ODE2MTBfMF8z_b_B11a778e34390a21de42d407e94f45b91.mp4'),
        ('春晚2019', 'https://alimov2.a.kwimgs.com/upic/2023/01/06/16/BMjAyMzAxMDYxNjMxMTRfNDAzMDAxOTlfOTI4OTY2ODE2MTBfMF8z_b_B11a778e34390a21de42d407e94f45b91.mp4'),
        ('春晚2020', 'https://alimov2.a.kwimgs.com/upic/2022/01/30/17/BMjAyMjAxMzAxNzA5NDdfNDAzMDAxOTlfNjYxNzQ2MDAyMTFfMF8z_b_B5d51d9564c5670dc66faeba20aa7af3f.mp4'),
        ('春晚2021', 'https://alimov2.a.kwimgs.com/upic/2022/01/30/17/BMjAyMjAxMzAxNzE4NTJfNDAzMDAxOTlfNjYxNzUzOTg3NjlfMF8z_b_Be41d9503181d7b0608a839ed401e02c2.mp4'),
        ('春晚2022', 'https://alimov2.a.kwimgs.com/upic/2022/02/01/11/BMjAyMjAyMDExMTEwMjNfNDAzMDAxOTlfNjYzNzA4MTk4NzNfMF8z_b_B898cc7ddd0025bf54ddb18ec1f723c84.mp4'),
        ('春晚2023', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5251197255879398624_hlshd15.m3u8'),
        ('春晚2024', 'https://p2.bdstatic.com/rtmp.liveshow.lss-user.baidubce.com/live/stream_bduid_6488563992_8982723413/merged_1707497046297_88536_25144_41936.m3u8'),
        ('春晚2025', 'https://res.cctvnews.cctv.com/video/3005/record/cctv/merge1/133396667284143308839013005/8fbd6180bdef4da19f6155cf6b4652e1-4.m3u8'),
        ('春晚1983', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/15/BMjAyMjAxMzExNTU5MTRfNDAzMDAxOTlfNjYyNzMxNjcwMjBfMF8z_b_Beb3bda599f76c60c463c433ca7460153.mp4'),
        ('春晚1984', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/15/BMjAyMjAxMzExNTU5NTRfNDAzMDAxOTlfNjYyNzMyMzg3MTRfMF8z_b_B192356dadbc90d207ba16964d4c2914c.mp4'),
        ('春晚1985', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMDFfNDAzMDAxOTlfNjYyNzMyNTAwMzJfMF8z_b_Be73c5abcbc0eeb2ec9fce6842e1362a4.mp4'),
        ('春晚1986', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMDRfNDAzMDAxOTlfNjYyNzMyNTU0OTRfMF8z_b_B24f7d19f1132fa5d7f502f8377ad5567.mp4'),
        ('春晚1987', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMDhfNDAzMDAxOTlfNjYyNzMyNjMyMDNfMF8z_b_B570493ed8f7200d4013a66b2d21b2de9.mp4'),
        ('春晚1988', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMTJfNDAzMDAxOTlfNjYyNzMyNjkxNjBfMF8z_b_B8c835b83a92d25bde81ba22c5cd9521e.mp4'),
        ('春晚1989', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjAwMTVfNDAzMDAxOTlfNjYyNzMyNzQ2OTlfMF8z_b_Be477b27b9ce655d2372df56a5a3d96ef.mp4'),
        ('春晚1990', 'https://cdn8.yzzy-online.com/20220704/597_e0d90c37/1000k/hls/index.m3u8'),
        ('春晚1991', 'https://alimov2.a.kwimgs.com/upic/2022/01/31/16/BMjAyMjAxMzExNjI2MTVfNDAzMDAxOTlfNjYyNzYwNjUxNjVfMF8z_b_B8feb7b85888678d71bf37a259c6850f6.mp4'),
        ('春晚1992', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5256826755663896297_hlshd15.m3u8'),
        ('春晚1993', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/22/BMjAyMzAxMTMyMjEwMDNfNDAzMDAxOTlfOTM1MTIzMzYwODJfMF8z_b_B647d10e431b4cc5e48e6c77347d69021.mp4'),
        ('春晚1994', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/22/BMjAyMzAxMTMyMjEwMDNfNDAzMDAxOTlfOTM1MTIzMzYxMjNfMF8z_b_B3dde97f36273f04403d4dc5eec611a35.mp4'),
        ('春晚1995', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQwNzVfMF8z_b_B811c0dec6b9a3d3074a18522c185010a.mp4'),
        ('春晚1996', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/22/BMjAyMzAxMTMyMjEwMDNfNDAzMDAxOTlfOTM1MTIzMzYxNTJfMF8z_b_Bd841eae10ab1c9955ef55fbedfae6c45.mp4'),
        ('春晚1997', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5230649583590411879_hlshd15.m3u8'),
        ('春晚1998', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5225864507896315430_hlshd15.m3u8'),
        ('春晚1999', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQxNTRfMF8z_b_B0b5e52bc003285ef66ec0cbb2be08556.mp4'),
        ('春晚2000', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/21/BMjAyMzAxMTMyMTE4MzRfNDAzMDAxOTlfOTM1MDY4ODIxMTNfMF8z_b_Bdddf4e7ef0ff6cfd477857bb40e78419.mp4'),
        ('春晚2001', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQyMDFfMF8z_b_B70592cb7c4054e9cabb675e849bbf4bd.mp4'),
        ('春晚2002', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/21/BMjAyMzAxMTMyMTE4MzRfNDAzMDAxOTlfOTM1MDY4ODIxNDdfMF8z_b_Ba6271d10b7e6cfae83759033a091f257.mp4'),
        ('春晚2003', 'https://alimov2.a.kwimgs.com/upic/2023/01/14/23/BMjAyMzAxMTQyMzQxNDdfNDAzMDAxOTlfOTM2MTU0MTk1NDFfMF8z_b_B182749d2cd2ea9323639254af385f24b.mp4'),
        ('春晚2004', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/21/BMjAyMzAxMTMyMTE4MzRfNDAzMDAxOTlfOTM1MDY4ODIxOTVfMF8z_b_B86c4430b82ff5a7f4e8132f6ee558536.mp4'),
        ('春晚2005', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQyMzhfMF8z_b_B35ad7cc86aec8fc9e5ddfb31fc7bed63.mp4'),
        ('春晚2006', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQyNzlfMF8z_b_Bbc3703fc331dc994c50859c19aad28ff.mp4'),
        ('春晚2007', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQzMjNfMF8z_b_B00b069c7899976459ceeaa99353dfefe.mp4'),
        ('春晚2008', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQzNTNfMF8z_b_Bd7346962e61bd7b84e11a1fa6e4616f9.mp4'),
        ('春晚2009', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQzOTBfMF8z_b_B29a36a85e0277f6c2a1f033ef7c10708.mp4'),
        ('春晚2010', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ0MjlfMF8z_b_B8818807a00eed329a69fb494f405bd43.mp4'),
        ('春晚2011', 'https://alimov2.a.kwimgs.com/upic/2023/01/16/11/BMjAyMzAxMTYxMTA3MjFfNDAzMDAxOTlfOTM3MjcyMjA3ODhfMF8z_b_B8214200efc869dc6fcf99dad619fa4c1.mp4'),
        ('春晚2012', 'https://cdn8.yzzy-online.com/20220704/591_82b72f82/1000k/hls/index.m3u8'),
        ('春晚2013', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ1NjNfMF8z_b_B4fea55408dca4471a68a963ae096be59.mp4'),
        ('春晚2014', 'https://alimov2.a.kwimgs.com/upic/2023/01/06/16/BMjAyMzAxMDYxNjMxMTNfNDAzMDAxOTlfOTI4OTY2ODAzNjlfMF8z_b_Bdee65c77f9e7b2120a185c919dad81d2.mp4'),
        ('春晚2015', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ2MTZfMF8z_b_B4851f43f5a2bc2871a9b0ec87294a6e7.mp4'),
        ('春晚2016', 'https://cdn8.yzzy-online.com/20220704/577_cda9c8d1/1000k/hls/index.m3u8'),
        ('春晚2017', 'https://alimov2.a.kwimgs.com/upic/2023/01/13/20/BMjAyMzAxMTMyMDA5MjJfNDAzMDAxOTlfOTM0OTkwNDQ2NDhfMF8z_b_B6527b0c2ce3dda1d9b3f34edd4fdb9aa.mp4'),
        ('春晚2018', 'https://alimov2.a.kwimgs.com/upic/2023/01/06/16/BMjAyMzAxMDYxNjMxMTRfNDAzMDAxOTlfOTI4OTY2ODE2MTBfMF8z_b_B11a778e34390a21de42d407e94f45b91.mp4'),
        ('春晚2019', 'https://alimov2.a.kwimgs.com/upic/2023/01/06/16/BMjAyMzAxMDYxNjMxMTRfNDAzMDAxOTlfOTI4OTY2ODE2MTBfMF8z_b_B11a778e34390a21de42d407e94f45b91.mp4'),
        ('春晚2020', 'https://alimov2.a.kwimgs.com/upic/2022/01/30/17/BMjAyMjAxMzAxNzA5NDdfNDAzMDAxOTlfNjYxNzQ2MDAyMTFfMF8z_b_B5d51d9564c5670dc66faeba20aa7af3f.mp4'),
        ('春晚2021', 'https://alimov2.a.kwimgs.com/upic/2022/01/30/17/BMjAyMjAxMzAxNzE4NTJfNDAzMDAxOTlfNjYxNzUzOTg3NjlfMF8z_b_Be41d9503181d7b0608a839ed401e02c2.mp4'),
        ('春晚2022', 'https://alimov2.a.kwimgs.com/upic/2022/02/01/11/BMjAyMjAyMDExMTEwMjNfNDAzMDAxOTlfNjYzNzA4MTk4NzNfMF8z_b_B898cc7ddd0025bf54ddb18ec1f723c84.mp4'),
        ('春晚2023', 'https://txmov2.a.kwimgs.com/bs3/video-hls/5251197255879398624_hlshd15.m3u8'),
        ('春晚2024', 'https://ikcdn01.ikzybf.com/20240205/QBNgom4j/2000kb/hls/index.m3u8'),
        ('春晚2025', 'https://res.cctvnews.cctv.com/video/3005/record/cctv/merge1/133396667284143308839013005/8fbd6180bdef4da19f6155cf6b4652e1-4.m3u8'),
    ],
}

# 缓存有效期：playurl 120秒（原300秒，缩短至签名有效期附近）
CACHE_TTL = 120
M3U8_CONTENT_CACHE_TTL = 5
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
if not os.path.exists(CACHE_DIR):
    os.makedirs(CACHE_DIR, 0o755, True)

_lock_dict = {}
_lock_dict_lock = threading.Lock()
_fail_count_dict = {}
_fail_count_lock = threading.Lock()

def get_cache_lock(cache_key):
    with _lock_dict_lock:
        if cache_key not in _lock_dict:
            _lock_dict[cache_key] = threading.Lock()
        return _lock_dict[cache_key]

def get_fail_count(cache_key):
    with _fail_count_lock:
        return _fail_count_dict.get(cache_key, 0)

def reset_fail_count(cache_key):
    with _fail_count_lock:
        _fail_count_dict[cache_key] = 0

def increment_fail_count(cache_key):
    with _fail_count_lock:
        _fail_count_dict[cache_key] = _fail_count_dict.get(cache_key, 0) + 1
        return _fail_count_dict[cache_key]

def clear_fail_count(cache_key):
    with _fail_count_lock:
        if cache_key in _fail_count_dict:
            del _fail_count_dict[cache_key]

class CKeyManager:
    DELTA = 0x9e3779b9
    ROUNDS = 16
    LOG_ROUNDS = 4
    SALT_LEN = 2
    ZERO_LEN = 7
    TEA_CKEY = binascii.unhexlify('59b2f7cf725ef43c34fdd7c123411ed3')
    GUARD_TEA_KEY = binascii.unhexlify('110DBEC10C23E7D2E56A1CAD6914EF1B')

    def __init__(self):
        self.xorKey = bytes([0x84, 0x2E, 0xED, 0x08, 0xF0, 0x66, 0xE6, 0xEA,
                             0x48, 0xB4, 0xCA, 0xA9, 0x91, 0xED, 0x6F, 0xF3])
        self.guardXorKey = bytes([0xB3, 0xC9, 0x53, 0xA0, 0x69, 0x13, 0xAD, 0x4D])
        self.standardAlphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/='
        self.customAlphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-='
        self.guid = ''
        self.generate_guid()

    def generate_guid(self):
        parts = [
            format(random.getrandbits(32), '08x'),
            format(random.getrandbits(16), '04x'),
            format(random.getrandbits(16), '04x'),
            format(random.getrandbits(16), '04x'),
            format(random.getrandbits(48), '012x')
        ]
        self.guid = ''.join(parts)
        if len(self.guid) != 32:
            self.guid = self.guid.ljust(32, '0')
        return self.guid

    def get_guid(self):
        return self.guid

    @staticmethod
    def calc_signature(buffer_bytes):
        signature = 0
        for b in buffer_bytes:
            signature = (0x83 * signature + b) & 0x7FFFFFFF
        return signature

    def custom_decode(self, text):
        if not text:
            return b''
        text = text.rstrip('=')
        if len(text) % 4 != 0:
            text += '=' * (4 - len(text) % 4)
        trans = str.maketrans(self.customAlphabet[:64], self.standardAlphabet[:64])
        translated = text.translate(trans)
        return base64.b64decode(translated)

    def custom_encode(self, data):
        encoded = base64.b64encode(data).decode()
        trans = str.maketrans(self.standardAlphabet[:64], self.customAlphabet[:64])
        translated = encoded.translate(trans)
        return translated.rstrip('=')

    def xor_array(self, byte_array):
        if isinstance(byte_array, bytes):
            byte_array = list(byte_array)
        result = bytearray(len(byte_array))
        for i, b in enumerate(byte_array):
            result[i] = b ^ self.xorKey[i & 0xF]
        return bytes(result)

    def tea_encrypt_ecb(self, p_in_buf, p_key):
        if len(p_in_buf) < 8:
            p_in_buf = p_in_buf.ljust(8, b'\0')
        y, z = struct.unpack('>2I', p_in_buf[:8])
        k = struct.unpack('>4I', p_key[:16])
        sum_val = 0
        for _ in range(self.ROUNDS):
            sum_val = (sum_val + self.DELTA) & 0xFFFFFFFF
            y = (y + (((z << 4) + k[0]) ^ (z + sum_val) ^ ((z >> 5) + k[1]))) & 0xFFFFFFFF
            z = (z + (((y << 4) + k[2]) ^ (y + sum_val) ^ ((y >> 5) + k[3]))) & 0xFFFFFFFF
        return struct.pack('>2I', y, z)

    def tea_decrypt_ecb(self, p_in_buf, p_key):
        y, z = struct.unpack('>2I', p_in_buf[:8])
        k = struct.unpack('>4I', p_key[:16])
        sum_val = (self.DELTA << self.LOG_ROUNDS) & 0xFFFFFFFF
        for _ in range(self.ROUNDS):
            z = (z - (((y << 4) + k[2]) ^ (y + sum_val) ^ ((y >> 5) + k[3]))) & 0xFFFFFFFF
            y = (y - (((z << 4) + k[0]) ^ (z + sum_val) ^ ((z >> 5) + k[1]))) & 0xFFFFFFFF
            sum_val = (sum_val - self.DELTA) & 0xFFFFFFFF
        return struct.pack('>2I', y, z)

    def oi_symmetry_encrypt2(self, p_in_buf, n_in_buf_len, p_key):
        n_pad_salt_body_zero_len = n_in_buf_len + 1 + self.SALT_LEN + self.ZERO_LEN
        n_pad_len = n_pad_salt_body_zero_len % 8
        if n_pad_len:
            n_pad_len = 8 - n_pad_len

        p_out_buf = bytearray()
        src_buf = bytearray(8)
        src_buf[0] = (random.randint(0, 255) & 0xF8) | n_pad_len
        src_i = 1

        while n_pad_len:
            src_buf[src_i] = random.randint(0, 255)
            src_i += 1
            n_pad_len -= 1

        iv_plain = bytearray(8)
        iv_crypt = bytearray(8)

        i = 0
        while i < self.SALT_LEN:
            if src_i < 8:
                src_buf[src_i] = random.randint(0, 255)
                src_i += 1
                i += 1
            if src_i == 8:
                for j in range(8):
                    src_buf[j] ^= iv_crypt[j]
                temp_out = self.tea_encrypt_ecb(bytes(src_buf), p_key)
                temp_bytes = list(temp_out)
                for j in range(8):
                    temp_bytes[j] ^= iv_plain[j]
                iv_plain = src_buf[:]
                iv_crypt = bytes(temp_bytes)
                p_out_buf.extend(temp_bytes)
                src_i = 0

        p_in_buf_index = 0
        while n_in_buf_len:
            if src_i < 8:
                src_buf[src_i] = p_in_buf[p_in_buf_index]
                p_in_buf_index += 1
                src_i += 1
                n_in_buf_len -= 1
            if src_i == 8:
                for j in range(8):
                    src_buf[j] ^= iv_crypt[j]
                temp_out = self.tea_encrypt_ecb(bytes(src_buf), p_key)
                temp_bytes = list(temp_out)
                for j in range(8):
                    temp_bytes[j] ^= iv_plain[j]
                iv_plain = src_buf[:]
                iv_crypt = bytes(temp_bytes)
                p_out_buf.extend(temp_bytes)
                src_i = 0

        i = 0
        while i < self.ZERO_LEN:
            if src_i < 8:
                src_buf[src_i] = 0
                src_i += 1
                i += 1
            if src_i == 8:
                for j in range(8):
                    src_buf[j] ^= iv_crypt[j]
                temp_out = self.tea_encrypt_ecb(bytes(src_buf), p_key)
                temp_bytes = list(temp_out)
                for j in range(8):
                    temp_bytes[j] ^= iv_plain[j]
                iv_plain = src_buf[:]
                iv_crypt = bytes(temp_bytes)
                p_out_buf.extend(temp_bytes)
                src_i = 0

        if src_i > 0:
            for j in range(src_i, 8):
                src_buf[j] = 0
            for j in range(8):
                src_buf[j] ^= iv_crypt[j]
            temp_out = self.tea_encrypt_ecb(bytes(src_buf), p_key)
            temp_bytes = list(temp_out)
            for j in range(8):
                temp_bytes[j] ^= iv_plain[j]
            p_out_buf.extend(temp_bytes)

        return bytes(p_out_buf)

    def oi_symmetry_decrypt2(self, p_in_buf, n_in_buf_len, p_key):
        if n_in_buf_len % 8 != 0 or n_in_buf_len < 16:
            return None
        dest_buf = list(self.tea_decrypt_ecb(p_in_buf[:8], p_key))
        n_pad_len = dest_buf[0] & 0x07
        i = n_in_buf_len - 1
        i = i - n_pad_len - self.SALT_LEN - self.ZERO_LEN
        if i < 0:
            return None
        p_out_buf_len = i

        iv_pre_crypt = bytearray(8)
        iv_cur_crypt = list(p_in_buf[:8])
        p_in_buf_offset = 8
        dest_i = 1 + n_pad_len

        salt_count = 1
        while salt_count <= self.SALT_LEN:
            if dest_i < 8:
                dest_i += 1
                salt_count += 1
            elif dest_i == 8:
                iv_pre_crypt = iv_cur_crypt[:]
                iv_cur_crypt = list(p_in_buf[p_in_buf_offset:p_in_buf_offset+8])
                for j in range(8):
                    if p_in_buf_offset + j >= n_in_buf_len:
                        return None
                    dest_buf[j] ^= iv_cur_crypt[j]
                temp_buf = self.tea_decrypt_ecb(bytes(dest_buf), p_key)
                dest_buf = list(temp_buf)
                p_in_buf_offset += 8
                dest_i = 0

        plain_bytes = bytearray()
        n_plain_len = p_out_buf_len
        while n_plain_len > 0:
            if dest_i < 8:
                plain_bytes.append(dest_buf[dest_i] ^ iv_pre_crypt[dest_i])
                dest_i += 1
                n_plain_len -= 1
            elif dest_i == 8:
                iv_pre_crypt = iv_cur_crypt[:]
                iv_cur_crypt = list(p_in_buf[p_in_buf_offset:p_in_buf_offset+8])
                for j in range(8):
                    if p_in_buf_offset + j >= n_in_buf_len:
                        return None
                    dest_buf[j] ^= iv_cur_crypt[j]
                temp_buf = self.tea_decrypt_ecb(bytes(dest_buf), p_key)
                dest_buf = list(temp_buf)
                p_in_buf_offset += 8
                dest_i = 0
        return bytes(plain_bytes)

    def generate_ck_guard_time(self, timestamp, guid, guard_data='-1', package_name='null', process_name='null'):
        body = struct.pack('>I', timestamp)
        for part in [self.guard_last_five(guid), self.guard_last_five(package_name),
                     self.guard_last_five(process_name), guard_data]:
            body += struct.pack('>H', len(part)) + part.encode('utf-8')
        plain = struct.pack('>H', len(body)) + body
        checksum = self.calc_signature(plain)
        encrypted = self.oi_symmetry_encrypt2(plain, len(plain), self.GUARD_TEA_KEY)
        encrypted += struct.pack('>I', checksum)
        bytes_list = list(encrypted)
        for i in range(len(bytes_list)):
            bytes_list[i] ^= self.guardXorKey[i & 7]
        return binascii.hexlify(bytes(bytes_list)).decode().upper()

    @staticmethod
    def guard_last_five(value):
        s = str(value)
        return s[-5:] if len(s) >= 5 else ''

    def encrypt_data_to_ckey(self, data):
        data_len = len(data)
        checksum = self.calc_signature(data)
        encrypted = self.oi_symmetry_encrypt2(data, data_len, self.TEA_CKEY)
        encrypted += struct.pack('>I', checksum)
        xor_encrypted = self.xor_array(encrypted)
        base64_encoded = self.custom_encode(xor_encrypted)
        return "--01" + base64_encoded

    def decrypt_ckey_to_data(self, ckey):
        ckey_without_prefix = ckey[4:]
        base64_decoded = self.custom_decode(ckey_without_prefix)
        if base64_decoded is None:
            return None
        xor_decrypted = self.xor_array(base64_decoded)
        data_len = len(xor_decrypted) - 4
        encrypted_data = xor_decrypted[:data_len]
        checksum_bytes = xor_decrypted[data_len:]
        checksum = struct.unpack('>I', checksum_bytes)[0]
        decrypted = self.oi_symmetry_decrypt2(encrypted_data, data_len, self.TEA_CKEY)
        if decrypted is None:
            return None
        return {'data': decrypted, 'checksum': checksum}

    def build_packet(self, params):
        data = bytearray(binascii.unhexlify('0000004200000004000004d2'))
        data += struct.pack('>I', params['Platform'])
        data += struct.pack('>I', 0)
        data += struct.pack('>I', params['Timestamp'])
        for key in ['Sdtfrom', 'randFlag', 'appVer', 'vid', 'guid']:
            val = params[key].encode('utf-8')
            data += struct.pack('>H', len(val)) + val
        data += struct.pack('>I', 1)
        data += struct.pack('>I', 1)
        uid = "2622783A".encode('utf-8')
        data += struct.pack('>H', len(uid)) + uid
        bundleID = "nil".encode('utf-8')
        data += struct.pack('>H', len(bundleID)) + bundleID
        uuid4 = params['uuid4'].encode('utf-8')
        data += struct.pack('>H', len(uuid4)) + uuid4
        data += struct.pack('>H', len(bundleID)) + bundleID
        ckeyVersion = "v0.1.000".encode('utf-8')
        data += struct.pack('>H', len(ckeyVersion)) + ckeyVersion
        packageName = "com.cctv.yangshipin.app.iphone".encode('utf-8')
        data += struct.pack('>H', len(packageName)) + packageName
        platform_str = "4330403".encode('utf-8')
        data += struct.pack('>H', len(platform_str)) + platform_str
        ex_json_bus = "ex_json_bus".encode('utf-8')
        data += struct.pack('>H', len(ex_json_bus)) + ex_json_bus
        ex_json_vs = "ex_json_vs".encode('utf-8')
        data += struct.pack('>H', len(ex_json_vs)) + ex_json_vs
        ck_guard_time = params['ck_guard_time'].encode('utf-8')
        data += struct.pack('>H', len(ck_guard_time)) + ck_guard_time

        body_length = len(data)
        buffer = struct.pack('>H', body_length) + data
        signature = self.calc_signature(buffer)
        buffer = buffer[:18] + struct.pack('>I', signature) + buffer[22:]
        return buffer

    def generate_ckey(self, cnlid, timestamp=None):
        if timestamp is None:
            timestamp = int(time.time())
        randFlag = base64.b64encode(os.urandom(18)).decode()
        uuid4 = f"{random.getrandbits(16):04x}{random.getrandbits(16):04x}-{random.getrandbits(16):04x}-{random.getrandbits(16):04x}-{random.getrandbits(16):04x}-{random.getrandbits(16):04x}{random.getrandbits(16):04x}{random.getrandbits(16):04x}"
        ck_guard_time = self.generate_ck_guard_time(timestamp, self.guid)
        params = {
            'Platform': 4330403,
            'Timestamp': timestamp,
            'Sdtfrom': 'dcgh',
            'vid': cnlid,
            'guid': self.guid,
            'appVer': 'V8.22.1035.3031',
            'randFlag': randFlag,
            'uuid4': uuid4,
            'ck_guard_time': ck_guard_time
        }
        buffer = self.build_packet(params)
        ckey = self.encrypt_data_to_ckey(buffer)
        return {'ckey': ckey, 'params': params}

    def make_live_request(self, cnlid, livepid, defn):
        self.generate_guid()
        ckey_result = self.generate_ckey(cnlid)
        ckey = ckey_result['ckey']
        params = ckey_result['params']

        flowid = f"{random.getrandbits(16):04X}{random.getrandbits(16):04X}-{random.getrandbits(16):04X}-{random.getrandbits(16):04X}-{random.getrandbits(16):04X}-{random.getrandbits(16):04X}{random.getrandbits(16):04X}{random.getrandbits(16):04X}_4330403"

        spvcode = "MSgzMDoyMTYwLDYwOjIxNjB8MzA6MjE2MCw2MDoyMTYwKTsyKDMwOjIxNjAsNjA6MjE2MHwzMDoyMTYwLDYwOjIxNjAp"

        request_params = {
            "atime": "120",
            "livepid": livepid,
            "cnlid": cnlid,
            "appVer": "V8.22.1035.3031",
            "app_version": "300090",
            "caplv": "1",
            "cmd": "2",
            "defn": defn,
            "device": "iPhone",
            "encryptVer": "4.2",
            "getpreviewinfo": "0",
            "hevclv": "33",
            "lang": "zh-Hans_JP",
            "livequeue": "0",
            "logintype": "1",
            "nettype": "1",
            "newnettype": "1",
            "newplatform": "4330403",
            "platform": "4330403",
            "sdtfrom": "v3021",
            "spacode": "23",
            "spaudio": "1",
            "spdemuxer": "6",
            "spdrm": "2",
            "spdynamicrange": "7",
            "spflv": "1",
            "spflvaudio": "1",
            "sphdrfps": "60",
            "sphttps": "0",
            "spvcode": spvcode,
            "spvideo": "4",
            "stream": "1",
            "system": "1",
            "sysver": "ios18.2.1",
            "uhd_flag": "4",
            "cKey": ckey,
            "guid": self.guid,
            "fntick": str(params['Timestamp']),
            "flowid": flowid,
            "playbacktime": "0"
        }
        return self.send_http_request(request_params)

    def make_playback_request(self, cnlid, livepid, defn, playback_timestamp):
        self.generate_guid()
        ckey_result = self.generate_ckey(cnlid)
        ckey = ckey_result['ckey']
        params = ckey_result['params']

        flowid = f"{random.getrandbits(16):04X}{random.getrandbits(16):04X}-{random.getrandbits(16):04X}-{random.getrandbits(16):04X}-{random.getrandbits(16):04X}-{random.getrandbits(16):04X}{random.getrandbits(16):04X}{random.getrandbits(16):04X}_4330403"

        spvcode = "MSgzMDoyMTYwLDYwOjIxNjB8MzA6MjE2MCw2MDoyMTYwKTsyKDMwOjIxNjAsNjA6MjE2MHwzMDoyMTYwLDYwOjIxNjAp"

        request_params = {
            "atime": "120",
            "livepid": livepid,
            "cnlid": cnlid,
            "appVer": "V8.22.1035.3031",
            "app_version": "300090",
            "caplv": "1",
            "cmd": "2",
            "defn": defn,
            "device": "iPhone",
            "encryptVer": "4.2",
            "getpreviewinfo": "0",
            "hevclv": "33",
            "lang": "zh-Hans_JP",
            "livequeue": "0",
            "logintype": "1",
            "nettype": "1",
            "newnettype": "1",
            "newplatform": "4330403",
            "platform": "4330403",
            "sdtfrom": "v3021",
            "spacode": "23",
            "spaudio": "1",
            "spdemuxer": "6",
            "spdrm": "2",
            "spdynamicrange": "7",
            "spflv": "1",
            "spflvaudio": "1",
            "sphdrfps": "60",
            "sphttps": "0",
            "spvcode": spvcode,
            "spvideo": "4",
            "stream": "1",
            "system": "1",
            "sysver": "ios18.2.1",
            "uhd_flag": "4",
            "cKey": ckey,
            "guid": self.guid,
            "fntick": str(params['Timestamp']),
            "flowid": flowid,
            "playbacktime": str(playback_timestamp)
        }
        
        result = self.send_http_request(request_params)
        
        if not result.get('success'):
            del request_params['playbacktime']
            result = self.send_http_request(request_params)
            
            if result.get('success') and result.get('playurl'):
                playurl = result['playurl']
                playurl = self._process_playback_url(playurl, playback_timestamp)
                result['playurl'] = playurl
                result['success'] = True
        
        return result

    def _process_playback_url(self, playurl, playback_timestamp):
        parsed = urlparse(playurl)
        path = parsed.path or ''
        query = parsed.query or ''
        
        new_host = 'tlivecloud-playback-cdn.ysp.cctv.cn'
        new_path = '/tcloud.cctv.com' + path
        
        new_url = f'https://{new_host}{new_path}'
        if query:
            new_url += f'?{query}'
        new_url += f'&starttime={playback_timestamp}'
        
        return new_url

    def send_http_request(self, params):
        url = "https://bkliveinfo.ysp.cctv.cn"
        headers = {
            'User-Agent': 'qqlive',
            'Connection': 'Keep-Alive',
            'Accept': 'application/json'
        }
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=15, verify=False)
            if resp.status_code == 200:
                data = resp.json()
                if data.get('iretcode') == 0:
                    playurl = data.get('playurl')
                    return {'success': True, 'playurl': playurl}
                else:
                    return {'success': False, 'iretcode': data.get('iretcode')}
            else:
                return {'success': False, 'http_code': resp.status_code}
        except Exception:
            return {'success': False, 'error': 'request failed'}

    def get_play_url(self, cnlid, livepid, defn, playback_timestamp=None):
        if playback_timestamp:
            result = self.make_playback_request(cnlid, livepid, defn, playback_timestamp)
        else:
            result = self.make_live_request(cnlid, livepid, defn)
        
        if result.get('success') and result.get('playurl'):
            return result['playurl']
        return None

class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.session = None
        self._init_session()
        self._m3u8_cache = {}
        self._m3u8_cache_lock = threading.Lock()

    def _init_session(self):
        self.session = requests.Session()
        adapter = HTTPAdapter(pool_connections=3, pool_maxsize=5,
                              max_retries=Retry(total=2, backoff_factor=0.5,
                                                status_forcelist=[429, 500, 502, 503, 504],
                                                allowed_methods=["GET"]))
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        # 记录 Session 创建时间，用于健康检查
        self._session_created_at = time.time()

    def _ensure_session(self):
        """检查 Session 状态，必要时重建（每 5 分钟或连接异常时）"""
        if not hasattr(self, '_session_created_at'):
            self._init_session()
            return
        # 每 5 分钟强制重建一次，释放旧连接
        if time.time() - self._session_created_at > 300:
            self._init_session()
            return
        # 简单探测，若连接异常则重建
        try:
            self.session.head('https://www.cctv.com', timeout=3)
        except Exception:
            self._init_session()

    def getName(self):
        return "全能直播"

    def init(self, extend):
        pass

    def _cache_path(self, cache_key):
        return os.path.join(CACHE_DIR, hashlib.md5(cache_key.encode()).hexdigest() + '.cache')

    def _get_cached_playurl(self, cache_key):
        cache_file = self._cache_path(cache_key)
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    playurl = data.get('playurl')
                    playurl_time = data.get('playurl_time', 0)
                    now = time.time()
                    if playurl and (now - playurl_time) < CACHE_TTL:
                        fail_cnt = get_fail_count(cache_key)
                        if fail_cnt < 2:   # 原为 3，改为 2 更快自愈
                            return playurl, True
                        else:
                            self._clear_cache_file(cache_key)
                            return None, False
                    else:
                        return None, False
            except Exception:
                return None, False
        return None, False

    def _set_cached_playurl(self, cache_key, playurl):
        cache_file = self._cache_path(cache_key)
        data = {
            'playurl': playurl,
            'playurl_time': int(time.time())
        }
        try:
            tmp_file = cache_file + '.tmp'
            with open(tmp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f)
            os.replace(tmp_file, cache_file)
            reset_fail_count(cache_key)
            self._clean_cache()
        except Exception:
            pass

    def _clear_cache_file(self, cache_key):
        cache_file = self._cache_path(cache_key)
        try:
            if os.path.exists(cache_file):
                os.remove(cache_file)
        except Exception:
            pass

    def _clean_cache(self):
        """清理超过2倍CACHE_TTL（240秒）未使用的缓存文件"""
        now = time.time()
        try:
            for fname in os.listdir(CACHE_DIR):
                filepath = os.path.join(CACHE_DIR, fname)
                if os.path.isfile(filepath):
                    mtime = os.path.getmtime(filepath)
                    if now - mtime > (CACHE_TTL * 2):
                        os.remove(filepath)
        except Exception:
            pass

    def _get_cached_m3u8(self, cache_key):
        with self._m3u8_cache_lock:
            entry = self._m3u8_cache.get(cache_key)
            if entry:
                content, timestamp = entry['content'], entry['time']
                if time.time() - timestamp < M3U8_CONTENT_CACHE_TTL:
                    return content, True
        return None, False

    def _set_cached_m3u8(self, cache_key, content):
        with self._m3u8_cache_lock:
            self._m3u8_cache[cache_key] = {'content': content, 'time': time.time()}

    def _fetch_and_fix_m3u8(self, play_url):
        """获取m3u8，将TS相对路径转为绝对路径（不附加任何查询参数）"""
        # 确保 Session 健康
        self._ensure_session()
        try:
            headers = {
                'connection': 'Keep-Alive',
                'Range': 'bytes=0-',
                'accept-encoding': 'gzip',
                'user-agent': 'qqlive',
                'Accept-Language': 'zh-CN,zh;q=0.9',
            }
            resp = self.session.get(play_url, headers=headers, timeout=20, verify=False)
            if resp.status_code != 200:
                return None

            content = resp.text
            if '#EXTM3U' not in content:
                return None

            parsed = urlparse(play_url)
            base = f"{parsed.scheme}://{parsed.netloc}{parsed.path[:parsed.path.rfind('/')+1]}"

            fixed_lines = []
            for line in content.splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith('#') and '.ts' in stripped:
                    if not stripped.startswith(('http://', 'https://')):
                        ts_url = urljoin(base, stripped)
                    else:
                        ts_url = stripped
                    fixed_lines.append(ts_url)
                else:
                    fixed_lines.append(line)

            return '\n'.join(fixed_lines)
        except Exception:
            return None

    def localProxy(self, params):
        try:
            fun = params.get('fun')

            if fun == 'cctv':
                channel_id = params.get('id')
                if not channel_id:
                    return self._error_response("缺少频道ID")
                ch = CHANNELS.get(channel_id)
                if not ch:
                    return self._error_response(f"频道 {channel_id} 不存在")

                playseek = params.get('playseek')
                if playseek:
                    return self._handle_playback(channel_id, ch, playseek)
                else:
                    return self._handle_live(channel_id, ch)
            else:
                return self._error_response("未知请求")
        except Exception:
            return self._error_response("内部错误")

    def _handle_live(self, channel_id, ch):
        cache_key = channel_id
        lock = get_cache_lock(cache_key)
        with lock:
            # 1. 优先检查m3u8内容缓存
            cached_m3u8, valid = self._get_cached_m3u8(cache_key)
            if valid and cached_m3u8:
                return [200, "application/vnd.apple.mpegurl", cached_m3u8]

            # 2. 获取playurl（可能缓存）
            playurl, valid = self._get_cached_playurl(cache_key)
            if valid and playurl:
                for attempt in range(3):
                    m3u8_content = self._fetch_and_fix_m3u8(playurl)
                    if m3u8_content:
                        reset_fail_count(cache_key)
                        self._set_cached_m3u8(cache_key, m3u8_content)
                        return [200, "application/vnd.apple.mpegurl", m3u8_content]
                    else:
                        fail_cnt = increment_fail_count(cache_key)
                        if fail_cnt >= 2:   # 原为 3，改为 2
                            self._clear_cache_file(cache_key)
                            clear_fail_count(cache_key)
                            break
                        time.sleep(0.2)
                # 降级：使用旧缓存（即使过期）
                old_m3u8, _ = self._get_cached_m3u8(cache_key)
                if old_m3u8:
                    return [200, "application/vnd.apple.mpegurl", old_m3u8]
                self._clear_cache_file(cache_key)

            # 3. 重新获取playurl
            manager = CKeyManager()
            new_playurl = manager.get_play_url(ch['cnlid'], ch['livepid'], ch['defn'])
            if not new_playurl:
                self._clear_cache_file(cache_key)   # 获取失败立即清除缓存
                return self._error_response("获取播放地址失败")

            m3u8_content = self._fetch_and_fix_m3u8(new_playurl)
            if not m3u8_content:
                return self._error_response("获取 m3u8 失败")

            self._set_cached_playurl(cache_key, new_playurl)
            self._set_cached_m3u8(cache_key, m3u8_content)
            return [200, "application/vnd.apple.mpegurl", m3u8_content]

    def _handle_playback(self, channel_id, ch, playseek):
        try:
            parts = playseek.split('-')
            if len(parts) != 2:
                return self._error_response("回看参数格式错误")
            start_time_str = parts[0]
            start_dt = datetime.strptime(start_time_str, '%Y%m%d%H%M%S')
            playback_timestamp = int(start_dt.timestamp())

            cache_key = f"{channel_id}_{playback_timestamp}"
            lock = get_cache_lock(cache_key)
            with lock:
                # 1. 检查m3u8内容缓存
                cached_m3u8, valid = self._get_cached_m3u8(cache_key)
                if valid and cached_m3u8:
                    return [200, "application/vnd.apple.mpegurl", cached_m3u8]

                # 2. 获取playurl缓存
                playurl, valid = self._get_cached_playurl(cache_key)
                if valid and playurl:
                    for attempt in range(3):
                        m3u8_content = self._fetch_and_fix_m3u8(playurl)
                        if m3u8_content:
                            reset_fail_count(cache_key)
                            self._set_cached_m3u8(cache_key, m3u8_content)
                            return [200, "application/vnd.apple.mpegurl", m3u8_content]
                        else:
                            fail_cnt = increment_fail_count(cache_key)
                            if fail_cnt >= 2:   # 原为 3，改为 2
                                self._clear_cache_file(cache_key)
                                clear_fail_count(cache_key)
                                break
                            time.sleep(0.2)
                    # 降级
                    old_m3u8, _ = self._get_cached_m3u8(cache_key)
                    if old_m3u8:
                        return [200, "application/vnd.apple.mpegurl", old_m3u8]
                    self._clear_cache_file(cache_key)

                # 3. 重新获取playurl（回看）
                manager = CKeyManager()
                new_playurl = manager.get_play_url(ch['cnlid'], ch['livepid'], ch['defn'], playback_timestamp)
                if not new_playurl:
                    self._clear_cache_file(cache_key)   # 获取失败立即清除缓存
                    return self._get_live_fallback(ch)

                m3u8_content = self._fetch_and_fix_m3u8(new_playurl)
                if not m3u8_content:
                    return self._get_live_fallback(ch)

                self._set_cached_playurl(cache_key, new_playurl)
                self._set_cached_m3u8(cache_key, m3u8_content)
                return [200, "application/vnd.apple.mpegurl", m3u8_content]
        except Exception:
            return self._error_response("回看处理失败")

    def _get_live_fallback(self, ch):
        channel_id = None
        for pid, info in CHANNELS.items():
            if info['cnlid'] == ch['cnlid']:
                channel_id = pid
                break
        if not channel_id:
            return self._error_response("找不到频道ID")
        return self._handle_live(channel_id, ch)

    def liveContent(self, url):
        lines = ['#EXTM3U']
        base_proxy = self.getProxyUrl()
        if not base_proxy.endswith(('?', '&')):
            base_proxy += '&'
        for group_name, channel_ids in CHANNEL_GROUPS.items():
            lines.append(f'\n#  {group_name}\n')
            for pid in channel_ids:
                if pid in CHANNELS:
                    info = CHANNELS[pid]
                    lines.append(f'#EXTINF:-1 tvg-id="{info["name"]}" tvg-name="{info["name"]}" group-title="{group_name}",{info["name"]}')
                    proxy_url = base_proxy + f'fun=cctv&id={pid}'
                    lines.append(proxy_url)
        # 第三方直连频道：明流裸 URL，客户端直接取流，不走代理
        for group_name, chans in DIRECT_GROUPS.items():
            lines.append(f'\n#  {group_name}\n')
            for name, url in chans:
                lines.append(f'#EXTINF:-1 tvg-name="{name}" group-title="{group_name}",{name}')
                lines.append(url)
        return '\n'.join(lines)

    def _error_response(self, msg):
        error_m3u = (
            "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA-SEQUENCE:0\n"
            "#EXT-X-TARGETDURATION:10\n#EXTINF:10.0,\nerror.ts\n"
            f"#EXT-X-ENDLIST\n# {msg}"
        )
        return [500, "application/vnd.apple.mpegurl", error_m3u]

    def destroy(self):
        if self.session:
            self.session.close()
            self.session = None
