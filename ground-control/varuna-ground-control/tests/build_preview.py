"""Generate an offline demonstration of the cockpit with an embedded independent topic tab."""
import json
import pathlib
import sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import server as s
from catalog import SERVICES, PROFILES, PORTS, CAMERAS, TOPICS, CONE_CLASSES, DIAGNOSTICS, REVISION, SOURCE
web=ROOT/"web"
state=s.Station().snapshot()
boot=dict(token="offline-preview",services=SERVICES,profiles=PROFILES,ports=PORTS,cameras=CAMERAS,topics=TOPICS,classes=CONE_CLASSES,diagnostics=list(DIAGNOSTICS),revision=REVISION,source=SOURCE,watch_limit=s.WATCH_LIMIT,password_auth=True,build=s.BUILD,push=False)
def jsdata(v):return json.dumps(v,ensure_ascii=True,separators=(",",":")).replace("</","<\\/")
transport="<script>window.VARUNA_PREVIEW=true;window.PREVIEW_BOOTSTRAP="+jsdata(boot)+";window.PREVIEW_STATE="+jsdata(state)+";\n"+(ROOT/"tests/preview_runtime.js").read_text()+"</script>"
def inline(name,script,styles):
    html=(web/name).read_text()
    for css in styles:html=html.replace('<link rel="stylesheet" href="/'+css+'">','<style>'+(web/css).read_text()+'</style>')
    html=html.replace('<script src="/'+script+'" defer></script>','').replace('<script src="/live-feed.js" defer></script>','')
    return html.replace("</body>",('<script>window.VARUNA_TOPIC_PREVIEW=true;</script>' if name=="topics.html" else "")+transport+"<script>"+(web/"live-feed.js").read_text()+"</script><script>"+(web/script).read_text()+"</script></body>")
monitor=inline("topics.html","topics.js",["style.css","topics.css"])
monitor=monitor.replace('href="/"','href="#"').replace('← Ground control','Close this tab to return').replace('Watch selection shared within the current server session','Standalone preview · independent simulated session').replace('Training mode · values are simulated summaries','Offline monitor preview · values are simulated summaries')
monitor=monitor.replace("</body>",'<script>document.getElementById("back-link").onclick=e=>{e.preventDefault();window.close();};document.querySelector(".monitor-brand").onclick=e=>{e.preventDefault();window.close();};</script></body>')
main=inline("index.html","app.js",["style.css"])
embed='<script>const topicPreviewText='+jsdata(monitor)+';const topicPreviewURL=URL.createObjectURL(new Blob([topicPreviewText],{type:"text/html"}));document.querySelectorAll("a.topic-link").forEach(a=>a.href=topicPreviewURL);</script>'
main=main.replace("</body>",embed+"</body>")
dest=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/"VARUNA-27-preview.html"
dest.write_text(main)
if len(sys.argv)>2:pathlib.Path(sys.argv[2]).write_text(monitor)
print("Wrote preview:",dest, dest.stat().st_size)
