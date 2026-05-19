# ComfyUI 接入指南

## 1. 启动 ComfyUI

```bash
# 在 ComfyUI 目录下
python main.py --enable-cors-header --listen 0.0.0.0 --port 8188
```

关键参数：
- `--enable-cors-header`：允许后端跨域调用
- `--listen 0.0.0.0`：允许外部访问（本机用 127.0.0.1 即可）
- `--port 8188`：API 端口

## 2. 导出 Workflow JSON

1. 在 ComfyUI 网页界面搭建好你的工作流
2. 点击右上角 "Save (API Format)" 按钮
3. 保存为 JSON 文件

## 3. 配置 workflow_node_config.json

在 `comfy-workflows/workflow_node_config.json` 中填写各节点的 ID：

```json
{
  "checkpoint": "节点的数字ID",
  "positive_prompt": "正向提示词节点ID",
  "negative_prompt": "负向提示词节点ID",
  "load_image": "LoadImage节点ID（图生图）",
  "latent": "EmptyLatentImage节点ID（文生图）",
  "vae_encode": "VAEEncode节点ID",
  "sampler": "KSampler节点ID",
  "vae_decode": "VAEDecode节点ID",
  "save_image": "SaveImage节点ID"
}
```

**如何找到节点 ID：**
- 在 ComfyUI 中右键节点 → "Show Node ID"
- 或在导出的 workflow JSON 中查看每个对象的 key

## 4. 从 MockProvider 切换到 ComfyUIProvider

### 方式一：全局默认

修改 `.env`：

```bash
DEFAULT_PROVIDER=comfyui
```

### 方式二：单次调用

创建 batch 时指定：

```json
{
  "provider": "comfyui",
  "workflow_template": "menswear_img2img",
  ...
}
```

## 5. 可用的 Workflow 模板

| 模板文件 | 用途 | 模式 |
|----------|------|------|
| `menswear_basic.json` | 文生图（T-Shirt → 模特图） | t2i |
| `menswear_img2img.json` | 图生图（服装图 → 模特图） | i2i |

## 6. 节点 ID 配置参数说明

系统在运行时自动替换：

| 参数 | 替换位置 |
|------|----------|
| prompt | CLIPTextEncode (正向) |
| negative_prompt | CLIPTextEncode (负向) |
| seed | KSampler.seed |
| width / height | EmptyLatentImage |
| input_image | LoadImage |
| filename_prefix | SaveImage |

## 7. 常见错误排查

### ComfyUI 不在线

```
错误：无法连接 ComfyUI（http://127.0.0.1:8188），请确保 ComfyUI 已启动
解决：检查 ComfyUI 是否运行，确认端口号
```

### 生成超时

```
错误：ComfyUI 生成超时（600秒），可能原因：显存不足、模型未加载、图片过大
解决：
1. 降低输出尺寸（如 1024x1024）
2. 降低采样步数
3. 确认模型文件存在
4. 检查 GPU 显存使用
```

### 节点 ID 不匹配

```
错误：ComfyUI 未返回 prompt_id，请检查 workflow 是否合法
解决：检查 workflow_node_config.json 中节点 ID 是否与 workflow JSON 一致
```

### 图片上传失败

```
错误：输入图片不存在
解决：确认 MinIO 中原图存在，Celery Worker 下载成功
```

## 8. 测试 ComfyUI 连接

```python
from app.providers.comfyui_provider import ComfyUIProvider

provider = ComfyUIProvider()
print(provider.check_health())
```

## 9. 模型和插件要求

最小可用配置：
- SDXL Base 1.0 或更新模型
- 推荐使用服装专用 LoRA 提高出图质量
- 所有模型的授权必须可商用

## 10. 性能建议

- 单张 SDXL 图生图（30 步）约需 15-30 秒（RTX 4090）
- 建议 max_retries=2，Celery 并发数 ≤ GPU 可同时处理数量
- 大图（2048+）显存需求高，建议先用 1200x1600
