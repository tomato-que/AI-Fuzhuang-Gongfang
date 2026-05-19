# 后端安全与优化审查报告

**项目**: menswear-ai-studio  
**审查日期**: 2026-05-17  
**审查范围**: 用户端后端安全、数据隔离、接口设计、优化建议

---

## 1. 当前已具备的安全能力

### ✅ 已实现的安全措施

1. **密码哈希存储**
   - 使用 bcrypt 对密码进行哈希加密
   - 密码存储在 `hashed_password` 字段，不存明文
   - 位置: `app/api/auth.py` - `hash_password()` 和 `verify_password()`

2. **JWT 认证**
   - 使用 JWT token 进行用户认证
   - Token 包含 username、role、exp
   - 使用 jose 库进行 JWT 编解码
   - 位置: `app/api/deps.py` - `create_access_token()` 和 `get_current_user()`

3. **角色权限控制**
   - 支持 admin 和 operator 两种角色
   - 提供 `require_admin()` 和 `require_operator_or_admin()` 依赖
   - 位置: `app/api/deps.py`

4. **文件上传基础校验**
   - 校验 MIME 类型（image/jpeg, image/png, image/webp）
   - 校验文件后缀（.jpg, .jpeg, .png, .webp）
   - 校验文件大小（默认最大 20MB）
   - 使用 UUID 重命名文件，防止路径穿越
   - 位置: `app/api/assets.py`

5. **MinIO 密钥隔离**
   - MinIO 密钥存储在 `.env` 文件
   - 通过 `app/core/config.py` 读取
   - 前端不直接接触 MinIO 密钥

6. **CORS 配置**
   - 限制允许的前端域名
   - 位置: `app/main.py`

---

## 2. 当前缺失的安全能力

### ❌ 严重安全问题

1. **用户数据隔离缺失**
   - **问题**: 当前系统只有 admin/operator 角色，没有普通用户（user）角色
   - **风险**: 所有批次、任务、资产都没有绑定 `user_id`
   - **影响**: 无法实现用户端数据隔离，任何人都可以查看所有数据
   - **位置**: `app/models/batch.py`, `app/models/task.py`

2. **文件下载无权限校验**
   - **问题**: 当前没有文件下载接口，只有预签名 URL
   - **风险**: 如果直接返回 MinIO 预签名 URL，任何人获得 URL 都可以下载
   - **影响**: 用户可能访问其他用户的文件
   - **位置**: `app/api/assets.py` - 只有上传，没有下载接口

3. **批次和任务无用户绑定**
   - **问题**: `GenerationBatch` 只有 `created_by` 字段（字符串），没有 `user_id` 外键
   - **风险**: 无法通过数据库层面强制用户隔离
   - **影响**: 查询时无法过滤当前用户的数据
   - **位置**: `app/models/batch.py`, `app/models/task.py`

4. **接口无用户权限校验**
   - **问题**: `GET /api/batches` 和 `GET /api/batches/{id}` 使用 `optional_user`
   - **风险**: 未登录用户也可以查看所有批次和任务
   - **影响**: 数据泄露
   - **位置**: `app/api/batches.py`

5. **图片上传未验证文件内容**
   - **问题**: 只检查 MIME 和后缀，未使用 Pillow 打开图片验证
   - **风险**: 恶意文件伪装成图片上传
   - **影响**: 可能导致服务器漏洞
   - **位置**: `app/api/assets.py`

6. **未处理 EXIF 方向和元数据**
   - **问题**: 上传的图片未自动修复 EXIF 方向
   - **风险**: 图片显示方向错误
   - **影响**: 用户体验差
   - **位置**: `app/api/assets.py`

7. **未转换 RGB 模式**
   - **问题**: 未强制转换为 RGB
   - **风险**: CMYK 或其他模式图片可能导致处理失败
   - **影响**: 任务失败率高
   - **位置**: `app/api/assets.py`

8. **Provider 信息可能泄露**
   - **问题**: 任务详情返回 `provider_task_id`, `model_name`, `workflow_template` 等
   - **风险**: 暴露内部 Provider 配置
   - **影响**: 安全风险
   - **位置**: `app/api/batches.py` - `_task_detail()`

9. **ComfyUI 地址可能暴露**
   - **问题**: 错误信息可能包含 ComfyUI 地址或内部路径
   - **风险**: 暴露内部服务地址
   - **影响**: 安全风险
   - **位置**: 各 Provider 实现

10. **无 Rate Limiting**
    - **问题**: 没有请求频率限制
    - **风险**: 恶意用户可以大量提交任务
    - **影响**: 资源耗尽
    - **位置**: 全局缺失

11. **无 Idempotency Key**
    - **问题**: 没有幂等性保证
    - **风险**: 用户重复点击导致重复创建任务
    - **影响**: 资源浪费
    - **位置**: `app/api/batches.py`

12. **错误响应格式不统一**
    - **问题**: 使用 FastAPI 默认错误格式
    - **风险**: 前端难以统一处理错误
    - **影响**: 用户体验差
    - **位置**: 全局缺失

