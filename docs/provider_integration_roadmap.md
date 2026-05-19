# Provider 接入路线图

## Provider 总览

| Provider | 标识 | 阶段 | 说明 |
|----------|------|------|------|
| MockProvider | mock | 可用 | 本地测试，生成纯色占位图 |
| ComfyUIProvider | comfyui | 可用 | 第一阶段核心生图引擎 |
| OpenAIImageProvider | openai_image | 预留 | 后续接入 OpenAI 图像 API |
| GeminiImageProvider | gemini_image | 预留 | 后续接入 Google Gemini |
| JimengProvider | jimeng | 预留 | 后续接入即梦 |
| KlingProvider | kling | 预留 | 后续接入 Kling |

## 统一接口设计

所有 Provider 必须实现 `BaseImageProvider` 抽象接口：

```
generate_image(request: ImageGenerationRequest) -> ImageGenerationResult
```

这样切换 Provider 时业务代码不需要修改，只需要改配置。

## 接入原则

1. **前端不直接调用任何 Provider**：所有 Provider 调用必须经过后端
2. **API Key 只放后端 .env**：不写在代码里、不提交到 Git、不暴露给前端
3. **Provider 返回结果先保存到 MinIO**：不把第三方原始 URL 暴露给前端
4. **所有 Provider 都要支持超时**：防止某个 Provider 卡住影响整体
5. **所有 Provider 都要支持失败重试**：与系统重试机制配合
6. **所有 Provider 都记录版本信息**：便于追溯每张图的生成来源

## 错误统一转换

所有 Provider 的错误必须统一转换成系统错误分类：

| 分类 | 说明 |
|------|------|
| provider_offline | Provider 服务不可达 |
| provider_timeout | 请求超时 |
| provider_auth_error | 认证失败（Key 错误） |
| provider_rate_limited | 请求频率限制 |
| provider_quota_exceeded | 额度用尽 |
| provider_invalid_request | 请求参数错误 |
| provider_generation_error | 生图过程出错 |
| provider_content_policy_error | 内容审核不通过 |
| provider_unknown_error | 未知错误 |

## 各 Provider 接入注意事项

### ComfyUIProvider（已实现）

- 需要本地或远程 ComfyUI 服务
- ComfyUI 不暴露公网
- workflow JSON 放在 comfy-workflows/ 目录
- 节点 ID 通过配置文件管理，不写死在代码里

### OpenAIImageProvider（预留）

接入前需要确认：
- [ ] OpenAI 图像 API 是否允许商用
- [ ] API 返回的图片尺寸是否符合电商需求
- [ ] API 是否支持控制输出格式

接入时：
- 使用官方 `openai` Python SDK
- API Key 从 .env 读取 OPENAI_API_KEY
- 不直接暴露返回 URL 给前端

### GeminiImageProvider（预留）

接入前需要确认：
- [ ] Gemini 图像生成 API 是否正式发布
- [ ] 是否允许商用
- [ ] 生成的图片是否适合电商场景

接入时：
- 使用官方 `google-generativeai` Python SDK
- API Key 从 .env 读取 GEMINI_API_KEY

### JimengProvider（预留）

接入前需要确认：
- [ ] 即梦是否提供正式 API 接口
- [ ] API 是否稳定可用
- [ ] 是否允许商用
- [ ] 是否有调用频率限制

接入时：
- 优先使用官方 Python SDK（如果有）
- 如果没有官方 SDK，使用 httpx 调用官方 API
- **不使用来路不明或逆向工程的 API**

### KlingProvider（预留）

接入前需要确认：
- [ ] Kling 是否提供正式 API 接口
- [ ] API 是否稳定可用
- [ ] 是否允许商用
- [ ] 生成速度是否满足批量需求

接入时：
- 优先使用官方 Python SDK（如果有）
- 如果没有官方 SDK，使用 httpx 调用官方 API
- **不使用来路不明或逆向工程的 API**

## 切换 Provider 的方法

### 全局切换

修改 .env：

```
DEFAULT_PROVIDER=comfyui
```

### 批量切换

创建 batch 时指定 provider：

```json
{
  "provider": "comfyui",
  ...
}
```

### Provider 降级

后续可以实现：如果 ComfyUI 不可用，自动降级到其他 Provider。

## 新增 Provider 的步骤

1. 在 `backend/app/providers/` 创建新文件
2. 继承 `BaseImageProvider`
3. 实现 `generate_image()` 方法
4. 在 `provider_factory.py` 注册
5. 在 .env.example 添加相关配置
6. 更新本文档
7. 确认商用授权后启用

## 当前状态

第一阶段只完整实现 MockProvider 和 ComfyUIProvider。
其他 Provider 有骨架代码（raise NotImplementedError），
等待后续阶段接通真实 API。
