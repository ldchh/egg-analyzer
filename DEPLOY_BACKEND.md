# 后端部署（FastAPI）指南

这个项目的 Netlify 站点只负责前端静态页面；图片分析逻辑在 FastAPI 后端，需要单独部署到公网并拿到一个 `https://...` 的后端地址。

## 部署到 Hugging Face Spaces（无需信用卡，推荐）

1. **注册账号**：访问 [huggingface.co](https://huggingface.co/) 注册。
2. **新建 Space**：
   - 点击右上角头像 -> New Space
   - **Space Name**: 随便填（如 `egg-analyzer`）
   - **License**: 选 MIT
   - **Space SDK**: 选择 **Docker**
   - **Space Hardware**: 选择 **CPU basic (free)**
   - 点击 **Create Space**
3. **上传代码**（两种方式）：
   - **方式 A（推荐）**：点击 "Files" -> "Add file" -> "Upload files"，把本地除了 `.git` 以外的所有文件拖进去提交。
   - **方式 B（Git）**：按页面提示，将本地代码 push 到这个 Space 的 Git 仓库地址。
4. **等待构建**：
   - 页面上方会显示 "Building"，几分钟后变成 "Running"。
   - 此时，点开右上角的 "Embed this space" -> "Direct URL"，复制那个以 `hf.space` 结尾的链接（如 `https://你的用户名-egg-analyzer.hf.space`）。
5. **配置前端**：
   - 回到 Netlify 页面，将该链接填入“后端地址”并保存。

注意：Hugging Face Spaces 可能会在一段时间不活跃后休眠，下次访问时会自动唤醒（需要等几十秒）。

## 部署到 Render（备选）

1. 把本仓库推到 GitHub（或你正在使用的 Git 托管平台）。
2. 打开 Render → New → Web Service → 选择该仓库。
3. Runtime 选择 Docker（仓库已提供 Dockerfile）。
4. 部署后会得到一个后端域名，例如：`https://xxx.onrender.com`。
5. 可选：在 Render 的 Environment 中设置 `ALLOWED_ORIGINS`，限制允许访问的前端来源：
   - 值为 `*`：允许任意来源（最省事）
   - 或填 Netlify 域名（逗号分隔）：`https://xxx.netlify.app,https://你的自定义域名`

验证：
- 打开 `https://你的后端域名/health` 返回 `{"ok":true}`
- 打开 `https://你的后端域名/docs` 能看到 FastAPI 文档

## 部署到 Railway（备选）

方式 A（推荐，使用 Docker）：
1. Railway → New Project → Deploy from GitHub Repo → 选择本仓库
2. 让 Railway 使用 Dockerfile 构建并部署
3. 拿到后端域名后按下方“前端对接”配置

方式 B（不使用 Docker，命令启动）：
- Start Command：`uvicorn main:app --host 0.0.0.0 --port $PORT`
- Dependencies：来自 `requirements.txt`

## 前端对接（Netlify 页面配置后端地址）

部署后端完成后，在 Netlify 页面里把后端地址配置成你的公网后端域名：

- 方式 1：页面里填写“后端地址”并点击保存（写入浏览器本地存储）
- 方式 2：访问链接时加参数 `?api=https://你的后端域名`（会自动保存）

注意：
- 在 Netlify 的网页里不能用“服务器端的 localhost”。只有当你在自己电脑打开网页并且本机运行后端时，`http://localhost:8000` 才能用。
