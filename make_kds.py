#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从电视备份（adb backup 解包目录）生成 kds_raw.json（超级iTV 源库）。

用法：
  python make_kds.py <backup_dir> [out_json]
backup_dir 结构：apps/com.cjitv.tvhd/db/kdshd.db 与 apps/com.cjitv.tvhd/f/source_list0.txt
"""
import json, os, re, sqlite3, sys, collections

AD_CH = re.compile(r"(推荐|广告|推广|扫码|红包|试看|购物|商城|福利|活动|公告|下载|客服)")
AD_URL = re.compile(r"(tvad|ad\.m3u8|/advert|/guanggao|kdsvod)", re.I)


def build(backup_dir):
    db = os.path.join(backup_dir, "apps", "com.cjitv.tvhd", "db", "kdshd.db")
    sl = os.path.join(backup_dir, "apps", "com.cjitv.tvhd", "f", "source_list0.txt")
    c = sqlite3.connect(db)
    meta = {}
    for chid, name, ename, prov, types, work in c.execute(
            "select chid,name,ename,prov,types,work from channel_list_table"):
        meta[str(ename).strip().lower()] = (str(name).strip(), str(prov or "").strip(),
                                            str(types or ""), str(work or ""))
    src = {}
    if os.path.exists(sl):
        for it in json.load(open(sl, encoding="utf-8-sig")):
            ename = str(it.get("ename", "")).strip().lower()
            url = str(it.get("url", "")).strip()
            fmt = str(it.get("format", "")).strip().lower()
            if not ename or not url.startswith("http"):
                continue
            if fmt not in ("m3u8", "flv", "ts"):
                continue
            src.setdefault(ename, []).append((url, fmt, int(it.get("score") or 0)))
    else:
        for ename, url, fmt, psize, score, work in c.execute(
                "select ename,url,format,psize,score,work from source_list_table"):
            ename = str(ename).strip().lower()
            if not str(url).startswith("http") or str(fmt).lower() not in ("m3u8", "flv", "ts"):
                continue
            src.setdefault(ename, []).append((url, str(fmt).lower(), int(score or 0)))

    items, seen, chans = [], set(), 0
    for ename, lst in src.items():
        if ename not in meta:
            continue
        name, prov, types, work = meta[ename]
        if not name or AD_CH.search(name) or AD_URL.search(work or ""):
            continue          # 广告/购物台直接剔除
        chans += 1
        for url, fmt, score in sorted(lst, key=lambda x: -x[2]):
            if url in seen or AD_URL.search(url):
                continue
            seen.add(url)
            items.append({"name": name, "prov": prov, "url": url, "fmt": fmt})
    return {"channels": chans, "items": items}


if __name__ == "__main__":
    d = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "kds_raw.json")
    data = build(d)
    json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    prov = collections.Counter(x["prov"] for x in data["items"])
    print(f"频道 {data['channels']} / 线路 {len(data['items'])} -> {out} ({os.path.getsize(out)//1024}KB)")
    for p, n in prov.most_common(8):
        print(f"  {p or '(空)'}: {n}")
