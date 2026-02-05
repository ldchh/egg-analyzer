## 关键限制（先说清）
- Netlify 的“普通站点部署”只能托管静态文件（HTML/CSS/JS）。
- 你现在的图片分析是 Python + OpenCV + OCR（FastAPI 后端），**不能直接在 Netlify 静态站点里运行**。
- 因此要在 Netlify 上可用，必须采用：
  1) Netlify 只放前端页面；
  2) 分析后端单独部署到支持 Python 的平台（Render/Fly.io/云服务器等）；
  3) 前端把图片 POST 到后端 `/analyze`。

## 我将交付什么
- 新增一个可直接上传到 Netlify 的文件夹（例如 `netlify-site/`），里面只有静态文件：
  - `index.html`：从你当前 [static/index.html](file:///e:/%E8%B6%A3%E5%91%B3%E5%B0%8F%E9%A1%B9%E7%9B%AE/%E8%9B%8B%E4%BB%94%E5%9B%BE%E7%89%87%E5%88%86%E6%9E%90/static/index.html) 改成静态可运行版本
  - `script.js`：从你当前 [static/script.js](file:///e:/%E8%B6%A3%E5%91%B3%E5%B0%8F%E9%A1%B9%E7%9B%AE/%E8%9B%8B%E4%BB%94%E5%9B%BE%E7%89%87%E5%88%86%E6%9E%90/static/script.js) 改为调用远程 API
  - `config.js`：你只需要改 1 行配置 `API_BASE` 指向你的后端地址
  - `netlify.toml`：告诉 Netlify 发布目录、以及可选的重定向
  - `README.md`：两步部署说明（先部署后端，再部署 Netlify 前端）

## 前端如何连后端
- `config.js` 里写：
  - `API_BASE = "https://你的后端域名"`
- `script.js` 将：
  - `fetch(API_BASE + "/analyze")` 上传图片
  - 调试图展示使用：`API_BASE + "/static/" + debug_image`（兼容你当前后端返回结构）

## 可选增强（仍然保持“可上传文件夹”体验）
- 增加一个“后端地址输入框”，把 API_BASE 存到 `localStorage`，这样你部署后不用改文件也能切换后端。

## 验收方式
- 你把 `netlify-site/` 整个文件夹拖到 Netlify 站点（或指向它作为 publish 目录）即可上线。
- 页面上传图片能调用你部署的 FastAPI 后端 `/analyze`，并显示 5 个格子整数 + 总分整数（以及 debug 图）。

如果你确认，我会直接在仓库里生成 `netlify-site/` 文件夹并把 `index.html/script.js/config.js/netlify.toml/README.md` 一次性补齐。