13. **成功响应格式不统一**
    - **问题**: 有的返回 `{"batch_id": ...}`, 有的返回 `{"success": true, "data": ...}`
    - **风险**: 前端难以统一处理
    - **影响**: 代码复杂度高
    - **位置**: 各接口

14. **日志可能泄露敏感信息**
    - **问题**: 未检查日志是否打印 token、密钥、完整 prompt
    - **风险**: 日志泄露
    - **影响**: 安全风险
    - **位置**: 全局缺失

15. **任务状态不统一**
    - **问题**: 使用 `pending`, `processing`, `success`, `failed` 等
    - **风险**: 状态名称不一致
    - **影响**: 代码维护困难
    - **位置**: `app/models/task.py`

---

## 3. 数据隔离是否完整

### ❌ 数据隔离严重缺失

**当前状态**: 
- 只有 admin/operator 角色，没有普通用户（user）角色
- 批次和任务没有 `user_id` 字段
- 所有接口都是管理员接口，没有用户端接口

**必须实现**:
1. 新增 `user` 角色，区分管理员和普通用户
2. `GenerationBatch` 表增加 `user_id` 字段（外键）
3. `GenerationTask` 表增加 `user_id` 字段（外键）
4. 新增 `assets` 表，记录所有文件，绑定 `user_id`
5. 所有查询接口必须过滤 `user_id`
6. 所有下载接口必须校验 `user_id`
7. admin 可以查看所有数据，user 只能查看自己的数据

---

## 4. 文件上传是否安全

### ⚠️ 部分安全，需要增强

**已实现**:
- ✅ 校验 MIME 类型
- ✅ 校验文件后缀
- ✅ 校验文件大小
- ✅ 使用 UUID 重命名
- ✅ 防止路径穿越

**缺失**:
- ❌ 未使用 Pillow 打开图片验证是否损坏
- ❌ 未自动修复 EXIF 方向
- ❌ 未自动转 RGB
- ❌ 未去除 EXIF 元数据
- ❌ 未限制图片尺寸（像素）
- ❌ 未限制图片总像素数

**建议**:
1. 使用 `PIL.Image.open()` 验证图片
2. 使用 `ImageOps.exif_transpose()` 修复方向
3. 强制转换为 RGB: `image.convert('RGB')`
4. 去除 EXIF: 保存时不传 `exif` 参数
5. 检查 `image.width * image.height` 是否超过限制

---

## 5. 下载接口是否有越权风险

### ❌ 严重风险：没有下载接口

**当前状态**:
- 只有上传接口 `POST /api/assets/upload`
- 返回预签名 URL，任何人获得 URL 都可以下载
- 没有权限校验

**必须实现**:
1. `GET /api/user/assets/{asset_id}/preview` - 返回图片预览
2. `GET /api/user/assets/{asset_id}/download` - 返回文件下载
3. 校验 `asset.user_id == current_user.id`
4. admin 可以下载所有文件
5. 可以返回短期签名 URL，但必须先校验权限

---

## 6. 任务接口是否有重复提交风险

### ❌ 有风险：无幂等性保证

**当前状态**:
- `POST /api/batches` 没有 `idempotency_key`
- 用户重复点击会创建多个相同批次

**必须实现**:
1. 请求体增加 `idempotency_key: str` 字段
2. 使用 Redis 缓存 `idempotency_key` -> `batch_id`
3. 相同 key 在 5 分钟内返回相同结果
4. 过期后允许重新创建

---

## 7. Celery 任务是否有状态不一致风险

### ⚠️ 有风险：缺少状态机校验

**当前状态**:
- 任务状态直接修改，没有状态机校验
- 可能出现非法状态跳转（如 `success` -> `pending`）

**必须实现**:
1. 定义状态机：`queued` -> `processing` -> `succeeded` / `failed`
2. 只允许合法状态跳转
3. 重试时检查 `retry_count < max_retries`
4. 取消时检查状态是否为 `queued` 或 `processing`

---

## 8. MinIO Key 是否可能泄露

### ✅ 基本安全，但需要增强

**当前状态**:
- MinIO 密钥存储在 `.env`
- 通过 `settings` 读取
- 前端不直接接触

**建议增强**:
1. 不要在日志中打印 MinIO 密钥
2. 不要在错误信息中返回 MinIO 地址
3. 预签名 URL 必须经过权限校验后生成
4. 考虑使用 IAM 角色而非固定密钥（生产环境）

---

## 9. ComfyUI 地址是否可能暴露

### ⚠️ 有风险：错误信息可能暴露

**当前状态**:
- ComfyUI 地址存储在 `.env`
- Provider 错误信息可能包含 ComfyUI 地址

**必须实现**:
1. Provider 错误信息必须简化
2. 不返回 `raw_response`
3. 不返回 ComfyUI 地址
4. 不返回内部节点 ID
5. 只返回用户可理解的错误信息

---

## 10. 日志是否可能暴露敏感信息

### ⚠️ 需要检查

