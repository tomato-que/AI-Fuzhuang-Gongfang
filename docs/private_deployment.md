# 私有服务器 / 云 GPU 部署指南

## 安全注意事项

### ComfyUI 不要开放公网

```
❌ 不要：ComfyUI 监听 0.0.0.0 且防火墙全开
✅ 正确：ComfyUI 只监听 127.0.0.1，后端通过内网访问
```

### 端口最小化

只对外开放：
- 80/443 → Nginx 反代前端
- 22 → SSH（建议改端口 + 密钥登录）

不对外开放：
- 8001（后端 API）→ 只允许前端内网访问
- 8188（ComfyUI）→ 只允许后端内网访问
- 9002/9003（MinIO）→ 只允许后端内网访问
- 5432（PostgreSQL）→ 只允许本机
- 6380（Redis）→ 只允许本机

### 修改默认密码

生产环境必须修改：

1. `.env` 中：
   - `DEFAULT_ADMIN_PASSWORD`
   - `JWT_SECRET_KEY`
   - `MINIO_SECRET_KEY`
   - PostgreSQL密码（docker-compose.yml）

2. 生成强密码：
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### VPN 或 IP 白名单

推荐方案：
- 使用 Tailscale / WireGuard 组建内网
- 或 Nginx IP 白名单
- 或 Cloudflare Tunnel

## 云 GPU 方案

### AutoDL / 矩池云

1. 租用 GPU 实例（RTX 4090 / A5000）
2. 安装 ComfyUI + 模型
3. 部署本系统后端 + Celery Worker
4. 前端单独部署到便宜服务器

### 阿里云 / 腾讯云 GPU

1. 购买 GPU 云服务器
2. 同上部署流程
3. 注意：按量付费比包月贵，长期用建议包月

### 本地服务器

1. 自建 GPU 工作站（RTX 4090 × 2）
2. 安装 Ubuntu 22.04 + NVIDIA 驱动
3. Docker 部署所有服务
4. 配置内网穿透或 VPN

## Nginx 配置示例

```nginx
server {
    listen 80;
    server_name your-domain.com;

    # 前端
    location / {
        proxy_pass http://127.0.0.1:5173;
        proxy_set_header Host $host;
    }

    # 后端 API
    location /api/ {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        client_max_body_size 30m;
    }
}
```

## MinIO 安全

- 不要用默认的 `menswear_minio` / `menswear_minio_pass`
- Web Console (9003) 不要对外开放
- 设置 Bucket Policy 为私有
- 预签名 URL 有效期默认 1 小时，批量下载设为 24 小时
