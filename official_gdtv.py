"""广东广播电视台（gdtv.cn）官方直播抓取：页面自带的签名接口一次返回全部频道 playUrl。"""
import json, re, os, sys, urllib.request, ssl

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "official_gdtv.m3u")
PAGE = "https://www.gdtv.cn/tvChannelDetail/43"
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"


def check(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=10, context=ctx)
        return "#EXT" in r.read(400).decode("utf-8", "ignore")
    except Exception:
        return False


def grab():
    from playwright.sync_api import sync_playwright
    payload = []
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="msedge", headless=True, args=["--mute-audio"])
        except Exception:
            b = p.chromium.launch(headless=True, args=["--mute-audio"])
        pg = b.new_context(user_agent=UA).new_page()

        def on_resp(r):
            if "tv/v2/tvChannel?category=0" in r.url:
                try:
                    payload.append(r.text())
                except Exception:
                    pass
        pg.on("response", on_resp)
        try:
            pg.goto(PAGE, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print("[goto]", str(e)[:80])
        for _ in range(6):
            pg.wait_for_timeout(3000)
            if payload:
                break
        b.close()
    return payload[-1] if payload else None


def main():
    raw = grab()
    if not raw:
        print("[gdtv] 未捕获频道接口")
        if os.path.exists(OUT):
            print("[gdtv] 保留旧文件")
        return
    data = json.loads(raw)
    rows = []
    for ch in data:
        pu = ch.get("playUrl") or "{}"
        try:
            pu = json.loads(pu) if isinstance(pu, str) else pu
        except Exception:
            continue
        for k in ("hd", "sd", "fhd"):
            u = pu.get(k)
            if not u:
                continue
            if check(u):
                rows.append((ch["name"], u))
                break
        else:
            # 全部校验失败时，若存在地址仍保留 hd（云端探测可能被 403 误杀）
            u = pu.get("hd")
            if u:
                rows.append((ch["name"], u))
    lines = ["#EXTM3U"]
    seen = set()
    for nm, u in rows:
        if u in seen:
            continue
        seen.add(u)
        lines.append(f'#EXTINF:-1 tvg-name="{nm}" group-title="广东频道",{nm}')
        lines.append(u)
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"[gdtv] {len(seen)} 台 -> {OUT}")
    for nm, _ in rows:
        print("  ", nm)


if __name__ == "__main__":
    main()
