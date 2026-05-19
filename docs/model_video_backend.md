# 模特视频后端流程文档

版本：v1.0  
更新时间：2026-05-17

---

## 概述

模特视频功能允许用户上传服装图片，选择模特模板和动作场景，系统异步生成短视频（3-8 秒），用于电商展示、社交媒体等场景。

---

## 系统架构

```
用户 → FastAPI → Celery → Provider → MinIO
                    ↓
                PostgreSQL
```

---

## 数据库表

### model_video_jobs

模特视频任务表。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| user_id | UUID | 用户 ID（外键） |
| input_asset_id | UUID | 输入图片资产 ID（外键） |
| title | String | 任务标题 |
| status | String | 任务状态 |
| model_template_id | String | 模特模板 ID |
| video_type | String | 视频类型 |
| scene_style | Text | 场景风格描述 |
| motion_preset | String | 动作预设 |
| duration_seconds | Integer | 视频时长（秒） |
| aspect_ratio | String | 宽高比 |
| width | Integer | 输出宽度 |
| height | Integer | 输出高度 |
| fps | Integer | 帧率 |
| prompt | Text | 生成 prompt |
| negative_prompt | Text | 负面 prompt |
| provider | String | Provider 名称 |
| workflow_template | String | Workflow 模板 |
| workflow_version | String | Workflow 版本 |
| seed | Integer | 随机种子 |
| retry_count | Integer | 重试次数 |
| max_retries | Integer | 最大重试次数 |
| error_code | String | 错误代码 |
| error_message | Text | 错误信息 |
| idempotency_key | String | 幂等性 key |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |
| started_at | DateTime | 开始时间 |
| finished_at | DateTime | 完成时间 |

**索引**：
- `idx_video_user_status` (user_id, status)
- `idx_video_idempotency` (user_id, idempotency_key) UNIQUE

### model_video_results

模特视频结果表。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| job_id | UUID | 任务 ID（外键） |
| user_id | UUID | 用户 ID（外键） |
| video_asset_id | UUID | 视频资产 ID（外键） |
| cover_asset_id | UUID | 封面图片资产 ID（外键） |
| duration_seconds | Float | 实际视频时长 |
| width | Integer | 视频宽度 |
| height | Integer | 视频高度 |
| fps | Integer | 帧率 |
| file_size | Integer | 文件大小（字节） |
| status | String | 状态 |
| quality_note | Text | 质量评估 |
| compliance_note | Text | 合规评估 |
| created_at | DateTime | 创建时间 |

---

## API 流程

### 1. 创建任务

**接口**：`POST /api/user/model-videos/jobs`

**流程**：

1. **认证校验**
2. **输入校验**
   - 校验 input_asset_id 是否属于当前用户
   - 校验 fps 是否在允许范围（16, 24, 30）
   - 校验 aspect_ratio 是否在允许范围（9:16, 1:1, 4:5, 16:9）
   - 校验 duration_seconds 是否在 3-8 秒范围内

3. **合规检查**
   - 检查 prompt 和 negative_prompt 是否包含敏感词
   - 如果违规，返回 `CONTENT_VIOLATION` 错误

4. **幂等性检查**
   - 如果提供了 idempotency_key
   - 查询是否已存在相同 (user_id, idempotency_key) 的任务
   - 如果存在，返回已有任务信息

5. **创建任务记录**
   - 插入 model_video_jobs 表
   - 状态设为 `queued`

6. **提交到 Celery 队列**
   - 调用 `generate_model_video_job.delay(job_id)`

7. **返回响应**

---

### 2. 查询任务列表

**接口**：`GET /api/user/model-videos/jobs`

**流程**：
1. 认证校验
2. 查询数据库（过滤 user_id）
3. 分页返回

---

### 3. 查询任务详情

**接口**：`GET /api/user/model-videos/jobs/{job_id}`

