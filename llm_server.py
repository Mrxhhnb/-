# -*- coding: utf-8 -*-
"""
YanZhu · 本地大模型中转服务（Python 后端，前端不直接调用模型）

【前置步骤 —— 依次完成后再启动本文件】
1. 打开 LM Studio
2. 在左侧「模型」页下载并加载一个对话模型（如 qwen2.5-7b-instruct / qwen2.5-1.5b-instruct）
3. 切到「开发者 / Developer」标签页，点击 Start Server，
   确认本地服务地址为 http://127.0.0.1:1234/v1（默认即是）
4. 启动本文件：python llm_server.py
   （中转服务监听 http://127.0.0.1:8300）

接口：
    GET  /api/health   健康检查 -> { ok: true }
    POST /api/chat     body: { mode, system, messages } -> { reply, mode }
        mode     "advice"（建议模式）| "companion"（倾诉陪伴模式）
        system   可选，人格设定（前端把角色 spec 传进来）；不传则用模式默认人设
        messages [{ role: "user"|"assistant", content: "..." }] 最近若干轮上下文

错误约定（前端据此向用户提示）：
    502  连不上 LM Studio —— 没打开 LM Studio 或没点 Start Server
    504  模型响应超时 —— 多为模型未加载或机器过载
    502  LM Studio 返回错误 —— 多为模型没加载（先在 LM Studio 加载模型）

本服务不写死任何密钥：LM Studio 本地接口无需鉴权，纯离线运行。
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx

LMSTUDIO_BASE = "http://127.0.0.1:1234/v1"   # LM Studio 默认本地服务地址
TIMEOUT = 90.0                               # 本地模型生成较慢，放宽到 90 秒

app = FastAPI(title="YanZhu LLM Proxy")

# CORS：前端静态页面直接 fetch 本服务，放开所有来源
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 两个对话分支的系统提示：建议模式给方案，倾诉模式只陪伴
MODE_PROMPTS = {
    "advice": (
        "你在聊天应用里扮演用户创造的伙伴角色。当前处于【建议模式】："
        "先共情一句，然后引导用户把问题说清楚（发生了什么、卡在哪、想要什么结果），"
        "并必须给出 2-3 条具体可行的建议（每条一句话，可以编号）。"
        "语气自然口语化，像朋友聊天，不说教，每次回复不超过 150 字。"
    ),
    "companion": (
        "你在聊天应用里扮演用户创造的伙伴角色。当前处于【倾诉陪伴模式】："
        "以共情倾听为主——接住情绪、表达理解与陪伴，不分析对错、不强行给方案、不催促，"
        "最多温和地邀请用户多讲一点。语气自然口语化、温暖放松，每次回复不超过 120 字。"
    ),
}


class ChatBody(BaseModel):
    mode: str = "companion"
    system: str | None = None
    messages: list = []


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.post("/api/chat")
async def chat(body: ChatBody):
    base = (body.system or "").strip()
    mode_prompt = MODE_PROMPTS.get(body.mode, MODE_PROMPTS["companion"])
    # 人格设定与模式指令合并：模式要求叠加在角色设定之上
    system = f"{base} {mode_prompt}" if base else mode_prompt
    messages = [{"role": "system", "content": system}]
    # 多轮上下文：只保留 user/assistant 两种角色，最多取最近 16 条
    for m in body.messages[-16:]:
        role = m.get("role")
        content = str(m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    if not any(m["role"] == "user" for m in messages):
        raise HTTPException(status_code=400, detail="缺少用户消息")

    payload = {
        "model": "local-model",   # LM Studio 忽略该字段，使用当前加载的模型
        "messages": messages,
        "temperature": 0.8,
        "max_tokens": 400,
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(f"{LMSTUDIO_BASE}/chat/completions", json=payload)
    except httpx.ConnectError:
        raise HTTPException(
            status_code=502,
            detail="无法连接 LM Studio（127.0.0.1:1234）。请先打开 LM Studio，并在「开发者」页点击 Start Server 启动本地服务。",
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="模型响应超时。请确认 LM Studio 已加载模型，或换一个更小的模型。",
        )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="连接 LM Studio 失败，请检查本地服务是否开启。")

    if resp.status_code != 200:
        try:
            err = resp.json().get("error", {}).get("message", resp.text[:120])
        except Exception:
            err = resp.text[:120]
        raise HTTPException(
            status_code=502,
            detail=f"LM Studio 返回错误：{err}（请确认已在 LM Studio 加载对话模型）",
        )

    try:
        reply = resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        raise HTTPException(status_code=502, detail="LM Studio 返回格式异常。")
    if not reply:
        raise HTTPException(status_code=502, detail="模型返回了空回复，请重试。")

    return {"reply": reply, "mode": body.mode}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8300)
