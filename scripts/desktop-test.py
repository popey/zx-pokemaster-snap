#!/usr/bin/env python3
"""Require a rendered installed window, clean quit and reopening on X11."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from PIL import ImageGrab, ImageStat

results = Path('test-results/desktop').resolve()
results.mkdir(parents=True, exist_ok=True)
result = {'passed': False, 'checks': []}

def xdo(*args, check=True):
    return subprocess.run(['xdotool', *args], capture_output=True, text=True, check=check).stdout.strip()

try:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        ready = subprocess.run(['xprop', '-root', '_NET_SUPPORTED'], capture_output=True, text=True)
        if '_NET_ACTIVE_WINDOW' in ready.stdout:
            break
        time.sleep(0.2)
    else:
        raise AssertionError('Window manager never became ready')
    with tempfile.TemporaryDirectory(prefix='zx-desktop-check-', dir=Path.home()) as temporary:
        env = dict(os.environ, XDG_CONFIG_HOME=str(Path(temporary) / 'config'),
                   XDG_DATA_HOME=str(Path(temporary) / 'data'))
        for attempt in (1, 2):
            with (results / f'launch-{attempt}.log').open('w') as log:
                process = subprocess.Popen(['snap', 'run', 'zx-pokemaster'], env=env, stdout=log, stderr=subprocess.STDOUT)
                try:
                    deadline = time.monotonic() + 60
                    window = None
                    while time.monotonic() < deadline:
                        assert process.poll() is None, f'Application exited: {process.returncode}'
                        windows = xdo('search', '--onlyvisible', '--name', '^ZX Pokemaster v1\\.6$', check=False)
                        if windows:
                            window = windows.splitlines()[-1]
                            break
                        time.sleep(0.25)
                    assert window, 'Main window never appeared'
                    xdo('windowactivate', '--sync', window)
                    time.sleep(5)
                    assert process.poll() is None, 'Application died after launch'
                    geometry = dict(re.findall(r'(X|Y|WIDTH|HEIGHT)=(-?\d+)', xdo('getwindowgeometry', '--shell', window)))
                    x, y, w, h = (int(geometry[k]) for k in ('X', 'Y', 'WIDTH', 'HEIGHT'))
                    shot = ImageGrab.grab(bbox=(x, y, x+w, y+h), xdisplay=os.environ['DISPLAY'])
                    shot.save(results / f'window-{attempt}.png')
                    # Pinned ui/SorterLauncher.py defines a 500x550 minimum.
                    assert w >= 500 and h >= 550, geometry
                    assert max(ImageStat.Stat(shot.crop((30, 50, w-30, h-30)).convert('RGB')).stddev) > 5
                    result['checks'].append(f'launch {attempt}: correct title, render and survive')
                    xdo('key', '--clearmodifiers', 'alt+F4')
                    assert process.wait(timeout=15) == 0, 'Unclean close'
                    result['checks'].append(f'launch {attempt}: clean window close')
                finally:
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
            assert 'Traceback' not in (results / f'launch-{attempt}.log').read_text()
        result['passed'] = True
finally:
    (results / 'result.json').write_text(json.dumps(result, indent=2)+'\n')
print('ZX Pokemaster desktop checks passed')
