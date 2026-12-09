"""
AI layer / طبقة الذكاء الاصطناعي
Picks the first available language model:
  1. Ollama on this computer (free, offline)          -> http://localhost:11434
  2. Any OpenAI-compatible cloud API (Groq, Gemini, OpenRouter, ...) when a key is configured
     in .streamlit/secrets.toml or environment variables:
        LLM_API_KEY  = "..."
        LLM_BASE_URL = "https://api.groq.com/openai/v1"     (default)
        LLM_MODEL    = "llama-3.3-70b-versatile"            (default)
  3. None -> the app falls back to rule-based features.
Only the standard library is used (urllib), so nothing extra to install.
"""
import json
import os
import re
import urllib.error
import urllib.request

import streamlit as st

OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
PREFERRED = ("qwen2.5", "qwen3", "llama3", "gemma")


def _setting(name, default=None):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:              # no secrets file
        pass
    return os.environ.get(name, default)


def _get(url, timeout=1.5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def _post(url, body, headers=None, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


@st.cache_data(ttl=30, show_spinner=False)
def ollama_models():
    try:
        return [m["name"] for m in _get(OLLAMA + "/api/tags").get("models", [])]
    except Exception:
        return []


def providers():
    """list of (provider, model, label) that can be used right now"""
    out = []
    models = ollama_models()
    models = sorted(models, key=lambda m: next((i for i, p in enumerate(PREFERRED) if m.startswith(p)), 99))
    for m in models:
        out.append(("ollama", m, f"Ollama على جهازك · {m}"))
    if _setting("LLM_API_KEY"):
        m = _setting("LLM_MODEL", "llama-3.3-70b-versatile")
        out.append(("cloud", m, f"نموذج سحابي · {m}"))
    return out


def current():
    """the provider chosen in the sidebar (or the first available)"""
    ps = providers()
    if not ps:
        return None
    chosen = st.session_state.get("llm_choice")
    return next((p for p in ps if p[2] == chosen), ps[0])


def _extract_json(text):
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def chat(messages, json_mode=False, provider=None, temperature=0.1, timeout=120):
    """messages = [{"role": "system"|"user"|"assistant", "content": "..."}]; returns text (or dict if json_mode)"""
    p = provider or current()
    if p is None:
        raise RuntimeError("لا يوجد نموذج لغوي متاح")
    kind, model, _ = p
    if kind == "ollama":
        body = {"model": model, "messages": messages, "stream": False, "options": {"temperature": temperature}}
        if json_mode:
            body["format"] = "json"
        text = _post(OLLAMA + "/api/chat", body, timeout=timeout)["message"]["content"]
    else:
        base = _setting("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
        body = {"model": model, "messages": messages, "temperature": temperature}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {_setting('LLM_API_KEY')}"}
        try:
            res = _post(base + "/chat/completions", body, headers, timeout=timeout)
        except urllib.error.HTTPError as e:
            if json_mode and e.code == 400:        # some providers do not support response_format
                body.pop("response_format")
                res = _post(base + "/chat/completions", body, headers, timeout=timeout)
            else:
                raise RuntimeError(f"خطأ من مزود النموذج ({e.code})") from e
        text = res["choices"][0]["message"]["content"]
    return _extract_json(text) if json_mode else text


def sidebar_status():
    ps = providers()
    if not ps:
        st.caption("الذكاء الاصطناعي: غير متاح. شغّل Ollama أو أضف مفتاح API.")
        return
    labels = [p[2] for p in ps]
    if len(labels) == 1:
        st.caption(f"الذكاء الاصطناعي: {labels[0]}")
        st.session_state["llm_choice"] = labels[0]
    else:
        st.selectbox("النموذج اللغوي", labels, key="llm_choice")
