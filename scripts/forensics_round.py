#!/usr/bin/env python3
"""One forensics probe round: switch Clash AI group to NODE then probe."""
import http.client
import json
import re
import socket
import subprocess
import sys
import time

SOCK = '/var/run/clash-verge-service/users/501/verge-mihomo.sock'
SECRET = 'set-your-secret'


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__('localhost')
        self._p = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(self._p)
        self.sock = s


def api(method, path, body=None):
    c = UnixHTTP(SOCK)
    hdrs = {'Authorization': f'Bearer {SECRET}', 'Content-Type': 'application/json'}
    c.request(method, path, body=json.dumps(body) if body else None, headers=hdrs)
    r = c.getresponse()
    out = r.read().decode()
    c.close()
    return r.status, out


def switch(group, node):
    st, _ = api('PUT', f'/proxies/{group}', {'name': node})
    return st


def curl(args, timeout=15):
    r = subprocess.run(f'curl {args}', shell=True, capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip()


def probe():
    out = {}
    for proto, flag in (('v4', '-4'), ('v6', '-6')):
        raw = curl(f'{flag} -s --max-time 8 https://1.1.1.1/cdn-cgi/trace')
        m = dict(re.findall(r'(\w+)=([^\n]+)', raw))
        out[f'trace_{proto}'] = {k: m.get(k) for k in ('ip', 'loc', 'colo')}
    raw = curl("-s --max-time 12 https://policies.google.com/terms -H 'User-Agent: Mozilla/5.0'", timeout=20)
    m = re.search(r'Country version:</a>\s*([^<]+)<', raw)
    out['google_country'] = m.group(1).strip() if m else None
    out['gemini_direct'] = curl("-s --max-time 8 -o /dev/null -w '%{http_code}' https://gemini.google.com/") or '000'
    out['gemini_mixed'] = curl("-s --max-time 8 -x http://127.0.0.1:7897 -o /dev/null -w '%{http_code}' https://gemini.google.com/") or '000'
    out['genlang_direct'] = curl("-s --max-time 8 -o /dev/null -w '%{http_code}' https://generativelanguage.googleapis.com/") or '000'
    out['cloudcode_direct'] = curl("-s --max-time 8 -o /dev/null -w '%{http_code}' https://cloudcode-pa.googleapis.com/") or '000'
    return out


if __name__ == '__main__':
    node = sys.argv[1] if len(sys.argv) > 1 else None
    if node:
        st = switch('AI', node)
        print(f'switch AI -> {node}: {st}')
        if st != 204:
            sys.exit(2)
        time.sleep(3)
    result = probe()
    result['node'] = node or '(current)'
    with open(sys.argv[2] if len(sys.argv) > 2 else '/tmp/agy-probe-round.json', 'w') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
    print(json.dumps(result, ensure_ascii=False, indent=1))
