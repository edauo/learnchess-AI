"""Standalone HTML comparison and a separate blinded human-rating packet."""
import json
import random
from pathlib import Path
from uuid import uuid4

from .evaluation import RUBRIC, summarize
from .examples import EXAMPLES
from .runner import load_results, sanitized

HTML = """<!doctype html>
<html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Laboratoire du coach</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101b1a;color:#edf4eb;font:16px/1.55 system-ui,sans-serif}
header,main{max-width:1500px;margin:auto;padding:24px}header{border-bottom:1px solid #344a42}
h1{font-size:28px;margin:0 0 8px}h2{font-size:20px}p{margin:8px 0}select,button,input,textarea{font:inherit;color:inherit;background:#1e302a;border:1px solid #658173;border-radius:6px;padding:8px}
button{cursor:pointer;background:#c8e69b;color:#112719}label{display:inline-block;margin:8px 18px 8px 0}
.layout{display:grid;grid-template-columns:320px 1fr;gap:24px}.board{display:grid;grid-template-columns:repeat(8,1fr);width:100%;aspect-ratio:1}
.square{display:grid;place-items:center;position:relative;font-size:30px;line-height:1;color:#101510;text-shadow:0 0 1px #eee}
.light{background:#e3e6cf}.dark{background:#7c967d}.coord{font-size:10px;position:absolute;bottom:2px;left:3px;color:#17241d}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px}
article,.panel{border:1px solid #476050;padding:18px;border-radius:8px;background:#172720}
.answer{white-space:pre-wrap;overflow-wrap:anywhere}.muted{color:#b4c8bb}.error{color:#ffd199}
details{margin:12px 0}pre{white-space:pre-wrap;font-size:13px}table{border-collapse:collapse;width:100%;font-size:14px}
td,th{text-align:left;border-bottom:1px solid #476050;padding:10px}textarea{display:block;width:100%}
.score{display:flex;justify-content:space-between;align-items:center;gap:8px}.score input{width:85px}
fieldset{border:1px solid #476050;margin-top:12px}.check{font-size:14px}.toolbar{display:flex;gap:16px;align-items:center;flex-wrap:wrap}
@media(max-width:800px){.layout{grid-template-columns:1fr}.board{max-width:320px}.cards{grid-template-columns:1fr}}
</style>
<header><h1 id="title"></h1><p id="intro"></p><div class="toolbar">
<label>Scénario <select id="scenario"></select></label><span id="filters"></span>
<button id="download" hidden>Exporter les notes</button><label id="import-label" hidden>Reprendre des notes <input id="import" type="file" accept=".json"></label>
</div></header>
<main><div class="layout"><aside><div id="board" class="board" aria-label="Position du scénario"></div>
<h2 id="question"></h2><p id="level"></p><div id="context"></div><details><summary>Critères attendus</summary><div id="expected"></div></details></aside>
<section><p id="status" class="muted"></p><div id="cards" class="cards"></div></section></div>
<section id="global"></section></main>
<script id="data" type="application/json">__DATA__</script>
<script>
const data=JSON.parse(document.getElementById("data").textContent);
const el=id=>document.getElementById(id), storeKey="prompt-lab-"+data.packet_id;
let ratings={};try{ratings=JSON.parse(localStorage.getItem(storeKey)||"{}")}catch{}
const symbols={r:"♜",n:"♞",b:"♝",q:"♛",k:"♚",p:"♟",R:"♖",N:"♘",B:"♗",Q:"♕",K:"♔",P:"♙"};
const configs=new Set(["A","B","C","D","E"]);
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function save(){try{localStorage.setItem(storeKey,JSON.stringify(ratings))}catch{}}
el("title").textContent=data.blind?"Évaluation du coach":"Comparaison des prompts";
el("intro").textContent=data.blind?"Lisez le contexte avant de noter chaque réponse. Les scores servent à une évaluation humaine.":"Les drapeaux automatiques signalent des points à vérifier. Les scores pédagogiques proviennent des notes importées.";
for(const s of data.scenarios){const o=node("option",s.id+" · "+s.question);o.value=s.id;el("scenario").append(o)}
if(!data.blind){for(const c of configs){const l=node("label");const i=node("input");i.type="checkbox";i.checked=true;i.onchange=()=>{i.checked?configs.add(c):configs.delete(c);render()};l.append(i,node("span"," "+c));el("filters").append(l)}}
function board(fen){el("board").replaceChildren();let index=0;for(const token of fen.split(" ")[0]){if(token==="/")continue;const count=/[1-8]/.test(token)?Number(token):1;for(let j=0;j<count;j++){const rank=8-Math.floor(index/8),file=index%8;const square=node("div",/[1-8]/.test(token)?"":symbols[token],"square "+((file+rank)%2?"dark":"light"));square.append(node("span","abcdefgh"[file]+rank,"coord"));el("board").append(square);index++}}}
function scoring(card,row){const state=ratings[row.blind_id]||{blind_id:row.blind_id,scores:{},critical:[],notes:""};
ratings[row.blind_id]=state;const total=node("p");const update=()=>{total.textContent="Total renseigné "+Object.values(state.scores).reduce((a,b)=>a+b,0)+" / 100";save()};
for(const [key,rule] of Object.entries(data.rubric)){const label=node("label",rule.label+" / "+rule.max,"score");const input=node("input");input.type="number";input.min=0;input.max=rule.max;input.step=1;input.value=state.scores[key]??"";input.oninput=()=>{const value=Number(input.value);if(input.value!==""&&Number.isInteger(value)&&value>=0&&value<=rule.max)state.scores[key]=value;else delete state.scores[key];update()};label.append(input);card.append(label);const detail=node("details");detail.append(node("summary","Repères de notation"));for(const [score,description] of Object.entries(rule.anchors))detail.append(node("p",score+" · "+description));card.append(detail)}
const field=node("fieldset");field.append(node("legend","Erreurs critiques confirmées"));for(const flag of data.critical){const label=node("label",data.critical_labels[flag],"check");const input=node("input");input.type="checkbox";input.checked=state.critical.includes(flag);input.onchange=()=>{state.critical=input.checked?[...new Set([...state.critical,flag])]:state.critical.filter(x=>x!==flag);save()};label.prepend(input);field.append(label)}card.append(field);
const notes=node("textarea");notes.placeholder="Justification des notes ou erreurs";notes.value=state.notes;notes.oninput=()=>{state.notes=notes.value;save()};card.append(notes,total);update()}
function render(){const s=data.scenarios.find(s=>s.id===el("scenario").value);board(s.fen);el("question").textContent=s.question;el("level").textContent=({beginner:"Débutant",intermediate:"Intermédiaire"}[s.level]||s.level)+" · "+({direct:"Réponse directe",guided:"Guidé"}[s.mode]||s.mode);el("context").replaceChildren();for(const turn of s.history){el("context").append(node("p","Joueur · "+turn.question),node("p","Coach · "+turn.answer))}
el("expected").replaceChildren(...s.expected.map(x=>node("p",x)));el("cards").replaceChildren();
const rows=data.rows.filter(r=>r.scenario===s.id&&(data.blind||configs.has(r.configuration)));
el("status").textContent=rows.length?rows.length+" réponses ou tentatives disponibles":"Aucune réponse disponible pour ce scénario.";
for(const row of rows){const card=node("article");card.append(node("h2",data.blind?"Réponse "+row.blind_id:({ollama:"Ollama",openrouter:"NVIDIA"}[row.provider]||row.provider)+" · "+row.configuration+" · répétition "+row.repetition),node("p",row.answer??"Appel en échec · "+row.error,"answer"));if(data.blind){scoring(card,row)}else{card.append(node("p",row.status+" · "+row.latency_ms+" ms · "+(row.model||"modèle non déclaré"),"muted"));const flags=node("p",row.automatic_flags.map(x=>x.rule).join(", "),"error");card.append(flags);const details=node("details");details.append(node("summary","Exemples utilisés"));for(const id of row.examples){const ex=data.examples.find(e=>e.id===id);details.append(node("pre",JSON.stringify(ex,null,2)))}card.append(details);if(row.passes){const trace=node("details");trace.append(node("summary","Faits, vérification et corrections"));trace.append(node("pre",JSON.stringify({fact_plan:row.fact_plan,passes:row.passes,corrections:row.corrections},null,2)));card.append(trace)}}el("cards").append(card)}}
el("scenario").onchange=render;
if(data.blind){el("download").hidden=false;el("import-label").hidden=false;el("download").onclick=()=>{const completed=Object.values(ratings).filter(r=>Object.keys(r.scores).length===Object.keys(data.rubric).length);const blob=new Blob([JSON.stringify({packet_id:data.packet_id,ratings:completed},null,2)],{type:"application/json"});const a=node("a");a.href=URL.createObjectURL(blob);a.download="ratings.json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
el("import").onchange=async()=>{try{const packet=JSON.parse(await el("import").files[0].text());if(packet.packet_id!==data.packet_id)throw Error("Paquet différent");for(const r of packet.ratings)if(data.rows.some(x=>x.blind_id===r.blind_id))ratings[r.blind_id]=r;save();render()}catch(e){el("status").textContent="Import impossible · "+e.message}}}
else{const section=el("global");section.append(node("h2","Résultats globaux"));const table=node("table");const head=node("tr");for(const h of ["Fournisseur","Config.","Générées / appels","Notées","Moyenne / 100","Échecs API","Drapeaux automatiques"])head.append(node("th",h));table.append(head);for(const row of data.stats.groups){const tr=node("tr");for(const val of [row.provider,row.configuration,row.generated+" / "+row.attempts,row.scored,row.score_mean===null?"À noter":row.score_mean.toFixed(1),(100*row.api_failure_rate).toFixed(1)+"%",row.automatic_flag_rate===null?"—":(100*row.automatic_flag_rate).toFixed(1)+"%"])tr.append(node("td",val));table.append(tr)}section.append(table,node("p",data.stats.warning));}
render();
</script></html>
"""


