import pathlib, re
p = pathlib.Path(r'.tmp-work/esp32/evidence/trycompile-build.ninja')
b = p.read_bytes()
print('file:', p, 'bytes:', len(b))
try:
    b.decode('utf-8'); print('valid_utf8: yes')
except UnicodeDecodeError as e:
    print('valid_utf8: NO ->', e)
nonascii = sorted(set(x for x in b if x > 127))
print('non-ascii bytes:', [hex(x) for x in nonascii])
for i, line in enumerate(b.split(b'\n')):
    if any(x > 127 for x in line):
        print('line', i, ':', line.decode('latin1')[:200])
