# Run without flags to inspect drift. --write refreshes the two public indexes and samples.
from pathlib import Path
from argparse import ArgumentParser
import json, re, shutil

root = Path(__file__).resolve().parents[1]
src = root/'resources/starter-pack'
docs = root/'docs'
data = json.loads((src/'index.json').read_text(encoding='utf8'))
checks = json.loads((root/'validation/resource-pages.json').read_text(encoding='utf8'))
passed = {p['id'] for p in checks['pages'] if p['deterministic'] and not p['errors']}
assert len(data) == 27 and passed == {p['id'] for p in data}
parser = ArgumentParser()
parser.add_argument('--write',action='store_true')
parser.add_argument('--find',default='')
args = parser.parse_args()
diff = []
def sync(file,content):
    assert file.resolve().is_relative_to(docs.resolve())
    if file.exists() and file.read_bytes() == content:
        return
    diff.append(str(file.relative_to(docs)))
    if args.write:
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(content)

for item in data:
    file = Path(item['bundle_relative'])/'files/index.html'
    assert (src/file).resolve().is_relative_to(src.resolve())
    assert item['license'] and item['source_url'].startswith('https://')
    sync(docs/'Starter'/file,(src/file).read_bytes())
page = docs/'resources.html'
text = page.read_text(encoding='utf8')
start = text.index('[{"id":',text.index('"entries"'))
rows,end = json.JSONDecoder().raw_decode(text[start:])
index = iter(data)
updated = [next(index) if row['id'].startswith('starter:') else row for row in rows]
assert next(index,None) is None
if rows != updated:
    sync(page,(text[:start]+json.dumps(updated,ensure_ascii=False).replace('</','<\\/')+text[start+end:]).encode())
demo = root/'skills/video-link-reader/examples'
sync(docs/'assets/coverage.mp4',(demo/'demo.mp4').read_bytes())
evidence = json.loads((demo/'demo-evidence.json').read_text(encoding='utf8'))
payload = dict(components=data, seconds=[x['seconds']for x in evidence['frames']],duration=evidence['coverage']['duration_seconds'])
sync(docs/'starter-data.js',('window.starterData='+json.dumps(payload,ensure_ascii=False,indent=2)+';\n').encode())
print(json.dumps({'checked':len(data),'updated':args.write,'differences':[s for s in diff if args.find.casefold() in s.casefold()]},ensure_ascii=False))
if diff and not args.write:
    raise SystemExit(1)
