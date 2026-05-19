# CHANGELOG

## [0.1.0] - 2026-05-16

### 阶段 1：项目基础结构

- 创建项目目录结构
- 添加 docker-compose.yml（PostgreSQL、Redis、MinIO）
- 添加 .env.example
- 添加 README.md 初稿
- 添加 docs/project_overview.md
- 添加 docs/legal_clean_room_note.md
- 添加 docs/commercial_compliance_checklist.md
- 添加 docs/provider_integration_roadmap.md
- 添加 CHANGELOG.md
- 添加 .gitignore

### 阶段 2：后端基础

- 创建 backend/requirements.txt
- 创建 backend/app/main.py（FastAPI 入口 + /health 接口）
- 创建 backend/app/core/config.py（.env 配置读取，所有配置项不写死）
- 创建 backend/app/core/__init__.py
- 创建 backend/README.md
- /health 接口测试通过，返回 {"status":"ok","version":"0.1.0"}

### 阶段 3：数据库和用户

- 创建 SQLAlchemy 数据库连接（db/session.py, db/base.py）
- 创建 4 个 ORM 模型：User, GenerationBatch, GenerationTask, ProviderConfig
- 创建 JWT 鉴权依赖（api/deps.py）
- 创建登录接口 POST /api/auth/login 和 GET /api/auth/me
- 创建 admin/operator 角色权限控制
- 创建数据库初始化脚本（scripts/init_db.py）
- 修复 Docker Desktop WSL2 环境下 localhost 无法连接 PostgreSQL 的问题
- 修复 passlib 与 bcrypt 5.x 不兼容，改用 bcrypt 直接处理密码
- Docker Compose Redis 端口从 6379 改为 6380（Docker Desktop 占用 6379）
- 登录接口测试通过：admin/change_me_please 成功获取 JWT token

### 阶段 4：Provider 抽象层

- 创建 ImageGenerationRequest / ImageGenerationResult 数据模型
- 创建 BaseImageProvider 抽象基类（统一 generate_image 接口）
- 创建 MockProvider 完整实现（生成 jpg/png/webp 测试图）
- 创建 ComfyUIProvider 骨架（TODO + NotImplementedError）
- 创建 OpenAIImageProvider 预留骨架（接入前需确认商用授权）
- 创建 GeminiImageProvider 预留骨架
- 创建 JimengProvider 预留骨架（禁止使用非官方 API）
- 创建 KlingProvider 预留骨架
- 创建 ProviderFactory（按名称创建 Provider，支持注册扩展）
- 修复 Python 3.9 不支持 `dict | None` 语法（添加 `from __future__ import annotations`）
- 修复 MockProvider Pillow JPG 格式映射问题
- MockProvider 验证通过：jpg/png/webp 三种格式均可正常生成

### 阶段 5：MinIO 和图片上传

- 创建 MinIO 客户端单例（utils/minio_client.py）
- bucket 自动创建：raw-images, processed-images, generated-images, exports
- 创建 POST /api/assets/upload 接口
- 上传校验：文件类型（jpg/png/webp）、后缀、大小限制
- UUID 安全文件名，防止覆盖和路径穿越
- 返回预签名 URL
- 修复 Docker Desktop 占用 MinIO 端口（9000/9001 → 9002/9003）
- 上传接口测试通过：jpg 上传成功，txt 被拒绝，无认证被 401

### 阶段 6：图片预处理

- 创建 image_preprocess_service.py
- EXIF 方向自动修复（手机拍照横竖问题）
- RGBA/P/CMYK/L 等各种模式 → RGB 转换
- 透明通道自动铺白底（可配置背景色）
- 坏图/截断文件检测（Pillow verify）
- 大图自动等比缩小（长边限制 2048px + 总像素限制）
- 不会拉伸变形（始终等比缩放）
- 预处理图保存为 PNG 格式
- 所有错误信息均为中文新手友好提示
- 测试通过：正常图、超大图、透明图、损坏图、不存在文件

### 图生图 + AI生图 功能

**后端：**
- 创建 POST /api/ai-image/generate 接口
- 支持两种模式：image_to_image（图生图）、ai_generate（AI生图）
- 图生图：用户上传参考图，系统基于参考图生成新电商图
- AI生图：用户上传服装图 + 自定义提示词，系统生成电商模特图
- 不填提示词时自动使用系统默认电商提示词
- 上传校验、图片预处理、Provider 调用、MinIO 上传全流程
- 无效 mode 返回 400 错误
- 接口测试通过：两种模式均返回成功结果

**前端：**
- 创建 React + Vite 前端项目
- 登录页：用户名/密码登录，JWT token 管理
- AI 生成页：双 Tab 切换（AI生图 / 图生图）
- 图片上传组件：拖拽/点击上传，预览，类型/大小校验
- 风格提示词快捷按钮（韩系街拍、高级感棚拍等 8 种预设）
- 输出格式选择（jpg/png/webp）
- 生成按钮 loading 状态 + 禁止重复提交
- 结果展示：生成图 + 下载 + 重新生成 + 信息面板
- Vite proxy 转发到后端，避免跨域问题

### 批量生成 + 图生图双图源 + Zip 下载

**后端（重写）：**
- 新增 `POST /api/ai-image/generate-batch`：核心批量接口
  - AI生图：多张服装图片，每张独立生成
  - 图生图：商品图列表 × 效果图列表 = 全组合生成
