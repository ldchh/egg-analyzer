## 问题定位
- 你现在的 Netlify 站点是纯静态前端，但它需要调用 FastAPI 后端的 `/analyze`。
- 你截图里的 `Failed to fetch` 本质是：页面在公网环境访问不到后端（常见是还在用 `http://localhost:8000`，或者后端没部署到公网/被 CORS 拦截）。

## 目标
- 把后端（FastAPI + OpenCV + RapidOCR）部署到公网，得到一个 `https://xxxx` 的后端地址。
- Netlify 前端配置这个后端地址后即可正常上传分析。

## 我将做的改动（仓库内）
1) 增加后端部署用的容器化文件
- 新增 `Dockerfile`（基于 python slim）
- 新增 `.dockerignore`
- 新增 `start` 启动方式：`uvicorn main:app --host 0.0.0.0 --port $PORT`

2) 调整依赖更适合云端
- 把 `opencv-python` 改为 `opencv-python-headless`（云端更稳、更小）

3) 增强后端可部署性
- 确保 CORS 允许从 Netlify 域名请求
- 可选：新增 `/health` 接口便于平台健康检查

4) 前端对接方式（不需要你改代码）
- 部署完后端后，你可以：
  - 在页面里填“后端地址”并保存
  - 或用链接参数 `?api=https://你的后端域名` 一键写入

## 部署平台方案（推荐 Render，最省事）
- 在 Render 新建 Web Service，选择“从 Git 仓库部署”
- 环境选择 Docker
- 自动构建并启动，拿到后端域名（如 `https://xxx.onrender.com`）

## 验证步骤
- 在浏览器访问 `https://你的后端域名/docs` 能看到 FastAPI 文档
- 在 Netlify 页面设置后端地址为该域名
- 上传图片验证不再出现 `Failed to fetch`，并能返回识别结果

确认后我会直接把上述部署文件与依赖调整写进仓库，并给你一份 Render/Railway 两套部署步骤（你选一个照着点即可）。