#!/usr/bin/env python3
"""Static file server for the Hetta Huskies pitch site, with security response headers.

Drop-in replacement for `python3 -m http.server 8766`. A plain http.server cannot send
response headers, so the site's clickjacking defence (a <meta> CSP `frame-ancestors`) is a
no-op — that directive is ignored in meta and only works as a real HTTP header. This server
sends it (plus a few standard hardening headers) for every response.

Run:  python3 serve.py [port]     # default 8766, binds 127.0.0.1 (behind the cloudflared tunnel)
"""
import pathlib
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

DIRECTORY = str(pathlib.Path(__file__).resolve().parent)

# Resource-loading is intentionally NOT restricted (no script-src/img-src): the page uses
# inline scripts and pulls Medium blog thumbnails from arbitrary CDNs, so a strict CSP would
# break it. These headers only harden framing/sniffing/referrer/permissions — all safe.
SECURITY_HEADERS = {
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        super().end_headers()


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    handler = partial(Handler, directory=DIRECTORY)
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving {DIRECTORY} on 127.0.0.1:{port} (with security headers)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
