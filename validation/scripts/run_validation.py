"""Run CoMeta's long validations (29, 29c-29h) and the unit
tests (Validation 11) headless.

The notebook is the source of truth: this script runs its setup cells, the
Step 16 cell and the chosen validation cell in an IPython shell, then calls
the cell's own functions. See README.md in this folder.

    python run_validation.py v29  [--max-features 0.5]
    python run_validation.py v29e worker I K   [--out DIR] [--max-features sqrt]
    python run_validation.py v29e pool         [--out DIR]
    python run_validation.py v29e smoke                      (29e-29h)
    python run_validation.py unit                            (Validation 11, every test)
"""
import argparse, glob, json, os, sys, time

import matplotlib
matplotlib.use('Agg')
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SETUP_CELLS = range(1, 10)        # setup and data cells; cells 7 and 8 need a dataset and fail harmlessly
TITLES = {                         # each cell is found by the start of its title, not by its position
    'step16': '#@title 🌳 16. Exploratory Meta-Forest',
    'step16b': '#@title 🏁 16b. Predictive Benchmark',
    'v29': '#@title 🧪 Validation 29:',
    'v29b': '#@title 🧪 Validation 29b',
    'v29c': '#@title 🧪 Validation 29c',
    'v29d': '#@title 🧪 Validation 29d',
    'v29e': '#@title 🧪 Validation 29e',
    'v29f': '#@title 🧪 Validation 29f',
    'v29g': '#@title 🧪 Validation 29g',
    'v29h': '#@title 🧪 Validation 29h',
    'step8': '#@title ⚙️ 8. Subgroup Analysis: Configuration',
    'step9': '#@title 🔬 9. Subgroup Analysis: Execution',
    'step12': '#@title 📈 12. Meta-Regression',
    'step14': '#@title 📈📈 14. Non-Linear Spline',
    'step19': '#@title 📉 19. Publication Bias: PET-PEESE',
    'vimports': '#@title 🧪 Validation: Imports',
    'unit': '#@title 🧪 Validation 11:',
}
# cells whose code the unit tests check (the test cell skips, with a reason, the tests of a step not run)
UNIT_CELLS = ['step8', 'step9', 'step12', 'step14', 'step16', 'step16b', 'step19']
RUN_FLAG = {'v29b': 'if V29B_RUN:', 'v29c': 'if V29C_RUN:', 'v29d': 'if V29D_RUN:', 'v29e': 'if V29E_RUN:',
            'v29f': 'if V29F_RUN:', 'v29g': 'if V29G_RUN:', 'v29h': 'if V29H_RUN:'}
NEEDS = {'v29c': ['step16', 'step16b', 'v29'], 'v29d': ['step16', 'v29'], 'v29e': ['step16'],
         'v29f': ['step16', 'v29'], 'v29g': ['step16', 'v29'],
         'v29h': ['step16', 'step16b', 'v29', 'v29b', 'v29c']}   # 29h reuses the data and measures of 29b and 29c
OUT_FILES = {'v29c': 'v29c_w{i}.jsonl', 'v29d': 'v29d_w{i}.jsonl', 'v29e': 'v29e_w{i}.jsonl',
             'v29f': 'v29f_w{i}.jsonl', 'v29g': 'v29g_w{i}.jsonl', 'v29h': 'v29h_w{i}.jsonl'}

sh = InteractiveShell.instance()
nb = json.load(open(os.environ.get('COMETA_NB', os.path.join(REPO, 'CoMeta.ipynb')), encoding='utf-8'))


def cell(name):
    hits = [''.join(c['source']) for c in nb['cells'] if ''.join(c['source']).startswith(TITLES[name])]
    if len(hits) != 1:
        sys.exit(f"found {len(hits)} cells titled {TITLES[name]!r}")
    return hits[0]


def run(src, what, must=True):
    with capture_output():                     # the cells' widgets and messages are not needed here
        r = sh.run_cell(src, silent=True)
    if not r.success and must:
        sys.exit(f"{what} failed: {r.error_in_exec or r.error_before_exec}")
    return r.success


def setup(name, max_features=None):
    sh.run_cell("ANALYSIS_CONFIG = {}")
    for i in SETUP_CELLS:
        run(''.join(nb['cells'][i]['source']), f"cell {i}", must=False)
    for dep in NEEDS.get(name, ['step16']):
        src = cell(dep)
        if dep == 'v29':                       # definitions only: stop before the run
            src = src[:src.index('v29_results = _v29_main()')]
        elif dep in RUN_FLAG:                  # a long validation used for its definitions: stop before its switch
            src = src[:src.index(RUN_FLAG[dep])]
        run(src, dep)
    if max_features is not None:               # e.g. 'sqrt' to repeat a run made before 0.5 was the default
        mf = max_features if max_features == 'sqrt' else float(max_features)
        sh.user_ns['ML_FOREST_MAX_FEATURES'] = mf
    if name in RUN_FLAG:
        src = cell(name)
        run(src[:src.index(RUN_FLAG[name])], name)
    print('ML_FOREST_MAX_FEATURES =', sh.user_ns.get('ML_FOREST_MAX_FEATURES'), flush=True)
    return sh.user_ns


