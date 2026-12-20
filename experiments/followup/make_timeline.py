"""Build an offline timeline from validated gameplay observations."""
import json
from live import ROOT,run

if not __debug__:
    raise SystemExit('Keep Python assertions enabled')
rows=run()['records']
dates=[72,100,103,162,165,167,190,192,207,209,281,545,551,552,553,616,618,643,650]
assert all(list(samples)==dates for samples in rows.values())
raw=json.dumps(rows,default=str,ensure_ascii=False,separators=(',',':'))
template=(ROOT/'timeline.template').read_text(encoding='utf-8')
assert template.count('__RECORDS__')==1
print(template.replace('__RECORDS__',raw.replace('<',r'\u003c')).rstrip())
