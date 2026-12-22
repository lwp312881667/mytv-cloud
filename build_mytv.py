#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端聚合：抓多个 IPTV 源 -> 并发探测 -> 归一/分组/排序 -> 输出 output/mytv.m3u
纯标准库，可在 GitHub Actions 上运行。
"""
import json, os, re, ssl, sys, time, collections, urllib.request
import concurrent.futures
from urllib.parse import urljoin
try:
    from pypinyin import lazy_pinyin
except Exception:
    lazy_pinyin = None

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "output")
OUT_FILE = os.path.join(OUT_DIR, "mytv.m3u")

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0 (Linux; Android 9) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"

CANDS = [
    # 自建直采：央视官方 CDN 直连（由 official_cctv.py 采集）
    ("official", ["LOCAL:official_cctv.m3u"]),
    # 自建直采：江苏台官方直播（荔枝 CDN 长效签名）
    ("jstv", ["LOCAL:official_jstv.m3u"]),
    # 自建直采：浏览器嗅探型官方直播（东方/河南等，短效签名，每次构建刷新）
    ("browser", ["LOCAL:official_live.m3u"]),
    # 自建直采：省级/城市台官方 CDN 域名线路（official_domain.py 采集）
    ("officialdom", ["LOCAL:official_domain.m3u"]),
    ("Guovin", ["https://raw.githubusercontent.com/Guovin/iptv-api/gd/output/result.m3u",
                "https://cdn.jsdelivr.net/gh/Guovin/iptv-api@gd/output/result.m3u"]),
    # Guovin 的 IPv6/4K 优化版（其中 IPv4 线路仍然保留，纯 IPv6 会被过滤）
    ("guovin6", ["https://cdn.jsdelivr.net/gh/Guovin/iptv-api@gd/output/ipv6/result.m3u",
                 "https://raw.githubusercontent.com/Guovin/iptv-api/gd/output/ipv6/result.m3u"]),
    # fanmingming/live：4K/8K 覆盖最全，域名走不通时回落 raw
    ("fanmingming", ["https://live.fanmingming.cn/tv/m3u/itv.m3u",
                     "https://raw.githubusercontent.com/fanmingming/live/main/tv/m3u/itv.m3u",
                     "https://cdn.jsdelivr.net/gh/fanmingming/live@main/tv/m3u/itv.m3u"]),
    # CCSH/IPTV：每日采集整合，频道量最大
    ("ccsh", ["https://raw.githubusercontent.com/CCSH/IPTV/main/live.m3u",
              "https://cdn.jsdelivr.net/gh/CCSH/IPTV@main/live.m3u"]),
    # iptv-org 中国区筛选版（全球总集含境外台，不并入）
    ("iptvorg", ["https://iptv-org.github.io/iptv/countries/cn.m3u"]),
    ("vbskycn", ["https://raw.githubusercontent.com/vbskycn/iptv/master/tv/iptv4.m3u",
                 "https://cdn.jsdelivr.net/gh/vbskycn/iptv@master/tv/iptv4.m3u"]),
    ("peter", ["https://peterhchina.github.io/iptv/IPTV-V4.m3u"]),
    ("hacks", ["https://live.hacks.tools/tv/iptv4.m3u"]),
    ("alive", ["https://raw.githubusercontent.com/zwc456baby/iptv_alive/master/live.txt",
               "https://cdn.jsdelivr.net/gh/zwc456baby/iptv_alive@master/live.txt"]),
    ("itvlist", ["https://cdn.jsdelivr.net/gh/mzky/checklist@master/itvlist.m3u"]),
    # akiralereal/iptv：精选 20 台（港台/国际/文旅），仓库无公开聚合产物，只取内置清单
    ("akira", ["https://raw.githubusercontent.com/akiralereal/iptv/main/IPTV.m3u",
               "https://cdn.jsdelivr.net/gh/akiralereal/iptv@main/IPTV.m3u"]),
    # akiralereal/iptv：from-the-web 采集表（影视/港台/国际/东南亚等 80 条）
    ("akiraweb", ["https://raw.githubusercontent.com/akiralereal/iptv/main/from-the-web/from-the-web.m3u",
                  "https://cdn.jsdelivr.net/gh/akiralereal/iptv@main/from-the-web/from-the-web.m3u"]),
    # 新增补充源（2026-12-22）：zbds/zbefine 等自带大量省级/地市台官方直连，补卫视与地方台短板
    ("zbds", ["https://live.zbds.top/tv/iptv4.m3u"]),
    ("zbefine", ["https://cdn.jsdelivr.net/gh/zbefine/iptv/iptv.m3u",
                 "https://raw.githubusercontent.com/zbefine/iptv/main/iptv.m3u"]),
    ("MercuryZz", ["https://cdn.jsdelivr.net/gh/MercuryZz/IPTVN@Files/IPTV.m3u",
                   "https://raw.githubusercontent.com/MercuryZz/IPTVN/Files/IPTV.m3u"]),
    ("jazzforlove", ["https://jazzforlove.github.io/IPTV/CN-IPTV.m3u"]),
    ("cuikaipeng", ["https://gh-proxy.com/https://raw.githubusercontent.com/cuikaipeng/IPTV/main/IPTV.m3u",
                    "https://cdn.jsdelivr.net/gh/cuikaipeng/IPTV@main/IPTV.m3u"]),
    ("skddyj", ["https://gh-proxy.com/https://raw.githubusercontent.com/skddyj/iptv/main/IPTV.m3u",
                "https://cdn.jsdelivr.net/gh/skddyj/iptv@main/IPTV.m3u"]),
    ("Rivens7", ["https://gh-proxy.com/https://raw.githubusercontent.com/Rivens7/Livelist/main/IPTV.m3u",
                 "https://cdn.jsdelivr.net/gh/Rivens7/Livelist@main/IPTV.m3u"]),
    # 家用宽带实测通过的线路固化名单（home_ok.m3u，用本机同网逐条深探活，免 runner 误杀）
    ("homeok", ["LOCAL:home_ok.m3u"]),
    ("hd", ["LOCAL:hd_local.m3u"]),
    ("kds", ["LOCAL:kds_raw.json"]),
]

PROV = ["北京", "上海", "天津", "重庆", "河北", "山西", "辽宁", "吉林", "黑龙江", "江苏", "浙江",
        "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "广西", "海南", "四川",
        "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆", "内蒙古"]

ALIAS = {
    "上海卫视": "东方卫视", "上海东方卫视": "东方卫视", "东方卫视高清": "东方卫视",
    "少儿卫视": "卡酷少儿", "BTV卡酷": "卡酷少儿", "卡酷动画": "卡酷少儿",
    "北京卡酷少儿": "卡酷少儿", "卡酷少儿卫视": "卡酷少儿", "河北少儿科教": "河北少儿",
    "金鹰卡通卫视": "金鹰卡通", "炫动卡通卫视": "炫动卡通", "嘉佳卡通卫视": "嘉佳卡通",
    "优漫卡通卫视": "优漫卡通", "福建东南卫视": "东南卫视", "东南卫视高清": "东南卫视",
    "兵团卫": "兵团卫视", "南国都市": "广东南方都市", "新视觉": "上海新视觉",
    "经济科教": "广东经济科教", "福建海峡卫视": "海峡卫视", "陕西农林卫视": "农林卫视",
    "CCTV5测试": "CCTV-5", "CCTV9测试": "CCTV-9", "中国教育": "CETV-1", "CETV1": "CETV-1",
    "CETV2": "CETV-2", "CETV3": "CETV-3", "CETV4": "CETV-4",
    "余杭未来E频道": "余杭未来E", "余杭综合频道": "余杭综合", "浙江钱江频道": "浙江钱江",
    "萧山生活频道": "萧山生活", "邯郸公共频道": "邯郸公共", "浙江数码时代": "数码时代",
    "上海第一财经": "第一财经", "电影谍战片": "电影谍战", "湖南金鹰纪实": "金鹰纪实",
    "湖南金鹰卡通": "金鹰卡通", "上海哈哈炫动": "炫动卡通", "广东嘉佳卡通": "嘉佳卡通",
    "江苏优漫卡通": "优漫卡通", "北京卡酷动画卫视": "卡酷少儿",
    "南方五": "广东少儿", "南方少儿": "广东少儿", "南方电视台少儿": "广东少儿",
    "CCTV14": "CCTV-14", "CCTV14少儿": "CCTV-14", "CCTV-14少儿": "CCTV-14",
    "CCTV5+": "CCTV-5+", "CCTV5加": "CCTV-5+",
    "旅游卫视": "海南卫视", "海南旅游卫视": "海南卫视",
    "CCTV少儿": "CCTV-14", "CCTV音乐": "CCTV-15", "苏州4K频道": "苏州4K",
}

SHORT_HENAN = {"新闻综合", "梨园", "中华特产", "四海钓鱼", "环球旅游", "都市", "公共",
               "民生", "新闻", "都市报道", "党建新闻"}

GROUP_ORDER = ["央视频道", "4K/8K超高清", "教育频道", "卫视频道", "港澳台频道",
               "电影频道", "纪录频道", "体育频道", "少儿频道", "国际频道", "音乐频道",
               "游戏频道", "春晚频道"] + [p + "频道" for p in PROV] + ["其他频道"]
KNOWN_GROUPS = set(GROUP_ORDER)

# 频道名后缀清洗：把「CCTV 1 50 FPS」「湖南卫视HEVC」这类画质/编码标记去掉，
# 让同一频道的多条线路归到同一个频道名下（4K/8K/UHD 保留，用于单独分组）。
QUAL_RE = re.compile(r"(?i)(?:\s*(?:\d{2}\s*fps|hevc|h\.?265|avc|h\.?264|hdr|高清|超清|标清|蓝光|原画|流畅|hd|sd))+$")
TAG_RE = re.compile(r'(?i)\s*(?:\((?:2160|1080|720|576|540|480|360|240)p\)|\[(?:not 24/7|geo-blocked|offline)\]|\(\d{3,4}p\))')
CCTV_RE = re.compile(r"(?i)^CCTV[- ]?(\d{1,2})(\+)?(.*)$")

# iptv-org 的中国频道用英文命名，这里把常见写法折回中文频道名
EN_PROV = {"beijing": "北京", "shanghai": "上海", "tianjin": "天津", "chongqing": "重庆",
           "hebei": "河北", "shanxi": "山西", "liaoning": "辽宁", "jilin": "吉林",
           "heilongjiang": "黑龙江", "jiangsu": "江苏", "zhejiang": "浙江", "anhui": "安徽",
           "fujian": "福建", "jiangxi": "江西", "shandong": "山东", "henan": "河南",
           "hubei": "湖北", "hunan": "湖南", "guangdong": "广东", "guangxi": "广西",
           "hainan": "海南", "sichuan": "四川", "guizhou": "贵州", "yunnan": "云南",
           "tibet": "西藏", "shaanxi": "陕西", "gansu": "甘肃", "qinghai": "青海",
           "ningxia": "宁夏", "xinjiang": "新疆", "nei monggol": "内蒙古", "inner mongolia": "内蒙古"}
EN_FIX = {"brtv kaku childrens channel": "卡酷少儿", "chc action": "CHC动作电影",
          "chc home theater": "CHC家庭影院", "chc family": "CHC家庭影院",
          "chc movies": "CHC高清电影", "bingtuan satellite tv": "兵团卫视",
          "cctv+ 1": "CCTV+ 1", "cctv+ 2": "CCTV+ 2"}


PYMAP = {}  # 拼音 -> 中文台名，main() 里按 city_prov.json / local_map.json 生成
ASCII_RE = re.compile(r"^[A-Za-z0-9 ._'’&+\-/]+$")
EN_WORDS = {"comprehensive": "综合", "general": "综合", "news": "新闻", "economy": "经济",
            "economic": "经济", "finance": "财经", "life": "生活", "travel": "旅游",
            "tourism": "旅游", "culture": "文化", "sports": "体育", "sport": "体育",
            "movie": "电影", "movies": "电影", "film": "电影", "cinema": "电影",
            "drama": "影视", "children": "少儿", "childrens": "少儿", "kids": "少儿",
            "education": "教育", "educational": "教育", "international": "国际",
            "public": "公共", "city": "城市", "county": "县", "opera": "戏曲",
            "music": "音乐", "agriculture": "农业", "science": "科技", "technology": "科技",
            "chinese": "汉语", "cinese": "汉语", "tibetan": "藏语", "mongolian": "蒙古语",
            "star": "星光", "straits": "海峡", "sanxia": "三峡", "metro": "都市",
            "comedy": "喜剧", "security": "法制", "society": "社会", "legal": "法制"}
EN_DROP = {"channel", "chanel", "channal", "chanal", "tv", "television", "satellite",
           "station", "hd", "fhd", "sd", "digital", "network", "china"}


def en_to_cn(nm):
    """把 Yichang Sanxia General Channel 这类拼音/英文台名折回中文台名。"""
    if not PYMAP:
        return None
    s = re.sub(r"[^a-z0-9]+", " ", nm.lower().replace("'", "").replace("’", ""))
    place, desc = [], []
    for t in s.split():
        if t in EN_DROP:
            continue
        w = EN_WORDS.get(t)
        desc.append(w) if w else place.append(t)
    if not place:
        return None
    joined = "".join(place)
    if joined in PYMAP:
        base, tail = PYMAP[joined], "".join(desc)
        return base if (not tail or base.endswith(tail)) else base + tail
    if place[0] in PYMAP:
        base = PYMAP[place[0]]
        tail = "".join(EN_WORDS.get(t, "") for t in place[1:]) + "".join(desc)
        return base if (not tail or base.endswith(tail)) else base + tail
    return None


def norm_name(nm):
    nm = re.sub(r"(?i)^(NewTV|iHOT|MiguTV|咪咕|CIBN|华数|百视通)\s*", "", nm or "")
    nm = TAG_RE.sub("", nm)
    nm = re.sub(r"\s+", " ", nm).strip()
    low = re.sub(r"(?i)\s*(?:hd|sd)$", "", nm).strip().lower()
    if low in EN_FIX:
        return EN_FIX[low]
    m = re.match(r"(?i)^(.+?)\s+(satellite tv|tv|channel)$", low)
    if m and m.group(1) in EN_PROV:
        return EN_PROV[m.group(1)] + "卫视"
    if ASCII_RE.match(nm):
        cn = en_to_cn(nm)
        if cn:
            return cn
    return nm


def canon_cctv(nm):
    m = CCTV_RE.match(nm)
    if not m:
        return nm
    num, plus, rest = m.group(1), m.group(2) or "", m.group(3) or ""
    if re.search(r"(?i)4k|8k|超高清|uhd", nm):  # 4K/8K 频道单独成组，只规范编号
        return re.sub(r"(?i)CCTV-?0?(\d)\s*K", r"CCTV-\1K", nm)
    return "CCTV-" + num.zfill(2) + plus


def http_get(url, referer=None, timeout=30):
    h = {"User-Agent": UA}
    if referer:
        h["Referer"] = referer
    last = None
    for i in range(4):                     # raw.githubusercontent 常回 429，退避重试
        try:
            req = urllib.request.Request(url, headers=h)
            return urllib.request.urlopen(req, timeout=timeout, context=ctx).read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            print(f"[fetch] retry{i} {url[:60]} {str(e)[:50]}")
            time.sleep(3 + i * 6)          # 3 / 9 / 15 秒
    raise last


def parse_m3u(tag, text, out):
    text = text.lstrip("\ufeff")
    cur, name = "", ""
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if "#genre#" in text and "#EXTM3U" not in text:
            if ln.endswith(",#genre#"):
                cur = ln[:-8]
            elif "," in ln:
                nm, url = ln.split(",", 1)
                out.append({"src": tag, "group": cur, "name": nm.strip(), "url": url.strip()})
            continue
        if ln.startswith("#EXTINF"):
            m = re.search(r'group-title="([^"]*)"', ln)
            if m:
                cur = m.group(1)
            tail = re.match(r"#EXTINF[^,]*,(.*)$", ln)
            name = tail.group(1).strip() if tail else ""
            if '",' in name:  # 少数源把属性写进了名字，取最后一个属性后的真名
                name = name.rsplit('",', 1)[1].strip()
            if not name:
                tn = re.search(r'tvg-name="([^"]*)"', ln)
                if tn:
                    name = tn.group(1).strip()
        elif ln.startswith("http"):
            if "://[" in ln:  # 纯 IPv6 线路：这台电视和 Actions 都走 IPv4，直接跳过
                continue
            out.append({"src": tag, "group": cur, "name": name, "url": ln})


MIN_SEG = 20 * 1024  # 真视频分片体积下限，用于剔掉只回 1KB 错误包的假线路


def fetch_blob(url, limit=65536):
    h = {"User-Agent": UA}
    r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=8, context=ctx)
    b = r.read(limit)
    r.close()
    return b


def segment_ok(base, body):
    """m3u8 首层通过后，再拉首个分片，确认真有视频数据。"""
    txt = body.decode("utf-8", "ignore")
    if "#EXT" not in txt:
        return True
    cands = []
    for ln in txt.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        cands.append(ln if ln.startswith("http") else base.rsplit("/", 1)[0] + "/" + ln)
        if len(cands) >= 3:
            break
    for cu in cands:
        try:
            b2 = fetch_blob(cu, limit=MIN_SEG + 1024)
            if len(b2) >= MIN_SEG and not b2.lstrip()[:1] == b"<":
                return True
        except Exception:
            continue
    return False


def kds_deep_ok(url):
    try:
        b = fetch_blob(url, limit=131072)
        if b"#EXT" not in b:
            return len(b) >= MIN_SEG
        return segment_ok(url.split("?")[0], b)
    except Exception:
        return False


def _read(url, limit, timeout=8, referer=None):
    h = {"User-Agent": UA}
    if referer:
        h["Referer"] = referer
    r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout, context=ctx)
    b = r.read(limit)
    r.close()
    return b


def _is_video_blob(b):
    """分片/裸流是否真视频数据：TS 同步字节 0x47 或 fMP4 box，且体积达标。"""
    if len(b) < MIN_SEG:
        return False
    if b.lstrip()[:1] == b"<":
        return False
    if b"ftyp" in b[:64] or b"styp" in b[:64] or b"moov" in b[:4096]:
        return True
    if b[:1] == b"\x47":
        hits = sum(1 for i in range(0, min(len(b) - 188, 188 * 8), 188) if b[i] == 0x47)
        return hits >= 5
    return False


def deep_ok(url, referer=None):
    """深验证：m3u8 主清单 -> 媒体清单 -> 首个分片真视频；裸 TS 直接验同步字节。"""
    try:
        b = _read(url, 16384, 7, referer)
    except Exception:
        return False, "net"
    if b"#EXT" not in b:
        if b[:1] == b"\x47" or b"ftyp" in b[:64]:
            return (True, "raw") if _is_video_blob(b) else (False, "raw-small")
        return False, ("html" if b.lstrip()[:1] == b"<" else "notm3u8")
    txt = b.decode("utf-8", "ignore")
    base = url
    if "#EXT-X-STREAM-INF" in txt:
        subs = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")]
        if not subs:
            return False, "empty-master"
        base = urljoin(url, subs[0])
        try:
            b2 = _read(base, 32768, 8, referer)
        except Exception:
            return False, "sub-fail"
        txt = b2.decode("utf-8", "ignore")
    segs = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")]
    if not segs:
        return False, "noseg"
    for s in segs[:2]:
        try:
            b3 = _read(urljoin(base, s), MIN_SEG + 8192, 8, referer)
            if _is_video_blob(b3) or (b3[:1] == b"\x47" and len(b3) >= 4096):
                return True, "seg"
        except Exception:
            continue
    return False, "seg-fail"


SEG_CAP = 4 * 1024 * 1024  # 测速时单分片最多读 4MB


def _read_timed(url, limit, timeout=12, referer=None, budget=10):
    """读完整个分片（≤limit），返回 (bytes, 耗时秒)。总耗时不超过 budget 秒，免得慢源拖死整轮。"""
    h = {"User-Agent": UA}
    if referer:
        h["Referer"] = referer
    t0 = time.time()
    r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout, context=ctx)
    buf = bytearray()
    while len(buf) < limit and time.time() - t0 < budget:
        try:
            c = r.read(min(65536, limit - len(buf)))
        except Exception:
            break
        if not c:
            break
        buf += c
    try:
        r.close()
    except Exception:
        pass
    return bytes(buf), max(time.time() - t0, 0.02)


def measure_margin(url, referer=None):
    """带宽余量 = 分片时长 / 实际下载该分片耗时。
    >=1 表示下载整块的时间短于它要播放的时长，能跟上码率；<1 表示放一会儿就会卡。"""
    try:
        b = _read(url, 16384, 7, referer)
        txt = b.decode("utf-8", "ignore")
        if "#EXT" not in txt:
            return None                      # 裸 TS 流没有分片时长，不测
        base = url
        if "#EXT-X-STREAM-INF" in txt:
            subs = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")]
            if not subs:
                return None
            base = urljoin(url, subs[0])
            txt = _read(base, 32768, 8, referer).decode("utf-8", "ignore")
        durs = [float(m.group(1)) for m in re.finditer(r"#EXTINF:\s*([0-9.]+)", txt)]
        segs = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")]
        if not segs or not durs or durs[0] <= 0:
            return None
        b3, dt = _read_timed(urljoin(base, segs[0]), SEG_CAP, 12, referer)
        if len(b3) < MIN_SEG:
            return None
        return round(durs[0] / dt, 2)
    except Exception:
        return None


def speed_probe(item):
    ref = "https://iptv.hacks.tools/" if item["src"] == "hacks" else None
    item["_mg"] = measure_margin(item["url"], ref)
    return item


def probe(item):
    url = item["url"]
    ref = "https://iptv.hacks.tools/" if item["src"] == "hacks" else None
    t0 = time.time()
    ok, why = deep_ok(url, ref)
    if not ok and why == "net":                        # 网络抖动重试一次，降低误杀
        time.sleep(0.6)
        ok, why = deep_ok(url, ref)
    item["_st"] = "ok" if ok else "bad"
    item["_info"] = round(time.time() - t0, 2) if ok else why
    return item


_CCTV_URL = re.compile(r"(?i)(?:^|[^a-z0-9])cctv[-_ ]?0?(\d{1,2})(?![0-9])")


def url_name_conflict(nm, url):
    """URL 里自带明确的频道标识却与台名矛盾 -> 判为错配（源里常见的张冠李戴）。"""
    u = url.lower()
    m = _CCTV_URL.search(u)
    if m:
        num = int(m.group(1))
        mm = re.match(r"(?i)^CCTV[- ]?0?(\d{1,2})", nm)
        if mm and 1 <= num <= 17 and int(mm.group(1)) != num:
            return True
    if re.search(r"rthk", u) and not re.search(r"RTHK|香港电台|港台", nm, re.I):
        return True
    if re.search(r"(?:^|[^a-z])(?:tvb|jade|pearl)", u) and not re.search(r"TVB|翡翠|明珠|无线", nm, re.I):
        return True
    return False


def load_kds(channels):
    """超级iTV 原始源表（json）转成统一条目。"""
    data = json.load(open(os.path.join(BASE, "kds_raw.json"), encoding="utf-8"))
    before = len(channels)
    for it in data["items"]:
        prov = (it.get("prov") or "").strip()
        g = prov + "频道" if prov in PROV else ""
        channels.append({"src": "kds", "group": g, "name": (it["name"] or "").strip(), "url": it["url"]})
    return len(channels) - before


def main():
    channels = []
    for tag, urls in CANDS:
        got = False
        for u in urls:
            try:
                if tag == "kds":
                    n = load_kds(channels)
                else:
                    if u.startswith("LOCAL:"):
                        text = open(os.path.join(BASE, u[6:]), encoding="utf-8").read()
                    else:
                        text = http_get(u, referer="https://iptv.hacks.tools/" if tag == "hacks" else None)
                    before = len(channels)
                    parse_m3u(tag, text, channels)
                    n = len(channels) - before
                print(f"[fetch] {tag} ok {n} 条")
                got = True
                break
            except Exception as e:
                print(f"[fetch] {tag} fail {str(e)[:60]}")
        if not got:
            print(f"[fetch] {tag} 全部失败")

    if len(channels) < 800:
        print("[fetch] 总数过少，重试一轮")
        channels = []
        for tag, urls in CANDS:
            for u in urls:
                try:
                    if tag == "kds":
                        load_kds(channels)
                    else:
                        text = open(os.path.join(BASE, u[6:]), encoding="utf-8").read() if u.startswith("LOCAL:") else http_get(u)
                        parse_m3u(tag, text, channels)
                    break
                except Exception:
                    pass
        if len(channels) < 800:
            print("抓取失败，终止")
            sys.exit(1)

    # 同一 URL 只探测一次（多个源大量重复），并给总量兜底
    seen_url, uniq = set(), []
    for ch in channels:
        u = ch["url"]
        if not u.startswith("http") or u in seen_url:
            continue
        seen_url.add(u)
        uniq.append(ch)
    channels = uniq[:40000]
    print(f"[dedupe] 去重后 {len(channels)} 条待探测")

    # 自采源信任名单：这些线路已由采集器在本机验证过，境外 runner 探活会误杀（腾讯云鉴权按 IP/区域）
    TRUST = set()
    for tf in ("official_jstv.m3u", "official_live.m3u", "official_domain.m3u", "home_ok.m3u"):
        try:
            for ln in open(os.path.join(BASE, tf), encoding="utf-8"):
                ln = ln.strip()
                if ln.startswith("http"):
                    TRUST.add(ln)
        except Exception:
            pass
    print(f"[trust] 免探活线路 {len(TRUST)} 条")

    if os.environ.get("MYTV_DRY"):
        print("[probe] DRY 模式：跳过探测，全部视为可用")
        for x in channels:
            x["_st"], x["_info"], x["_mg"] = "ok", 0.0, None
        ok = channels
    else:
        print(f"[fetch] 共 {len(channels)} 条，开始探测")
        trusted = [x for x in channels if x["url"] in TRUST]
        rest = [x for x in channels if x["url"] not in TRUST]
        with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
            res = list(ex.map(probe, rest))
        for x in trusted:
            x["_st"], x["_info"], x["_mg"] = "ok", 0.0, 99.0
        ok = [x for x in trusted + res if x["_st"] == "ok"]
        print(f"[probe] 可用 {len(ok)}/{len(trusted) + len(res)}（含信任 {len(trusted)}）")
        reasons = collections.Counter(str(x.get("_info")) for x in res if x["_st"] != "ok")
        print("[probe] 剔除原因", reasons.most_common(8))
        # 测速：算「分片时长 / 实际下载耗时」的带宽余量，<1 的一放就卡
        todo = [x for x in ok if x["url"] not in TRUST]
        if todo and not os.environ.get("MYTV_NOSPEED"):
            print(f"[speed] 开始测速 {len(todo)} 条")
            with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
                list(ex.map(speed_probe, todo))
            mgs = [x["_mg"] for x in todo if isinstance(x.get("_mg"), (int, float))]
            slow = [m for m in mgs if m < 1.0]
            print(f"[speed] 测出码率余量 {len(mgs)} 条，可跟上的 {len(mgs) - len(slow)} 条，"
                  f"带宽不足(<1.0x) {len(slow)} 条")
    if not ok:
        sys.exit(1)

    # 规则表
    M = json.load(open(os.path.join(BASE, "city_prov.json"), encoding="utf-8"))
    LM = json.load(open(os.path.join(BASE, "local_map.json"), encoding="utf-8"))
    global PYMAP
    if lazy_pinyin:
        for cn in list(M.keys()) + PROV:
            PYMAP.setdefault("".join(lazy_pinyin(cn)).lower(), cn)
        for cn in LM.keys():
            PYMAP.setdefault("".join(lazy_pinyin(cn)).lower(), cn)
        print(f"[i18n] 拼音表 {len(PYMAP)} 条")
    else:
        print("[i18n] 未安装 pypinyin，跳过拼音台名还原")
    LM["新闻综合"] = "河南频道"
    LM["普陀新闻综合"] = "浙江频道"
    LM["清河新闻综合"] = "河北频道"
    M["山歌"] = "广西频道"
    M["数码时代"] = "浙江频道"

    names = {norm_name(x["name"]) for x in ok}
    used = {}
    for k in sorted(M, key=len, reverse=True):
        if len(k) < 2:
            continue
        if any(n.startswith(k) for n in names) or (len(k) >= 3 and any(k in n for n in names)):
            used[k] = M[k]
    used.update(LM)
    used.update({"呼市": "内蒙古频道", "乌市": "新疆频道", "兵团": "新疆频道",
                    "第一财经": "上海频道", "七彩戏剧": "上海频道", "法治天地": "上海频道",
                    "金色学堂": "上海频道", "乐游": "上海频道", "哈哈炫动": "上海频道",
                    "炫舞未来": "上海频道", "潮妈辣婆": "上海频道", "游戏风云": "上海频道",
                    "茶友频道": "上海频道", "怡伴健康": "上海频道", "武搏世界": "体育频道"})
    K = sorted(used, key=len, reverse=True)
    K2 = sorted([k for k in M if len(k) >= 2], key=len, reverse=True)

    def clean(g):
        return re.sub(r"^[^0-9A-Za-z\u4e00-\u9fa5]+", "", g or "").strip()

    SHORT_PROV = {"内": "内蒙古", "蒙": "内蒙古", "京": "北京", "沪": "上海", "津": "天津",
                  "渝": "重庆", "冀": "河北", "晋": "山西", "辽": "辽宁", "吉": "吉林",
                  "黑": "黑龙江", "苏": "江苏", "浙": "浙江", "皖": "安徽", "闽": "福建",
                  "赣": "江西", "鲁": "山东", "豫": "河南", "鄂": "湖北", "湘": "湖南",
                  "粤": "广东", "桂": "广西", "琼": "海南", "川": "四川", "蜀": "四川",
                  "黔": "贵州", "滇": "云南", "藏": "西藏", "陕": "陕西", "秦": "陕西",
                  "甘": "甘肃", "陇": "甘肃", "青": "青海", "宁": "宁夏", "新": "新疆",
                  "疆": "新疆"}

    def fix_group(g):
        """把'内''蒙'这类省份简称分组补全成标准省份分组。"""
        if not g:
            return g
        base = g.replace("频道", "").replace("台", "").strip()
        # 外部源（akira 等）用的地区/题材分组名，折回本项目的标准分组
        EXT_G = {
            "香港": "港澳台频道", "澳门": "港澳台频道", "台湾": "港澳台频道",
            "港澳": "港澳台频道", "港台": "港澳台频道", "港澳台": "港澳台频道",
            "国际": "国际频道", "海外": "国际频道", "亚洲": "国际频道",
            "新加坡": "国际频道", "马来西亚": "国际频道", "日本": "国际频道",
            "韩国": "国际频道", "泰国": "国际频道", "越南": "国际频道",
            "印度": "国际频道", "印尼": "国际频道", "菲律宾": "国际频道",
            "欧洲": "国际频道", "美国": "国际频道", "英国": "国际频道",
            "法国": "国际频道", "德国": "国际频道", "俄罗斯": "国际频道",
            "文旅": "纪录频道", "旅游": "纪录频道", "风景": "纪录频道", "风光": "纪录频道",
            "影视": "电影频道", "电影": "电影频道",
            "体育": "体育频道", "卫视": "卫视频道", "少儿": "少儿频道", "音乐": "音乐频道",
            "宠物": "其他频道", "娱乐综艺": "其他频道", "综艺": "其他频道",
            "生活": "其他频道", "轮播": "其他频道", "其他": "其他频道",
        }
        if base in EXT_G:
            return EXT_G[base]
        if base in SHORT_PROV:
            return SHORT_PROV[base] + "频道"
        if base in ("地方", "其他地方", "其他", "其他地区"):
            return "其他频道"
        if base in ("央视付费", "央视收费", "央视精品", "付费"):
            return "央视频道"
        return g

    def decide(g0, n0):
        n = ALIAS.get(n0, n0)
        g = fix_group(clean(g0))
        if g == "港·澳·台":
            g = "港澳台频道"
        if g in ("影视频道", "经典剧场", "解说频道"):
            g = "电影频道"
        if g in ("动画频道", "卡通频道", "儿童频道", "动漫频道"):
            g = "少儿频道"
        if g == "备用频道":
            g = "其他频道"
        if g in ("体育频道", "咪咕赛事"):
            g = "体育频道"
        if re.search(r"4K|8K|超高清|UHD", n, re.I):
            return "4K/8K超高清", n
        if re.search(r"少儿|卡通|动画|动漫", n):
            return "少儿频道", n
        if "香港卫视" in n or "人间卫视" in n:
            return "港澳台频道", n
        if re.search(r"TVB|翡翠|明珠台|凤凰|星空|香港|澳门|台湾|中天|东森|三立|台视|华视|中视|民视|公视|八大|龙华|龙祥|靖洋|华艺|开电视|NOW|天映|Viutv|J2|无线|纬来|靖天|TVBS", n, re.I):
            return "港澳台频道", n
        if n == "五华台":
            return "广东频道", n
        if n == "之江纪录":
            return "浙江频道", n
        if "金鹰纪实" in n:
            return "纪录频道", n
        if "兵团" in n:
            return "新疆频道", n
        if "卫视" in n:
            return "卫视频道", n
        if re.match(r"^CETV", n, re.I) or re.search(r"中学生|新影|教育|教科", n):
            return "教育频道", n
        if re.match(r"^CGTN", n, re.I):
            return "国际频道", n
        if re.search(r"CCTV(女性时尚|怀旧剧场|文化精品|第一剧场|台球|赛事|风云剧场)", n, re.I) or n in ("兵器科技", "高清综合"):
            return "央视频道", n
        if re.search(r"CCTV|央视", n, re.I):
            return "央视频道", n
        if n in SHORT_HENAN:
            return ("上海频道" if "上海" in g else "河南频道"), n
        if n.startswith("内蒙"):
            return "内蒙古频道", n
        IHOT = {"院线": "电影频道", "谍战": "电影频道", "经典": "电影频道", "怀旧": "电影频道",
                "科幻": "电影频道", "喜剧": "电影频道", "悬疑": "电影频道", "都市": "电影频道",
                "青春": "电影频道", "浪漫": "电影频道", "奇谈": "电影频道", "玩具": "少儿频道",
                "幼教": "教育频道", "科学": "纪录频道", "历史": "纪录频道", "旅行": "纪录频道",
                "体育": "体育频道", "赛车": "体育频道"}
        core = n[1:] if n.startswith("爱") and n[1:] in IHOT else n
        if core in IHOT:  # iHOT 爱系列轮播台
            return IHOT[core], n
        if "春晚" in n:
            return "春晚频道", n
        if re.search(r"纪录|纪实|求索|探索|国家地理|地理|动物世界|动物星球|人与自然|航拍|发现", n, re.I):
            return "纪录频道", n
        if re.search(r"体育|赛事|足球|篮球|网球|台球|电竞|健身|垂钓|武术|乒乓|羽毛球|赛车|棋", n, re.I):
            return "体育频道", n
        if re.search(r"美国之音|VOA|CNN|BBC|HBO|Discovery|Fox|NHK|KBS|新加坡|朝鲜中央|半岛|泰国|俄罗斯|BRICS|澳州|欧洲", n, re.I):
            return "国际频道", n        # 影视点播/剧集库里的一堆片名，统一进电影频道
        if g.replace("频道", "") in ("电影", "影视", "电视剧", "剧场", "影院", "剧集", "热播", "追剧"):
            return "电影频道", n
        if g.replace("频道", "") in ("音乐", "歌曲", "广播"):
            return "音乐频道", n
        if re.search(r"音乐|歌曲|金曲|DJ|广播|之声", n, re.I):
            return "音乐频道", n
        if re.search(r"电影|影院|影视|剧场|剧集|连续剧|电视剧", n):
            return "电影频道", n
        if re.match(r"^QTV[- ]?\d", n, re.I):  # 青岛电视台 QTV-1/2/5
            return "山东频道", n
        if len(n) >= 2 and ASCII_RE.match(n):  # 拼音/英文都还原不了的外台
            return "国际频道", n
        if n == "数码时代":
            return "浙江频道", n
        if n == "山歌":
            return "广西频道", n
        hit = used.get(n)
        if not hit:
            for k in K2:  # 全量市县表兜底（赤峰综合新闻 / 梁山 之类）
                if n.startswith(k):
                    hit = M[k]
                    break
        if not hit:
            for p in PROV:
                if n.startswith(p):
                    hit = p + "频道"
                    break
        if not hit:
            for k in K:
                if n.startswith(k):
                    hit = used[k]
                    break
        if not hit:
            for k in K:
                if len(k) >= 3 and k in n:
                    hit = used[k]
                    break
        if not hit:
            for p in PROV:
                if p in n:
                    hit = p + "频道"
        if hit:
            return fix_group(hit), n
        if g in ("地方频道", "小地方"):
            return "其他频道", n
        return fix_group(g), n

    def pad(nm):
        nm = re.sub(r"(?i)(\d+)\s*k", lambda m: m.group(1) + "K", nm)
        mplus = re.match(r"^CCTV\s*[+＋]\s*(\d{1,2})\s*(.*)$", nm, re.I)
        if mplus:
            return "CCTV-" + mplus.group(1).zfill(2) + "+"
        m = re.match(r"^CCTV[- ]?(\d{1,2})(.*)$", nm, re.I)
        if m:
            return "CCTV-" + m.group(1).zfill(2) + (m.group(2) or "")
        return nm

    def sort_time(x):
        return float(x["_info"]) if isinstance(x["_info"], (int, float)) else 99.0

    # key=txiptv 的 IP 池线（标称 8.8M 实测只有几百 K，家用宽带必卡）即使探活通过也强制沉底
    TXIPTV_RE = re.compile(r"[?&]key=txiptv", re.I)

    def sort_key(x):
        """每台内按带宽余量从大到小排：官方/快线在前，跟不上的慢线沉到末尾。"""
        mg = x.get("_mg")
        if not isinstance(mg, (int, float)):
            mg = 3.0
        if TXIPTV_RE.search(x["url"]):
            mg = min(mg, 0.05)
        return (-min(mg, 50.0), sort_time(x))

    grouped = collections.defaultdict(list)
    AD_NAME = re.compile(r"(休闲推荐|热门推荐|广告|推广|宣传|扫码|红包|测试台|试看|购物推荐)", re.I)
    AD_URL = re.compile(r"(ad\.m3u8|id=ad|tvad|kdsvod|/advert|/guanggao)", re.I)
    for x in ok:
        if "example.com" in x["url"] or "更新时间" in x["name"] or "支持作者" in x["name"] or "更新时间" in (x["group"] or ""):
            continue
        if re.match(r"^\d{4}-\d{2}-\d{2}", x["name"]):
            continue
        if AD_NAME.search(x["name"] or "") or AD_URL.search(x["url"]):
            print(f"[skip-ad] {x['name']} {x['url'][:60]}")
            continue
        nm0 = norm_name(x["name"])
        g, nm = decide(x["group"], nm0)
        nm = canon_cctv(pad(nm))
        nm = QUAL_RE.sub("", re.sub(r"\s+", " ", nm)).strip()
        nm = nm.strip()
        nm = ALIAS.get(nm, nm)
        if g == "港澳台频道" and len(nm) >= 4 and nm.endswith("台"):
            nm = nm[:-1]  # 「东森电影台 / 东森电影」这类同台异名合并
        if url_name_conflict(nm, x["url"]):
            print(f"[skip-mislabel] {x['name']} -> {x['url'][:70]}")
            continue
        if not nm:
            continue
        if g not in KNOWN_GROUPS:  # 新源里的英文/杂分组统一收到「其他频道」
            g = "其他频道"
        x["_g"], x["_n"] = g, nm
        grouped[(g, nm)].append(x)

    GROUP_ORDER = ["央视频道", "4K/8K超高清", "教育频道", "卫视频道", "港澳台频道",
                   "电影频道", "纪录频道", "体育频道", "少儿频道", "国际频道", "音乐频道",
                   "游戏频道", "春晚频道"] + [p + "频道" for p in PROV] + ["其他频道"]
    RANK = {g: i for i, g in enumerate(GROUP_ORDER)}

    def gkey(kv):
        return (RANK.get(kv[0][0], 900), kv[0][1])

    lines = []
    slow_out = 0
    for (g, nm), lst in sorted(grouped.items(), key=gkey):
        lst.sort(key=sort_key)
        seen, keep = set(), []
        for x in lst:
            if x["url"] in seen:
                continue
            seen.add(x["url"])
            keep.append(x)
        for x in keep:
            mg = x.get("_mg")
            if isinstance(mg, (int, float)) and mg < 1.0:
                slow_out += 1
            lines.append(f'#EXTINF:-1 group-title="{g}",{nm}')
            lines.append(x["url"])
    print(f"[speed] 成品里带宽不足(<1.0x)的线路 {slow_out} 条（已沉到各台末尾）")

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n" + "\n".join(lines) + "\n")
    print(f"[out] 频道 {len(grouped)} 台 / 线路 {len(lines)//2} 条 / {round(os.path.getsize(OUT_FILE)/1024,1)}KB")


if __name__ == "__main__":
    main()

