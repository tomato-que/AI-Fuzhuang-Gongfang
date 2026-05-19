# 错误处理指南（新手版）

## 为什么大图会失败？

AI 生图需要显存（GPU 内存）。图片越大，需要的显存越多。

- 输入图长边 > 2048px → 系统会自动等比缩小
- 输出尺寸 > 2048x3072 → 系统会拒绝并提示
- 如果仍然失败 → 尝试降低输出尺寸到 1024x1024

## 为什么显存不足会失败？

SDXL 模型生图通常需要 6-8GB 显存。
如果同时处理多张图，显存翻倍。

解决方案：
1. 降低输出尺寸
2. 减少 Celery 并发数
3. 使用更轻量的模型（SD 1.5）

## 为什么 ComfyUI 会超时？

可能原因：
1. 模型文件太大，首次加载慢 → 耐心等待或预加载
2. 电脑性能不足 → 降低采样步数（20 → 15）
3. ComfyUI 假死 → 重启 ComfyUI

## 为什么第三方 Provider 会限流？

OpenAI、Gemini 等第三方 API 都有每分钟调用次数限制。
批量生成时如果全部失败并报 rate_limited：
→ 系统会自动重试（间隔 30 秒）
→ 或降低并发数量

## 为什么第三方 Provider 会额度不足？

API 需要预付费或绑定信用卡。
报 quota_exceeded 时：
→ 检查 API 控制台余额
→ 充值或等待下个计费周期

## 为什么生成图可能变形？

AI 生成的结果不一定完美：
1. 手指/手部可能畸形 → 使用 negative prompt 减少
2. 衣服细节可能改变 → 提高 denoise 值（ComfyUI）
3. 颜色可能偏差 → 使用更精确的 prompt 描述
4. logo 可能模糊 → 当前技术限制，需人工审核

## 失败任务怎么处理？

### 自动重试

系统会自动重试 2 次（可在 .env 修改 MAX_RETRIES）。

### 手动重试

1. 进入管理员端 → 找到失败任务
2. 点击"重试"按钮
3. 或调用接口：

```bash
curl -X POST http://127.0.0.1:8001/api/tasks/{task_id}/retry
```

### 查看失败原因

批次详情页会显示每张图的 `error_message`。

常见错误分类：

| 分类 | 含义 | 建议 |
|------|------|------|
| preprocess_error | 图片预处理失败 | 换一张图试试 |
| provider_offline | AI 服务不在线 | 检查 ComfyUI 或 API 服务 |
| provider_timeout | AI 服务超时 | 降低尺寸或等待 |
| provider_rate_limited | 被限流 | 降低并发、等待 |
| comfyui_offline | ComfyUI 不在线 | 启动 ComfyUI |
| comfyui_timeout | ComfyUI 生成超时 | 降低参数、检查显存 |
| image_validation_error | 输出图异常 | 自动重试通常能解决 |
| minio_upload_error | 存储服务异常 | 检查 MinIO 容器 |
| unknown_error | 未知错误 | 查看后端日志 |

## 如何查看后端日志？

```bash
# 后端日志直接显示在终端
# Celery Worker 日志也是
# 如果有 Docker 日志：
docker compose logs -f
```

## 图片打不开或显示异常？

1. 检查 MinIO 是否运行：`docker compose ps`
2. 检查 MinIO 端口：`http://localhost:9002`
3. 尝试用预签名 URL 直接下载
