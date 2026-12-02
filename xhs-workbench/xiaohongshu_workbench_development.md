# 小红书采集工作台开发文档

> 文档版本：2026-09-15  
> 工作台状态：本地可用版  
> MCP 版本标识：`keyword-threshold-v1`  
> 目标：作为后续功能扩展、故障排查、迁移部署，以及接入其他 Agent 的技术基线。

---

## 1. 项目定位

这套工作台是一个运行在 Windows 本机的小红书数据采集与监控工具，核心用途分为三块：

1. **关键词采集**
   - 手工输入关键词并采集。
   - 当前固定规则：`最多点赞 · 一周内 · 点赞≥100`。
   - 连续 3 次滚动没有发现新的 ≥100 赞笔记后停止。
   - 展示全部符合条件的笔记，不再限制 Top100。
   - 结果会持久化，页面刷新后自动恢复最近一次采集结果。

2. **账号监控**
   - 监控账号粉丝、关注、获赞与收藏、主页笔记数。
   - 自动识别主页新笔记。
   - 支持账号主页分享口令/链接识别。
   - 支持手工刷新，以及由全局自动采集任务刷新。

3. **单篇笔记监控**
   - 监控点赞、收藏、评论、分享。
   - 记录历史快照。
   - 计算较上一次快照的增量和按真实时间折算的每小时增长速度。
   - 提供交互式趋势图。

本项目不是小红书官方 API 客户端。底层仍然依赖浏览器自动化，因此设计原则是：**低频、串行、按业务需要采集，尽量避免无意义的高密度页面访问。**

---

## 2. 总体架构

```text
┌──────────────────────────────┐
│        浏览器 / 用户          │
│ http://127.0.0.1:18080       │
└──────────────┬───────────────┘
               │ HTTP / JSON
               ▼
┌──────────────────────────────┐
│      Flask 工作台             │
│ D:\xhs-workbench             │
│                              │
│ app.py                       │
│ templates/index.html         │
│ SQLite                       │
└──────────────┬───────────────┘
               │ REST
               ▼
┌──────────────────────────────┐
│  定制版 xiaohongshu-mcp      │
│ http://127.0.0.1:18060       │
│ Docker                       │
└──────────────┬───────────────┘
               │ Chromium / Web
               ▼
┌──────────────────────────────┐
│          小红书 Web           │
└──────────────────────────────┘
```

### 2.1 主要目录

```text
D:\xiaohongshu-mcp
├─ data
│  ├─ cookies.json
│  ├─ home
│  └─ config
└─ images

D:\xiaohongshu-mcp-src
├─ xiaohongshu
├─ handlers_api.go
├─ routes.go
├─ types.go
├─ service.go
├─ app-linux
└─ Dockerfile.local

D:\xhs-workbench
├─ app.py
├─ requirements.txt
├─ start.bat
├─ templates
│  └─ index.html
└─ data
   └─ xhs_workbench.db
```

### 2.2 端口

| 服务 | 地址 | 用途 |
|---|---|---|
| 工作台 | `http://127.0.0.1:18080` | 用户界面、业务 API |
| MCP REST | `http://127.0.0.1:18060` | 小红书底层采集 |
| MCP | `http://127.0.0.1:18060/mcp` | MCP 协议入口 |

工作台只绑定 `127.0.0.1`，当前没有用户认证。**不要直接暴露到公网。**

---

## 3. 技术栈

### 3.1 工作台

```text
Python
Flask 3.1.3
requests 2.34.2
openpyxl 3.1.5
SQLite
原生 HTML / CSS / JavaScript
原生 SVG 趋势图
```

### 3.2 MCP

底层基于：

```text
xpzouying/xiaohongshu-mcp
```

当前运行的是定制版本，版本健康检查返回：

```json
{
  "service": "xiaohongshu-mcp",
  "status": "healthy",
  "version": "keyword-threshold-v1"
}
```

Docker 容器名称：

```text
xhs-mcp-searchfix
```

当前镜像标签：

```text
xiaohongshu-mcp-searchfix:latest
```

持久化挂载：

```text
D:\xiaohongshu-mcp\data   -> /app/data
D:\xiaohongshu-mcp\images -> /app/images
```

主要环境变量：

