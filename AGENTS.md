# AGENTS.md — 言筑 YanZhu 仓库协作指引（面向 AI）

> 本文件供首次进入本仓库的 AI 读取。读完应能自主完成：拉取代码 → 安装依赖 → 启动前后端 → 验证可运行。  
> 目标仅为「拉取并运行」，不含推送/PR 流程。命令均经仓库现状核对，可直接执行。

## 0. 项目速览

言筑是一个 AI 人格页面生成器：用户输入人格限定词，工程师 AI 扩写成结构化 spec JSON，预置骨架装配成聊天页，支持 SSE 流式对话、五步 Agent、场景化 RAG 与 AI 装修师。

| 项    | 值                                                     |
| ---- | ----------------------------------------------------- |
| 仓库   | `https://github.com/noderift0811/yanzhu.git`（public）  |
| 分支   | `main`（默认分支）                                          |
| 后端   | FastAPI + SQLite，端口 **8100**，源码 `backend/`            |
| 前端   | React 18 + Vite + Antd 5，预览端口 **4180**，源码 `frontend/` |
| 运行前提 | Python ≥ 3.10、Node ≥ 18                               |
| 演示账号 | `demo` / `yanzhu2026`（登录页有一键填充）                       |

## 1. 拉取代码（双通道）

### 通道 A：标准 git clone（能直连 github.com 时）

```bash
git clone https://github.com/noderift0811/yanzhu.git
cd yanzhu
```

若 clone 报 `schannel ... CRYPT_E_REVOCATION_OFFLINE` 或连接超时，先清除宿主代理再试：

```bash
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy
git -c http.proxy= -c https.proxy= -c http.schannelCheckRevoke=false clone \
  https://github.com/noderift0811/yanzhu.git
```

### 通道 B：受限环境的 zip 下载（直连超时、只有 API 可达时）

实测本机 `github.com:443` 直连 21 秒超时，但以下两个通道返回 200。二选一：

```bash
# B1：codeload（推荐，稳定）
curl -L --noproxy '*' -o yanzhu.zip \
  https://codeload.github.com/noderift0811/yanzhu/zip/refs/heads/main

# B2：GitHub API zipball
curl -L --noproxy '*' -o yanzhu.zip \
  https://api.github.com/repos/noderift0811/yanzhu/zipball/main
```

注意：zip 方式**不含 `.git` 历史**，仅是某一时刻的代码快照。若后续需要提交或比对版本，仍需在能联网的环境补一次通道 A 的 clone。解压后根目录会带一层 `yanzhu-main/`，进入该目录继续。

## 2. 安装依赖

两个终端分别操作，或从项目根目录依次执行。

### 后端

```bash
cd backend
python -m venv .venv
# Windows:
.venv/Scripts/python.exe -m pip install -r requirements.txt
# macOS / Linux:
# .venv/bin/python -m pip install -r requirements.txt
```

依赖仅 7 个（fastapi / uvicorn / pydantic / pydantic-settings / PyJWT / bcrypt / httpx），无需编译重包。

### 前端

```bash
cd frontend
npm install
```

Node 要求 ≥ 18。若 `npm install` 遇到权限或 optional 依赖问题，追加 `--omit=optional`，并把缓存指到可写目录。

## 3. 配置（密钥可选）

复制模板并按需填写：

```bash
cp backend/.env.example backend/.env
```

**关键：不填任何密钥也能完整跑通。** `APP_ENV=framework` 时，两组 `*_LLM_API_KEY` 留空会自动降级到 MockAdapter，五步生成与对话都可演示。只有接入真实模型时才填写：

- `ENGINEER_LLM_*`：工程师 AI，产 spec JSON（低频、质量优先）
- `PERSONA_LLM_*`：人格 AI，聊天运行时（高频、快且便宜）

`backend/.env` 已被 `.gitignore` 排除，不会入库。**不要提交任何密钥、数据库或 `data/` 下的文件。**

## 4. 启动两端

### 推荐：手动启动（跨环境可靠）

终端一（后端）：

```bash
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8100
```

终端二（前端）：

```bash
cd frontend
npm run build
npm run preview -- --host 127.0.0.1 --port 4180
```

### 可选：Windows 一键脚本 `start.bat`

