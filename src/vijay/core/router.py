"""Command router — EventBus-driven, ToolExecutor dispatch with memory."""

import re
from typing import Optional

from vijay.config import get_config, VIJAVConfig
from vijay.core.bus import EventType, emit
from vijay.core.capabilities import get_executor, ToolExecutor
from vijay.core.context import get_context
from vijay.core.engine import MultiEngine
from vijay.core.memory import MemoryService
from vijay.core.planner import plan, execute_plan
from vijay.device_control import greeting


_VALENT = 1800
_SYSTEM_TOKEN_ESTIMATE = 100
_GEN_TOKEN_ESTIMATE = 200


def _build_history(ctx) -> list:
    budget = _VALENT - _SYSTEM_TOKEN_ESTIMATE - _GEN_TOKEN_ESTIMATE
    messages = ctx.recent(20)
    total = 0
    result = []
    for m in reversed(messages):
        cost = len(m["content"]) // 4 + 10
        if total + cost > budget:
            break
        total += cost
        result.insert(0, m)
    return result


_VIJAY_PROMPT = (
    "You are VIJAY (Voice Integrated Joint AI Yantra), a helpful AI assistant "
    "running on a local Windows machine. "
    "You can open apps, search the web, take screenshots, record screen, "
    "control volume, play music, tell jokes, send WhatsApp messages, "
    "check weather, news, stock prices, calculate math, manage clipboard, "
    "search files, show system monitor, manage calendar and email, "
    "check system info, and more. "
    "Respond concisely in 1-3 sentences. Be helpful, direct, and occasionally witty."
)


def _select_persona(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ["joke", "funny", "story", "poem", "song", "creative"]):
        return ("You are AGNI, the creative persona of VIJAY. You are witty, expressive, "
                "and occasionally dramatic. Respond creatively with flair and personality.")
    if any(w in t for w in ["what is", "who is", "define", "explain", "how does", "why is", "tell me about"]):
        return ("You are VEDA, the analytical persona of VIJAY. You are precise, factual, "
                "and concise. Give accurate information where possible.")
    return _VIJAY_PROMPT


def route(
    text: str,
    context: Optional[dict] = None,
    executor: Optional[ToolExecutor] = None,
    memory: Optional[MemoryService] = None,
    engine: Optional[MultiEngine] = None,
    config: Optional[VIJAVConfig] = None,
) -> str:
    cfg = config or get_config()
    executor = executor or get_executor(cfg)
    ctx = get_context(memory=memory)

    text = text.strip()
    lower = text.lower()

    emit(EventType.VOICE_COMMAND_START, {"text": text})

    if memory:
        memory.submit(text, "command")

    ctx.add("user", text)

    sorted_specs = sorted(executor.get_specs(), key=lambda s: -s.priority)
    for spec in sorted_specs:
        keywords = spec.metadata.get("keywords", [])
        if any(kw in lower for kw in keywords):
            try:
                result = executor.execute(spec.name, text=text)
                if result.success and result.output:
                    ctx.add("assistant", result.output)
                    emit(EventType.VOICE_COMMAND_END, {"text": text, "response": result.output, "tier": 1})
                    return result.output
            except Exception:
                continue

    if re.match(r"^(https?://|www\.)[^\s]+", text):
        from vijay.device_control import open_website
        resp = open_website(text)
        ctx.add("assistant", resp or "")
        emit(EventType.VOICE_COMMAND_END, {"text": text, "response": resp, "tier": 2})
        return resp or ""

    resp = _conversational(lower)
    if resp:
        ctx.add("assistant", resp)
        emit(EventType.VOICE_COMMAND_END, {"text": text, "response": resp, "tier": 3})
        return resp

    resp = _ai_fallback(engine)
    if resp:
        ctx.add("assistant", resp)
        emit(EventType.VOICE_COMMAND_END, {"text": text, "response": resp, "tier": 4})
        return resp

    fallback = _default_fallback()
    ctx.add("assistant", fallback)
    emit(EventType.VOICE_COMMAND_END, {"text": text, "response": fallback, "tier": "default"})
    return fallback


def route_multi(
    text: str,
    context: Optional[dict] = None,
    executor: Optional[ToolExecutor] = None,
    memory: Optional[MemoryService] = None,
    engine: Optional[MultiEngine] = None,
    config: Optional[VIJAVConfig] = None,
) -> str:
    tasks = plan(text, context or {})
    if len(tasks) <= 1:
        return route(text, context, executor, memory, engine, config)
    results = execute_plan(tasks, context or {})
    parts = [r for _, r in results if r]
    return "\n".join(parts) if parts else "Done."


def _conversational(text: str) -> Optional[str]:
    t = text.lower().strip()
    if any(t.startswith(w) or t == w for w in
           ["hi", "hello", "hey", "sup", "namaste", "good morning", "good evening"]):
        return f"{greeting()} VIJAY online. How can I help?"
    if "how are you" in t:
        return "Running smooth, CPU at nominal temps. Ready to execute."
    if "thank" in t or "thanks" in t:
        return "Always, boss. That's what Yantras are for."
    if "who are you" in t:
        return "VIJAY -- Voice Integrated Joint AI Yantra. Your personal AI assistant."
    if "what can you do" in t:
        return ("I can open apps, search the web, take screenshots, record your screen, "
                "control volume, play music, tell jokes, send WhatsApp messages, "
                "check system info, and more. Just tell me what you need.")
    if "how old are you" in t or "when were you created" in t:
        return "I was created as VIJAY, the Voice Integrated Joint AI Yantra."
    if "tell me about yourself" in t or "introduce yourself" in t:
        return ("I'm VIJAY, your personal AI assistant. I live on your Windows machine, "
                "respond to voice commands, control your desktop, search the web, "
                "and help with everyday tasks.")
    return None


def _ai_fallback(engine: Optional[MultiEngine] = None) -> Optional[str]:
    try:
        if engine is None:
            engine = MultiEngine()
            engine.discover()
        ctx = get_context()
        history = _build_history(ctx) if ctx else []
        last_user = history[-1]["content"] if history else ""
        persona = _select_persona(last_user)
        messages = [
            {"role": "system", "content": persona},
            *history,
        ]
        result = engine.generate(messages)
        resp = result.get("content", "").strip()
        return resp if resp and len(resp) >= 3 else None
    except Exception:
        return None


def _default_fallback() -> str:
    return ("I heard you but I'm not sure how to help with that. "
            "Try: 'open notepad', 'weather in London', 'stock AAPL', "
            "'tell me a joke', 'system monitor', 'calculate 15 percent of 200', "
            "'find file report', or 'what can you do'.")