```text
COOKIES_PATH=/app/data/cookies.json
HOME=/app/data/home
XDG_CONFIG_HOME=/app/data/config
TZ=Asia/Shanghai
```

---

## 4. 启动方式

### 4.1 Docker MCP

正常情况下 Docker 容器设置了自动重启。

健康检查：

```powershell
Invoke-RestMethod http://127.0.0.1:18060/health
```

登录状态：

```powershell
Invoke-RestMethod http://127.0.0.1:18060/api/v1/login/status
```

### 4.2 工作台

启动脚本：

```text
D:\xhs-workbench\start.bat
```

也可以直接：

```powershell
cd D:\xhs-workbench
.venv\Scripts\python.exe app.py
```

默认配置：

```python
MCP_BASE = "http://localhost:18060"
AUTO_REFRESH_SECONDS = 3600
```

可通过环境变量覆盖：

```text
XHS_MCP_BASE
AUTO_REFRESH_SECONDS
```

---

## 5. 登录机制

### 5.1 在线状态检测

工作台：

```http
GET /api/status
```

内部会同时检查：

```http
GET /health
GET /api/v1/login/status
```

前端定期检查登录状态。

当前行为：

```text
已登录
→ 显示账号昵称
→ 可手工开始自动采集
→ 显示退出登录

未登录
→ 显示红色状态
→ 提示重新登录
→ 显示“重新登录”按钮
→ 自动采集会被强制暂停
```

### 5.2 二维码登录

工作台：

```http
GET /api/login/qrcode
```

代理到 MCP：

```http
GET /api/v1/login/qrcode
```

响应中的二维码为：

```text
data:image/png;base64,...
```

二维码会话当前约 4 分钟有效。

前端扫码后约每 20 秒检测一次登录状态，检测到登录成功后自动关闭二维码窗口。

### 5.3 退出登录

工作台：

```http
POST /api/logout
```

底层调用：

```http
DELETE /api/v1/login/cookies
```

退出后：

```text
删除 MCP Cookie
自动采集切换为暂停
不会自动恢复采集
```

这是为了避免更换账号后意外继续跑采集任务。

---

## 6. 自动采集控制

### 6.1 当前规则

**关键词采集永远只允许手工触发。**

自动采集只处理：

```text
账号监控
单篇笔记监控
```

默认：

```text
自动采集：暂停
间隔：60 分钟
```

### 6.2 开始/暂停接口

```http
POST /api/collection/control
Content-Type: application/json
```

开始：

```json
{
  "enabled": true
}
```

暂停：

```json
{
  "enabled": false
}
```

开始时必须处于已登录状态。

启动自动采集后：

```text
立即执行一轮
    ↓
账号监控逐个刷新
    ↓
笔记监控逐个刷新
    ↓
等待 60 分钟
    ↓
下一轮
```

暂停时会唤醒后台线程；每处理完一个监控对象还会再次检查开关，因此不会强制把整轮跑到底。

如果登录状态失效：

```text
检测到未登录
→ auto_collection_enabled = 0
→ 自动采集暂停
→ 必须重新登录后人工再次点击“开始采集”
```

### 6.3 采集状态

`GET /api/status` 中包含：

```json
{
  "collection": {
    "enabled": false,
    "running": false,
    "interval_seconds": 3600,
    "last_started_at": "",
    "last_finished_at": "",
    "last_error": ""
  }
}
```

---

## 7. 关键词采集

### 7.1 业务规则

当前固定业务口径：

```text
排序：最多点赞
时间：一周内
点赞：>=100
停止：连续 3 次滚动没有发现新的 >=100赞 笔记
展示：全部达标结果
```

工作台请求：

```http
POST /api/search
Content-Type: application/json
```

请求：

```json
{
  "keyword": "班主任"
}
```

工作台向 MCP 发送：

```json
{
  "keyword": "班主任",
  "filters": {
    "sort_by": "最多点赞",
    "publish_time": "一周内"
  },
  "max_items": 3000,
  "min_likes": 100,
  "stop_after_no_match_scrolls": 3
}
```

其中：

```text
3000 = 异常情况下的安全上限
不是业务采集目标
```

### 7.2 MCP 深度搜索

新增定制接口：

```http
POST /api/v1/feeds/search/deep
```

