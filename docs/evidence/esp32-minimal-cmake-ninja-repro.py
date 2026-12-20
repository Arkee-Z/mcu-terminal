import subprocess, pathlib, os, psutil
base = pathlib.Path(os.environ['TEMP']) / 'ninja-cases2'
ninja = r'C:\Users\Administrator\.platformio\packages\tool-ninja\ninja.exe'
cases = {
 'python_write': r'''C:\Python315\python.exe -c "open('out.txt','w').write('hi')"''',
 'cmd_write': r'''C:\Windows\System32\cmd.exe /C "echo hi > out.txt"''',
}
for name, cmd in cases.items():
    d = base / name; d.mkdir(parents=True, exist_ok=True)
    (d / 'build.ninja').write_text('rule r\n  command = ' + cmd + '\n  description = ' + name + '\nbuild out.txt: r\n', encoding='ascii')
    p = subprocess.Popen([ninja, '-v'], cwd=str(d), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        out, _ = p.communicate(timeout=8)
        print(name, 'EXIT', p.returncode, 'OUT', out.strip()[:200].replace('\n',' | '), 'FILE', (d/'out.txt').read_text() if (d/'out.txt').exists() else 'none')
    except subprocess.TimeoutExpired:
        print(name, 'TIMEOUT after 8s')
        for q in psutil.process_iter():
            try:
                if q.ppid() == p.pid:
                    print('   child:', q.pid, q.name(), ' '.join(q.cmdline() or [])[:200])
            except Exception: pass
        p.kill(); p.communicate()