**流程**：
1. 认证校验
2. 查询任务
3. 权限校验
4. 查询输入资产
5. 查询视频结果
6. 返回详情（包含视频 URL 和封面 URL）

---

### 4. 重试任务

**接口**：`POST /api/user/model-videos/jobs/{job_id}/retry`

**流程**：
1. 认证校验
2. 查询任务
3. 权限校验
4. 状态校验（只能重试 `failed` 任务）
5. 重试次数校验
6. 更新状态为 `queued`
7. 重新提交到 Celery 队列

---

### 5. 取消任务

**接口**：`POST /api/user/model-videos/jobs/{job_id}/cancel`

**流程**：
1. 认证校验
2. 查询任务
3. 权限校验
4. 状态校验（只能取消 `queued` 或 `processing` 任务）
5. 更新状态为 `cancelled`

---

## Celery 任务流程

### generate_model_video_job(job_id)

**流程**：

1. **查询任务**
   - 从数据库查询 model_video_jobs

2. **更新状态为 processing**
   - status = `processing`
   - started_at = 当前时间

3. **查询输入资产**
   - 从数据库查询 assets

4. **下载输入图片**
   - 从 MinIO 下载到临时目录

5. **构建 prompt**
   - 如果用户提供了自定义 prompt，使用用户 prompt
   - 否则，根据 video_type 和 motion_preset 生成默认 prompt
   - 示例：`"professional male model wearing the uploaded menswear item, slow turn, ecommerce product video, realistic fabric texture"`

6. **调用 Provider**
   - 创建 Provider 实例（MockVideoProvider 或 ComfyUIVideoProvider）
   - 构建 VideoProviderRequest
   - 调用 `provider.generate(request)`
   - 获取 VideoProviderResult

7. **检查 Provider 结果**
   - 如果 success = False，抛出异常

8. **上传视频文件**
   - 上传到 MinIO (bucket: generated-images)
   - 获取文件大小
   - 创建 Asset 记录（asset_type: video）

9. **上传封面图片**
   - 如果 Provider 返回了封面图片
   - 上传到 MinIO
   - 创建 Asset 记录（asset_type: video_cover）

10. **创建 ModelVideoResult 记录**
    - 记录 video_asset_id 和 cover_asset_id
    - 记录视频元数据（duration, width, height, fps, file_size）

11. **清理临时文件**

12. **更新任务状态为 succeeded**
    - status = `succeeded`
    - finished_at = 当前时间

13. **异常处理**
    - 如果发生异常：
      - status = `failed`
      - error_code = 错误代码
      - error_message = 错误信息
      - retry_count += 1
      - 如果 retry_count < max_retries，延迟 60 秒后自动重试

---

## Provider 接口

### BaseVideoProvider

**方法**：`generate(request: VideoProviderRequest) -> VideoProviderResult`

**VideoProviderRequest**：
```python
{
    "input_image_path": str,
    "model_template_id": str,
    "prompt": str,
    "negative_prompt": Optional[str],
    "duration_seconds": int,
    "width": int,
    "height": int,
    "fps": int,
    "seed": Optional[int],
    "workflow_template": Optional[str],
    "node_config": Optional[dict]
}
```

**VideoProviderResult**：
```python
{
    "success": bool,
    "output_video_path": Optional[str],
    "cover_image_path": Optional[str],
    "provider_job_id": Optional[str],
    "raw_metadata": Optional[dict],
    "error_code": Optional[str],
    "error_message": Optional[str]
}
```

---

## Provider 实现

### MockVideoProvider

**用途**：测试和开发

**实现**：
- 生成占位视频文件（实际是空文件，写入 "MOCK_VIDEO_FILE"）
- 生成封面图片（使用 Pillow 创建纯色背景图片）
- 在封面上绘制文本（"Video Cover"）

### ComfyUIVideoProvider

**用途**：生产环境

**实现**：
- 加载 workflow JSON 模板
- 替换节点参数
- 调用 ComfyUI API（视频生成节点）
- 轮询任务状态
- 下载生成的视频和封面

