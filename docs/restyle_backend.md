# 智能改款后端流程文档

版本：v1.0  
更新时间：2026-05-17

---

## 概述

智能改款功能允许用户上传服装图片，选择改款方向（颜色、面料、领型、袖型、版型、风格等），系统异步生成多张候选改款图。

---

## 系统架构

```
用户 → FastAPI → Celery → Provider → MinIO
                    ↓
                PostgreSQL
```

---

## 数据库表

### restyle_jobs

智能改款任务表。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| user_id | UUID | 用户 ID（外键） |
| input_asset_id | UUID | 输入图片资产 ID（外键） |
| title | String | 任务标题 |
| status | String | 任务状态（queued, processing, succeeded, failed, cancelled, rejected） |
| garment_category | String | 服装类别 |
| restyle_type | String | 改款类型 |
| target_style | Text | 目标风格描述 |
| target_color | String | 目标颜色 |
| fabric_description | Text | 面料描述 |
| keep_elements | Text | 保留元素（JSON 数组） |
| change_elements | Text | 改变元素（JSON 数组） |
| avoid_elements | Text | 避免元素（JSON 数组） |
| prompt | Text | 生成 prompt |
| negative_prompt | Text | 负面 prompt |
| output_count | Integer | 输出图片数量 |
| width | Integer | 输出宽度 |
| height | Integer | 输出高度 |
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
- `idx_restyle_user_status` (user_id, status)
- `idx_restyle_idempotency` (user_id, idempotency_key) UNIQUE

### restyle_results

智能改款结果表。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| job_id | UUID | 任务 ID（外键） |
| user_id | UUID | 用户 ID（外键） |
| output_asset_id | UUID | 输出图片资产 ID（外键） |
| index | Integer | 结果索引（0, 1, 2, ...） |
| width | Integer | 图片宽度 |
| height | Integer | 图片高度 |
| status | String | 状态 |
| quality_note | Text | 质量评估 |
| compliance_note | Text | 合规评估 |
| created_at | DateTime | 创建时间 |

**索引**：
- `idx_restyle_result_job` (job_id, index)

---

## API 流程

### 1. 创建任务

**接口**：`POST /api/user/restyle/jobs`

**流程**：

1. **认证校验**
   - 验证 JWT token
   - 获取当前用户

2. **输入校验**
   - 校验 input_asset_id 是否属于当前用户
   - 校验参数格式和范围

3. **合规检查**
   - 检查 target_style 是否包含敏感词
   - 检查 keep_elements、change_elements、avoid_elements 是否包含敏感词
   - 如果违规，返回 `CONTENT_VIOLATION` 错误

4. **幂等性检查**
   - 如果提供了 idempotency_key
   - 查询是否已存在相同 (user_id, idempotency_key) 的任务
   - 如果存在，返回已有任务信息

5. **创建任务记录**
   - 插入 restyle_jobs 表
   - 状态设为 `queued`
   - 记录所有参数

6. **提交到 Celery 队列**
   - 调用 `generate_restyle_job.delay(job_id)`
   - 异步执行

7. **返回响应**
   - 返回 job_id 和状态

---

### 2. 查询任务列表

**接口**：`GET /api/user/restyle/jobs`

**流程**：

1. **认证校验**
2. **查询数据库**
   - 过滤 user_id = 当前用户
   - 可选：过滤 status
   - 分页查询
   - 按 created_at 降序排序
3. **返回列表**

---

### 3. 查询任务详情

**接口**：`GET /api/user/restyle/jobs/{job_id}`

**流程**：

1. **认证校验**
2. **查询任务**
   - 查询 restyle_jobs 表
   - 如果不存在，返回 404
3. **权限校验**
   - 如果 user_id != 当前用户 且 当前用户不是 admin
   - 返回 403
4. **查询输入资产**
   - 查询 assets 表
5. **查询结果**
   - 查询 restyle_results 表
   - 按 index 排序
6. **返回详情**
   - 包含输入资产信息
   - 包含所有结果图信息

---

### 4. 重试任务

**接口**：`POST /api/user/restyle/jobs/{job_id}/retry`

**流程**：

1. **认证校验**
2. **查询任务**
3. **权限校验**
4. **状态校验**
   - 只能重试 `failed` 状态的任务
   - 如果状态不是 `failed`，返回 `INVALID_TASK_STATE` 错误
5. **重试次数校验**
   - 如果 retry_count >= max_retries
   - 返回 `TASK_RETRY_LIMIT_EXCEEDED` 错误
6. **更新状态**
   - 状态改为 `queued`
   - retry_count += 1
7. **重新提交到 Celery 队列**
8. **返回响应**

---

### 5. 取消任务

**接口**：`POST /api/user/restyle/jobs/{job_id}/cancel`

**流程**：

