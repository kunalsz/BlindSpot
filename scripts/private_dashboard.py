"""Open the IAM-protected BlindSpot stack via a loopback-only SigV4 bridge."""
import argparse
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.exceptions import BotoCoreError


class Bridge(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        target = urlsplit(self.path)
        local = f"127.0.0.1:{self.server.server_port}"
        if (self.headers.get("Host") != local or
                self.headers.get("Origin", "http://"+local) != "http://"+local or
                self.headers.get("Sec-Fetch-Site","none") not in ("none","same-origin")):
            return self.send_error(403)
        if self.command == "POST":
            if target.path != "/simulate" or self.headers.get_content_type() != "application/json":
                return self.send_error(400)
            try:
                size = int(self.headers.get("Content-Length","0"))
            except ValueError:
                return self.send_error(400)
            if not 0 < size <= 4096:
                return self.send_error(413)
            body = self.rfile.read(size)
        elif re.fullmatch(r"/(?:app\.js|style\.css|live|catalog|audit|episodes(?:/[0-9]+)?|health)?",target.path):
            body = b""
        else:
            return self.send_error(404)
        query = urlencode(sorted(parse_qsl(target.query)),quote_via=quote)
        path = target.path + ("?"+query if query else "")
        upstream = HTTPSConnection(self.server.host, timeout=20)
        try:
            req = AWSRequest(method=self.command,url="https://"+self.server.host+path,
                             data=body,headers={"Content-Type":"application/json"} if body else {})
            auth = SigV4Auth(self.server.credentials.get_frozen_credentials(),
                             "execute-api", self.server.region)
            auth.add_auth(req)
            upstream.request(self.command,path,body,dict(req.headers))
            res = upstream.getresponse()
            result = res.read()
            self.send_response(res.status)
            for key in ("Content-Type","X-Request-Id","X-Runtime"):
                if res.getheader(key):
                    self.send_header(key,res.getheader(key))
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","frame-ancestors 'none'; default-src 'self'; style-src 'self' 'unsafe-inline'")
            self.send_header("Content-Length",str(len(result)))
            self.end_headers()
            self.wfile.write(result)
        except (OSError,BotoCoreError):
            self.send_error(502,"Check your network and AWS login")
        finally:
            upstream.close()

    do_POST = do_GET


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile",default="blindspot")
    parser.add_argument("--region",default="ap-south-1")
    parser.add_argument("--port",type=int,default=8046)
    args = parser.parse_args()
    session = boto3.Session(profile_name=args.profile,region_name=args.region)
    stack = session.client("cloudformation").describe_stacks(StackName="blindspot")["Stacks"][0]
    host = urlsplit(next(o["OutputValue"] for o in stack["Outputs"]
                         if o["OutputKey"]=="DashboardUrl")).hostname
    if not re.fullmatch(r"[a-z0-9]+\.execute-api\."+re.escape(args.region)+r"\.amazonaws\.com",host):
        raise ValueError("Unexpected stack output")
    with ThreadingHTTPServer(("127.0.0.1",args.port),Bridge) as server:
        server.region = args.region
        server.credentials = session.get_credentials()
        server.host = host
        print(f"Open http://127.0.0.1:{args.port}/ in a new tab. Ctrl+C stops access.",flush=True)
        server.serve_forever()
