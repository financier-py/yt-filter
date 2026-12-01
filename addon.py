# прогоняем запросы и ответы YouTube через скрипты Maasea в worker.js
# какой адрес каким скриптом - как в YouTube.Enhance.sgmodule той же версии
import asyncio
import base64
import itertools
import json
import logging
import os
import re

from mitmproxy import http

HERE = os.path.dirname(os.path.abspath(__file__))
DUMP = os.environ.get("DUMP")
if DUMP:
    os.makedirs(DUMP, exist_ok=True)

API = re.compile(r"^https://youtubei\.googleapis\.com/youtubei/v1/(browse|next|player|search|reel/reel_watch_sequence|guide|account/get_setting|get_watch|log_event|config)(\?.*)?$")
LOG_EVENT = re.compile(r"^https://youtubei\.googleapis\.com/youtubei/v1/log_event")
INIT = re.compile(r"^https?://[\w-]+\.googlevideo\.com/initplayback.+&ack.*")
# реклама посреди ролика идет отдельным запросом, в модуле его нет.
# пустой protobuf дает поля по умолчанию, то есть без рекламы
AD_BREAK = re.compile(r"^https://youtubei\.googleapis\.com/youtubei/v1/player/ad_break")


def status(v):
    # у Surge тут число, у Quantumult X - строка вида "HTTP/1.1 200 OK"
    return int(re.search(r"\d{3}", str(v)).group())


ARGUMENT = json.dumps({"captionLang": "off", "lyricLang": "off", "blockUpload": True,
                       "blockImmersive": True, "blockShorts": False, "debug": bool(DUMP)})


class Filter:
    def __init__(self):
        self.proc = None
        self.waiting = {}
        self.ids = itertools.count()

    async def running(self):
        await self.start()

    async def start(self):
        self.proc = await asyncio.create_subprocess_exec(
            "node", os.path.join(HERE, "worker.js"),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            limit=64 * 1024 * 1024)
        asyncio.create_task(self.read())

    async def read(self):
        proc = self.proc
        while line := await proc.stdout.readline():
            d = json.loads(line)
            fut = self.waiting.pop(d.pop("id"), None)
            if fut and not fut.done():
                fut.set_result(d)
        # worker упал - пропускаем ждущие запросы как есть и перезапускаем
        for fut in self.waiting.values():
            fut.set_result({})
        self.waiting.clear()
        logging.warning("worker.js exited, restarting")
        await asyncio.sleep(1)
        await self.start()

    async def call(self, script, flow, with_response):
        job = {"id": next(self.ids), "script": script, "argument": ARGUMENT,
               "url": flow.request.pretty_url, "method": flow.request.method,
               "reqHeaders": dict(flow.request.headers),
               "reqBody": base64.b64encode(flow.request.content or b"").decode()}
        if with_response:
            job |= {"status": flow.response.status_code,
                    "respHeaders": dict(flow.response.headers),
                    "respBody": base64.b64encode(flow.response.content or b"").decode()}
        fut = asyncio.get_running_loop().create_future()
        self.waiting[job["id"]] = fut
        self.proc.stdin.write((json.dumps(job) + "\n").encode())
        try:
            r = await asyncio.wait_for(fut, 10)
        except asyncio.TimeoutError:
            self.waiting.pop(job["id"], None)
            r = {}
        if "error" in r or "timeout" in r:
            logging.warning(f"{script} {flow.request.path[:60]}: {r}")
        return r

    def requestheaders(self, flow: http.HTTPFlow):
        # видео и все остальное стримим, в память не грузим
        url = flow.request.pretty_url
        if not (LOG_EVENT.match(url) or INIT.match(url) or AD_BREAK.match(url)):
            flow.request.stream = True

    def responseheaders(self, flow: http.HTTPFlow):
        url = flow.request.pretty_url
        if not (API.match(url) or INIT.match(url)):
            flow.response.stream = True

    async def request(self, flow: http.HTTPFlow):
        url = flow.request.pretty_url
        if AD_BREAK.match(url):
            flow.response = http.Response.make(200, b"", {"content-type": "application/x-protobuf"})
            return
        if not (LOG_EVENT.match(url) or INIT.match(url)):
            return
        r = await self.call("request", flow, False)
        if "response" in r:
            resp = r["response"]
            flow.response = http.Response.make(
                status(resp.get("status", 200)),
                base64.b64decode(resp.get("body", "")),
                resp.get("headers") or {})
        elif "headers" in r:
            flow.request.headers.clear()
            for k, v in r["headers"].items():
                flow.request.headers[k] = str(v)
        elif "url" in r:
            flow.request.url = r["url"]

    async def response(self, flow: http.HTTPFlow):
        url = flow.request.pretty_url
        if INIT.match(url):
            script = "ump"
        elif API.match(url):
            script = "response"
        else:
            return
        orig = flow.response.content
        r = await self.call(script, flow, True)
        if DUMP and script == "response":
            name = f"{DUMP}/{next(self.ids):05d}-{flow.request.path.split('?')[0].rsplit('/', 1)[-1]}"
            open(name + ".orig", "wb").write(orig or b"")
            if "body" in r:
                open(name + ".new", "wb").write(base64.b64decode(r["body"]))
        if "status" in r:
            flow.response.status_code = status(r["status"])
        if "headers" in r:
            flow.response.headers.clear()
            for k, v in r["headers"].items():
                flow.response.headers[k] = str(v)
        if "body" in r:
            flow.response.content = base64.b64decode(r["body"])
        if "headers" in r or "body" in r:
            # после замены заголовков длины может не быть, а HTTP/1.1 без нее падает
            flow.response.headers.pop("transfer-encoding", None)
            flow.response.headers["content-length"] = str(len(flow.response.raw_content or b""))


addons = [Filter()]
