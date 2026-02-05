# 蛋仔资质分析器（Netlify 前端）

这个文件夹用于部署到 Netlify（静态站点）。图片分析仍由你部署的 FastAPI 后端提供。

## 1. 部署后端（FastAPI）

后端需要能在公网访问，并提供：

- `POST /analyze`
- `GET /static/<debug_image>`

你的本地开发地址通常是：

- `http://localhost:8000`

## 2. 配置前端指向后端

打开 `config.js`，把 `API_BASE` 改成你的后端地址，例如：

- `https://your-backend.example.com`

## 3. 部署到 Netlify

两种方式任选其一：

### A. 直接拖拽上传

把整个 `netlify-site/` 文件夹拖拽到 Netlify 的 Deploy 页面即可。

### B. 连接 Git 仓库

- Base directory: 留空
- Publish directory: `netlify-site`
- Build command: 留空

如果你在 Netlify 里把 Base directory 设成了 `netlify-site`，那 Publish directory 需要改成 `.`（否则会变成查找 `netlify-site/netlify-site`，导致发布目录不存在）。

部署完成后需要配置后端地址：

- 方式 1：在页面里直接填写“后端地址”并点击保存（会写入浏览器本地存储）
- 方式 2：访问时带参数 `?api=https://你的后端域名`（会自动保存）

注意：Netlify 只托管前端静态页面，后端需要单独部署在公网（或你本机运行后端并填 `http://localhost:8000`）。

## 4. 常见问题

### 4.1 跨域（CORS）

如果你的后端域名和 Netlify 域名不同，浏览器可能会拦截请求。

解决方式：

- 在后端添加 CORS 允许来源为你的 Netlify 域名（推荐）

### 4.2 调试图加载失败

前端会按 `API_BASE + /static/ + debug_image` 去加载调试图。

请确保后端静态目录能在公网访问，并且返回结果里包含 `debug_image` 文件名。

### 4.3 格子与分数的取整规则

- 每条资质条会先计算填充比例，再换算成 0~20 格。
- 格子数采用分段取整：小于 19 格时四舍五入；19 格及以上向下取整。
- 若识别到右侧数值为“当前/上限”且两数相等（例如 74.77/74.77），则该条强制视为满格 20。
- 总分是根据 5 维格子计算得到的浮点数，直接展示（不对总分做取整）。