- 新增 `POST /api/ai-image/download-zip`：批量 zip 下载
- `POST /api/ai-image/generate` 保留向后兼容

**前端（重写）：**
- AI生图模式：单上传区，支持多选文件
- 图生图模式：双上传区（商品图 + 效果图），均支持多选
- 显示组合预览（N×M 张结果图）
- 结果网格展示（自适应列数）
- 单张下载 + 一键 zip 批量下载
- 失败项单独标记，不影响成功项

**测试结果：**
| 测试 | 结果 |
|------|------|
| AI生图 2 张 | 2 成功 0 失败 |
| 图生图 2×2 | 4 成功 0 失败 |
| Zip 下载 | 200 OK, 15588 bytes |

### 异步任务 + ComfyUI + 图片标准化 + 前端重设计

**后端（Celery 异步）：**
- 创建 Celery app + worker（app/workers/celery_app.py）
- 创建 generate_image_task（预处理→Provider→标准化→上传→更新DB）
- 创建 process_batch_tasks（批量分发 + 计数更新）
- API 改为异步分发：批量提交立即可返回，后台 Celery 执行
- 新增轮询接口：GET /batches/{id}、GET /tasks/{id}
- 新增批次列表：GET /batches
- 新增重试接口：POST /batches/{id}/retry-failed
- Celery 自动重试（max 2 次，delay 30s）

**ComfyUI Provider：**
- 完整实现：上传图片→提交 workflow→轮询 history→下载输出
- 读取 comfy-workflows/*.json 模板
- 读取 workflow_node_config.json 节点 ID 映射
- 自动替换 prompt/seed/size/input_image
- 错误分类：comfyui_offline/timeout/generation_error
- 创建默认 SDXL workflow 模板 + 节点配置

**图片标准化服务（阶段 7）：**
- image_normalize_service.py
- 支持 contain/crop 两种缩放模式
- 支持 jpg/png/webp 输出
- RGBA→RGB 透明铺底
- 不拉伸变形（始终等比缩放）
- Celery 任务集成标准化步骤

**前端重设计（参考 musegate.tech）：**
- 暗色主体 + 白色卡片 + 紫蓝渐变强调
- 右侧主内容区 + 左侧固定导航栏
- 圆角设计系统（8/12/16/24px + 全圆按钮）
- 现代化登录页（居中卡片 + 径向渐变背景）
- 双栏上传布局（图生图：商品图 + 效果图）
- 风格标签圆角药片按钮
- 输出格式药片选择器
- 批次统计面板（总数/成功/失败/处理中）
- 生成进度条（渐变填充）
- 结果卡片网格（hover 上浮 + 状态色条）
- 失败/处理中/排队中状态覆盖层
- 自适应：移动端隐藏侧栏

### 阶段 11：批量导出

**后端：**
- 新增 `POST /api/batches/{batch_id}/export`：导出批次为 zip + CSV 报告
- 新增 `GET /api/exports/{export_key}/download`：流式下载导出文件
- CSV 报告含 22 个字段（batch_id, task_id, sku_id, status, quality_score 等）
- zip 内文件名保留 sku_id + 真实后缀
- 标准化图优先，生成图为备选
- 导出文件上传到 MinIO exports bucket
- 预签名下载 URL 24h 有效

**前端：**
- 管理员批次列表新增"导出zip"按钮（仅在有成功任务时显示）
- api.js 新增 `exportBatch()` / `downloadExport()` 方法

**测试：**
- 无成功任务时返回清晰中文错误："该批次没有成功的任务可以导出"

### 前端重设计 v2：无需登录 + 高级 SaaS 视觉

**核心变化：**
- 免登录使用：用户无需登录即可上传图片和生成
- 后端 `optional_user` 依赖：generate 接口支持可选认证
- 单页布局：Hero → 工作台 → 案例 → 流程 → Footer

**设计系统：**
- 浅色高级 SaaS 风格（米白背景 + 白色卡片）
- 紫蓝渐变强调色（#5b4cc4 → #a78bfa）
- 玻璃拟态导航栏（backdrop-filter: blur）
- 圆角设计（8/12/16/24px + 全圆按钮）
- 轻阴影系统（sm/md/lg/glow 四级）
- Inter + PingFang SC 字体栈

**页面结构：**
- Navbar：Logo + 导航 + 登录按钮（弱入口）+ 立即体验
- Hero：徽章 + 标题 + 渐变文字 + 双按钮 + Before/After 预览卡片
- Workspace：左面板（模式切换 + 上传 + 风格标签 + 提示词 + 格式选择 + 生成按钮）+ 右预览区（空状态/结果网格/进度条）
- Cases：5 个 Before/After 案例卡片
- Steps：3 步流程说明
- Footer：深色简洁 Footer

**交互优化：**
- 无提示词时自动使用默认电商提示词
- 内置 negative prompt
- 风格快捷标签 10 个（圆角药片按钮）
- 输出格式药片选择器
- 生成进度条 + 实时轮询统计
- 失败任务可重试
- 结果网格 + 单张下载 + zip 打包
- 登录弹窗（不阻断主流程）

**技术变更：**
- 删除独立 LoginPage / GeneratePage / ImageUploader 组件文件
- 全部内联到 App.jsx（单文件 ~420 行，含所有子组件）
- api.js 简化适配免登录
- 后端 deps.py 新增 optional_user 依赖
