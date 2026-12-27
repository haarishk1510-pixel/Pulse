"""Offline release checks. No network, running services or changes to raw evidence."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent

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
    print('Release checks passed')

if __name__ == '__main__':
    check()
