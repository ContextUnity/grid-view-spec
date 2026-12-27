import json
import sys
from pathlib import Path

from tests.browser_testing import chromium_session, require_chromium

out = Path(sys.argv[1])
page = out / "k.html"
page.write_text(
    "<!doctype html><input id=i value=old><input id=n type=number value=1><script>const ev=[];"
    "for (const e of [i,n]) for (const t of ['keydown','input','change','blur'])"
    " e.addEventListener(t, x => ev.push(e.id+':'+t+(x.key?'='+x.key:'')));</script>"
)
with chromium_session(require_chromium(), page, out) as b:
    print("XPathEvaluator", b.evaluate("typeof XPathEvaluator"))
    for el in ("i", "n"):
        b.evaluate(f"ev.length=0, {el}.focus(), {el}.select()")
        for ch in ("7", "Enter"):
            b.press(ch)
        print(el, b.evaluate(f"JSON.stringify([{el}.value, ev])"))
        b.evaluate(f"ev.length=0, {el}.blur()")
        print(el, "after blur", b.evaluate("JSON.stringify(ev)"))
    b.evaluate("i.value='x', i.focus(), i.select()")
    b.press("Backspace")
    print("backspace", json.dumps(b.evaluate("i.value")))