原版搜索主要读取一次：

```javascript
window.__INITIAL_STATE__.search.feeds
```

通常只能得到首批约 20 条。

定制版通过页面真实滚动容器：

```javascript
const el = document.scrollingElement || document.documentElement;
el.scrollTop = el.scrollHeight;
window.dispatchEvent(new Event("scroll"));
```

不断触发后续数据加载，然后读取新的搜索状态并按 `feed_id` 去重。

核心停止条件：

```text
新滚动出现达标笔记
→ noMatchScrolls = 0

本轮新增结果中没有 >=100赞 新笔记
→ noMatchScrolls += 1

noMatchScrolls >= 3
→ 停止
```

另有：

```text
连续 5 次滚动没有任何新增 feed_id
→ 停止

最多 250 轮滚动
→ 安全保护

max_items
→ 安全保护
```

### 7.3 工作台二次过滤

即使 MCP 已过滤，Flask 层仍然再次：

```text
按 feed_id 去重
过滤 liked < 100
相同 feed_id 保留点赞数更高的版本
最终按点赞数降序
```

这是业务层的防御性校验。

### 7.4 发布时间

搜索卡片本身没有显式 `time`。

当前做法：

```text
feed_id 前 8 位
→ 十六进制转整数
→ Unix 秒时间戳
→ Asia/Shanghai
→ YYYY-MM-DD
```

函数：

```python
publish_date_from_feed_id(feed_id)
```

优点：

```text
不额外打开详情页
不增加请求次数
不增加采集密度
```

### 7.5 最近一次结果持久化

采集成功后写入：

```text
search_runs
latest_search_result
```

`search_runs` 目前只保留：

```text
keyword
ran_at
result_count
```

`latest_search_result` 保留最近一次完整结果：

```text
keyword
ran_at
result_count
exhausted
rule
feeds_json
```

前端刷新页面时调用：

```http
GET /api/search/latest
```

自动恢复：

```text
关键词
结果表格
统计文案
```

注意：当前只持久化“最近一次完整结果”，尚未实现多次关键词历史结果浏览。

---

## 8. 账号监控

### 8.1 添加方式

接口：

```http
POST /api/accounts/watch
POST /api/accounts/watch-share
```

手工添加需要：

```text
user_id
xsec_token
nickname（可选）
```

分享口令方式会：

```text
提取第一个 URL
如果是 xhslink.cn 则跟随跳转
解析 /user/profile/{user_id}
提取 xsec_token
尽可能提取分享文本里的昵称
```

### 8.2 刷新数据源

底层：

```http
POST /api/v1/user/profile
```

请求：

```json
{
  "user_id": "...",
  "xsec_token": "...",
  "tab": "note"
}
```

记录：

```text
followers
following
interactions
note_count
主页 feeds
```

### 8.3 新笔记识别

数据库保存所有曾经看到过的主页笔记 `feed_id`。

规则：

```text
第一次刷新
→ 当前所有主页笔记作为基线
→ 不标记新增

后续刷新
→ 当前 feed_id 不在历史 account_posts 中
→ 记为本次新增
```

`is_new` 表示“最近一次刷新中新发现”，不是持久的未读状态。

### 8.4 增长值

当前账号表格里的：

```text
+粉丝
+关注
+获赞与收藏
+笔记数
```

计算方式：

```text
最新快照 - 上一条快照
```

不是固定“过去 60 分钟”。

因此手工刷新会改变下一次自动刷新所对比的基准。

---

## 9. 单篇笔记监控

### 9.1 添加方式

接口：

```http
POST /api/notes/watch
POST /api/notes/watch-share
```

需要：

```text
feed_id
xsec_token
```

分享链接支持：

```text
/discovery/item/{feed_id}
/explore/{feed_id}
```

### 9.2 数据源

刷新使用：

```http
POST /api/v1/feeds/detail
```

请求：

```json
{
  "feed_id": "...",
  "xsec_token": "...",
  "load_all_comments": false
}
```

`load_all_comments=false` 是有意设置的，避免为了监控互动数加载全部评论。

记录字段：

```text
liked
collected
comments
shared
title
author
user_id
cover
```

### 9.3 快照与增长速度

每次刷新新增一条 `note_snapshots`。

