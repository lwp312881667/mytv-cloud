# -*- coding: utf-8 -*-
"""浏览器嗅探型官方直播源采集器：打开各台官网直播页，真实播放，拦截 m3u8。
适用于"服务端签发短时签名（wsTime/txTime）+ 需点击播放"的台，云端每次构建刷新。
输出 official_live.m3u。
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_F = os.path.join(HERE, "official_live.m3u")

# (页面URL, 频道名, 分组, 流地址关键词)
PAGES = [
    ("https://live.kankanews.com/", "东方卫视", "卫视频道", r"kksmg|kankan"),
    ("https://static.hntv.tv/kds/#/", "河南卫视", "卫视频道", r"hndt"),
    ("https://www.brtn.cn/live", "北京卫视", "卫视频道", r"brtn|btime|bj|live"),
    ("https://www.cztv.com/live", "浙江卫视", "卫视频道", r"cztv|zj|live"),
    ("https://www.gdtv.cn/tvChannel", "广东卫视", "卫视频道", r"gdtv|gds|live"),
]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def grab(ctx, url, kw):
    found = []
    pg = ctx.new_page()
    pg.on("request", lambda r: found.append(r.url) if ".m3u8" in r.url else None)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=45000)
    except Exception:
        pass
    pg.wait_for_timeout(9000)
    # 尝试点播放/切换频道
    for sel in ["video", ".play-btn", ".player", "[class*=play]"]:
        try:
            pg.click(sel, force=True, timeout=1500)
            break
        except Exception:
            pass
    try:
        pg.evaluate("document.querySelectorAll('video').forEach(v=>{v.muted=true;v.play().catch(()=>{})})")
    except Exception:
        pass
    for _ in range(4):
        pg.wait_for_timeout(4000)
        if found:
            break
    pg.close()
    uniq = list(dict.fromkeys(found))
    hit = [u for u in uniq if re.search(kw, u, re.I) and "wsBindIP" not in u]
    if not hit:
        hit = [u for u in uniq if "wsBindIP" not in u]
    return hit[0] if hit else None


def main():
    res = []
    with sync_playwright() as p:
        b = None
        for kw in ({"channel": "msedge"}, {}):
            try:
                b = p.chromium.launch(headless=True, args=[
                    "--mute-audio", "--autoplay-policy=no-user-gesture-required", "--no-sandbox"], **kw)
                break
            except Exception:
                continue
        if b is None:
            print("[out] 无可用浏览器")
            return
        ctx = b.new_context(user_agent=UA, viewport={"width": 1366, "height": 800})
        for url, name, grp, kw in PAGES:
            try:
                u = grab(ctx, url, kw)
            except Exception as e:
                print("[%s] 异常 %s" % (name, str(e)[:60]), flush=True)
                u = None
            if u:
                res.append((name, grp, u))
                print("[%s] ✓ %s" % (name, u[:110]), flush=True)
            else:
                print("[%s] ✗ 未抓到" % name, flush=True)
        b.close()

    if not res:
        print("[out] 全部失败，保留旧文件")
        return
    lines = ["#EXTM3U"]
    for name, grp, u in res:
        lines.append('#EXTINF:-1 tvg-name="%s" group-title="%s",%s' % (name, grp, name))
        lines.append(u)
    open(OUT_F, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("[out] 浏览器直采 %d 台" % len(res))


if __name__ == "__main__":
    main()
