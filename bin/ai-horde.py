"""通过本机 New API (v1.0.0-rc.53) 试用外部 AI Horde。社区节点可见聊天内容。

1. 启动本地服务后，执行 python3 bin/ai-horde.py setup 配置渠道和零价。
2. 在游乐场选择 horde-qwen3.5-9b 即可聊天。
3. 测试客户端时，在令牌管理创建仅限此模型、127.0.0.1、有效期 7 天的令牌。
   执行 python3 bin/ai-horde.py test 或 python3 bin/ai-horde.py test --stream。

密码和令牌通过终端输入，不写入文件。仅测试时发送固定问候。
"""

import argparse
import getpass
import http.client
import json
from contextlib import closing


MODEL = "horde-qwen3.5-9b"
CHANNEL = {
    "name": "AI Horde · Qwen3.5-9B 免费试用",
    "type": 1,
    "group": "default",
    "base_url": "https://oai.aihorde.net",
    # Public anonymous access documented at https://github.com/Haidra-Org/AI-Horde
    "key": "0000000000",
    "models": MODEL,
    "test_model": MODEL,
    "model_mapping": json.dumps({MODEL: "lmstudio/Qwen3.5-9B"}),
    "param_override": json.dumps({"horde": {"conformance": "best_effort"}}),
    "status": 1,
    "auto_ban": 0,
    "weight": 1,
    "priority": 0,
    "remark": "社区节点可见输入输出，请仅使用非敏感测试内容。仅用于免费聊天试用。",
}


def setup():
    headers = {"Content-Type": "application/json"}

    def api(path, body=None, method=None):
        with closing(http.client.HTTPConnection("127.0.0.1", 3000, timeout=15)) as conn:
            verb = method or ("GET" if body is None else "POST")
            conn.request(verb, "/api/" + path, None if body is None else json.dumps(body), headers)
            response = conn.getresponse()
            if response.status != 200:
                raise SystemExit(f"{path} HTTP {response.status}")
            result = json.load(response)
            if not result.get("success"):
                raise SystemExit(f"{path} 请求失败，请检查本地控制台。")
            return result.get("data")

    if not api("status").get("setup"):
        raise SystemExit("请先在本地控制台完成初始化。")
    login = api("user/login", {"username": input("管理员账号: "), "password": getpass.getpass()})
    if not login or not login.get("access_token") or login["user"]["role"] != 100:
        raise SystemExit("需要已完成登录的超级管理员。")
    headers["Authorization"] = "Bearer " + login["access_token"]
    headers["New-Api-User"] = str(login["user"]["id"])

    matches = []
    page = 1
    while True:
        batch = api(f"channel/?p={page}&page_size=100")
        for item in batch["items"]:
            if item["name"] == CHANNEL["name"] or MODEL in item["models"].split(","):
                matches.append(item)
        if page * batch["page_size"] >= batch["total"]:
            break
        page += 1

    if matches:
        existing = matches[0]
        fields = ("type", "group", "base_url", "models", "status")
        if len(matches) != 1 or any(existing[k] != CHANNEL[k] for k in fields):
            raise SystemExit("同名渠道或模型存在冲突，已保留原配置。")
        for field in ("model_mapping", "param_override"):
            if json.loads(existing[field] or "{}") != json.loads(CHANNEL[field]):
                raise SystemExit("已有渠道的映射或参数不同，已保留原配置。")

    pricing = api("option/model_pricing?model=" + MODEL)["entries"][0]
    free = {"ModelRatio": 0}
    if pricing["model_name"] != MODEL or (pricing["configured"] and pricing["configured"] != free):
        raise SystemExit("模型已有其他定价，已保留原配置。")
    if not matches:
        api("channel/", {"mode": "single", "channel": CHANNEL})
    if not pricing["configured"]:
        change = {"model_name": MODEL, "expected_version": pricing["version"], "pricing": free}
        api("option/model_pricing", {"changes": [change]}, "PATCH")
    print(f"在 http://127.0.0.1:3000/playground 选择 {MODEL}")


def test_chat(stream):
    key = getpass.getpass("New API Key: ").strip()
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
    body = {
        "model": MODEL,
        "stream": stream,
        "max_tokens": 120,
        "messages": [{"role": "user", "content": "你好，请只回复一句中文问候。"}],
    }
    with closing(http.client.HTTPConnection("127.0.0.1", 3000, timeout=125)) as conn:
        conn.request("POST", "/v1/chat/completions", json.dumps(body), headers)
        response = conn.getresponse()
        if response.status != 200:
            raise SystemExit(f"HTTP {response.status}，请检查令牌和上游可用性。")
        if stream:
            parts = []
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    break
                for choice in json.loads(data).get("choices", []):
                    parts.append(choice["delta"].get("content") or "")
            else:
                raise SystemExit("流式响应中断。")
            reply = "".join(parts)
        else:
            reply = json.load(response)["choices"][0]["message"]["content"]
        if not reply or not reply.strip():
            raise SystemExit("模型未返回文本。")
        print(reply)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["setup", "test"])
    parser.add_argument("--stream", action="store_true")
    args = parser.parse_args()
    if args.command == "setup":
        setup()
    else:
        test_chat(args.stream)