表格增量：

```text
delta = 最新快照 - 上一条快照
```

增长速度：

```text
speed = delta / 两次快照真实间隔小时数
```

例如：

```text
间隔 30.4 分钟
点赞 +1000
→ 约 +1973.7 / 小时
```

不会机械按“30 分钟”计算。

### 9.4 趋势图

历史接口：

```http
GET /api/notes/{id}/history
```

当前最多返回最近 50 条，按时间正序给前端。

趋势图采用原生 SVG。

当前特性：

```text
X轴
- 按真实采集时间比例摆放节点
- 不是按快照序号等距
- 自动选择规律时间刻度
- 候选间隔包括 5/10/15/30 分钟、1/2/3/6/12/24 小时等

Y轴
- 点赞、收藏、评论分别独立缩放
- 三条曲线不强制共用同一数值尺度
- 使用 nice tick 规则
- 步长按 1 / 2 / 2.5 / 5 × 10^n 自动选择
- 刻度规律递增

交互
- 鼠标悬停采集节点
- 高亮同一时间点的三项指标
- 显示竖向辅助线
- Tooltip 显示精确采集时间、点赞、收藏、评论
```

保持三个独立 Y 尺度的原因是：

```text
点赞可能 21000
收藏可能 2800
评论可能 1500
```

如果强行共用单一 Y 轴，收藏和评论曲线会被点赞数量级严重压缩。

---

## 10. 小红书计数精度限制

`parse_count()` 支持：

```text
纯数字
万
亿
k
逗号
+
```

例如：

```text
"2760"  → 2760
"2万"   → 20000
"2.1万" → 21000
"3.5k"  → 3500
```

已确认一个重要限制：

小红书网页对于高互动笔记，可能只返回：

```text
2万
2.1万
1.9万
```

而不是：

```text
20347
21126
19452
```

因此万赞以上的点赞增长可能呈现 1000 为单位的台阶。

当前策略：

```text
接受网页公开值的精度
不为了拿精确点赞数调用更敏感的内部接口
```

曾经测试 Web 内部 `/api/sns/web/v1/feed` 时出现：

```text
300011
当前账号存在异常，请切换账号后重试
```

因此后续不要为了精确互动数继续做这类高风险接口探测，除非明确重新评估风险。

---

## 11. 数据库

数据库：

```text
D:\xhs-workbench\data\xhs_workbench.db
```

SQLite 使用 WAL。

### 11.1 `app_settings`

保存工作台运行配置。

当前：

```text
auto_collection_enabled
```

值：

```text
0 = 暂停
1 = 开始
```

### 11.2 `search_runs`

关键词采集运行历史摘要。

| 字段 | 含义 |
|---|---|
| id | 主键 |
| keyword | 关键词 |
| ran_at | 采集时间 |
| result_count | 达标结果数量 |

### 11.3 `latest_search_result`

只保存最近一次关键词完整结果。

| 字段 | 含义 |
|---|---|
| id | 固定为 1 |
| keyword | 关键词 |
| ran_at | 采集时间 |
| result_count | 结果数 |
| exhausted | 是否按停止条件结束 |
| rule | 采集规则 |
| feeds_json | 完整结果 JSON |

### 11.4 `account_watch`

账号监控配置。

关键字段：

```text
user_id
xsec_token
nickname
avatar
created_at
updated_at
last_error
```

### 11.5 `account_snapshots`

账号历史快照。

关键字段：

```text
account_id
captured_at
followers
following
interactions
note_count
new_notes
raw_json
```

### 11.6 `account_posts`

用于识别主页新笔记。

关键字段：

```text
account_id
feed_id
xsec_token
title
cover
liked
first_seen_at
last_seen_at
is_new
```

唯一约束：

```text
(account_id, feed_id)
```

### 11.7 `note_watch`

单篇笔记监控配置。

关键字段：

```text
feed_id
xsec_token
title
author
user_id
cover
created_at
updated_at
last_error
```

### 11.8 `note_snapshots`

单篇笔记历史快照。

关键字段：

```text
note_id
captured_at
liked
collected
comments
shared
title
author
raw_json
```

---

## 12. 工作台 API

下面这些接口是后续接其他 Agent 时优先使用的业务 API。

### 状态