def export_html(data, folder):
    folder = Path(folder)
    rows = load_results(folder)
    keyfile = folder/"review_key.json"
    mapping = json.loads(keyfile.read_text(encoding="utf-8")) if keyfile.exists() else {}
    run_to_blind = {run: blind for blind, run in mapping.items()}
    for row in rows:
        if row["status"] == "generated" and row["id"] not in run_to_blind:
            blind = uuid4().hex[:10]
            mapping[blind] = row["id"]
            run_to_blind[row["id"]] = blind
    keyfile.write_text(json.dumps(mapping, indent=2), encoding="utf-8")
    packet_file = folder/"packet_id.txt"
    if not packet_file.exists():
        packet_file.write_text(uuid4().hex, encoding="utf-8")
    packet_id = packet_file.read_text(encoding="utf-8")
    common = {"scenarios": [{key: scenario[key] for key in ("id", "fen", "question", "history", "level", "mode", "expected")}
                            for scenario in data["scenarios"]], "packet_id": packet_id}
    from .runner import CRITICAL
    blind_rows = [{"blind_id": run_to_blind[row["id"]], "scenario": row["scenario"], "answer": row["answer"]}
                  for row in rows if row["status"] == "generated"]
    random.Random(219).shuffle(blind_rows)
    blind = {**common, "blind": True, "rows": blind_rows, "rubric": RUBRIC, "critical": CRITICAL,
             "critical_labels": dict(zip(CRITICAL, (
                 "Affirmation échiquéenne fausse", "Variante inventée", "Hors sujet",
                 "Répétition", "Perte du contexte", "Solution révélée en mode guidé")))}
    report = {**common, "blind": False, "rows": rows, "examples": EXAMPLES, "stats": summarize(folder)}
    for name, payload in (("blind.html", blind), ("comparison.html", report)):
        serialized = json.dumps(sanitized(payload), ensure_ascii=False).replace("<", r"\u003c")
        (folder/name).write_text(HTML.replace("__DATA__", serialized), encoding="utf-8")
    (folder/"statistics.json").write_text(json.dumps(summarize(folder), ensure_ascii=False, indent=2), encoding="utf-8")

