# 部署路线图

## 阶段 1：本地 Windows 测试 ✅

### 当前状态
已可在 Windows 11 本地完整运行。

### 架构
```
[浏览器] → [Vite Dev :5173] → [FastAPI :8001] → [MockProvider / ComfyUI]
                  ↑                      ↑
           [Docker: PostgreSQL, Redis, MinIO]
```

### 步骤
1. `docker compose up -d` 启动基础服务
2. `uvicorn app.main:app --reload` 启动后端
3. `celery -A app.workers worker --pool=solo` 启动 Worker
4. `npm run dev` 启动前端

### 限制
- 仅用 MockProvider 跑通流程（不需要 GPU）
- ComfyUI 可选连接
- 单机、单用户、小批量测试

---

## 阶段 2：云 GPU 私有部署 📋

### 目标架构
```
[用户电脑] → [Nginx :443] → [前端静态文件]
                    ↓
            [FastAPI :8001] → [Celery Worker] → [ComfyUI :8188 (GPU)]
                    ↓
            [PostgreSQL + Redis + MinIO (内网)]
```

### 部署清单
- [ ] 云 GPU 服务器（RTX 4090 + 24GB VRAM 起步）
- [ ] 安装 ComfyUI + SDXL 模型 + 服装 LoRA
- [ ] ComfyUI 只监听 127.0.0.1
- [ ] 另一台轻量服务器部署后端 + 前端 + 数据库
- [ ] Nginx 反代配置
- [ ] 防火墙：只开放 80/443
- [ ] VPN 或 Tailscale 内网
- [ ] 修改所有默认密码
- [ ] 配置 HTTPS (Let's Encrypt)

### 性能预估
| 硬件 | 单张耗时 | 并发量 |
|------|----------|--------|
| RTX 4090 24GB | 15-30秒 | 1-2 |
| RTX 4090 × 2 | 15-30秒 | 2-4 |
| A100 80GB | 8-15秒 | 4-8 |

---

## 阶段 3：混合 Provider 📋

### 目标
默认用私有 ComfyUI，失败或高峰期降级到第三方 API。

### Provider 优先级
1. ComfyUI（私有）→ 质量最好，成本最低
2. OpenAI 图像 API → 兜底，按量付费
3. Gemini → 备选
4. 即梦 / Kling → 后续评估

### 降级策略
```python
try:
    result = comfyui.generate(request)
except (ComfyUIOffline, ComfyUITimeout):
    result = openai.generate(request)  # fallback
```

### 成本控制
- ComfyUI：只算电费和 GPU 租赁
- OpenAI：Image API 约 $0.04/张（1024×1024）
- 建议批量生成用 ComfyUI，紧急单张用 API

### 监控
- [ ] Celery Flower 面板监控任务队列
- [ ] GPU 显存监控（nvidia-smi）
- [ ] 每日生成量统计
- [ ] Provider 调用次数统计
- [ ] 失败率告警（> 10%）
