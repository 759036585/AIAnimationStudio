# AI 漫剧全自动生产系统（AI Animation Studio）

> 一套可运行的多 Agent 漫剧生产平台：从故事创意 → 世界观 → 50 集大纲 → 分集剧本 → 分镜 → 角色/场景资产 → 视频镜头 → 配音 → 自动剪辑 → 质量审核 → 成片归档。
>
> 开箱即用：**无需任何 API Key 也能离线跑通完整链路**（Mock Provider），接入真实模型只需改环境变量 / 实现一个适配器。

---

## 界面预览

| 工作台 | 单集详情（剧本） |
|---|---|
| ![工作台](docs/screenshots/dashboard.png) | ![单集详情](docs/screenshots/episode.png) |

| 视频生产（镜头级） | 成片预览包 |
|---|---|
| ![视频生产](docs/screenshots/video.png) | ![预览包](docs/screenshots/preview.png) |

---

## 1. 快速开始

### 1.1 一键启动（Windows）

```powershell
.\scripts\start_all.ps1
```

### 1.2 分别启动（任意平台）

```bash
# 后端（首次会自动建 venv 并装依赖）
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt      # Windows
# backend/.venv/bin/python -m pip install -r backend/requirements.txt            # Linux/macOS
cd backend && ../backend/.venv/Scripts/python.exe -m uvicorn app.main:app --reload

# 前端
cd frontend && npm install && npm run dev
```

| 地址 | 说明 |
|---|---|
| http://localhost:5173 | Web 管理后台 |
| http://127.0.0.1:8000/docs | FastAPI 自动文档 |
| http://127.0.0.1:8000/api/system/providers | 当前模型通道 |

### 1.3 一键演示（命令行）

```bash
backend/.venv/Scripts/python.exe scripts/demo_run.py --episodes 5 --shots 24 --produce 1
```

约 30 秒内即可看到 `EP001` 从 0 跑到「COMPLETED」（24 个镜头、整集审核 PASS、发布素材包）。

### 1.4 Docker

```bash
docker compose up --build
# 前端 http://localhost:5173  后端 http://localhost:8000/docs
```

镜像内置 PostgreSQL 与 **ffmpeg**（有真实视频素材时可直接输出 MP4）。

### 1.5 运行测试

```bash
cd backend && .venv/Scripts/python.exe -m pytest tests -q
```

---

## 2. 已实现能力

### 2.1 Agent 团队（13 岗位）

| Agent | 任务类型 | 产出 |
|---|---|---|
| 总制片 Producer | `project.bootstrap` / `episode.run` / `batch.run` / `cost.report` | 计划、调度、风险、验收 |
| 世界观 Worldbuilding | `world.build` | Story Bible、势力、时间线 |
| 总编剧 Head Writer | `outline.generate` | 全剧分集大纲、篇章结构 |
| 分集编剧 Episode Writer | `episode.script` | 结构化单集剧本（含承接上集状态） |
| 角色设计 Character | `character.design` | 角色设定 + 参考图 + 固定音色 |
| 场景设计 Scene | `scene.design` | 场景设定 + 参考图 + 道具 |
| 分镜导演 Storyboard | `episode.storyboard` | 镜头表（景别/运镜/时长/资产引用） |
| 视频生成 Video | `shot.video` | 镜头视频 + 生成记录 + 成本 |
| 配音音频 Audio | `shot.audio` | 对白音频（角色固定音色） |
| 剪辑合成 Editor | `episode.render` | 成片 / 字幕 / 封面 / 渲染报告 |
| 质量审核 Quality | `*.review*` | 四级质检报告（可定位到镜头） |
| 成本管理 Cost | `cost.report` | 分类成本、单集成本、预算告警 |
| 发布运营 Publishing | `episode.publish` | 标题/简介/话题/封面文案（**不自动发布**） |

每个岗位都有独立提示词（[backend/app/prompts/skills.py](backend/app/prompts/skills.py)）、统一 JSON 输出、独立可测试的执行逻辑。

### 2.2 生产链路（单集）

```
episode.run
  → episode.script ──→ episode.review_script ──(不通过)──→ 带反馈重新编剧
        │(通过)
        ↓
  episode.storyboard ──→ episode.review_storyboard ──(不通过)──→ 重新分镜
        │(通过)
        ↓
  shot.video × N  ──→ shot.review ──(失败,≤3次)──→ 策略化返工(增强参考/简化动作)
  shot.audio × N
        │(全部通过 + 音频就绪)
        ↓
  episode.render ──→ episode.review ──(REWORK)──→ 只重跑问题镜头
        │(PASS)
        ↓
  episode.publish
```

### 2.3 工程能力

