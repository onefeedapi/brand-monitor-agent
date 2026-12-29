"""OneFeedAPI Brand Monitor. Python 3.9+, standard library only."""
import argparse
import collections
import datetime as dt
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

SOURCES = {
    'Xiaohongshu': '/v1/xiaohongshu/notes/search',
    'Douyin': '/v1/douyin/videos/search',
    'Bilibili': '/v1/bilibili/videos/search',
}
ROOT = Path(__file__).resolve().parent
SAMPLES = {
    'Issue': ['broken refund crash failed error overheating leaks disappointed',
              '坏了 漏水 退款 退货 闪退 故障 失望 客服不回复 无法使用 发热 严重掉电'],
    'Buying': ['price discount buy purchase order stock available coupon cost',
               '价格 哪里买 多少钱 优惠 券 购买 下单 有货 补货 想买 值得买吗'],
    'Request': ['please add feature wish support improve missing option',
                '希望 新增 功能 建议 改进 能否支持 缺少 期待 增加'],
    'Praise': ['excellent love amazing great recommend perfect happy',
               '好用 喜欢 推荐 满意 不错 好评 惊喜 很棒 真香'],
}
ACTIONS = {
    'Issue': 'Inspect the cited posts and verify the reported problem before escalating.',
    'Buying': 'Check whether the product page answers questions about price and availability.',
    'Request': 'Compare the requested change with the product backlog.',
    'Praise': 'Review which benefits people mention before drawing conclusions.',
    'Other': 'Review the examples manually. No clear intent was detected.',
}


def norm(s):
    return unicodedata.normalize('NFKC', s).casefold()


def features(text):
    for token in re.findall(r'[a-z]+|[一-鿿]+', norm(text)):
        if token.isascii() or len(token) == 1:
            yield token
        else:
            yield from (token[i:i+2] for i in range(len(token)-1))


# Multinomial naive Bayes with equal class priors and additive smoothing.
TRAIN = {k: collections.Counter(features(' '.join(v))) for k, v in SAMPLES.items()}
VOCAB = set().union(*TRAIN.values())


def classify(text):
    words = set(features(text)) & VOCAB
    if not words:
        return 'Other'
    scores = {k: sum(math.log((counts[w]+0.3)/(sum(counts.values())+0.3*len(VOCAB)))
                     for w in words) for k, counts in TRAIN.items()}
    a, b = sorted(scores, key=scores.get, reverse=True)[:2]
    return a if scores[a]-scores[b] >= 0.9 else 'Other'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(source, brand, cap, identity):
    query = urllib.parse.urlencode({'query': brand, 'sort': 'latest'})
    req = urllib.request.Request('https://onefeedapi.com'+SOURCES[source]+'?'+query,
        headers={'Authorization': 'Bearer '+os.environ['ONEFEEDAPI_KEY'],
                 'X-Max-Price': cap, 'Idempotency-Key': identity})
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(req, timeout=25) as res:
        return json.loads(res.read(4_000_000))


def extract(payload, brand):
    if payload.get('code') != 'ok':
        raise ValueError('API error')
    items = payload['data']['items']
    if not isinstance(items, list):
        raise ValueError('Malformed page')
    for item in items:
        text = ' '.join(' '.join(str(item.get(k) or '') for k in ('title','text')).split())
        key = item.get('id') or item.get('post_id') or item.get('url')
        if not key or norm(brand) not in norm(text):
            continue
        url = str(item.get('url') or '')
        if not re.fullmatch(r'https://[a-zA-Z0-9.-]+/[^\s]*', url):
            url = ''
        yield str(key), text[:240], url, classify(norm(text).replace(norm(brand), ' '))


