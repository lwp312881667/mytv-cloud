# -*- coding: utf-8 -*-
"""江苏台（荔枝/我苏）官方直播源采集器。
原理：live.jstv.com 前端用腾讯云 CDN typeD 鉴权，txSecret = md5(key + 流名 + txTime)，
key 从前端 JS 混淆串还原。自带 key 即可签发长效地址（默认 30 天），每天构建刷新。
输出 official_jstv.m3u。
"""
import hashlib, os, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_F = os.path.join(HERE, "official_jstv.m3u")

KEY = "enxG6z6eEWFWKHeTFNQ8"
HOST = "https://litchi-play-encrypted-site.jstv.com/applive/%s.m3u8"
UA = "Mozilla/5.0 (Linux; Android 9) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
VALID_DAYS = 30

# (流名, 显示名, 分组)
CH = [
    ("jswspro", "江苏卫视", "卫视频道"),
    ("jscspro", "江苏城市", "江苏频道"),
    ("jsxwpro", "江苏公共新闻", "江苏频道"),
    ("jszypro", "江苏综艺", "江苏频道"),
    ("jsyspro", "江苏影视", "江苏频道"),
    ("jsxxpro", "江苏体育休闲", "江苏频道"),
    ("jsjypro", "江苏教育", "江苏频道"),
    ("jsgjpro", "江苏国际", "江苏频道"),
    ("ymktpro", "优漫卡通", "少儿频道"),
]


def sign(name, secs=VALID_DAYS * 86400):
    tt = format(int(time.time()) + secs, "x")
    sec = hashlib.md5((KEY + name + tt).encode()).hexdigest()
    return HOST % name + "?txSecret=%s&txTime=%s" % (sec, tt)


def ok(u):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": "https://live.jstv.com/"})
        t = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
        return "#EXT" in t
    except Exception:
        return False


def main():
    lines, total = ["#EXTM3U"], 0
    for name, title, grp in CH:
        u = sign(name)
        if not ok(u):
            print("[jstv] %s 失败" % title, flush=True)
            continue
        lines.append('#EXTINF:-1 tvg-name="%s" group-title="%s",%s' % (title, grp, title))
        lines.append(u)
        total += 1
        print("[jstv] %s ✓" % title, flush=True)
    if total == 0:
        print("[jstv] 全部失败，保留旧文件")
        return
    open(OUT_F, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("[out] 江苏官方 %d 台（签名 %d 天）" % (total, VALID_DAYS))


if __name__ == "__main__":
    main()
