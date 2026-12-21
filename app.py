"""An HTTP/JSON contract exercised entirely in-process with WSGI."""
import io
import json
import sys
from wsgiref.util import setup_testing_defaults

STATUS = {200:"OK", 201:"Created", 400:"Bad Request", 404:"Not Found",
          405:"Method Not Allowed", 415:"Unsupported Media Type", 422:"Unprocessable Entity"}


def app(env, start):
    path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
    allowed = {"/health":"GET","/tickets":"POST"}
    headers = [("Content-Type","application/json; charset=utf-8")]
    if path not in allowed:
        code, msg = 404, {"error":"not found"}
    elif method != allowed[path]:
        headers.append(("Allow",allowed[path]))
        code, msg = 405, {"error":"method not allowed"}
    elif path == "/health":
        code, msg = 200, {"ok":True}
    elif env.get("CONTENT_TYPE","").partition(";")[0].lower().strip() != "application/json":
        code, msg = 415, {"error":"expected application/json"}
    else:
        try:
            raw = env["wsgi.input"].read(int(env.get("CONTENT_LENGTH") or 0))
            item = json.loads(raw)
        except (UnicodeError,ValueError):
            code, msg = 400, {"error":"invalid JSON"}
        else:
            label = item.get("title") if isinstance(item,dict) else None
            if isinstance(label,str) and label.strip():
                code, msg = 201, {"title":label.strip()}
            else:
                code, msg = 422, {"error":"title is required"}
    out = json.dumps(msg).encode()
    start(f"{code} {STATUS[code]}", [*headers, ("Content-Length",str(len(out)))])
    return [out]


def request(path, method="GET", raw=b"", media="application/json"):
    env = {}; setup_testing_defaults(env)
    env.update(PATH_INFO=path, REQUEST_METHOD=method, CONTENT_LENGTH=str(len(raw)),
               CONTENT_TYPE=media)
    env["wsgi.input"] = io.BytesIO(raw)
    meta = []
    body = b"".join(app(env,lambda s,h:meta.extend([s,dict(h)])))
    s,h = meta
    assert int(h["Content-Length"]) == len(body)
    assert h["Content-Type"].startswith("application/json")
    return int(s[:3]), json.loads(body), h


if __name__ == "__main__":
    if "--check" in sys.argv:
        assert request("/health")[:2] == (200,{"ok":True})
        assert request("/tickets","POST",b'{"title":"  hi  "}')[:2] == (201,{"title":"hi"})
        assert request("/tickets","POST",b"bad")[0] == 400
        assert request("/tickets","POST",b'[]')[0] == 422
        assert request("/tickets","POST",b'{"title":" " }')[0] == 422
        assert request("/tickets","POST",b"{}","text/plain")[0] == 415
        code,_,h = request("/tickets")
        assert (code,h["Allow"]) == (405,"POST")
        assert request("/missing")[0] == 404
        print("OK: eight local HTTP contract cases")
    else:
        print(request("/health")[:2])