- **任务状态机**：PENDING / RUNNING / RETRY_WAIT / COMPLETED / FAILED / MANUAL_REVIEW / CANCELLED
- **指数退避重试**：`2^(attempt-1)`，超限进人工队列，不无限循环
- **幂等键**：重复投递不会重复扣费、重复生成
- **断点恢复**：服务重启后自动把 RUNNING 任务重新入队
- **分类并发**：剧本 3 / 分镜 5 / 视频 2 / 配音 5 / 渲染 2 / 审核 3（可配）
- **预算硬闸门**：达到总额自动暂停项目，所有调用落 `production_costs` 与 `model_calls`
- **资产版本化**：`media_assets` 记录版本、创建者、来源任务、审核状态
- **剧情记忆三层**：世界观（全局）/ 分集大纲（篇章）/ 单集状态（地点、事件、伏笔）
- **白名单工具**：Agent 只能执行 `registry.py` 中登记的任务类型

### 2.4 Web 管理后台（13 个页面）

工作台 · 项目管理 · 单集详情 · 剧本管理 · 人物资产 · 场景资产 · 分镜管理 · 视频生产 · 音频管理 · 剪辑中心 · 质量审核 · Agent 中心 · 成本中心

---

## 3. 目录结构

```
AIAnimationStudio/
├── backend/
│   ├── app/
│   │   ├── api/            # projects / episodes / shots / tasks / system
│   │   ├── agents/         # 13 个岗位 Agent + 任务注册表
│   │   ├── core/           # 配置、数据库、ID
│   │   ├── models/         # 15 张核心表
│   │   ├── prompts/        # 岗位提示词
│   │   ├── providers/      # LLM / 图像 / 视频 / 音频 适配层 + Mock
│   │   ├── schemas/        # 请求/响应模型
│   │   ├── services/       # 任务引擎、成本、记忆、存储、事件
│   │   ├── workflows/      # episode / project / batch 工作流
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/               # Vue 3 + Element Plus + ECharts
├── media/                  # 参考图、镜头、音频、成片（本地对象存储）
├── data/                   # SQLite 数据库
├── scripts/                # 一键启动、演示脚本
└── docker-compose.yml
```

---

## 4. 配置

复制 `.env.example` 为 `.env`（或设置环境变量）：

```env
LLM_PROVIDER=mock            # mock | openai（任意 OpenAI 兼容网关）
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_MODEL=gpt-4o-mini

IMAGE_PROVIDER=mock
VIDEO_PROVIDER=mock          # mock | seedance | kling | veo | wan
AUDIO_PROVIDER=mock

DATABASE_URL=sqlite+aiosqlite:///./data/studio.db
# DATABASE_URL=postgresql+asyncpg://studio:studio@localhost:5432/studio
```

> `LLM_MOCK_FALLBACK=true`：真实 LLM 超时时自动降级到 Mock，保证 50 集批量生产不会因单次超时中断。

---

## 5. 接入真实模型

### 5.1 LLM（零改造）

把 `LLM_PROVIDER=openai` + `LLM_BASE_URL` + `LLM_API_KEY` + `LLM_MODEL` 指向任意 OpenAI 兼容服务即可（OpenAI / DeepSeek / Qwen / 本地 vLLM）。所有 Agent 的 prompt 与 JSON Schema 已就绪。

### 5.2 视频（火山方舟 Seedance，已实现）

`VIDEO_PROVIDER=openai` 时走 [backend/app/providers/video.py](backend/app/providers/video.py) 的 `ArkVideoProvider`，已完整实现三步：

```
submit()    POST /contents/generations/tasks        → 拿任务 id
poll()      GET  /contents/generations/tasks/{id}   → 直到 succeeded
download()  content.video_url（24h 有效）→ 落盘 media/shots/*.mp4
```

- `VIDEO_RESOLUTION=720p`（2.0-fast 仅支持 480p/720p），`VIDEO_GENERATE_AUDIO=false`（项目另有独立配音，避免双音轨）
- 镜头时长自动规整到模型允许的 **4–15 秒整数**
- `reference_assets` 中的角色/场景参考图会转为 base64 data URI 作为**首帧图**，用于人物一致性；SVG 占位图不能作首帧，会自动退化为文生视频并记日志

### 5.3 图像 / TTS（火山方舟，已实现）

- 图像：`ArkImageProvider` → `POST /images/generations`（Seedream），负向提示词自动并入 prompt，签名 URL 立刻落盘
- 配音：`ArkAudioProvider` → `POST /contents/generations`（Seed-Audio 同步接口，**不是** OpenAI 的 `/audio/speech`）。音色用 `speaker://<音色ID>` 引用，`VOICES` 表把项目的 `zh_male_calm` 等预设映射到火山音色；台词塞不进镜头时长时自动提速

> 三个媒体通道失败都会抛出带供应商原文的 `ProviderError`，**不会静默退回 Mock 冒充真实产出**。

### 5.4 开通模型与连通性自检

`/models` 能列出某个模型 **≠ 已开通**。未开通会返回 `ModelNotOpen`，需先在方舟控制台「模型开通管理」开通。

开通后跑一遍自检，确认四个通道真正可用（图像/音频/视频真实计费，视频默认跳过）：

```bash
cd backend
.venv/Scripts/python.exe ../scripts/check_providers.py                # LLM + 图像 + 音频
.venv/Scripts/python.exe ../scripts/check_providers.py --with-video   # 含视频（数分钟）
.venv/Scripts/python.exe ../scripts/check_providers.py --only image   # 只测某一个
```

