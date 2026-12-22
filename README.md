# mytv-cloud

为小米电视上的 myTV 提供自动更新的 IPTV 直播源，构建与提交全部在 GitHub Actions 上完成，不依赖本地电脑开机。

- `build_mytv.py`：抓取多个公开源 → 并发深度探活（m3u8 主清单→子清单→首个分片真视频数据）→ 测「带宽余量」（分片时长 ÷ 实际下载耗时）→ 归一别名、按省/央视/港澳台/少儿/电影分组 → 每台按余量从大到小排序（`key=txiptv` 的 IP 池线无论余量多少一律沉到该台末尾）→ 输出 `output/mytv.m3u`
- `.github/workflows/update-mytv.yml`：每天北京时间 04:10 / 16:10 自动构建并提交，构建完自动刷新 jsDelivr 缓存
- `.github/workflows/refresh-live.yml`：每小时 25 分只刷新东方/河南等短效签名官方线，`patch_live.py` 原位替换进成品（不重跑全量）
- 每个频道保留**全部**实测可用线路（排序不截断、不删线）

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
## 聚合的直播源（2026-12-22 扩容）

| 源 | 地址 | 特点 |
| --- | --- | --- |
| fanmingming/live | `https://live.fanmingming.cn/tv/m3u/itv.m3u`（失败自动回落 GitHub raw） | 4K/8K 覆盖最全 |
| Guovin/iptv-api（通用） | `output/result.m3u`（raw + jsDelivr） | 自动测速验效 |
| Guovin/iptv-api（4K 优化） | `output/ipv6/result.m3u` | 保留其中 IPv4 线路，纯 IPv6 已过滤 |
| CCSH/IPTV | `https://raw.githubusercontent.com/CCSH/IPTV/main/live.m3u` | 每日采集整合，频道量最大 |
| iptv-org/iptv（中国区） | `https://iptv-org.github.io/iptv/countries/cn.m3u` | 英文台名自动折回中文；全球总集因体量与境外台过多未并入 |
| vbskycn、peterhchina、hacks.tools、iptv_alive、mzky/checklist | 见 `build_mytv.py` 的 `CANDS` | 原有源 |
| akiralereal/iptv（精选） | `IPTV.m3u`（raw + jsDelivr） | 20 条港台/国际/文旅精选 |
| akiralereal/iptv（web 采集） | `from-the-web/from-the-web.m3u` | 80 条影视/港台/东南亚 |
| zbds（直播源站） | `https://live.zbds.top/tv/iptv4.m3u` | 2026-12-22 新增，大量省级/地市台官方直连（浙江 cztv、黑龙江 hljtv、吉林 jlntv、河北 hebyun、苏州、东方/湖南/东南卫视等） |
| zbefine/iptv | `https://cdn.jsdelivr.net/gh/zbefine/iptv/iptv.m3u` | 2026-12-22 新增，县市级台海量（河南/河北/吉林/浙江/四川） |
| MercuryZz/IPTVN | `https://cdn.jsdelivr.net/gh/MercuryZz/IPTVN@Files/IPTV.m3u` | 2026-12-22 新增，含浙江 cztv 系列、CGTN、部分港台 |
| jazzforlove/IPTV、cuikaipeng/IPTV、skddyj/iptv、Rivens7/Livelist | 见 `CANDS` | 2026-12-22 新增，贡献 CGTN / 浙江新闻等；广播音频线在固化时剔除 |

**未并入的已知死源**：Ftindy/IPTV-URL（raw 与 jsDelivr 均 404）、Moexin/IPTV、joevess/IPTV、lalifeier/IPTV、yuanzl77/IPTV、iptv.228088.xyz、live.kakaxi-1.ink（DNS 不通）、gitee xxy002/zhiboyuan（404）。候选地址多为中国移动 CDN IP（39.134.x / 39.135.x），家用宽带（电信/联通）连不上，不并入。

### 两个「免探活」信任名单（`build_mytv.py` 的 TRUST）

GitHub Actions runner 在境外/机房，国内官方源和按 IP 鉴权的源会被它误杀，所以下列文件里的 URL 跳过探活直接保留、并排在前面：

- `official_jstv.m3u`、`official_live.m3u`、`official_domain.m3u`：自采官方直连层（江苏荔枝、浏览器嗅探、官方域名白名单）
- `home_ok.m3u`：**本机（与电视同一宽带）逐条深探活得到的固化名单**（347 条，含东方卫视/浙江卫视/湖南卫视/黑龙江卫视/东南卫视/延边卫视/山东教育卫视/东方卫视4K/苏州4K 等）。每次换网络环境或名单里的站失效，可以重跑本地的 `cand_test_all.py` + `gen_homeok.py` 重新生成并上传。

### 仍需 txiptv 兜底的 10 个卫视

南方、吉林、四川、天津、山西、新疆、江西、辽宁、重庆、陕西卫视：公开源里只有 `key=txiptv` 的移动 IP 池线路（家宽实测 300~1000kbps），因此只能沉底保留；这些台用电视上 MyTV 的本地源「超级iTV源」或 App 里看更流畅。

去重策略：同一 URL 只探测一次；文件名中的 `50 FPS`、`HEVC`、`HD`、`(1080p)`、`[Not 24/7]` 等画质/状态标记统一剥离后归到同一频道，`CCTV 1 综合` 与 `CCTV-01` 会合并为 `CCTV-01`。

### 超级 iTV（云帆直播）频道库 `kds_raw.json`

这批台来自小米电视上的 `com.cjitv.tvhd`（App 内名“云帆直播”，包内标识 `cc.yftv.tvhd`）。它的频道库不在任何公开源里：

- App 启动时请求 `http://<节点>:88/api/get_status2024.php?listtype=bq&...&key=<设备签名>`，返回的是 base64 密文；解密在 native 层完成（`libencrypt.so` 的 `NativeEncrypt.decrypt`，配合 `assets/global.xiri`）。
- 解密后的明文只落在电视私有目录：`db/kdshd.db`、`f/source_list0.txt`，云端 Actions 访问不到。

所以这一份**不能像其它源那样每天自动抓**，只能从电视上取。取法（电视开机、与电脑同一局域网、电视已开 ADB 调试）：

```powershell
python refresh_cjitv.py 192.168.5.106
```

脚本会 `adb backup`（电视上点“确定”）→ 解包 → 用 `make_kds.py` 生成 `kds_raw.json` → 提交本仓库 → 触发重建。

这套库变化很慢：2026-12-03 → 2026-12-20 的十七天里，5868 条线路只换掉约 1%（新增 49、消失 50），频道 1492 → 1483。一个月刷一次足够；期间失效线路由每次构建的探活自动剔除，同名频道由其它每日更新的源补齐。
