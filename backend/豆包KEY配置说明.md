# 豆包 Key 配置说明

## 1. Key 设置位置

把豆包 Key 写到这个文件：

`backend/.env`

系统已经支持自动读取 `backend/.env`，不需要每次手动执行 `set` 或 `$env:`。

## 2. 直接复制的配置内容

在 `backend` 目录下新建 `.env` 文件，然后把下面内容完整复制进去：

```env
DOUBAO_API_KEY=64cde2e1-0bf4-4bcc-98f6-a967ab608913
DOUBAO_VLM_ENABLED=1
DOUBAO_VLM_MODEL=doubao-1.6-vision
DOUBAO_VLM_ENDPOINT=https://ark.cn-beijing.volces.com/api/v3/chat/completions
DOUBAO_VLM_TIMEOUT=25
DOUBAO_VLM_MAX_REVIEWS=4
DOUBAO_VLM_STRICT=1

WEBHOOK_ALERT_ENABLED=0
WECOM_WEBHOOK_URL=
DINGTALK_WEBHOOK_URL=
FEISHU_WEBHOOK_URL=
PUBLIC_BASE_URL=http://127.0.0.1:8000
```

## 3. 示例

如果你只想先测豆包视觉复核，不用 Webhook：

```env
DOUBAO_API_KEY=你的豆包Key
DOUBAO_VLM_ENABLED=1
DOUBAO_VLM_MODEL=doubao-1.6-vision
DOUBAO_VLM_ENDPOINT=https://ark.cn-beijing.volces.com/api/v3/chat/completions
DOUBAO_VLM_TIMEOUT=25
DOUBAO_VLM_MAX_REVIEWS=4
DOUBAO_VLM_STRICT=1

WEBHOOK_ALERT_ENABLED=0
WECOM_WEBHOOK_URL=
DINGTALK_WEBHOOK_URL=
FEISHU_WEBHOOK_URL=
PUBLIC_BASE_URL=http://127.0.0.1:8000
```

## 4. 保存后怎么生效

### 方式一：一键启动

直接双击：

`start-local.bat`

### 方式二：手动启动后端

在 `backend` 目录执行：

```powershell
uvicorn app.main:app --reload
```

如果你当前项目就是通过根目录命令启动，也可以继续用你原来的启动方式，只要后端进程能加载 `backend/.env` 即可。

## 5. 如何确认已生效

启动后打开：

[http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

看返回里的 `doubao_status`：

- `enabled: true` 说明豆包 Key 已生效
- `enabled: false` 说明 `.env` 没读到，或 `DOUBAO_API_KEY` 为空

## 6. 常见问题

### 1. 文件名写错

必须是：

`backend/.env`

不是：

- `.env.txt`
- `env`
- `.env.example`

### 2. Key 两边不要加引号

正确：

```env
DOUBAO_API_KEY=你的豆包Key
```

不建议：

```env
DOUBAO_API_KEY="你的豆包Key"
```

### 3. 修改 `.env` 后没生效

重启后端进程即可。