```http
GET /api/status
```

返回：

```text
MCP 健康状态
登录状态
自动采集状态
自动采集间隔
```

### 登录

```http
GET  /api/login/qrcode
POST /api/logout
```

### 自动采集控制

```http
POST /api/collection/control
```

### 关键词

```http
POST /api/search
GET  /api/search/latest
```

### 账号

```http
GET    /api/accounts
POST   /api/accounts/watch
POST   /api/accounts/watch-share
POST   /api/accounts/{id}/refresh
POST   /api/accounts/refresh-all
DELETE /api/accounts/{id}
GET    /api/accounts/{id}/history
```

### 笔记

```http
GET    /api/notes
POST   /api/notes/watch
POST   /api/notes/watch-share
POST   /api/notes/{id}/refresh
POST   /api/notes/refresh-all
DELETE /api/notes/{id}
GET    /api/notes/{id}/history
```

### 导出

```http
GET /api/export/search?format=csv
GET /api/export/search?format=xlsx

GET /api/export/accounts?format=csv
GET /api/export/accounts?format=xlsx

GET /api/export/notes?format=csv
GET /api/export/notes?format=xlsx
```

---

## 13. 导出机制

三个功能页均支持：

```text
CSV
Excel (.xlsx)
```

前端优先使用：

```javascript
window.showSaveFilePicker()
```

因此在支持 File System Access API 的 Chrome 环境中，会由用户人工选择：

```text
文件夹
文件名
```

如果浏览器不支持，则回退为普通下载。

### 13.1 关键词导出

导出最近一次完整关键词结果。

字段包括：

```text
发布时间
标题
作者
点赞
收藏
评论
分享
笔记ID
作者ID
笔记链接
作者主页
```

### 13.2 账号导出

导出当前所有监控账号的最新状态，包括：

```text
账号
用户ID
粉丝
粉丝较上次
关注
关注较上次
获赞与收藏
互动较上次
主页笔记
笔记较上次
本次新增笔记
最近刷新
主页链接
最后错误
```

### 13.3 笔记导出

导出当前所有监控笔记的最新状态，包括：

```text
发布时间
笔记
作者
点赞
点赞较上次
收藏
收藏较上次
评论
评论较上次
分享
分享较上次
点赞速度/小时
收藏速度/小时
评论速度/小时
统计窗口/分钟
最近刷新
笔记ID
作者ID
笔记链接
作者主页
最后错误
```

当前导出是“当前状态导出”，不是完整历史快照导出。

如果后续需要分析历史，应新增：

```text
账号历史快照导出
笔记历史快照导出
关键词多次采集历史导出
```

---

## 14. MCP 定制点

当前项目不要直接认为可以无损升级到上游最新版，因为本地 MCP 有定制修改。

### 14.1 搜索超时修复

原版搜索曾出现页面 DOM 持续变化导致稳定等待超时的问题。

当前源代码基于修复搜索超时的分支继续二次开发。

### 14.2 深度搜索接口

新增：

```http
POST /api/v1/feeds/search/deep
```

请求扩展字段：

```json
{
  "max_items": 3000,
  "min_likes": 100,
  "stop_after_no_match_scrolls": 3
}
```

相关文件：

```text
D:\xiaohongshu-mcp-src\xiaohongshu\search.go
D:\xiaohongshu-mcp-src\types.go
D:\xiaohongshu-mcp-src\service.go
D:\xiaohongshu-mcp-src\routes.go
D:\xiaohongshu-mcp-src\handlers_api.go
```

### 14.3 升级上游时的注意事项

如果未来同步 `xpzouying/xiaohongshu-mcp` 上游：

```text
不要直接覆盖本地源码
```

建议流程：

```text
1. 新建分支或新目录
2. 拉取上游
3. 对比 search.go / types.go / service.go / handlers_api.go / routes.go
4. 重新移植深度搜索
5. 单独构建测试镜像
6. 用测试登录态验证
7. 通过后再替换生产镜像
8. 保留旧镜像作为 rollback
```

---

## 15. 风控与运行原则

这是后续任何 Agent 接入时都必须遵守的边界。

### 15.1 已确定的低风险策略