### 5.5 成本单价

`COST_*` 系列环境变量为 Mock 单价，接入真实供应商后按其账单单位配置，`production_costs` 会按实际调用量累加。

---

## 6. 与设计方案的对应关系（重要说明）

| 方案要求 | 本实现 | 说明 |
|---|---|---|
| LangGraph 编排 | 任务图 + 持久化状态机（`services/task_engine.py`） | 同等能力：有状态、可暂停、可恢复、可重试。Agent 与工作流已解耦，替换为 LangGraph 只需改引擎适配层 |
| Celery + Redis 队列 | 进程内调度 + DB 轮询 | 单机零依赖；接口一致（`enqueue` / `Step`），多机可换 Celery |
| PostgreSQL | 默认 SQLite（WAL），支持 PG | `DATABASE_URL` 切换即可，模型使用通用 JSON 类型 |
| 视频模型 | Mock 分镜帧 / 火山方舟 Seedance | 真实生成见 5.2，含首帧参考图、轮询与落盘 |
| FFmpeg 剪辑 | 逐镜头混流（配音补静音/截断）后无损拼接；无素材时输出预览包 | **绝不伪造 MP4**，`render_report.mode` 明确标注 |
| 视觉模型审核 | 规则引擎（结构/一致性/时长/引用） | 视觉一致性复核需接入 VLM，接口已预留 |
| 发布 | 只生成素材包 | 需人工确认授权，系统不对外发布 |

### 当前 Mock 模式下"视频/图片/音频"是什么

- 参考图/镜头帧：SVG 分镜帧（含镜号、运镜、动作描述），浏览器可直接预览
- 配音：纯 Python 合成的合法 WAV（不同角色不同基频，可播放、可试听）
- 成片：`EPxxx_preview.html` 分镜预览包 + `EPxxx.srt` 字幕 + `manifest.json`

---

## 7. 主要 API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/projects` | 创建项目（`auto_start` 立即启动） |
| GET | `/api/projects/{id}/overview` | 工作台聚合数据 |
| POST | `/api/projects/{id}/bootstrap` | 启动前期策划 |
| POST | `/api/projects/{id}/batch` | 批量投递 `{start,end}` |
| POST | `/api/projects/{id}/pause` / `resume` | 暂停 / 恢复 |
| GET | `/api/episodes/{id}` | 单集详情（剧本/镜头/质检/成片） |
| POST | `/api/episodes/{id}/run` | 生产/续跑 |
| POST | `/api/episodes/{id}/render` / `review` | 重合成 / 重审核 |
| POST | `/api/shots/{id}/regenerate` | 镜头级返工（`strategy`: strengthen_ref / simplify_motion） |
| POST | `/api/shots/{id}/approve` | 人工通过 |
| GET | `/api/projects/{id}/costs` `quality` `tasks` `events` | 成本 / 质检 / 任务 / 事件 |
| POST | `/api/tasks/{id}/retry` / `cancel` | 任务重试 / 取消 |

完整文档：http://127.0.0.1:8000/docs

---

## 8. 规模与成本

按方案：50 集 × 180s × 24 镜头 ≈ **1200 个镜头**。

- Mock 模式：单集约 ¥56（其中视频 ¥54 = 180s × ¥0.30/s 的**示例单价**），用于跑通流程与验证成本模型
- 真实成本 = 供应商实际单价 × 镜头时长 ×（1 + 返工率）；请以账单为准，`costs` 接口可直接导出分类明细
- 成本控制已内置：资产复用、先审后产、只返工问题镜头、预算硬阈值暂停

---

## 9. 已知限制 / 下一步

1. **真实媒体依赖方舟模型开通**——图像/视频/音频适配已实现，未开通时返回 `ModelNotOpen`，可用 `scripts/check_providers.py` 自检
2. 视觉一致性审核为规则级，建议接入 VLM 做人物/服装/场景比对
3. 进程内调度适合单机批量；多机部署请将 `task_engine` 替换为 Celery/Redis（`Step` 结构可直接映射）
4. 尚无用户体系与权限（单租户内网使用）
5. 3D 路线 B（Blender/Unreal）未实现，建议先验证路线 A 的一致性收益

---

## 10. 验收自检清单（对应方案 14.1 MVP）

- [x] 自动生成一集剧本
- [x] 自动拆解约 20–30 个镜头（默认 24）
- [x] 生成 2–4 个主要人物参考资产
- [x] 生成 2–3 个场景资产
- [x] 自动生成视频镜头（Mock 分镜帧；Seedance 真实 MP4 已接入）
- [x] 自动生成角色配音（Mock WAV；Seed-Audio 真实配音已接入，含音色映射与语速自适应）
- [x] 自动合成约 3 分钟成片（预览包 + 字幕；真实素材下输出带配音的 MP4，ffmpeg 由 imageio-ffmpeg 自带）
- [x] 自动检查人物一致性（规则级：引用完整性、资产绑定）
- [x] 自动统计实际生产费用
- [x] 能定位失败镜头并重新生成