1. **认证校验**
2. **查询任务**
3. **权限校验**
4. **状态校验**
   - 只能取消 `queued` 或 `processing` 状态的任务
   - 如果状态不符合，返回 `INVALID_TASK_STATE` 错误
5. **更新状态**
   - 状态改为 `cancelled`
   - finished_at = 当前时间
6. **返回响应**

---

## Celery 任务流程

### generate_restyle_job(job_id)

**流程**：

1. **查询任务**
   - 从数据库查询 restyle_jobs
   - 如果不存在，返回错误

2. **更新状态为 processing**
   - status = `processing`
   - started_at = 当前时间

3. **查询输入资产**
   - 从数据库查询 assets
   - 获取 bucket 和 object_key

4. **下载输入图片**
   - 从 MinIO 下载到临时目录
   - 临时文件名：`restyle_input_{job_id}.jpg`

5. **构建 prompt**
   - 组合 target_style、target_color、fabric_description
   - 示例：`"lightweight spring summer casual menswear, color: beige, fabric: light cotton blend fabric"`

6. **调用 Provider**
   - 创建 Provider 实例（MockRestyleProvider 或 ComfyUIRestyleProvider）
   - 构建 RestyleProviderRequest
   - 调用 `provider.generate(request)`
   - 获取 RestyleProviderResult

7. **检查 Provider 结果**
   - 如果 success = False，抛出异常

8. **上传结果图片**
   - 遍历 output_paths
   - 对每张图片：
     - 上传到 MinIO (bucket: generated-images)
     - 使用 Pillow 读取图片尺寸
     - 创建 Asset 记录
     - 创建 RestyleResult 记录
     - 清理临时文件

9. **清理输入临时文件**

10. **更新任务状态为 succeeded**
    - status = `succeeded`
    - finished_at = 当前时间

11. **异常处理**
    - 如果发生异常：
      - status = `failed`
      - error_code = 错误代码
      - error_message = 错误信息
      - retry_count += 1
      - 如果 retry_count < max_retries，延迟 60 秒后自动重试

---

## Provider 接口

### BaseRestyleProvider

**方法**：`generate(request: RestyleProviderRequest) -> RestyleProviderResult`

**RestyleProviderRequest**：
```python
{
    "input_image_path": str,
    "prompt": str,
    "negative_prompt": Optional[str],
    "output_count": int,
    "width": int,
    "height": int,
    "seed": Optional[int],
    "workflow_template": Optional[str],
    "node_config": Optional[dict]
}
```

**RestyleProviderResult**：
```python
{
    "success": bool,
    "output_paths": List[str],
    "provider_job_id": Optional[str],
    "raw_metadata": Optional[dict],
    "error_code": Optional[str],
    "error_message": Optional[str]
}
```

---

## Provider 实现

### MockRestyleProvider

**用途**：测试和开发

**实现**：
- 生成占位图片
- 使用 Pillow 创建纯色背景图片
- 在图片上绘制文本（"Restyle Result #1"）
- 保存为 JPEG 格式

### ComfyUIRestyleProvider

**用途**：生产环境

**实现**：
- 加载 workflow JSON 模板
- 替换节点参数（input_image, prompt, width, height 等）
- 调用 ComfyUI API
- 轮询任务状态
- 下载生成结果

---

## 安全措施

1. **用户数据隔离**
   - 所有查询都过滤 user_id
   - 下载接口校验资产所有权

2. **合规检查**
   - 敏感词过滤
   - 名人、品牌、IP 检查

3. **幂等性保护**
   - idempotency_key 唯一索引
   - 防止重复提交

4. **重试控制**
   - max_retries 限制
   - 指数退避重试

5. **错误信息脱敏**
   - 不暴露服务器路径
   - 不暴露 Provider 内部信息

---

## 监控和日志

1. **任务状态监控**
   - 统计各状态任务数量
   - 监控失败率

2. **性能监控**
   - 任务执行时间
   - Provider 响应时间

3. **日志记录**
   - 任务创建日志
   - 任务执行日志
   - 错误日志

---

## 故障处理

1. **Provider 失败**
   - 自动重试（最多 max_retries 次）
   - 记录错误信息
   - 通知用户

2. **MinIO 失败**
   - 重试上传
   - 记录错误日志

3. **数据库失败**
   - 事务回滚
   - 记录错误日志

---

## 性能优化

1. **异步处理**
   - 使用 Celery 异步执行
   - 不阻塞 API 响应

2. **批量处理**
   - 可以批量创建多个任务
   - 并发执行

3. **缓存**
   - 预签名 URL 缓存
   - 资产元数据缓存

---

## 未来扩展

1. **更多 Provider**
   - 支持更多 AI 模型
   - 支持自定义 workflow

2. **更多改款类型**
   - 支持更细粒度的改款控制
   - 支持局部改款

3. **质量评估**
   - 自动评估改款质量
   - 推荐最佳结果

4. **用户反馈**
   - 收集用户评分
   - 优化改款算法
