"""HTTP API v2 adapter. Local SAM and Lambda use the same packaged evidence."""
import gzip
import json
import os
import time
from functools import lru_cache
from pathlib import Path

from .service import Evidence
from .monitor import read_live

ROOT = Path(__file__).resolve().parent.parent
STATIC = {"/":("index.html","text/html"),"/style.css":("style.css","text/css"),
          "/app.js":("app.js","text/javascript")}


def response(data, code=200, mime="application/json"):
    body = json.dumps(data,allow_nan=False,separators=(",",":")) if mime=="application/json" else data
    return {"statusCode":code,"body":body,"headers":{"Content-Type":mime+"; charset=utf-8",
            "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}}


def health(event, context):
    return response({"service":"blindspot","status":"ok","phase":5})


@lru_cache(maxsize=1)
def archive():
    with gzip.open(ROOT/"archive.json.gz","rt") as f:
        return Evidence(**json.load(f))


def serve(event, get_archive):
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]
    if method=="GET" and path in STATIC:
        file,mime = STATIC[path]
        return response((ROOT/"web"/file).read_text(),mime=mime)
    if method == "GET" and path == "/live":
        if os.getenv("AWS_SAM_LOCAL") or not os.getenv("CASES_TABLE"):
            return response({"error": "offline"}, 503)
        try:
            return response(read_live())
        except Exception as exc:
            print(json.dumps({"live_error": type(exc).__name__}))
            return response({"error": "unavailable"}, 503)
    if path=="/health":
        return health(event,None)
    try:
        return response(get_archive().route(method,path.removeprefix("/api"),event))
    except OverflowError:
        return response({"error":"Body exceeds 4096 bytes"},413)
    except KeyError:
        return response({"error":"Unknown endpoint or episode"},404)
    except ValueError:
        return response({"error":"Invalid request parameters"},400)


def main(event, context):
    started = time.perf_counter()
    result = serve(event,archive)
    request_id = context.aws_request_id
    result["headers"]["X-Request-Id"] = request_id
    result["headers"]["X-Runtime"] = "SAM local" if os.getenv("AWS_SAM_LOCAL") else "AWS Lambda"
    print(json.dumps({"request_id":request_id,"status":result["statusCode"],
                      "duration_ms":round((time.perf_counter()-started)*1000,2),
                      **json.loads((ROOT/"version.json").read_text())}))
    return result
