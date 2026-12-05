import json
import os
import sys
import time

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)

load_dotenv()

API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "30"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
STREAM = os.getenv("STREAM", "true").strip().lower() == "true"
JSON_MODE = os.getenv("JSON_MODE", "false").strip().lower() == "true"

# 这几种错误重试没有意义：key 错误、权限不足、参数错误、模型不存在
FATAL_ERRORS = (AuthenticationError, PermissionDeniedError, BadRequestError, NotFoundError)


def build_client():
    if not API_KEY:
        print("未找到 DEEPSEEK_API_KEY。")
        print("请把 .env.example 复制为 .env，并把你的 key 填进去。")
        sys.exit(1)
    return OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=REQUEST_TIMEOUT)


client = build_client()


def create_completion(messages):
    kwargs = {}
    if JSON_MODE:
        kwargs["response_format"] = {"type": "json_object"}

    return client.chat.completions.create(
        model=MODEL,
        messages=messages,
        stream=STREAM,
        **kwargs,
    )


def chat_once(messages):
    """发一次请求，失败按指数退避重试，返回完整回复文本。"""
    for attempt in range(MAX_RETRIES + 1):
        try:
            if STREAM:
                stream = create_completion(messages)
                parts = []
                started = False
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta.content
                    if delta:
                        if not started:
                            print("AI: ", end="", flush=True)
                            started = True
                        print(delta, end="", flush=True)
                        parts.append(delta)
                if started:
                    print()
                return "".join(parts)

            response = create_completion(messages)
            return response.choices[0].message.content or ""

        except FATAL_ERRORS as exc:
            raise RuntimeError(f"不可重试的错误（{type(exc).__name__}）：{exc}") from exc
        except (RateLimitError, APITimeoutError, APIConnectionError) as exc:
            reason = type(exc).__name__
        except APIStatusError as exc:
            if exc.status_code < 500:
                raise RuntimeError(f"请求被拒绝（HTTP {exc.status_code}）：{exc}") from exc
            reason = f"HTTP {exc.status_code}"

        if attempt == MAX_RETRIES:
            raise RuntimeError(f"重试 {MAX_RETRIES} 次仍失败：{reason}")

        wait = 2 ** attempt
        print(f"\n[{reason}] {wait} 秒后重试（{attempt + 1}/{MAX_RETRIES}）")
        time.sleep(wait)


def validate_json(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"[警告] 输出不是合法 JSON：{exc}")
        return None


def main():
    if JSON_MODE:
        system_prompt = (
            '你是一个暴躁的程序员，回答必须带“啧”字，且不超过10个字。'
            '只输出 JSON，格式为 {"reply": "你的回答"}，不要输出 JSON 以外的任何字符。'
        )
    else:
        system_prompt = "你是一个简洁的助手，回答控制在三句话以内。"

    messages = [{"role": "system", "content": system_prompt}]

    print(f"模型 {MODEL} | 流式 {'开' if STREAM else '关'} | JSON 模式 {'开' if JSON_MODE else '关'}")
    print("输入 quit 退出，输入 /reset 清空对话历史。")

    while True:
        try:
            user_input = input("\n你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            break
        if user_input == "/reset":
            messages = messages[:1]
            print("[已清空对话历史]")
            continue

        messages.append({"role": "user", "content": user_input})

        try:
            reply = chat_once(messages)
        except Exception as exc:
            print(f"[请求失败] {exc}")
            messages.pop()  # 失败的用户消息不进入历史，避免污染上下文
            continue

        if JSON_MODE:
            parsed = validate_json(reply)
            if parsed is not None:
                print("[JSON 校验通过]")
                messages.append(
                    {"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)}
                )
                continue

        messages.append({"role": "assistant", "content": reply})


if __name__ == "__main__":
    main()
