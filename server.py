#!/usr/bin/env python3
"""«Кіно зараз»: сторінка з програмою кіноканалів пакета «Престижний»."""
import datetime as dt, html, json, re, struct, threading, time, urllib.request, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Kyiv")
CINEMA = [("ViasatKinoAction_HD", "Viasat Kino Action"), ("ViasatKinohd", "Viasat Kino HD"),
          ("ViasatKinoWorld", "Viasat Kino World"), ("ViasatKinoComedy", "Viasat Kino Comedy"),
          ("cine_plus", "Cine+"), ("cine_plus_legend", "Cine+ Legend"),
          ("hollywood", "Hollywood"), ("enter_film", "Enter-фільм")]
SERIES = [("epicdrama", "Epic Drama"), ("fx", "FX"), ("fx_life", "FX Life"), ("dizi", "Dizi"),
          ("bolt", "Bolt"), ("DORAMA", "Dorama"), ("super_plus", "Super+")]
cache = {}  # канал -> (коли взято, [[unix-час, назва]])

def day(channel, date):
    req = urllib.request.Request(f"https://viasat.com.ua/program/day/{channel}/{date}",
                                 headers={"User-Agent": "kino-now/1.0"})
    page = urllib.request.urlopen(req, timeout=30).read().decode()
    rows, prev = [], None
    for t, name in re.findall(r'class="time">([\d:]+)</span>\s*<span class="title">(.*?)</span>', page, re.S):
        h, m = map(int, t.split(":"))
        start = dt.datetime.combine(date, dt.time(h, m), TZ)
        while prev and start < prev:  # програма перейшла за північ
            start += dt.timedelta(days=1)
        prev = start
        rows.append([int(start.timestamp()), " ".join(html.unescape(name).split())])
    return rows

def refresh():
    today = dt.datetime.now(TZ).date()
    for channel, _ in CINEMA + SERIES:
        try:
            rows = []
            for delta in (-1, 0, 1):
                rows += day(channel, today + dt.timedelta(days=delta))
            if rows:
                cache[channel] = (int(time.time()), sorted(rows))
        except Exception as e:  # лишаємо попередні дані
            print(channel, e, flush=True)

PAGE = """<!doctype html><html lang="uk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow"><title>Кіно зараз</title>
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Кіно зараз">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<style>
:root{color-scheme:light dark;--card:#f1f1f4;--dim:#666}
@media(prefers-color-scheme:dark){:root{--card:#1c1c1e;--dim:#9a9aa0}}
body{font:19px/1.35 -apple-system,system-ui,sans-serif;margin:0;
padding:calc(env(safe-area-inset-top) + 16px) 14px 40px}
h1{font-size:28px;margin:0 0 4px}.dim{color:var(--dim);font-size:16px}
.card{background:var(--card);border-radius:14px;padding:12px 14px;margin:10px 0}
.ch{color:var(--dim);font-size:15px;text-transform:uppercase}
.now{font-size:23px;font-weight:600;margin:4px 0}
summary{cursor:pointer;margin-top:6px}details p{margin:6px 0}
#warn{color:#d33}
</style></head><body>
<h1>Кіно зараз</h1><div class="dim" id="clock"></div><div id="warn"></div>
<div id="cinema"></div>
<details id="more"><summary>Серіали та шоу</summary><div id="series"></div></details>
<p class="dim">Неофіційна сторінка. Програма: viasat.com.ua. Час київський.</p>
<script>
const DATA=__DATA__;
const hm=t=>new Date(t*1000).toLocaleTimeString('uk-UA',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Kyiv'});
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e};
const clean=s=>s.replace(/^Х\\/ф\\s*/,'');
function draw(){
  const now=Date.now()/1000;
  document.getElementById('clock').textContent='Зараз '+hm(now);
  let oldest=now;
  for(const g of ['cinema','series']){
    const box=document.getElementById(g);
    const open=new Set([...box.querySelectorAll('details[open]')].map(d=>d.dataset.ch));
    box.replaceChildren();
    for(const c of DATA[g]){
      const card=el('div','card');card.append(el('div','ch',c.name));box.append(card);
      let i=-1;c.rows.forEach((r,k)=>{if(r[0]<=now)i=k});
      if(i<0||i===c.rows.length-1){card.append(el('div','dim','Немає програми'));continue}
      oldest=Math.min(oldest,c.at);
      card.append(el('div','now',clean(c.rows[i][1])),el('div','dim','з '+hm(c.rows[i][0])));
      card.append(el('div','',hm(c.rows[i+1][0])+' — '+clean(c.rows[i+1][1])));
      const d=el('details');d.dataset.ch=c.name;d.open=open.has(c.name);d.append(el('summary','dim','Далі'));
      for(const r of c.rows.slice(i+2,i+8))d.append(el('p','',hm(r[0])+' — '+clean(r[1])));
      card.append(d);
    }
  }
  document.getElementById('warn').textContent=now-oldest>43200?'Програма давно не оновлювалась, може бути неточною.':'';
}
draw();setInterval(draw,60000);
const loaded=Date.now();
document.addEventListener('visibilitychange',()=>{if(!document.hidden){Date.now()-loaded>18e5?location.reload():draw()}});
</script></body></html>"""

def render():
    def group(channels):
        return [{"name": name, "at": cache.get(c, (0, []))[0], "rows": cache.get(c, (0, []))[1]}
                for c, name in channels]
    data = json.dumps({"cinema": group(CINEMA), "series": group(SERIES)}, ensure_ascii=False)
    return PAGE.replace("__DATA__", data.replace("<", "\\u003c")).encode()

def icon(size=180):
    """Темний квадрат із жовтим трикутником «play»."""
    rows = b""
    for y in range(size):
        rows += b"\0"
        for x in range(size):
            inside = 62 <= x <= 134 and abs(y - 90) <= (134 - x) * 44 / 72
            rows += bytes((255, 204, 0) if inside else (24, 24, 32))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        routes = {"/": ("text/html; charset=utf-8", render),
                  "/apple-touch-icon.png": ("image/png", icon),
                  "/robots.txt": ("text/plain", lambda: b"User-agent: *\nDisallow: /\n")}
        if path not in routes:
            return self.send_error(404)
        kind, make = routes[path]
        body = make()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

def loop():
    while True:
        refresh()
        time.sleep(3 * 3600 if len(cache) == len(CINEMA + SERIES) else 600)

if __name__ == "__main__":
    threading.Thread(target=loop, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
