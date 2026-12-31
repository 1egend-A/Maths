# -*- coding: utf-8 -*-
"""
fetch_data_all.py — 抓取全 A 股（沪深主板/创业板/科创板，不含 B 股）月度后复权行情，用于稳健性检验
输入 : 无（联网：新浪行情列表 + 腾讯月 K 接口）；已有个股（monthly_raw.csv.gz）与断点文件 _fetch_all_partial.jsonl 自动跳过
输出 : 03_结果/empirical/universe_all.csv
       03_结果/empirical/monthly_raw_all.csv.gz
       03_结果/empirical/fetch_log_all.json

实现要点：分块（120 只/块）+ 每块 75s 超时；卡住的个股记入 bad 并继续下一块（不再无限等待）。
"""
import json, csv, gzip, time, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, '03_结果', 'empirical')
PARTIAL = os.path.join(OUT, '_fetch_all_partial.jsonl')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36',
      'Referer': 'https://finance.sina.com.cn/'}


def http_get(url, tries=2, timeout=12):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:  # noqa
            last = e
            time.sleep(0.8 * (i + 1))
    raise RuntimeError('failed %s: %r' % (url, last))


def fetch_universe_all():
    rows, page = [], 1
    while page <= 120:
        url = ('https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
               'Market_Center.getHQNodeData?page=%d&num=80&sort=nmc&asc=0&node=hs_a' % page)
        try:
            txt = http_get(url)
            data = json.loads(txt)
        except Exception:
            data = None
        if not data:
            break
        rows += data
        if len(data) < 80:
            break
        page += 1
        time.sleep(0.2)
    seen, uniq = set(), []
    for r in rows:
        if r['symbol'] in seen:
            continue
        seen.add(r['symbol'])
        uniq.append(r)
    uniq = [r for r in uniq if r['symbol'][:2] in ('sh', 'sz') and r['symbol'][2:4] in ('60', '68', '00', '30')]
    uniq.sort(key=lambda r: -float(r.get('nmc') or 0))
    return uniq


def fetch_kline(sym, bars=260):
    url = 'https://ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,month,,,%d,hfq' % (sym, bars)
    txt = http_get(url)
    j = json.loads(txt)
    d = j.get('data', {}).get(sym, {})
    rows = None
    for k in ('hfqmonth', 'qfqmonth', 'month'):
        if k in d and isinstance(d[k], list) and d[k]:
            rows = d[k]
            break
    out = []
    if rows:
        for it in rows:
            if len(it) < 6:
                continue
            out.append([it[0][:10], float(it[1]), float(it[2]), float(it[3]), float(it[4]), float(it[5])])
    return sym, out


def main():
    t0 = time.time()
    uni_path = os.path.join(OUT, 'universe_all.csv')
    if os.path.exists(uni_path) and os.path.getsize(uni_path) > 1000:
        with open(uni_path, encoding='utf-8') as f:
            uni = [r['symbol'] for r in csv.DictReader(f)]
    else:
        uni = [r['symbol'] for r in fetch_universe_all()]
        with open(uni_path, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            w.writerow(['rank', 'symbol', 'code', 'name', 'nmc_yi', 'mktcap_yi', 'pe', 'pb', 'turnoverratio', 'price'])
            # re-fetch details
            for i, r in enumerate(fetch_universe_all(), 1):
                w.writerow([i, r['symbol'], r['code'], r['name'], round(float(r['nmc']) / 1e4, 2),
                            round(float(r['mktcap']) / 1e4, 2), r.get('per'), r.get('pb'),
                            r.get('turnoverratio'), r.get('trade')])
    print('universe', len(uni), flush=True)

    ok = {}
    prev = os.path.join(OUT, 'monthly_raw.csv.gz')
    if os.path.exists(prev):
        with gzip.open(prev, 'rt', encoding='utf-8') as f:
            rd = csv.reader(f)
            next(rd)
            for row in rd:
                ok.setdefault(row[0], []).append([row[1]] + [float(x) for x in row[2:]])
    print('from top-1000 file:', len(ok), flush=True)

    if os.path.exists(PARTIAL):
        with open(PARTIAL, encoding='utf-8') as f:
            for line in f:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if len(d.get('rows') or []) >= 24:
                    ok[d['symbol']] = d['rows']
    print('with checkpoints:', len(ok), flush=True)

    todo = [s for s in uni if s not in ok]
    bad = []
    CH = int(os.environ.get('B1_CHUNK', '60'))
    WORKERS = int(os.environ.get('B1_WORKERS', '3'))
    PAUSE = float(os.environ.get('B1_PAUSE', '0.3'))
    blocked = False
    for ci in range(0, len(todo), CH):
        chunk = todo[ci:ci + CH]
        if blocked:
            break
        got = {}
        for attempt in range(2):
            ex = ThreadPoolExecutor(max_workers=WORKERS)
            futs = {ex.submit(fetch_kline, s): s for s in chunk if s not in got}
            try:
                for fut in as_completed(futs, timeout=90):
                    sym = futs[fut]
                    try:
                        _, rows = fut.result()
                        if len(rows) >= 24:
                            got[sym] = rows
                    except Exception:
                        pass
            except Exception:
                pass
            ex.shutdown(wait=False, cancel_futures=True)
            if len(got) >= max(1, len(chunk) // 10):
                break
            print('   chunk %d attempt %d got only %d/%d (rate-limited?)' % (ci, attempt, len(got), len(chunk)), flush=True)
            if attempt == 0:
                time.sleep(90)
            else:
                blocked = True
        if blocked:
            print('STOP EARLY: server appears to throttle; %d symbols left for a later resume' % (len(todo) - ci), flush=True)
            break
        ok.update(got)
        for sym in chunk:
            if sym in got:
                with open(PARTIAL, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({'symbol': sym, 'rows': got[sym]}, ensure_ascii=False) + '\n')
            else:
                bad.append(sym)
        print('%d/%d done, ok %d bad %d, elapsed %.0fs' % (min(ci + CH, len(todo)), len(todo), len(ok), len(bad), time.time() - t0), flush=True)
        time.sleep(PAUSE)

    with gzip.open(os.path.join(OUT, 'monthly_raw_all.csv.gz'), 'wt', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'open', 'close', 'high', 'low', 'volume'])
        for sym in sorted(ok):
            for row in ok[sym]:
                w.writerow([sym] + list(row))
    log = {'n_universe': len(uni), 'n_ok': len(ok), 'n_bad': len(bad), 'n_todo': len(todo),
           'elapsed_sec': round(time.time() - t0, 1), 'fetched_at': time.strftime('%Y-%m-%d %H:%M:%S')}
    json.dump(log, open(os.path.join(OUT, 'fetch_log_all.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('DONE', len(ok), 'ok,', len(bad), 'bad, %.0fs' % (time.time() - t0), flush=True)
    os._exit(0)


if __name__ == '__main__':
    main()
