# -*- coding: utf-8 -*-
"""run_all.py — B1 一键复现：抓数 -> 模拟 -> 理论校验 -> 功效 -> CSCV -> 实证 -> 图件 -> 数字校验"""
import os, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
steps = [
    ('fetch data (top-1000)', os.path.join(ROOT, '02_代码', 'empirical', 'fetch_data.py')),
    ('fetch data (full A-share)', os.path.join(ROOT, '02_代码', 'empirical', 'fetch_data_all.py')),
    ('simulate s1/s2', os.path.join(ROOT, '02_代码', 'sim', 'run_sim.py')),
    ('simulate s3 (mixture + corrections + randomized p)', os.path.join(ROOT, '02_代码', 'sim', 'run_sim_s3.py')),
    ('proposition 1 check', os.path.join(ROOT, '02_代码', 'sim', 'theory.py')),
    ('power plan', os.path.join(ROOT, '02_代码', 'sim', 'power_plan.py')),
    ('cscv/pbo', os.path.join(ROOT, '02_代码', 'sim', 'run_cscv.py')),
    ('empirical (top-1000)', os.path.join(ROOT, '02_代码', 'empirical', 'run_empirical.py')),
    ('empirical robustness (full A-share)', os.path.join(ROOT, '02_代码', 'empirical', 'run_empirical_all.py')),
    ('gate utility (overlap + split-sample, v10)', os.path.join(ROOT, '02_代码', 'empirical', 'run_gate_utility.py')),
    ('figures (zh)', os.path.join(ROOT, '02_代码', 'figures', 'make_figures.py')),
    ('figures (en)', os.path.join(ROOT, '02_代码', 'figures', 'make_figures.py')),
    ('verify numbers', os.path.join(ROOT, '05_记录', 'verify_numbers.py')),
]
if __name__ == '__main__':
    skip_fetch = '--nofetch' in sys.argv
    for name, path in steps:
        if skip_fetch and 'fetch' in name:
            print('skip', name); continue
        env = dict(os.environ)
        if name == 'figures (en)':
            env['B1_FIG_LANG'] = 'en'
        t0 = time.time()
        print('>>', name, flush=True)
        r = subprocess.run([sys.executable, path], env=env)
        print('<<', name, 'exit', r.returncode, '%.0fs' % (time.time() - t0), flush=True)
        if r.returncode != 0:
            sys.exit(1)
    print('ALL DONE')
