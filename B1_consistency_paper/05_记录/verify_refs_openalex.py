# -*- coding: utf-8 -*-
"""verify_refs_openalex.py — 用 OpenAlex 按题名检索 21 条待核文献，保存原始命中供人工比对。"""
import json, os, re, subprocess, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '_openalex_raw.json')

TARGETS = [
    ('harvey2020false', 'False (and Missed) Discoveries in Financial Economics', 2020),
    ('feng2020taming', 'Taming the Factor Zoo: A Test of New Factors', 2020),
    ('hou2020replicating', 'Replicating Anomalies', 2020),
    ('linnainmaa2018history', 'The History of the Cross-Section of Stock Returns', 2018),
    ('jensen2023replication', 'Is There a Replication Crisis in Finance?', 2023),
    ('white2000reality', 'A Reality Check for Data Snooping', 2000),
    ('romano2005stepwise', 'Stepwise Multiple Testing as Formalized Data Snooping', 2005),
    ('benjamini1995controlling', 'Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing', 1995),
    ('storey2002direct', 'A Direct Approach to False Discovery Rates', 2002),
    ('storey2004strong', 'Strong Control, Conservative Point Estimation and Simultaneous Conservative Consistency of False Discovery Rates', 2004),
    ('bailey2017probability', 'The Probability of Backtest Overfitting', 2017),
    ('bailey2014deflated', 'The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality', 2014),
    ('arnott2019backtesting', 'A Backtesting Protocol in the Era of Machine Learning', 2019),
    ('simonsohn2020specification', 'Specification Curve Analysis', 2020),
    ('gelman2014beyond', 'Beyond Power Calculations: Assessing Type S (Sign) and Type M (Magnitude) Errors', 2014),
    ('valkanov2003long', 'Long-Horizon Regressions: Theoretical Results and Applications', 2003),
    ('hansen1980forward', 'Forward Exchange Rates as Optimal Predictors of Future Spot Rates: An Econometric Analysis', 1980),
    ('newey1987simple', 'A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix', 1987),
    ('kunsch1989jackknife', 'The Jackknife and the Bootstrap for General Stationary Observations', 1989),
    ('bessembinderTimeseries', 'Time Series Variation in the Factor Zoo', 2022),
    ('bryzgalovaForest', 'Forest through the Trees: Building Cross-Sections of Stock Returns', 2020),
]

SEL = 'id,doi,title,publication_year,primary_location,biblio,type,cited_by_count'


def q(title, year):
    for attempt in range(3):
        url = ('https://api.openalex.org/works?search=%s&per-page=5&select=%s&mailto=research@example.org'
               % (urllib.parse.quote(title), SEL))
        p = subprocess.run(['curl', '-s', '-m', '30', url], capture_output=True)
        try:
            d = json.loads(p.stdout.decode('utf-8', 'ignore'))
            if 'results' in d:
                return d['results']
        except Exception:
            pass
        time.sleep(3 + 3 * attempt)
    return None


def sim(a, b):
    ta = set(re.findall(r'[a-z]+', a.lower())); tb = set(re.findall(r'[a-z]+', b.lower()))
    return len(ta & tb) / max(1, len(ta | tb))


if __name__ == '__main__':
    out = []
    for key, title, year in TARGETS:
        rs = q(title, year)
        if rs is None:
            out.append(dict(key=key, error='no response')); print(key, 'FAIL'); time.sleep(1); continue
        best, bs = None, -1
        for it in rs:
            t = it.get('title') or ''
            s = sim(title, t) - 0.02 * abs((it.get('publication_year') or 0) - year)
            if s > bs:
                best, bs = it, s
        rec = dict(key=key, query=title, year_expected=year)
        if best:
            src = (best.get('primary_location') or {}).get('source') or {}
            rec.update(dict(doi=(best.get('doi') or '').replace('https://doi.org/', ''), title=best.get('title'),
                            year=best.get('publication_year'), venue=src.get('display_name'),
                            biblio=best.get('biblio'), type=best.get('type'), sim=round(bs, 3),
                            cites=best.get('cited_by_count')))
        out.append(rec)
        print('%-24s %s | %s | %s | %s' % (key, rec.get('year'), rec.get('doi'), (rec.get('title') or '')[:55],
                                           (rec.get('venue') or '')[:35]), flush=True)
        time.sleep(1.0)
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', OUT, len(out))
