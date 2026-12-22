# -*- coding: utf-8 -*-
"""把官方短效线路原位刷新进 output/mytv.m3u（不重跑全量构建，由 refresh-live.yml 每小时调用）。
读 official_live.m3u（新抓到的签名地址）：
- 成品里已有同域名线路 -> 原位替换地址
- 成品里该台没有这个源站 -> 插到该台线路块的最前面（官方线优先于其它源）
"""
import os, re

BASE = os.path.dirname(os.path.abspath(__file__))
SRCS = [os.path.join(BASE, "official_live.m3u")]
OUT = os.path.join(BASE, "output", "mytv.m3u")


def read_srcs():
    """name -> [新地址, ...]"""
    m = {}
    for fp in SRCS:
        if not os.path.exists(fp):
            continue
        cur = None
        for ln in open(fp, encoding="utf-8"):
            ln = ln.strip()
            if ln.startswith("#EXTINF"):
                m2 = re.search(r'tvg-name="([^"]+)"', ln)
                cur = m2.group(1) if m2 else None
            elif ln.startswith("http") and cur:
                m.setdefault(cur, [])
                if ln not in m[cur]:
                    m[cur].append(ln)
                cur = None
    return m


def host_of(u):
    return re.sub(r"^https?://([^/]+).*", r"\1", u)


def main():
    live = read_srcs()
    if not live:
        print("[patch] 无新地址，退出")
        return
    if not os.path.exists(OUT):
        print("[patch] 成品不存在，退出")
        return
    lines = open(OUT, encoding="utf-8").read().splitlines()

    # 切成块：[(extinf_line_index, name, [url_index...])]
    blocks = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("#EXTINF"):
            m = re.search(r'tvg-name="([^"]+)"', lines[i])
            name = m.group(1) if m else lines[i].rsplit(",", 1)[-1].strip()
            urls = []
            j = i + 1
            while j < len(lines) and lines[j].startswith("http"):
                urls.append(j)
                j += 1
            blocks.append((i, name, urls))
            i = j
        else:
            i += 1

    changed = 0
    appended = 0
    inserts = []  # (位置, 行)
    for _, name, urls in blocks:
        if name not in live:
            continue
        for new_u in live[name]:
            h_new = host_of(new_u)
            same = [k for k in urls if host_of(lines[k]) == h_new]
            if same:
                if lines[same[0]] != new_u:
                    lines[same[0]] = new_u
                    changed += 1
            elif urls:
                # 插到线路块最前面（按位置倒序插入不会互相影响），让官方直采线排第一
                inserts.append((urls[0], new_u))
                appended += 1
    for pos, u in sorted(inserts, reverse=True):
        lines.insert(pos, u)

    if changed or appended:
        open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("[patch] 替换 %d 条 / 追加 %d 条官方线路" % (changed, appended))


if __name__ == "__main__":
    main()