**必须实现**:
1. 不打印 JWT token
2. 不打印 MinIO 密钥
3. 不打印完整 prompt（可以打印前 50 字符）
4. 不打印用户密码
5. 不打印 Provider API Key
6. 只打印 `task_id`, `batch_id`, `user_id`

---

## 11. 可以优化的数据库索引

### 建议增加索引

1. **users 表**
   - ✅ 已有: `username` (unique index)
   - 建议: `(role, is_active)` - 用于查询活跃用户

2. **generation_batches 表**
   - ✅ 已有: 无
   - 建议: `user_id` - 用于查询用户批次
   - 建议: `(user_id, status)` - 用于查询用户特定状态批次
   - 建议: `(user_id, created_at DESC)` - 用于分页查询

3. **generation_tasks 表**
   - ✅ 已有: `batch_id`, `status`
   - 建议: `user_id` - 用于查询用户任务
   - 建议: `(user_id, status)` - 用于查询用户特定状态任务
   - 建议: `(batch_id, status)` - 用于查询批次任务状态

4. **assets 表（新增）**
   - 建议: `user_id` - 用于查询用户资产
   - 建议: `(user_id, asset_type)` - 用于查询用户特定类型资产
   - 建议: `(user_id, created_at DESC)` - 用于分页查询

---

## 12. 可以优化的任务队列处理方式

### 建议优化

1. **批次任务分发**
   - 当前: `process_batch_tasks.delay(batch_id)` 一次性分发所有任务
   - 问题: 大批次可能导致队列阻塞
   - 建议: 分批分发，每次 10 个任务

2. **任务重试**
   - 当前: 手动重试
   - 建议: Celery 自动重试，配置 `autoretry_for` 和 `retry_backoff`

3. **任务超时**
   - 当前: 没有超时控制
   - 建议: 配置 `task_time_limit` 和 `task_soft_time_limit`

4. **任务优先级**
   - 当前: 所有任务同等优先级
   - 建议: VIP 用户任务优先级更高

---

## 13. 可以优化的大文件处理方式

### 建议优化

1. **流式上传**
   - 当前: 一次性读取文件到内存
   - 问题: 大文件可能导致内存溢出
   - 建议: 使用 `file.file` 流式读取

2. **分块上传**
   - 当前: 单次上传
   - 建议: 支持分块上传（multipart upload）

3. **视频处理**
   - 建议: 使用 ffmpeg 提取封面
   - 建议: 使用 ffmpeg 压缩视频
   - 建议: 异步处理，不阻塞上传接口

---

## 14. 可以优化的错误返回格式

### 建议统一格式

**当前**: FastAPI 默认错误格式
```json
{
  "detail": "错误信息"
}
```

**建议**: 统一错误格式
```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "用户可理解的错误信息",
    "request_id": "uuid"
  }
}
```

**实现方式**:
1. 自定义异常类 `APIException`
2. 全局异常处理器 `@app.exception_handler(APIException)`
3. 所有接口抛出 `APIException`

---

## 15. 可以优化的前后端接口设计

### 建议优化

1. **统一响应格式**
   - 成功: `{"success": true, "data": {}}`
   - 失败: `{"success": false, "error": {}}`

2. **分离管理端和用户端接口**
   - 管理端: `/api/admin/*`
   - 用户端: `/api/user/*`
   - 公共: `/api/auth/*`, `/api/system/*`

3. **RESTful 设计**
   - 使用标准 HTTP 方法（GET, POST, PUT, DELETE）
   - 使用标准 HTTP 状态码（200, 201, 400, 401, 403, 404, 500）
   - 资源命名使用复数（`/api/user/batches`, `/api/user/tasks`）

4. **分页查询**
   - 统一分页参数: `page`, `page_size`
   - 统一分页响应: `{"items": [], "total": 100, "page": 1, "page_size": 20}`

5. **过滤和排序**
   - 支持 `status`, `created_at_start`, `created_at_end` 等过滤参数
   - 支持 `sort_by`, `sort_order` 排序参数

---

## 总结

### 严重安全问题（必须立即修复）

1. ❌ 用户数据隔离缺失
2. ❌ 文件下载无权限校验
3. ❌ 批次和任务无用户绑定
4. ❌ 接口无用户权限校验
5. ❌ 无幂等性保证

### 重要安全问题（应尽快修复）

6. ⚠️ 图片上传未验证文件内容
7. ⚠️ Provider 信息可能泄露
8. ⚠️ ComfyUI 地址可能暴露
9. ⚠️ 错误响应格式不统一
10. ⚠️ 任务状态不统一

### 优化建议（可逐步实现）

11. 💡 增加数据库索引
12. 💡 优化任务队列处理
13. 💡 优化大文件处理
14. 💡 统一接口设计
15. 💡 增加 Rate Limiting

---

**下一步行动**:
1. 立即实现用户数据隔离
2. 新增用户端接口
3. 实现智能改款和模特视频模块
4. 补齐所有安全措施
5. 统一响应格式
6. 补齐文档
