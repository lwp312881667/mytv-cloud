# mytv-cloud

为小米电视上的 myTV 提供自动更新的 IPTV 直播源，构建与提交全部在 GitHub Actions 上完成，不依赖本地电脑开机。

- `build_mytv.py`：抓取多个公开源 → 并发探测可用性（含 m3u8 首片真实数据校验）→ 归一别名、按省/央视/港澳台/少儿/电影分组 → 输出 `output/mytv.m3u`
- `.github/workflows/update-mytv.yml`：每天北京时间 04:10 / 16:10 自动构建并提交，构建完自动刷新 jsDelivr 缓存
- 每个频道保留**全部**实测可用线路（按响应速度排序，去重），不做条数截断

## 电视端订阅地址（推荐）

```
https://cdn.jsdelivr.net/gh/lwp312881667/mytv-cloud@main/output/mytv.m3u
```

国内 GitHub 被墙时的镜像（任选其一，与上面内容一致）：

```
https://gh-proxy.com/https://raw.githubusercontent.com/lwp312881667/mytv-cloud/main/output/mytv.m3u
https://ghproxy.net/https://raw.githubusercontent.com/lwp312881667/mytv-cloud/main/output/mytv.m3u
```

原速地址（需要能直连 GitHub）：

```
https://raw.githubusercontent.com/lwp312881667/mytv-cloud/main/output/mytv.m3u
```

## 分组与命名规则

- CCTV 两位补零并升序：CCTV-01…CCTV-16、CCTV-5+；央视付费频道并入「央视频道」
- 别名归一：上海卫视→东方卫视；少儿卫视/卡酷动画→卡酷少儿；中国教育→CETV-1；南方五/南方少儿→广东少儿
- 影视频道 / 经典剧场 / 解说频道 → 电影频道；动画 / 卡通 / 儿童 / 动漫 → 少儿频道
- 4K 与 8K 合并为「4K/8K超高清」
- 港澳台（含原「港·澳·台」分组）合并为「港澳台频道」
- 地方频道按省市归属；兵团台归新疆，内/蒙简称补全为内蒙古
- 过滤广告台、只回错误包的假线路、example.com 占位条目

## 失败处理

构建脚本失败时不会提交（保留上一版订阅可用）；`git push` 遇到远端更新会自动 `git pull --rebase` 并重试 5 次，同一时间只跑一个构建任务，避免两个任务互相覆盖。