def render(brand, day, rows, status, demo):
    esc = html.escape
    totals = collections.Counter(r[4] for r in rows)
    focus = max(totals, key=totals.get) if totals else None
    if totals['Issue']:
        focus = 'Issue'
    channels = sorted({r[0] for r in rows if r[4] == focus})
    note = ('No new matching posts on successful sources.' if any(
        x.startswith('OK') for x in status.values()) else 'No usable coverage. Check credentials and budget.')
    if focus:
        note = f'{focus} · {totals[focus]} signals on {", ".join(channels)}. '+ACTIONS[focus]
    title = ('SIMULATION · ' if demo else '') + brand+' · '+day+' UTC'
    cards = ''.join(f'<li>{esc(s)} · {esc(v)}</li>' for s,v in status.items())
    articles = []
    for source, key, body, url, label in sorted(rows, key=lambda x:x[4]!=focus):
        ref = esc(source+' / '+key)
        if url:
            ref = f'<a rel="noreferrer noopener" href="{esc(url)}">{ref}</a>'
        articles.append(f'<article><strong>{label}</strong> · {ref}<p>{esc(body)}</p></article>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{esc(title)}</title><style>
body{{max-width:760px;margin:6vh auto;padding:0 20px;color:#162d37;background:#f4f7f6;font:17px/1.55 system-ui;overflow-wrap:anywhere}}
article,aside{{padding:18px;background:white;margin:12px 0;border-radius:12px}}
aside{{border-left:5px solid #058577}}a,strong{{color:#006559}}small{{color:#45616a}}
</style><small>ONEFEEDAPI / BRAND MONITOR</small><h1>{esc(title)}</h1>
<h2>{len(rows)} newly observed posts</h2><aside>{esc(note)}</aside>
<ul>{cards}</ul><small>One search page per source. First run is a baseline.
Automated labels may be wrong. Source text is untrusted.</small>
{''.join(articles)}</html>"""


def run(folder, brand, day, cap=None, fixtures=None):
    demo = fixtures is not None
    if not demo and (not os.getenv('ONEFEEDAPI_KEY') or not re.fullmatch(
            r'0\.[0-9]{1,6}', cap or '') or float(cap) <= 0):
        raise ValueError('Live mode requires ONEFEEDAPI_KEY and a positive cap below 1 USD.')
    digest = hashlib.sha256(norm(brand).encode()).hexdigest()
    dest = Path(folder)/('demo' if demo else 'live')/digest[:16]
    dest.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(dest/'history.sqlite')
    try:
        db.execute('CREATE TABLE IF NOT EXISTS attempts(day,source,status,PRIMARY KEY(day,source))')
        db.execute('CREATE TABLE IF NOT EXISTS posts(day,source,id,body,url,label,PRIMARY KEY(source,id))')
        for src in SOURCES:
            with db:
                if not db.execute('INSERT OR IGNORE INTO attempts VALUES(?,?,?)',
                                  (day,src,'Interrupted or still running')).rowcount:
                    continue
            try:
                key = f'brand-{digest}-{day}-{src}'
                page = fixtures[src] if demo else fetch(src,brand,cap,key)
                records = list(extract(page,brand))
                with db:
                    count = 0
                    for record in records:
                        count += db.execute('INSERT OR IGNORE INTO posts VALUES(?,?,?,?,?,?)',
                                            (day,src,*record)).rowcount
                    status = f'OK · {count} new'
                    if page.get('warnings'):
                        status += ' · partial response warning'
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
                status = 'Unavailable · '+('HTTP '+str(err.code) if isinstance(
                    err, urllib.error.HTTPError) else type(err).__name__)
            with db:
                db.execute('UPDATE attempts SET status=? WHERE day=? AND source=?',(status,day,src))
        status = dict(db.execute('SELECT source,status FROM attempts WHERE day=?',(day,)))
        rows = list(db.execute('SELECT source,id,body,url,label FROM posts WHERE day=?',(day,)))
        path = dest/(day+'.html')
        tmp = dest/f'.{day}-{os.getpid()}.tmp'
        tmp.write_text(render(brand,day,rows,status,demo), encoding='utf-8')
        tmp.replace(path)
        latest = dest/f'.latest-{os.getpid()}.tmp'
        latest.write_bytes(path.read_bytes())
        latest.replace(dest/'latest.html')
        return path, status
    finally:
        db.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live',action='store_true')
    p.add_argument('--daily',action='store_true',help='Stay running and check each UTC day')
    p.add_argument('--brand')
    p.add_argument('--max-price',help='USD per source, e.g. 0.02')
    p.add_argument('--out',default='reports')
    args = p.parse_args()
    if args.live and not (args.brand and args.brand.strip() and args.max_price):
        p.error('Live mode needs --brand and --max-price')
    if not args.live and (args.brand or args.max_price):
        p.error('Demo uses the fictional brand MossCup. Live access requires --live.')
    demo = None if args.live else json.loads((ROOT/'demo.json').read_text(encoding='utf-8'))
    previous = None
    while True:
        day = dt.datetime.now(dt.timezone.utc).date().isoformat()
        if day != previous:
            path, status = run(args.out,(args.brand or 'MossCup').strip(),day,args.max_price,demo)
            print(path, status, flush=True)
            previous = day
            if not args.daily:
                return int(any(not s.startswith('OK') for s in status.values()))
        time.sleep(60)


if __name__ == '__main__':
    raise SystemExit(main())
