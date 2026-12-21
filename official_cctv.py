# -*- coding: utf-8 -*-
"""央视官方直播源采集器：直连央视 CDN（与 tv.cctv.com 播放器同一链路）。
策略：先用上次成功的 CDN，失效再穷举 3 种路径前缀 x 6 个 CDN 域名。
输出 official_cctv.m3u，每频道保留全部可用线路（master 与 720p 子清单都收）。
"""
import json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MAP_F = os.path.join(HERE, "cctv_map.json")
OUT_F = os.path.join(HERE, "official_cctv.m3u")

CH = [
    ("1", "CCTV-1 综合", "央视频道"), ("2", "CCTV-2 财经", "央视频道"),
    ("3", "CCTV-3 综艺", "央视频道"), ("4", "CCTV-4 中文国际", "央视频道"),
    ("5", "CCTV-5 体育", "央视频道"), ("5p", "CCTV-5+ 体育赛事", "央视频道"),
    ("6", "CCTV-6 电影", "电影频道"), ("7", "CCTV-7 国防军事", "央视频道"),
    ("8", "CCTV-8 电视剧", "央视频道"), ("9", "CCTV-9 纪录", "纪录频道"),
    ("10", "CCTV-10 科教", "央视频道"), ("11", "CCTV-11 戏曲", "央视频道"),
    ("12", "CCTV-12 社会与法", "央视频道"), ("13", "CCTV-13 新闻", "央视频道"),
    ("14", "CCTV-14 少儿", "少儿频道"), ("15", "CCTV-15 音乐", "音乐频道"),
    ("16", "CCTV-16 奥林匹克", "央视频道"), ("17", "CCTV-17 农业农村", "央视频道"),
    ("4k", "CCTV-4K 超高清", "4K/8K超高清"), ("8k", "CCTV-8K 超高清", "4K/8K超高清"),
]
PRE = ["ldncctvwbcd", "ldocctvwbcd", "ldcctvwbcd"]
HOSTS = ["bd.a.bdydns.com", "ks.v.kcdnvip.com", "txy.liveplay.myqcloud.com",
         "ali.v.myalicdn.com", "cnc.v.wscdns.com", "hwy.cntv.myhwcdn.cn"]
# 真实主机名 = 路径前缀 + 上述后缀（无点分隔），如 ldncctvwbcd + bd.a.bdydns.com
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
BASE = "https://tv.cctv.com/live/"

# 主机前缀与路径前缀不一致的特例（嗅探得到）
SPEC = {
    "5p": "https://ldocctvwbcdtxy.liveplay.myqcloud.com/ldncctvwbcd/cdrmldcctv5p_1/index.m3u8?b=200-2100",
    "8k": "https://ldocctvwbcdtxy.liveplay.myqcloud.com/ldncctvwbcd/cdrmldcctv8k_1/index.m3u8?b=200-2100",
}


def get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": BASE})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def url_of(pre, host, n):
    return "https://%s%s/%s/cdrmldcctv%s_1/index.m3u8?b=200-2100" % (pre, host, pre, n)


def variants(u):
    """由 master 地址派生出子清单(720/576/480)地址"""
    out = [u]
    for br in ("td", "ud", "sd"):
        out.append(u + "&BR=" + br if "?" in u else u + "?BR=" + br)
    return out


def ok(u):
    """校验：能取到 m3u8，且（若是 master）子清单能取到、或（若是子清单）能取到分片"""
    try:
        t = get(u)
    except Exception:
        return False
    if "#EXT" not in t:
        return False
    if "#EXT-X-STREAM-INF" in t:
        child = re.search(r"^(?!#)(/\S+|\S+\.m3u8.*)$", t, re.M)
        if not child:
            return False
        cu = child.group(1)
        if cu.startswith("/"):
            cu = "https://" + u.split("://", 1)[1].split("/", 1)[0] + cu
        try:
            ct = get(cu)
        except Exception:
            return False
        return "#EXTINF" in ct
    seg = re.search(r"(https?://[^\s#]+\.ts[^\s#]*)", t)
    if seg:
        try:
            get(seg.group(1), timeout=8)
            return True
        except Exception:
            return False
    return "#EXTINF" in t


def ok_loose(u):
    try:
        return "#EXT" in get(u)
    except Exception:
        return False


def collect(n, cache):
    """收集该频道【全部】可用地址（多 CDN 备份），全部失效才返回空。"""
    good = []
    for pre in PRE:
        for host in HOSTS:
            u = url_of(pre, host, n)
            if u in good:
                continue
            if ok_loose(u):
                good.append(u)
    if not good and n in SPEC and ok_loose(SPEC[n]):
        good.append(SPEC[n])
    if not good:
        saved = cache.get(n, [])
        for u in saved:
            if ok(u):
                good.append(u)
                break
    return good


def main():
    cache = {}
    if os.path.exists(MAP_F):
        try:
            cache = json.load(open(MAP_F, encoding="utf-8"))
        except Exception:
            cache = {}
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else None

    result, lines, total = {}, ["#EXTM3U"], 0
    todo = [(n, name, grp) for n, name, grp in CH if not only or n in only]
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(collect, n, cache): (n, name, grp) for n, name, grp in todo}
        done = {}
        for f in cf.as_completed(futs):
            n, name, grp = futs[f]
            try:
                done[n] = f.result()
            except Exception:
                done[n] = []
            print("[cctv%s] %s 条" % (n, len(done[n])), flush=True)
    for n, name, grp in todo:
        urls = done.get(n, [])
        result[n] = urls
        if urls:
            total += len(urls)
            lines.append('#EXTINF:-1 tvg-name="%s" tvg-id="cctv%s" group-title="%s",%s' % (name, n, grp, name))
            lines.extend(urls)
            print("[cctv%s] %s 条 ✓" % (n, len(urls)), flush=True)
        else:
            print("[cctv%s] 0 条 ✗" % n, flush=True)
        time.sleep(0.2)

    if only:
        old = json.load(open(MAP_F, encoding="utf-8")) if os.path.exists(MAP_F) else {}
        old.update({k: v for k, v in result.items() if v})
        result = old
        # 重新生成完整文件
        lines, total = ["#EXTM3U"], 0
        for n, name, grp in CH:
            urls = result.get(n, [])
            if not urls:
                continue
            total += len(urls)
            lines.append('#EXTINF:-1 tvg-name="%s" tvg-id="cctv%s" group-title="%s",%s' % (name, n, grp, name))
            lines.extend(urls)

    open(OUT_F, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    json.dump({k: v for k, v in result.items() if v}, open(MAP_F, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("[out] 央视官方 %d 台 / %d 条" % (sum(1 for v in result.values() if v), total))


if __name__ == "__main__":
    main()
