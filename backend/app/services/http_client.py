import json
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

OPENER = build_opener(ProxyHandler({}))


def request(host, path, payload=None, timeout=10, *, multipart=None):
    if multipart is None:
        data = (
            None
            if payload is None
            else json.dumps(payload, ensure_ascii=False).encode()
        )
        content_type = "application/json"
    else:
        data, content_type = multipart
    req = Request(host + path, data, {"Content-Type": content_type})
    try:
        with OPENER.open(req, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise RuntimeError(
            f"{host}{path} 返回 HTTP {error.code}：{detail[:450]}"
        ) from error
    except OSError as error:
        raise RuntimeError(f"无法访问 {host}{path}：{error}") from error