---

## 视频参数说明

### 宽高比 (aspect_ratio)

| 宽高比 | 尺寸示例 | 用途 |
|--------|---------|------|
| 9:16 | 1080x1920 | 抖音、快手、Instagram Stories |
| 1:1 | 1080x1080 | Instagram Feed |
| 4:5 | 1080x1350 | Instagram Feed（竖屏） |
| 16:9 | 1920x1080 | YouTube、B站 |

### 帧率 (fps)

| 帧率 | 用途 |
|------|------|
| 16 | 低质量、快速生成 |
| 24 | 标准电影帧率 |
| 30 | 高质量、流畅 |

### 时长 (duration_seconds)

- 最小：3 秒
- 最大：8 秒
- 推荐：5 秒（电商短视频）

---

## 模特模板

### male_model_001

- 类型：男模
- 身高：180cm
- 体型：标准
- 风格：商务休闲

### male_model_002

- 类型：男模
- 身高：185cm
- 体型：健壮
- 风格：运动休闲

### male_model_003

- 类型：男模
- 身高：175cm
- 体型：瘦削
- 风格：时尚潮流

---

## 动作预设

### standing

- 描述：站立展示
- 时长：3-5 秒
- 适用：产品展示

### slow_turn

- 描述：慢速转身
- 时长：5-8 秒
- 适用：全方位展示

### walking

- 描述：走路展示
- 时长：5-8 秒
- 适用：动态展示

### pose_change

- 描述：换姿势
- 时长：5-8 秒
- 适用：多角度展示

### detail_zoom

- 描述：细节缩放
- 时长：3-5 秒
- 适用：细节特写

---

## 安全措施

1. **用户数据隔离**
   - 所有查询都过滤 user_id
   - 下载接口校验资产所有权

2. **合规检查**
   - 检查 prompt 是否包含敏感词
   - 不允许生成名人脸
   - 不允许品牌仿冒

3. **幂等性保护**
   - 使用 idempotency_key 防止重复提交

4. **重试控制**
   - 最大重试次数：2 次
   - 重试延迟：60 秒

5. **文件大小限制**
   - 最大视频文件：500MB

---

## 错误处理

### 常见错误

| 错误代码 | 说明 | 处理方式 |
|---------|------|---------|
| RESOURCE_NOT_FOUND | 资产不存在 | 检查 input_asset_id |
| CONTENT_VIOLATION | 内容违规 | 修改 prompt |
| INVALID_TASK_STATE | 任务状态不允许操作 | 检查任务状态 |
| TASK_RETRY_LIMIT_EXCEEDED | 重试次数超限 | 联系管理员 |
| MOCK_VIDEO_ERROR | Mock Provider 错误 | 检查临时目录权限 |

---

## 性能优化

1. **视频生成时间**
   - Mock Provider：< 5 秒
   - ComfyUI Provider：30-120 秒（取决于时长和分辨率）

2. **并发控制**
   - Celery worker 数量：4-8
   - 每个 worker 同时处理 1 个视频任务

3. **存储优化**
   - 视频压缩：H.264 编码
   - 封面图片：JPEG 格式，质量 92

---

## 监控指标

1. **任务成功率**
   - 目标：> 95%

2. **平均生成时间**
   - Mock Provider：< 5 秒
   - ComfyUI Provider：< 120 秒

3. **重试率**
   - 目标：< 5%

4. **存储使用量**
   - 每个视频：5-50MB
   - 每个封面：100-500KB

---

## 未来扩展

1. **更多模特模板**
   - 女模
   - 儿童模特
   - 不同体型

2. **更多动作预设**
   - 跳跃
   - 旋转
   - 手势

3. **视频编辑功能**
   - 添加文字
   - 添加音乐
   - 添加特效

4. **批量生成**
   - 一次上传多张图片
   - 生成多个视频

5. **视频拼接**
   - 多个视频拼接成一个
   - 添加转场效果