```text
关键词只手工采集
账号/笔记自动任务默认暂停
自动任务人工开始
自动任务 60 分钟一轮
任务串行执行
关键词达到业务停止条件后立即停止
发布时间本地解析，不额外打开详情
笔记监控不加载全部评论
掉线后自动暂停任务
重新登录后不会自动恢复采集
```

### 15.2 不建议做的动作

```text
多关键词同时并发深度搜索
大量账号并发刷新
大量笔记详情同时刷新
为发布时间逐篇打开详情
为精确点赞数调用未经验证的内部接口
高频轮询小红书页面
自动重试验证码/风控页面
使用大号进行不必要的测试
```

### 15.3 Agent 接入必须遵循

外部 Agent 不应该自行绕过工作台直接高频调用 MCP。

推荐：

```text
业务 Agent
→ 调工作台 18080 API
→ 工作台统一控制业务规则
→ MCP 负责底层页面行为
```

这样可以把：

```text
停止条件
采集频率
登录状态
持久化
数据规范化
风险策略
```

统一留在工作台。

---

## 16. 接入其他 Agent 的推荐方式

### 16.1 推荐接口层级

优先级：

```text
第一优先：工作台 HTTP API（18080）
第二优先：直接读取 SQLite（只读分析）
第三优先：直接 MCP（只有新增底层能力时使用）
```

### 16.2 Agent 获取当前状态

```http
GET http://127.0.0.1:18080/api/status
```

Agent 应先判断：

```text
MCP 是否健康
是否登录
自动采集是否运行
```

### 16.3 Agent 读取关键词最近结果

```http
GET http://127.0.0.1:18080/api/search/latest
```

这个接口只读，不会触发小红书采集，适合用于：

```text
内容分析
选题分析
摘要
爆文特征分析
作者聚类
后续 AI 处理
```

### 16.4 Agent 读取监控对象

```http
GET /api/accounts
GET /api/notes
```

都是本地数据库读取，不会主动触发页面采集。

### 16.5 Agent 主动刷新

如果 Agent 确实需要触发：

```http
POST /api/accounts/{id}/refresh
POST /api/notes/{id}/refresh
```

建议 Agent 在调用前：

```text
先检查登录状态
检查当前是否正在执行自动采集
避免重复并发刷新
```

### 16.6 Agent 触发关键词

接口：

```http
POST /api/search
```

因为关键词采集属于较重浏览器任务，默认不要让 Agent 自主频繁执行。

推荐 Agent 策略：

```text
需要用户明确下达“采集”指令
→ 才调用

需要分析已有数据
→ 只调用 /api/search/latest
```

---

## 17. 当前前端结构

当前 UI 主要集中在：

```text
D:\xhs-workbench\templates\index.html
```

三个 Tab：

```text
关键词采集
账号监控
笔记监控
```

当前仍是单文件原生前端。

优点：

```text
部署简单
无 Node 构建流程
便于快速修改
```

缺点：

```text
index.html 已逐渐变大
JS/CSS/HTML 混在同一个文件
后续复杂功能增加后维护成本会上升
```

建议当功能继续扩展时拆成：

```text
templates/index.html
static/css/app.css
static/js/api.js
static/js/search.js
static/js/accounts.js
static/js/notes.js
static/js/chart.js
```

如果以后要做更复杂的工作台，再考虑 Vue/React，不建议现在为了框架重写。

---

## 18. 当前后端结构

当前业务代码主要集中在：

```text
D:\xhs-workbench\app.py
```

目前包含：

```text
数据库迁移
MCP 调用
计数解析
URL 构造
关键词采集
账号刷新
笔记刷新
分享口令解析
登录
自动任务
导出
Flask API
```

后续明显变复杂时，建议逐步拆分：

```text
app.py
config.py
db.py
mcp_client.py
services/
  search_service.py
  account_service.py
  note_service.py
  collection_service.py
  export_service.py
routes/
  auth.py
  search.py
  accounts.py
  notes.py
  exports.py
```

不要一次性大重构，优先按新增功能需要逐模块迁移。

---

## 19. 建议的新功能扩展点

### 19.1 关键词历史

当前只保存最后一次完整结果。

可以增加：

```text
每个关键词多次采集历史
同关键词不同日期对比
100赞以上内容数量趋势
爆文新增/消失
作者重复出现率
```

