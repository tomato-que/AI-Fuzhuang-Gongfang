# 用户端 API 接口文档

版本：v1.0  
更新时间：2026-05-17

---

## 认证

所有用户端接口都需要 JWT 认证。

**请求头**：
```
Authorization: Bearer <access_token>
```

---

## 智能改款接口

### 1. 创建智能改款任务

**接口**：`POST /api/user/restyle/jobs`

**请求体**：
```json
{
  "input_asset_id": "asset-uuid",
  "title": "黑色夹克改成春夏浅色款",
  "garment_category": "jacket",
  "restyle_type": "color_and_style",
  "target_style": "lightweight spring summer casual menswear",
  "target_color": "beige",
  "fabric_description": "light cotton blend fabric",
  "keep_elements": [
    "original silhouette",
    "front zipper",
    "pocket position"
  ],
  "change_elements": [
    "change color to beige",
    "make fabric lighter",
    "make style more spring summer"
  ],
  "avoid_elements": [
    "do not change logo",
    "do not add extra patterns"
  ],
  "output_count": 4,
  "width": 1200,
  "height": 1600,
  "provider": "mock",
  "idempotency_key": "optional-uuid"
}
```

**字段说明**：
- `input_asset_id` (必填): 输入图片资产 ID
- `title` (必填): 任务标题，1-300 字符
- `garment_category` (必填): 服装类别（jacket, coat, shirt, t_shirt, sweater, pants, jeans, shorts, suit, other）
- `restyle_type` (必填): 改款类型（color, fabric, collar, sleeve, fit, style, color_and_style, detail, custom）
- `target_style` (可选): 目标风格描述，最多 1000 字符
- `target_color` (可选): 目标颜色，最多 100 字符
- `fabric_description` (可选): 面料描述，最多 1000 字符
- `keep_elements` (可选): 保留元素列表，最多 10 项，每项最多 200 字符
- `change_elements` (可选): 改变元素列表，最多 10 项，每项最多 200 字符
- `avoid_elements` (可选): 避免元素列表，最多 10 项，每项最多 200 字符
- `output_count` (可选): 输出图片数量，1-6，默认 4
- `width` (可选): 输出宽度，512-2048，默认 1200
- `height` (可选): 输出高度，512-3072，默认 1600
- `provider` (可选): Provider 名称，默认 "mock"
- `idempotency_key` (可选): 幂等性 key，防止重复提交

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "queued",
    "message": "智能改款任务已创建"
  }
}
```

**错误响应**：
```json
{
  "success": false,
  "error": {
    "code": "CONTENT_VIOLATION",
    "message": "不允许生成名人相关内容：某某明星",
    "request_id": "request-uuid"
  }
}
```

---

### 2. 获取智能改款任务列表

**接口**：`GET /api/user/restyle/jobs`

**查询参数**：
- `page` (可选): 页码，默认 1
- `page_size` (可选): 每页数量，默认 20
- `status` (可选): 状态过滤（queued, processing, succeeded, failed, cancelled, rejected）

**成功响应**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "job_id": "job-uuid",
        "title": "黑色夹克改成春夏浅色款",
        "status": "succeeded",
        "garment_category": "jacket",
        "restyle_type": "color_and_style",
        "output_count": 4,
        "created_at": "2026-05-17T10:30:00Z",
        "finished_at": "2026-05-17T10:32:00Z"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

---

### 3. 获取智能改款任务详情

**接口**：`GET /api/user/restyle/jobs/{job_id}`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "succeeded",
    "title": "黑色夹克改成春夏浅色款",
    "garment_category": "jacket",
    "restyle_type": "color_and_style",
    "input_asset": {
      "asset_id": "input-asset-uuid",
      "preview_url": "/api/user/assets/input-asset-uuid/preview"
    },
    "results": [
      {
        "result_id": "result-uuid-1",
        "asset_id": "output-asset-uuid-1",
        "preview_url": "/api/user/assets/output-asset-uuid-1/preview",
        "download_url": "/api/user/assets/output-asset-uuid-1/download",
        "width": 1200,
        "height": 1600,
        "quality_note": "尺寸正常"
      }
    ],
    "error_message": null,
    "created_at": "2026-05-17T10:30:00Z",
    "finished_at": "2026-05-17T10:32:00Z"
  }
}
```

