# 绝区零攻略知识库（Agent 版）

从 B 站 UP 主与米游社/NGA 抓取绝区零攻略视频与长帖，经「语音识别 + 画面字幕 OCR + 三路交叉校验」后，
由本地大模型整理成结构化笔记。**纯只读接口、零第三方依赖（Python 标准库即可）**，可直接给任意 Agent 调用。

数据来源清单见文末 [数据来源](#数据来源)，所有条目均保留原始 `url` 与作者署名。

## 快速开始

```bash
# 1. 拉取后直接查询（无需安装任何依赖，Python 3.10+）
python agent_api.py stats
python agent_api.py search "月城柳 配队" --limit 5
python agent_api.py list videos --limit 10
python agent_api.py get video BV1r5q9YXECT
python agent_api.py get doc 71061365
```

所有命令输出 **JSON**（UTF-8），字段稳定，可直接 `json.loads`。

## 数据内容

| 文件 | 说明 |
|---|---|
| `kb/videos.db` | SQLite：videos / segments / documents / images / knowledge 五张表 + 全文索引 |
| `kb/md/*.md` | 每条视频/帖子一份 Markdown 笔记（摘要、章节、养成推荐、完整文字稿） |
| `kb/md/*.json` | 结构化原始结果（summary、字幕、语音稿、关键画面说明） |
| `kb/images/*.jpg` | 攻略帖配图（长图材料表已用 OCR 转成 Markdown 表格） |
| `agent_api.py` | Agent 调用入口（只读，JSON 输出） |

## 接口约定

### `stats`
```json
{"videos": 196, "documents": 19, "images": 38, "segments": 696, "uploaders": ["卡特亚", "打游戏的老二", "..."]}
```
`uploaders` 为全部 23 位 UP 主的完整列表。

### `search`
```json
{"query": "音擎", "count": 5, "results": [
  {"kind": "doc|video|segment|image", "id": "66330179", "title": "...",
   "url": "...", "snippet": "...", "path": "kb/md/xxx.md", "t": 123}
]}
```
- `kind=segment` 是视频字幕命中，`t` 为秒数
- `kind=image` 是配图/长图 OCR 命中

### `get doc <source_id>`
返回 `title / url / author / version / summary / meta / body / images[] / path`。
`meta` 里含 `build`（音擎 S/A、驱动盘、主词条、副词条、配队、面板）。

### `get video <bvid>`
返回 `summary`（章节/实体/养成）、`transcript`（字幕时间轴）、`frame_notes`（画面说明）。

### `list videos|docs`
按入库时间倒序的索引。

## 路径约定

接口返回的 `path` 全部是**包内相对路径**，Agent 读取时拼上仓库根目录即可，跨机器无需改配置。

## 给 Agent 的提示词建议

> 需要查询绝区零角色攻略、音擎/驱动盘推荐、配队、机制数值时，调用 `agent_api.py search "<关键词>"`；
> 命中后按 `kind` 用 `get` 取全文。回答时引用 `url` 与 `path`，不确定的内容标注来源。

## 重新生成

知识库由同仓库的采集脚本维护（`kb.py` / `pipeline.py`，需本地模型与 ffmpeg，不随包分发）：

```bash
python kb.py batch          # 批量采集/重跑
python kb.py refresh        # 按缓存重跑已入库视频
python kb.py audit          # 体检：缺养成推荐、字幕覆盖偏低等
python pack_kb.py           # 重新打包 dist/video-kb-agent-YYYYMMDD.zip
```

## 数据来源

共 216 条原始资料：B 站视频 196 条、米游社长帖 18 篇、NGA 长帖 1 篇。每条记录的 `url` 字段均可回溯原帖。

### B 站 UP 主（196 条视频 / 23 位）

| UP 主 | 视频数 |
|---|---|
| 打游戏的老二 | 79 |
| 卡特亚 | 76 |
| 绝区零（官方） | 12 |
| 紫罗兰打烊了 | 3 |
| 游戏大猪猪 | 3 |
| 毕加丶 | 3 |
| 一丁尼摸摸夏老板 | 3 |
| Spzy暖光 | 2 |
| 黑桐谷歌 | 1 |
| 问肯局长是不是基 | 1 |
| 老猫不是猫CC | 1 |
| 老沐ocean | 1 |
| 缇w | 1 |
| 绝区一啊 | 1 |
| 热心网友阿言 | 1 |
| 波波獭_ | 1 |
| 水草之锅 | 1 |
| 尘游ACG | 1 |
| 好きな二次元 | 1 |
| 喵森凛 | 1 |
| 凯诺Kaino_Violet | 1 |
| 代號35 | 1 |
| 今天玩什么呢 | 1 |

### 米游社（18 篇长帖）

離風霜、猫冬、涡轮陈十四、欺枫、欧临、时歌timesong、庄生晓梦r、奇奇嚯嚯、墨小菊ぃ、喵喵菌儿、
别化骨、东欧不欧、一位绅士的狼、hsnbdh、MercedeSnow、Lincarry丶、LeaveOutAllTheRest、HOSHIMI流萤烧开水

### NGA（1 篇长帖）

《[攻略] 老玩家给新手的配队、自选建议：小月卡和氪金》（`doc id 47214856`）

## 许可与来源

内容版权归原作者（B 站 UP 主 / 米游社 / NGA 作者）所有，本仓库仅保存为个人学习用途的结构化笔记，转载内容请注明原链接。