建议新增：

```text
search_run_items
```

不要继续把历史全部塞进 `latest_search_result.feeds_json`。

### 19.2 账号趋势图

现在账号已有快照，但还没有可视化。

可以增加：

```text
粉丝增长趋势
获赞与收藏增长
主页笔记数量变化
新笔记发布时间线
```

数据已经在 `account_snapshots`，不需要增加小红书请求。

### 19.3 固定时间窗口增长

当前所有 delta 都是：

```text
最新 - 上一次
```

未来可以增加：

```text
30分钟
1小时
6小时
24小时
```

方法是从历史快照选择最接近目标时间点的基准，而不是改变现有快照结构。

### 19.4 告警

可以完全基于本地快照实现：

```text
笔记 1 小时新增点赞 > N
账号新增笔记
粉丝增长异常
评论增长异常
```

然后接：

```text
Agent
飞书
企业微信
Slack
邮件
```

告警判断本身不需要额外采集请求。

### 19.5 多账号登录态

当前 MCP 是单 Cookie 文件、单登录态。

如果以后需要多个采集账号，应设计：

```text
一个账号 = 一个独立 MCP 容器
独立数据目录
独立端口
独立 Cookie
```

不要在同一容器里频繁切号。

---

## 20. 故障排查

### 20.1 页面提示“MCP 连接异常”

检查：

```powershell
docker ps
Invoke-RestMethod http://127.0.0.1:18060/health
```

### 20.2 MCP 正常但“未登录”

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:18060/api/v1/login/status
```

如果 `is_logged_in=false`：

```text
使用工作台“重新登录”
扫码
等待状态更新
```

不要通过额外内部接口尝试修复登录态。

### 20.3 工作台打不开

检查 18080：

```powershell
Get-NetTCPConnection -LocalPort 18080 -State Listen
```

然后重新启动：

```powershell
cd D:\xhs-workbench
.venv\Scripts\python.exe app.py
```

### 20.4 关键词结果页面刷新后为空

正常情况下现在不会发生，因为会从：

```text
latest_search_result
```

恢复。

如果为空，检查数据库：

```sql
SELECT * FROM latest_search_result WHERE id=1;
```

### 20.5 自动采集没有运行

检查：

```http
GET /api/status
```

关注：

```text
login.is_logged_in
collection.enabled
collection.running
collection.last_error
```

### 20.6 趋势图没有数据

检查：

```http
GET /api/notes/{id}/history
```

至少需要 1 条快照才能显示节点；至少 2 条才有实际增长趋势。

---

## 21. 备份与回滚

历史开发过程中已经形成多次本地备份。

备份目录：

```text
D:\xhs-backups
```

近期关键备份示例：

```text
keyword-opt-20260915-171955
login-persist-20260915-202323
controls-export-20260915-204550
trend-axis-hover-20260915-210745
trend-nice-20260915-212052
```

MCP 也保留过回滚镜像标签。

后续修改规范：

```text
修改前
→ 备份 app.py
→ 备份 templates/index.html
→ SQLite 用 sqlite backup API 备份
→ 如果动 MCP，同时保留旧镜像 tag