---

### 4. 重试失败的智能改款任务

**接口**：`POST /api/user/restyle/jobs/{job_id}/retry`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "queued",
    "message": "任务已重新提交"
  }
}
```

---

### 5. 取消智能改款任务

**接口**：`POST /api/user/restyle/jobs/{job_id}/cancel`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "cancelled",
    "message": "任务已取消"
  }
}
```

---

## 模特视频接口

### 1. 创建模特视频任务

**接口**：`POST /api/user/model-videos/jobs`

**请求体**：
```json
{
  "input_asset_id": "asset-uuid",
  "title": "黑色夹克男模走路展示视频",
  "model_template_id": "male_model_001",
  "video_type": "tryon_showcase",
  "scene_style": "clean ecommerce studio",
  "motion_preset": "slow_turn",
  "duration_seconds": 5,
  "aspect_ratio": "9:16",
  "width": 1080,
  "height": 1920,
  "fps": 24,
  "prompt": "professional male model wearing the uploaded menswear item, slow turn, ecommerce product video",
  "negative_prompt": "deformed body, distorted clothing, changed logo, flickering",
  "provider": "mock",
  "idempotency_key": "optional-uuid"
}
```

**字段说明**：
- `input_asset_id` (必填): 输入图片资产 ID
- `title` (必填): 任务标题，1-300 字符
- `model_template_id` (必填): 模特模板 ID
- `video_type` (必填): 视频类型（tryon_showcase, product_display, detail_closeup, ecommerce_short, custom）
- `scene_style` (可选): 场景风格描述，最多 1000 字符
- `motion_preset` (必填): 动作预设（standing, slow_turn, walking, pose_change, detail_zoom, custom）
- `duration_seconds` (可选): 视频时长（秒），3-8，默认 5
- `aspect_ratio` (可选): 宽高比（9:16, 1:1, 4:5, 16:9），默认 "9:16"
- `width` (可选): 输出宽度，512-2048，默认 1080
- `height` (可选): 输出高度，512-3072，默认 1920
- `fps` (可选): 帧率（16, 24, 30），默认 24
- `prompt` (可选): 自定义 prompt，最多 2000 字符
- `negative_prompt` (可选): 负面 prompt，最多 2000 字符
- `provider` (可选): Provider 名称，默认 "mock"
- `idempotency_key` (可选): 幂等性 key

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "queued",
    "message": "模特视频任务已创建"
  }
}
```

---

### 2. 获取模特视频任务列表

**接口**：`GET /api/user/model-videos/jobs`

**查询参数**：
- `page` (可选): 页码，默认 1
- `page_size` (可选): 每页数量，默认 20
- `status` (可选): 状态过滤

**成功响应**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "job_id": "job-uuid",
        "title": "黑色夹克男模走路展示视频",
        "status": "succeeded",
        "video_type": "tryon_showcase",
        "motion_preset": "slow_turn",
        "duration_seconds": 5,
        "created_at": "2026-05-17T10:30:00Z",
        "finished_at": "2026-05-17T10:35:00Z"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

---

### 3. 获取模特视频任务详情

**接口**：`GET /api/user/model-videos/jobs/{job_id}`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "succeeded",
    "title": "黑色夹克男模走路展示视频",
    "video_type": "tryon_showcase",
    "motion_preset": "slow_turn",
    "input_asset": {
      "asset_id": "input-asset-uuid",
      "preview_url": "/api/user/assets/input-asset-uuid/preview"
    },
    "result": {
      "video_asset_id": "video-asset-uuid",
      "cover_asset_id": "cover-asset-uuid",
      "video_url": "/api/user/assets/video-asset-uuid/download",
      "cover_url": "/api/user/assets/cover-asset-uuid/preview",
      "duration_seconds": 5.0,
      "width": 1080,
      "height": 1920,
      "fps": 24,
      "file_size": 12345678
    },
    "error_message": null,
    "created_at": "2026-05-17T10:30:00Z",
    "finished_at": "2026-05-17T10:35:00Z"
  }
}
```

