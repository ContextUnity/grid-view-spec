"""Small feature page, run in the browser of tests/browser_testing.py (real or stand-in)."""
# ruff: noqa: E501

import json
import sys
from pathlib import Path

from tests.browser_testing import chromium_session, require_chromium

out = Path(sys.argv[1])
(out / "child.html").write_text("<p id=c>child</p>")
page = out / "f.html"
page.write_text(
    """<!doctype html><html lang=uk><meta charset=utf-8><style>
:root{--a:color-mix(in srgb,#fff 50%,#000)} #v{background:var(--a);border:1px solid var(--b,rgb(1,2,3))}
@layer x{#v{color:red}} #g{display:grid;grid-template-columns:1fr 2fr;width:300px}
</style><body><div id=v>x</div><div id=g><i>1</i><b id=g2>2</b></div>
<form name=f><input id=i required><input id=n type=number max=5></form>
<div id=late></div><iframe id=fr src=child.html></iframe><img id=im src=missing.png>
<table><tr><td id=td>cell</td></tr></table>
<script>const log={err:0,change:0,blur:0,raf:0,ro:0,io:0};
im.onerror=()=>log.err++; i.onchange=()=>log.change++; i.onblur=()=>log.blur++;
requestAnimationFrame(()=>log.raf++);
new ResizeObserver(()=>log.ro++).observe(v); new IntersectionObserver(()=>log.io++).observe(v);
</script>""",
    encoding="utf-8",
)
Q = {
    "named window access": "typeof window.v + typeof document.f",
    "color-mix variable": "getComputedStyle(v).backgroundColor",
    "border colour from variable": "getComputedStyle(v).borderColor",
    "grid column width": "g2.getBoundingClientRect().width",
    "table cell width > 0": "td.getBoundingClientRect().width > 0",
    "required message": "i.checkValidity() + ':' + (i.validationMessage.length > 0)",
    "custom message": "(i.setCustomValidity('bad'), i.validationMessage)",
    "number over max": "(n.value='9', n.validity.rangeOverflow)",
    "number rejects text": "(n.value='abc', n.value)",
    "iframe content": "fr.contentDocument && fr.contentDocument.body.textContent",
    "Intl uk": "new Intl.NumberFormat('uk',{style:'currency',currency:'UAH'}).format(1234.5)",
    "collator uk": "['Я','Є','Ґ','А'].sort(new Intl.Collator('uk').compare).join('')",
    "elementFromPoint": "(document.elementFromPoint(20,12)||{}).id",
    "popover": "typeof v.showPopover",
    "dialog": "(()=>{const d=document.createElement('dialog');document.body.append(d);d.showModal();return d.open})()",
    "drag events": "typeof DragEvent + typeof DataTransfer",
    "canvas text": "(()=>{const c=document.createElement('canvas').getContext('2d');return c&&c.measureText('abc').width>0})()",
    "history": "(history.pushState({},'','?q=1'), location.search)",
    "log": "JSON.stringify(log)",
}
with chromium_session(require_chromium(), page, out) as b:
    b.evaluate("new Promise(r=>setTimeout(r,1000))")
    res = {}
    for k, q in Q.items():
        try:
            res[k] = b.evaluate(q)
        except AssertionError as e:
            res[k] = "ERROR " + str(e)[:200]
    b.evaluate("i.setCustomValidity(''), i.focus()")
    for ch in ("1", ",", "2", "Backspace", "Enter"):
        b.press(ch)
    b.evaluate("new Promise(r=>setTimeout(r,200))")
    res["typed"] = b.evaluate("i.value + ' ' + JSON.stringify(log)")
print(json.dumps(res, ensure_ascii=False, indent=1))
