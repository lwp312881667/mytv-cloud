"""官方域名直连层：从公开聚合源里抽取「电视台自家 CDN 域名」的线路，作为官方直采层并入构建。"""
import re, os, ssl, urllib.request, concurrent.futures as cf

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "official_domain.m3u")
BASE_M3U = os.path.join(BASE, "official_domain_base.m3u")

SRC = [
    "https://cdn.jsdelivr.net/gh/Guovin/iptv-api@gd/output/result.m3u",
    "https://raw.githubusercontent.com/Guovin/iptv-api/gd/output/result.m3u",
    "https://cdn.jsdelivr.net/gh/Guovin/iptv-api@gd/output/ipv6/result.m3u",
    "https://raw.githubusercontent.com/Guovin/iptv-api/gd/output/ipv6/result.m3u",
    "https://cdn.jsdelivr.net/gh/CCSH/IPTV@main/live.m3u",
    "https://raw.githubusercontent.com/CCSH/IPTV/main/live.m3u",
    "https://live.fanmingming.cn/tv/m3u/itv.m3u",
    "https://cdn.jsdelivr.net/gh/fanmingming/live@main/tv/m3u/itv.m3u",
]

# 电视台自有 CDN 域名白名单（省级台 / 城市台官方直播域名）
DOM = ("cztv.com", "hebtv.com", "liangtv.cn", "jstv.com", "hndt.com", "kksmg.com", "brtn.cn",
       "gdtv.cn", "gztv.com", "gxtv.cn", "yntv.cn", "sctv.com", "ahtv.cn", "sdtv.cn", "hbtv.com",
       "hljtv.com", "lntv.cn", "jlntv.cn", "sxrtv.com", "gstv.com.cn", "qhtv.com", "xjtv.com",
       "xztv.cn", "gztv.cn", "hunantv.com", "btime.com", "idclive", "pull.hebtv.com")

# 广播/音频流不是电视直播，直接排除
BAD = ("cnr.cn", "radio.", "/radio/", "audio.")

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0 (Linux; Android 9) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"


def http_get(u, t=25):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=t, context=ctx)
    return r.read().decode("utf-8", "ignore")


def parse(txt):
    out, cur = [], None
    for line in txt.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF"):
            m = re.search(r'tvg-name="([^"]*)"', line)
            cur = m.group(1).strip() if m else line.rsplit(",", 1)[-1].strip()
        elif line.startswith("http") and cur:
            out.append((cur, line))
            cur = None
    return out


def host_of(u):
    return re.sub(r"^https?://([^/:]+).*", r"\1", u)


def official(u):
    h = host_of(u)
    if any(k in u for k in BAD):
        return False
    return any(k in h for k in DOM)


def probe(item):
    nm, u = item
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=10, context=ctx)
        body = r.read(400).decode("utf-8", "ignore")
        return (nm, u, "ok" if ("#EXT" in body) else "bad")
    except urllib.error.HTTPError as e:
        return (nm, u, "drop" if e.code in (403, 404, 410, 500) else "net")
    except Exception:
        return (nm, u, "net")


def main():
    cand = {}
    # 1) 已本地验证过的基线（保证源站抽不到时仍可用）
    if os.path.exists(BASE_M3U):
        for nm, u in parse(open(BASE_M3U, encoding="utf-8").read()):
            cand.setdefault(u, nm)
    # 2) 每次构建从公开源刷新抽取
    for s in SRC:
        try:
            for nm, u in parse(http_get(s)):
                if official(u):
                    cand.setdefault(u, nm)
        except Exception as e:
            print(f"[src] {s} -> {str(e)[:60]}")
    print(f"[cand] 官方域名候选 {len(cand)} 条")

    items = [(nm, u) for u, nm in cand.items()]
    with cf.ThreadPoolExecutor(max_workers=24) as ex:
        res = list(ex.map(probe, items))

    net = sum(1 for _, _, st in res if st == "net")
    keep = [(n, u) for n, u, st in res if st == "ok"]
    # 云端整段网络不通时的宽松兜底：网络异常视为可用，明确 403/404 的丢弃
    if len(keep) == 0 and net > 0:
        keep = [(n, u) for n, u, st in res if st != "drop"]
        print("[loose] 全网络异常，改宽松模式")
    print(f"[probe] 可用 {len(keep)}/{len(res)}（网络异常 {net}）")

    lines = ["#EXTM3U"]
    seen = set()
    for nm, u in keep:
        if u in seen:
            continue
        seen.add(u)
        lines.append(f'#EXTINF:-1 tvg-name="{nm}" group-title="官方直连",{nm}')
        lines.append(u)
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"[out] {len(seen)} 条 -> {OUT}")


if __name__ == "__main__":
    main()
