# -*- coding: utf-8 -*-
"""
fetch_data.py — 抓取 A 股月度行情（后复权 hfq，保证历史价格为正）与股票池快照
输入 : 无（联网：新浪行情列表 + 腾讯月K接口）
输出 : 03_结果/empirical/universe.csv
       03_结果/empirical/monthly_raw.csv.gz
       03_结果/empirical/fetch_log.json
说明 : 只读公开接口；写入 sources.md 登记 URL 与访问日期。
"""
import json, csv, gzip, time, os, sys, io, urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'empirical')
os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36',
      'Referer': 'https://finance.sina.com.cn/'}
N_UNIVERSE = 1000

def http_get(url, tries=4, timeout=20):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError('failed %s: %r' % (url, last))

def fetch_universe():
    rows, page = [], 1
    while page <= 40:
        url = ('https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
               'Market_Center.getHQNodeData?page=%d&num=80&sort=nmc&asc=0&node=hs_a' % page)
        txt = http_get(url)
        try:
            data = json.loads(txt)
        except Exception:
            break
        if not data:
            break
        rows += data
        if len(rows) >= 1200 or len(data) < 80:
            break
        page += 1
        time.sleep(0.3)
    # dedupe & sort by 流通市值
    seen, uniq = set(), []
    for r in rows:
        if r['symbol'] in seen: continue
        seen.add(r['symbol']); uniq.append(r)
    uniq.sort(key=lambda r: -float(r.get('nmc') or 0))
    return uniq[:N_UNIVERSE], len(uniq)

def fetch_kline(sym, bars=260):
    url = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,month,,,%d,hfq' % (sym, bars)
    txt = http_get(url)
    j = json.loads(txt)
    d = j.get('data', {}).get(sym, {})
    rows = None
    for k in ('hfqmonth', 'qfqmonth', 'month'):
        if k in d and isinstance(d[k], list) and d[k]:
            rows = d[k]; break
    out = []
    if rows:
        for it in rows:
            if len(it) < 6: continue
            out.append((it[0][:10], float(it[1]), float(it[2]), float(it[3]), float(it[4]), float(it[5])))
    return sym, out

if __name__ == '__main__':
    t0 = time.time()
    uni, total = fetch_universe()
    print('universe top', len(uni), 'of', total, flush=True)
    with open(os.path.join(OUT, 'universe.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['rank', 'symbol', 'code', 'name', 'nmc_yi', 'mktcap_yi', 'pe', 'pb', 'turnoverratio', 'price'])
        for i, r in enumerate(uni, 1):
            w.writerow([i, r['symbol'], r['code'], r['name'], round(float(r['nmc']) / 1e4, 2),
                        round(float(r['mktcap']) / 1e4, 2), r.get('per'), r.get('pb'),
                        r.get('turnoverratio'), r.get('trade')])

    ok, bad = {}, []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_kline, r['symbol']): r['symbol'] for r in uni}
        for i, fut in enumerate(as_completed(futs), 1):
            sym = futs[fut]
            try:
                _, rows = fut.result()
                if len(rows) >= 24: ok[sym] = rows
                else: bad.append(sym)
            except Exception as e:  # noqa
                bad.append(sym)
            if i % 100 == 0:
                print(i, 'done, ok', len(ok), 'bad', len(bad), 'elapsed %.0fs' % (time.time() - t0), flush=True)

    with gzip.open(os.path.join(OUT, 'monthly_raw.csv.gz'), 'wt', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'open', 'close', 'high', 'low', 'volume'])
        for sym in sorted(ok):
            for row in ok[sym]:
                w.writerow([sym, row[0], row[1], row[2], row[3], row[4], row[5]])
    log = {'n_universe': len(uni), 'n_ok': len(ok), 'n_bad': len(bad), 'bad': bad[:50],
           'elapsed_sec': round(time.time() - t0, 1), 'fetched_at': time.strftime('%Y-%m-%d %H:%M:%S')}
    json.dump(log, open(os.path.join(OUT, 'fetch_log.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('DONE', log['n_ok'], 'ok,', log['n_bad'], 'bad, %.0fs' % (time.time() - t0), flush=True)