修改后
→ 语法检查
→ 重启
→ GET /api/status
→ GET /api/accounts
→ GET /api/notes
→ 检查自动采集状态
→ 再进行必要的真实采集测试
```

不要用简单文件复制覆盖正在 WAL 写入的 SQLite 作为唯一备份方式，优先使用 SQLite backup API。

---

## 22. 开发约定

### 22.1 不把 Token 输出到日志

这些字段属于运行凭据：

```text
xsec_token
Cookie
web_session
id_token
```

开发日志、Agent 提示、导出日志中不要无必要暴露。

### 22.2 URL 中可能含 Token

当前生成的小红书链接包含 `xsec_token`。

因此：

```text
不要把工作台 API 直接暴露到不可信网络
不要随意把完整导出文件发到公网
```

### 22.3 任何新采集功能先判断请求成本

增加功能前先问：

```text
这个字段现有搜索/详情响应里是否已经有？
能否本地计算？
能否从数据库已有快照计算？
是否真的需要新增页面访问？
```

优先级：

```text
已有数据计算
> 已有接口字段
> 低频现有接口
> 新页面访问
> 未验证内部接口
```

---

## 23. 当前已知限制

1. 小红书 Web 页面结构变化可能导致 MCP 失效。
2. 搜索结果不是官方后台全量数据，属于登录账号当前 Web 搜索页可加载的数据。
3. 高点赞数据可能只有“2万 / 2.1万”这种粗粒度展示。
4. 当前只有一个 MCP 登录态。
5. 关键词完整历史尚未保存，只保存最近一次完整结果。
6. 账号“新增笔记”是最近一次刷新中新发现，不是未读系统。
7. Delta 是“较上次快照”，不是固定时间窗口。
8. 自动采集线程运行在 Flask 进程内，不适合多进程部署。
9. 当前没有账号权限和登录认证，只适合本机。
10. 工作台 API 目前不是正式版本化 API，未来嫁接外部 Agent 后建议增加 `/api/v1/...`。

---

## 24. 如果要迁移到服务器或其他 Agent

### 24.1 不建议直接原样公网部署

当前代码默认：

```text
127.0.0.1
无工作台认证
本地 SQLite
单 Flask 进程
Docker 浏览器自动化
```

如果服务器化，需要至少增加：

```text
认证
HTTPS
IP 白名单
任务队列
数据库备份
日志
进程守护
访问频率控制
```

### 24.2 最小 Agent Adapter

如果嫁接到其他 Agent，建议先只暴露以下只读动作：

```text
get_status
get_latest_keyword_result
list_accounts
list_notes
get_account_history
get_note_history
```

再单独将这些定义为需要明确确认的写动作：

```text
run_keyword_search
refresh_account
refresh_note
start_auto_collection
stop_auto_collection
logout
```

这样可以把“读数据”和“触发小红书页面行为”明显分开。

---

## 25. 推荐给 Agent 的系统约束

未来如果为这套工作台写 Agent Skill / Tool，可以把下面这段作为核心行为约束：

```text
你正在操作一个基于浏览器自动化的小红书采集工作台。

默认优先读取本地已保存数据，不要主动触发采集。

关键词采集只能在用户明确要求时触发，不得自动周期执行。

账号和笔记自动采集默认暂停，只有用户明确要求时才能启动。

启动自动采集前必须确认登录状态；登录失效时必须停止采集。

不要并发执行多个重采集任务。

不要为了获取已有数据而重复调用小红书详情页。

不要尝试调用未经工作台封装的小红书内部接口以绕过数据精度限制。

只读分析优先使用工作台 18080 API。
```

---

## 26. 后续开发的推荐工作流

新增任何功能时建议按下面顺序：

```text
1. 明确业务口径
2. 判断能否用现有数据库实现
3. 判断能否用现有 MCP 返回字段实现
4. 评估是否增加小红书访问次数
5. 先备份
6. 先改最小范围
7. 单模块测试
8. 验证登录/自动采集/其他模块未受影响
9. 再上线
10. 更新本文档
```

尤其不要为了“技术上能拿到更多数据”而自动增加采集强度。这个项目当前最重要的稳定性原则是：

> **业务够用优先，账户稳定优先，不追求理论上的绝对全量和绝对精度。**

---

## 27. 当前基线总结

截至本文档版本，工作台已经形成以下稳定基线：

```text
关键词采集
- 手工触发
- 最多点赞
- 一周内
- 点赞 >=100
- 连续3次低价值滚动停止
- 展示全部达标结果
- 发布时间本地解析
- 最近一次结果持久化
- CSV / Excel 导出

账号监控
- 分享口令识别
- 手工添加
- 粉丝/关注/互动/笔记快照
- 新笔记识别
- 手工刷新
- 自动刷新可人工启停
- 自动间隔60分钟
- CSV / Excel 导出

笔记监控
- 分享口令识别
- 手工添加
- 点赞/收藏/评论/分享快照
- 较上次增量
- 每小时增长速度
- 历史趋势
- 真实时间比例 X 轴
- nice tick 规律 Y 轴
- 节点悬停精确值
- CSV / Excel 导出

登录与控制
- 在线状态检测
- 二维码重新登录
- 退出登录
- 掉线自动暂停
- 开始采集 / 暂停采集
```

这份状态应视为后续开发和 Agent 集成的基线版本。
