# -*- coding: utf-8 -*-
"""把官方短效线路原位刷新进 output/mytv.m3u（不重跑全量构建）。
读 official_live.m3u（新抓到的签名地址），替换成品里同域名的旧地址。
"""
import os, re, sys

BASE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(BASE, "official_live.m3u")
OUT = os.path.join(BASE, "output", "mytv.m3u")


def read_live():
    m = {}
    if not os.path.exists(LIVE):
        return m
    cur = None
    for ln in open(LIVE, encoding="utf-8"):
        ln = ln.strip()
        if ln.startswith("#EXTINF"):
            m2 = re.search(r'tvg-name="([^"]+)"', ln)
            cur = m2.group(1) if m2 else None
        elif ln.startswith("http") and cur:
            m[cur] = ln
            cur = None
    return m


def main():
    live = read_live()
    if not live:
        print("[patch] 无新地址，退出")
        return
    if not os.path.exists(OUT):
        print("[patch] 成品不存在，退出")
        return
    lines = open(OUT, encoding="utf-8").read().splitlines()
    changed = 0
    for i, ln in enumerate(lines):
        if not ln.startswith("http"):
            continue
        # 找到上一条 EXTINF 的频道名
        name = None
        for j in range(i - 1, max(-1, i - 4), -1):
            if lines[j].startswith("#EXTINF"):
                m3 = re.search(r'tvg-name="([^"]+)"', lines[j])
                if not m3:
                    m3 = re.search(r",([^,]+)$", lines[j])
                name = m3.group(1) if m3 else None
                break
        if name in live and ln != live[name]:
            # 仅替换"同频道同源站"的旧地址，避免动别的线路
            d_old = re.sub(r"^https?://([^/]+).*", r"\1", ln)
            d_new = re.sub(r"^https?://([^/]+).*", r"\1", live[name])
            key_old = d_old.split(".")[0][-6:]
            key_new = d_new.split(".")[0][-6:]
            if key_old == key_new or d_old.split(".")[-2:] == d_new.split(".")[-2:]:
                lines[i] = live[name]
                changed += 1
    if changed:
        open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("[patch] 已刷新 %d 条官方线路" % changed)


if __name__ == "__main__":
    main()
