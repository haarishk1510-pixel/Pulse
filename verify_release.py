"""Offline release checks. No network, running services or changes to raw evidence."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent

def check_crashes():
    report = json.loads((root/'docs/results/crash-recovery.json').read_text())
    runs = report['runs']
    assert [len(r['ids']) for r in runs] == [10]*6 + [5, 5, 1]
    assert sorted(i for r in runs for i in r['ids']) == list(range(1, 72))
    roles = {'gateway', 'invoice', 'inventory', 'payment', 'broker'}
    assert {r['roles'][0] for r in runs[:5]} == roles
    assert set(runs[5]['roles']) == roles
    guide = (root/'RECOVERY.md').read_text()
    portfolio = (root/'docs/PULSE-Portfolio.html').read_text()
    for run in runs[:6]:
        assert len(run['stages']) == 10 and 'complete' not in run['stages']
        before = [line.split() for line in run['before'].splitlines()]
        after = [line.split() for line in run['after'].splitlines()]
        assert len(before) == len(after) == len(run['roles'])
        for role, (name, pid, count), (new_name, new_pid, new_count) in zip(run['roles'], before, after):
            assert name == new_name == f'/pulsecrashlab-{role}-1'
            assert pid != new_pid and int(new_count) == int(count)+1
        label = f"{run['seconds']:.2f} s"
        assert label in guide and label in portfolio
    assert report['verified_orders'] == 71 and report['stock'] == 100-71
    assert report['simulated_inr'] == 71*2499 and report['unresolved_commands'] == 0
    assert {line.split()[0] for line in report['queues'].splitlines()
            if line.split()[1:] == ['0','0','1']} == roles - {'broker'}
    assert [line.split()[1] for line in report['controlled_stop_log'].splitlines()
            if line.startswith('payment')] == ['5','10']
    print('Crash evidence verified: six restart records and 71 unique order IDs')


def check():
    if not __debug__:
        raise RuntimeError('Run without -O')
    subprocess.run([sys.executable, '-m', 'unittest', '-v'], cwd=root, check=True)
    for path in root.glob('*.py'):
        compile(path.read_bytes(), str(path), 'exec')
    for doc in root.rglob('*.md'):
        text = doc.read_text()
        links = re.findall(r'\]\(([^)]+)\)|<img src="([^"]+)"', text)
        for md, image in links:
            target = (md or image).split('#')[0]
            if target and '://' not in target:
                assert (doc.parent / target).exists(), (doc, target)
    with tempfile.TemporaryDirectory() as tmp:
        for folder in ('benchmark','benchmark75','confirm75'):
            src = root / folder
            dest = Path(tmp) / folder
            shutil.copytree(src / 'results', dest / 'results')
            shutil.copy(src / 'analyze.py', dest)
            subprocess.run([sys.executable,'analyze.py'],cwd=dest,check=True,stdout=subprocess.DEVNULL)
            saved = json.loads((src/'results/summary.json').read_text())
            actual = json.loads((dest/'results/summary.json').read_text())
            assert actual == saved, folder
            assert actual['http_errors'] == 0 and actual['integrity'] == 'PASS'
            queues = (src/'results/queues.txt').read_text().splitlines()
            assert {line.split()[0] for line in queues if line.split()[1:]==['0','0']} == {
                'gateway','inventory','payment','invoice'}
            assert (src/'load.py').read_bytes()==(root/'benchmark/load.py').read_bytes()
            print(folder, 'verified',actual['orders'],'orders')
    check_crashes()
    print('Release checks passed')

if __name__ == '__main__':
    check()