def progress(j, n, el, t):
    print(f"{j}/{n} {t} {el / 60:.1f} min", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('validation', choices=['v29', 'v29c', 'v29d', 'v29e', 'v29f', 'v29g', 'v29h', 'unit'])
    ap.add_argument('action', nargs='?', default='run', choices=['run', 'worker', 'pool', 'smoke'])
    ap.add_argument('i', nargs='?', type=int, help='worker index, 0 to K-1')
    ap.add_argument('k', nargs='?', type=int, help='number of workers')
    ap.add_argument('--out', default='.', help='folder for the record files (default: here)')
    ap.add_argument('--max-features', default=None, help="'sqrt' or a fraction; default: the notebook's")
    a = ap.parse_args()
    name, out = a.validation, os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)

    if name == 'unit':                         # every unit test, with the cells they check loaded
        sh.run_cell("ANALYSIS_CONFIG = {}")
        for i in SETUP_CELLS:
            run(''.join(nb['cells'][i]['source']), f"cell {i}", must=False)
        run(open(os.path.join(os.path.dirname(__file__), 'fixture_curtis.py')).read(), 'fixture')
        run(cell('vimports'), 'validation imports', must=False)
        for dep in UNIT_CELLS:
            run(cell(dep), dep)
        src = cell('unit').replace('ipytest.run("-vv", "--color=yes", "-rs")',
                                   'ipytest.run("-q", "--color=no", "-rs", "-p", "no:cacheprovider")')
        t0 = time.time()
        r = sh.run_cell(src)                   # not captured: pytest's summary is the output
        code = sh.user_ns.get('exit_code')
        print('UNIT exit code', code, 'in', round(time.time() - t0, 1), 's')
        sys.exit(0 if r.success and code == 0 else 1)

    if name == 'v29':                          # the 15-minute validation, with the Curtis data loaded first
        ns = setup('step16', a.max_features)
        run(open(os.path.join(os.path.dirname(__file__), 'fixture_curtis.py')).read(), 'fixture')
        if a.max_features is not None:         # the fixture reruns no cell, but set it again to be sure
            ns['ML_FOREST_MAX_FEATURES'] = a.max_features if a.max_features == 'sqrt' else float(a.max_features)
        t0 = time.time()
        run(cell('v29'), 'Validation 29')
        import pandas as pd
        pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 120)
        res = ns['v29_results']
        print(res.drop(columns=['criterion']).to_string())
        print('NOTES', res.attrs.get('notes'))
        print('STATUS', res['status'].value_counts().to_dict(), 'TOTAL', round(time.time() - t0, 1), 's')
        return

    ns = setup(name, a.max_features)
    p = name[1:]                               # 'v29e' -> '29e', function prefix _v29e_
    f = lambda s: ns[f'_v{p}_{s}']
    if a.action == 'worker':
        if a.i is None or a.k is None:
            sys.exit('worker needs I and K')
        own = os.path.join(out, OUT_FILES[name].format(i=a.i))
        if name in ('v29c', 'v29d'):           # these two write to one file and do not skip done records
            n = f('worker')(a.i, a.k, own, progress)
        else:                                  # these skip any task already recorded in any worker's file
            others = [q for q in glob.glob(os.path.join(out, OUT_FILES[name].format(i='*'))) if q != own]
            n = f('worker')(a.i, a.k, [own] + others, progress)
        print('WORKER DONE', a.i, n, flush=True)
    elif a.action == 'pool':
        recs = f('load')(sorted(glob.glob(os.path.join(out, OUT_FILES[name].format(i='*')))))
        S = f('summary')(recs)
        print(f('report')(S))
        json.dump(S, open(os.path.join(out, f'{name}_pooled.json'), 'w'), indent=1, default=str)
        print('POOLED', len(recs), '->', os.path.join(out, f'{name}_pooled.json'))
    elif a.action == 'smoke':                  # one task of each kind, on seeds no result uses
        tasks = f('tasks')()
        kinds = {}
        for t in tasks:
            kinds.setdefault(t[0], t)
        for t in kinds.values():
            t0 = time.time()
            rec = f('task')(*t, base={'v29e': 600_000, 'v29f': 700_000, 'v29g': 1_200_000, 'v29h': 900}[name])
            print('SMOKE', t, round(time.time() - t0, 1), 's', json.dumps(rec, default=str)[:300], flush=True)
    else:
        sys.exit(f"{name} needs an action: worker, pool or smoke")


if __name__ == '__main__':
    main()
