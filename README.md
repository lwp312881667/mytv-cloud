# mytv-cloud

为小米电视上的 myTV 提供自动更新的 IPTV 直播源。

- `build_mytv.py`：抓取多个公开源 → 并发探测可用性 → 归一别名、按省/央视/港澳台/少儿/电影分组 → 每台最多 3 条实测可用线路 → 输出 `output/mytv.m3u`
- `.github/workflows/update-mytv.yml`：每天北京时间 04:10 和 16:10 自动运行并提交

电视端订阅地址（jsDelivr 加速）：

```
https://cdn.jsdelivr.net/gh/<用户名>/mytv-cloud@main/output/mytv.m3u
```

原速地址：`https://raw.githubusercontent.com/<用户名>/mytv-cloud/main/output/mytv.m3u`

规则要点：CCTV 两位补零并升序（CCTV-01…CCTV-16、CCTV-5+）；上海卫视→东方卫视；少儿卫视→卡酷少儿；中国教育→CETV-1；影视频道/经典剧场/解说频道→电影频道；动画/卡通/儿童→少儿频道；港澳台合并；地方频道按省市归属。