双击 `start.bat` 会自动探测端口、按需建 venv / 装依赖、起两端并开浏览器。**注意**：脚本内嵌了原作者本机的 Python 路径作为兜底（`C:\Users\Administrator\.workbuddy\...`），在其他机器上该路径不存在，但只要按第 2 步先建好 `backend/.venv`，脚本会优先使用它，不受影响。若脚本卡住，改用上面的手动命令。

端口若被占用：后端 8100 / 前端 4180 定义在 `start.bat`、`frontend/vite.config.js`、`share.py` 三处，改动需同步。本机 8000 / 4173 / 5173 常被其他项目占用，故本项目固定用 8100 / 4180。

## 5. 验证可运行

按顺序确认，全部通过即算就绪：

```bash
# 1) 后端健康（期望 200）
curl --noproxy '*' http://127.0.0.1:8100/api/health

# 2) 前端页面（期望 200）
curl --noproxy '*' -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4180/

# 3) 新路由已注册（期望列出 imports/corpus/usage/undo 路径）
curl --noproxy '*' http://127.0.0.1:8100/openapi.json
```

浏览器打开 `http://127.0.0.1:4180/`，点登录页的演示账号一键填充，应能进入聊天页并正常对话。

需要接口级回归时（先停掉占用 8100 的服务或直接在该环境跑），后端测试以 `backend/*_test.py` 形式提供，例如：

```bash
cd backend
.venv/Scripts/python.exe smoke_test.py
```

连跑多个测试脚本会触发注册限流，此时用 `RATE_LIMIT_DISABLED=true` 启动后端；注意 `app_env=prod` 时该开关强制失效。`ratelimit_test.py` 反过来必须在限流开启、干净窗口下单独跑。

## 6. 文件边界与协作约定

**不要修改 / 不要提交：**

- `backend/.env`、`backend/data/*`、`*.db`、`node_modules/`、`dist/`、`.venv/` —— 均已被 `.gitignore` 排除，保持本地即可。
- `backend/app/pipeline/skeleton_presets.py` 的启动期断言：16 套骨架的主题成套校验，改动会破坏启动。
- 16 套骨架的 `--pf-*` 变量与纸感外壳的 `--yz-*` 变量分属两层，外壳不跟随骨架变色，勿混用。

**可安全修改：**

- 业务逻辑位于 `backend/app/`（routers / pipeline / 各能力模块）与 `frontend/src/`（pages / components / hooks / lib / styles）。
- 新增后端能力时，路由在 `backend/app/main.py` 注册；新增前端页面时，在 `frontend/src/App.jsx` 挂路由。

**测试基线（修改前后应对照）：** 后端各测试脚本累计 300+ 项通过；前端 `npm run build` 通过；浏览器 E2E 脚本位于 WorkBuddy 的 node workspace，命名 `pf-*.mjs`。

**提交口径：** 本仓库提交信息使用中文，格式为「类型: 概述」（如 `feat: 产品改进 B1-B6 六批落地`）。推送走本地 git，遇到宿主代理导致的 TLS/超时问题时，先 `unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy`，再 `git -c http.proxy= -c https.proxy= push`。

## 7. 常见问题

| 现象                           | 原因                      | 处理                                                           |
| ---------------------------- | ----------------------- | ------------------------------------------------------------ |
| `curl localhost:8100` 返回 502 | 宿主代理拦截                  | 加 `--noproxy '*'`；判存活看 `netstat` 是否 LISTENING，别只看状态码         |
| git clone 21 秒超时             | 直连 github.com 受限        | 走第 1 节通道 B，或补 unset 代理 + `-c http.schannelCheckRevoke=false` |
| 前端 403                       | Vite 拦截未知 Host（隧道场景）    | 在 `vite.config.js` 的 `allowedHosts` 加白名单后缀                   |
| 端口显示 LISTENING 但服务无响应        | 旧 preview 只绑 IPv6 或僵尸进程 | 结束占用进程后重启，`start.bat` 已内置清理逻辑                                |
| 聊天/生成全是固定文案                  | 未填密钥，走了 MockAdapter     | 属预期行为；要真实模型则填 `backend/.env` 的两组 key                         |

---

维护者：noderift0811。本文件描述的是「拉取并运行」的最小闭环；不涉及写权限与 PR 流程。
