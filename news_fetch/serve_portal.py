#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""日报门户 Web 服务：只暴露日报目录（$DAILYNEWS_DIR，默认 ../dailyreport），
端口 30000，仅允许指定 IP，其余直接关闭 TCP 连接。"""
import os
import functools
import http.server

ALLOWED = {"192.168.220.123"}
PORT = 30000
DDIR = os.path.abspath(os.path.expanduser(
    os.environ.get("DAILYNEWS_DIR")
    or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dailyreport")))


class Handler(http.server.SimpleHTTPRequestHandler):
    def handle(self):
        if self.client_address[0] not in ALLOWED:
            self.connection.close()
            return
        super().handle()


def main():
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", PORT),
                                            functools.partial(Handler, directory=DDIR))
    print("serving %s on 0.0.0.0:%d allow %s" % (DDIR, PORT, ",".join(sorted(ALLOWED))))
    httpd.serve_forever()


if __name__ == "__main__":
    main()