---

### 4. 重试失败的模特视频任务

**接口**：`POST /api/user/model-videos/jobs/{job_id}/retry`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "queued",
    "message": "任务已重新提交"
  }
}
```

---

### 5. 取消模特视频任务

**接口**：`POST /api/user/model-videos/jobs/{job_id}/cancel`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "job_id": "job-uuid",
    "status": "cancelled",
    "message": "任务已取消"
  }
}
```

---

## 用户端资产接口

### 1. 获取资产列表

**接口**：`GET /api/user/assets`

**查询参数**：
- `page` (可选): 页码，默认 1
- `page_size` (可选): 每页数量，默认 20
- `asset_type` (可选): 资产类型过滤
- `source` (可选): 来源过滤

**成功响应**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "asset_id": "asset-uuid",
        "asset_type": "restyle_image",
        "source": "restyle",
        "filename": "restyle_xxx.jpg",
        "content_type": "image/jpeg",
        "file_size": 123456,
        "width": 1200,
        "height": 1600,
        "preview_url": "/api/user/assets/asset-uuid/preview",
        "download_url": "/api/user/assets/asset-uuid/download",
        "created_at": "2026-05-17T10:32:00Z"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

---

### 2. 预览资产

**接口**：`GET /api/user/assets/{asset_id}/preview`

**响应**：返回图片或视频封面的预签名 URL（重定向）

---

### 3. 下载资产

**接口**：`GET /api/user/assets/{asset_id}/download`

**响应**：返回文件的预签名 URL（重定向）

---

### 4. 删除资产

**接口**：`DELETE /api/user/assets/{asset_id}`

**成功响应**：
```json
{
  "success": true,
  "data": {
    "message": "资产已删除"
  }
}
```

---

## 错误码

| 错误码 | 说明 |
|--------|------|
| `AUTHENTICATION_ERROR` | 认证失败，请重新登录 |
| `PERMISSION_DENIED` | 权限不足 |
| `FILE_TOO_LARGE` | 文件过大 |
| `UNSUPPORTED_FILE_TYPE` | 不支持的文件类型 |
| `FILE_CORRUPTED` | 文件损坏 |
| `RESOURCE_NOT_FOUND` | 资源不存在 |
| `RESOURCE_ACCESS_DENIED` | 无权访问资源 |
| `TASK_ALREADY_EXISTS` | 任务已存在（幂等性） |
| `INVALID_TASK_STATE` | 任务状态不允许该操作 |
| `TASK_RETRY_LIMIT_EXCEEDED` | 任务重试次数已达上限 |
| `INVALID_INPUT` | 输入参数无效 |
| `CONTENT_VIOLATION` | 内容违规 |
| `SERVICE_UNAVAILABLE` | 服务暂时不可用 |
| `RATE_LIMIT_EXCEEDED` | 请求过于频繁 |

---

## 任务状态

| 状态 | 说明 |
|------|------|
| `queued` | 已创建，等待执行 |
| `processing` | 正在执行 |
| `succeeded` | 成功完成 |
| `failed` | 执行失败 |
| `cancelled` | 用户或管理员取消 |
| `rejected` | 因输入违规或不符合要求被拒绝 |

---

## 注意事项

1. **幂等性**：使用 `idempotency_key` 防止重复提交任务
2. **合规检查**：所有输入都会进行敏感词过滤
3. **权限校验**：只能访问自己的资产和任务
4. **文件大小**：单张图片最大 20MB
5. **输出数量**：智能改款最多 6 张，模特视频 1 个
6. **视频时长**：第一阶段限制 3-8 秒
7. **重试限制**：失败任务最多重试 2 次
