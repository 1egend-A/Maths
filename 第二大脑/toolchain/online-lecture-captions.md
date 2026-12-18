> 状态：2026-12-17 · 在线课堂录像的语音识别稿与 PPT 帧抓取（JW 系在线课堂平台）

# 在线课堂字幕（语音识别稿）抓取

## 场景

学校在线课堂平台把每节课的「语音识别」结果和「PPT 识别帧」存在站内接口里；页面本身是 SPA，未登录会跳统一身份认证（SSO）。

## 做法

1. 页面链接形如 `/livingroom?course_id=<课程>&sub_id=<小节>&tenant_code=<n>`。
2. 用 agent-browser 开 **headed** 会话，让本人手动在弹出窗口里登录，并点开一次「语音识别 / 字幕」让字幕加载；不要读取本人浏览器的 cookie。登录后会话留在临时 profile 里。
3. 登录后在页面上下文 `fetch`（同源、自动带 cookie）：
   - **转写稿**：`/courseapi/v3/web-socket/search-trans-result?sub_id=<sub_id>&format=json` → `list[0].all_content`，每段 `{BeginSec, Text, EndSec}`；中英混排时译文在 `TransText`。
   - **PPT 帧时间线**：`/pptnote/v1/schedule/search-ppt?course_id=<course_id>&sub_id=<sub_id>&page=1&per_page=100` → 每项 `content` 是 JSON 字符串，含 `pptimgurl`、`created_sec`（秒）。
   - **热词**：`/courseapi/v2/web-socket/search-keywords?sub_id=<sub_id>`。
4. 要批量落盘：`agent-browser cookies get --json` 导出会话 cookie，用 Python urllib 带 `Cookie` 头下载（站点 DNS/TLS 偶发抖动，写重试循环）；事后关闭会话并删除导出的 cookie 文件。
5. PPT 帧图在同源 `/play/ai3/ppt/.../<毫秒时间戳>.jpg`，可直接下；文件名用 `mm分ss秒`（Windows 文件名不能含冒号）。

## 要点 / 坑

- 转写是纯 ASR：**同音错字极多**（「协方差阵」→「写法举证」、「似然比」→「饲养比」、「Wishart」→「微 / VC 分布」等），必须按教材章节与术语表通读校正，再用 PPT 截图核对章节号、习题号与公式。
- 用 `BeginSec` 生成 `[mm:ss]` 时间轴，方便纲要回链；口语寒暄多，可按连续时间段合并提炼。
- 101 分钟课约 1435 段、2.5 万字（去重后）；**逐段读完再写纲要**，不要只搜关键词——老师用口语说重点，未必出现「重点」二字。
- PPT 帧只在屏幕共享幻灯片时才有；空档期的口头重点以转写稿为准。
- 课间（约 45–55 分钟）多为环境噪音 / 零星答疑，答疑里可能有考试口径补充（如「分布算不出就写形式化拒绝域」），别整段跳过。

## 产出样例（2026-12-17）

一门统计学课程的期末复习课（101 分钟）→ 逐章考点纲要 md + docx + 带时间戳转写稿 + 37 张解题截图；考纲按「★掌握 / ○了解 / ×不考」分级，并单列每章习题范围与「老师反复强调的应试细节」。

## 2026-12-18 复用补充（微观 / 回归期末复习课）

- `search-ppt` 接口返回的列表含大量重复项（同一 `pptimgurl` 可能重复出现十几次），按 URL 去重后再下载；唯一帧数：90 分钟课约 14–70 帧。
- 要读黑板板书时：页面有 `video#cmc_player_video`（MP4，时长=整段课）；在页面上下文用 `video.currentTime=t` + `seeked` 事件 + `canvas.drawImage(video,0,0,1920,1080)` + `toDataURL('image/jpeg',0.85)` 可拿到全分辨率帧（base64，~300 KB/帧），比页面截图清晰得多。取完裁剪指定区域 3–5 倍放大即可读手写公式。
- 用 `agent-browser eval` 批量取帧较慢（每帧 1–2 s，经 CLI 输出 base64）；可写 bash 循环：eval 输出重定向到临时文件 → Python `json.loads` 后 `base64.b64decode` 存盘。
- 平台转写质量因课而异：数学类课尚可，口语/案例多的课错字率显著更高，纲要必须按教材术语校正并把"推断"与"原话"分开标注。
- 用户手机拍的高清板书照片比视频帧清晰得多：先用视频帧定位结构与时间段，再请用户提供或对照照片复核符号/数据。
- 导出 cookies 的临时文件用完即删；agent-browser 会话用 `close` 关闭。
