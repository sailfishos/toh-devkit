import re,sys
from design import CONN
s=open(sys.argv[1]).read()
got={}
for m in re.finditer(r'\(net\s+\(code "?\d+"?\)\s+\(name "([^"]+)"\)([\s\S]*?)\)\s*(?=\(net\s|\)\s*\)\s*$)',s):
    for r,p in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)',m.group(2)):
        got[(r,p)]=m.group(1).lstrip('/')
exp={(r,p):n for r,d in CONN.items() for p,n in d.items()}
bad=[(k,exp[k],got.get(k)) for k in exp if got.get(k)!=exp[k]]
extra=[(k,v) for k,v in got.items() if k not in exp and not v.startswith('unconnected')]
print('netcheck: expected',len(exp),'mismatches',bad,'extra',extra)
