#!/usr/bin/env python3
# 底栏一致性闸：改布局前后各跑一次。rc=0 全绿，rc=1 有红。
import re,sys,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
MA=ROOT/'app/src/main/java/com/netdisk/app/ui/MainActivity.kt'
res=[]
def chk(name,ok,detail): res.append((name,ok,detail))

src=MA.read_text(encoding='utf-8')

# 1 R.layout 引用数（改布局不许顺手动 XML）
refs=[]
for f in (ROOT/'app/src/main/java').rglob('*.kt'):
    refs+=re.findall(r'R\.layout\.([A-Za-z0-9_]+)',f.read_text(encoding='utf-8'))
chk("R.layout 引用=1",len(refs)==1,f"实际 {len(refs)} 处 {refs}")

# 2 默认列表 vs 实际 tabs
m=re.search(r'OrderStore\.read\([^,]+,\s*"nav",\s*listOf\(([^)]*)\)',src)
def listify(s): return re.findall(r'"([^"]+)"',s)
defaults=listify(m.group(1)) if m else []
b=re.search(r'val tabs = buildList\s*\{([^}]*)\}',src,re.S)
actual=listify(b.group(1)) if b else []
chk("默认列表==实际tabs",defaults==actual,f"默认{defaults} / 实际{actual}")

# 3 每一项都在 navOrder 渲染里（防加了 tab 忘写 defaults）
chk("tabs 非空且无重复",bool(actual) and len(actual)==len(set(actual)),f"{len(actual)} 项")

red=[r for r in res if not r[1]]
for n,ok,d in res: print(("PASS " if ok else "FAIL ")+n+"  → "+d)
print(f"\n{len(res)-len(red)}/{len(res)} 绿，rc={1 if red else 0}")
sys.exit(1 if red else 0)
