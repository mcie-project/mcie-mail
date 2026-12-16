# -*- coding: utf-8 -*-
"""MCIE Webmail : habillage (charte graphique MCIE : fond nuit, accents cyan, emblème hexagonal, Debian 13 en rouge)."""
import html, re

from . import VERSION

CSS = r'''
:root{--bg:#060c18;--card:rgba(12,22,44,.9);--fg:#e4eeff;--muted:#8ea5c9;--line:#1b3156;--acc:#1f6bff;--cyan:#00d4ff;--rouge:#d70a53;
--ok:#3ddc97;--ko:#ff5c7a;--warn:#ffc35a;--code:#0a1428;--panneau:rgba(5,11,24,.92)}
*{box-sizing:border-box}html{background:#060c18}
body{margin:0;min-height:100vh;color:var(--fg);font:14.5px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:
 radial-gradient(1200px 700px at 80% -10%,rgba(31,107,255,.25),transparent 60%),
 radial-gradient(900px 600px at -10% 110%,rgba(0,212,255,.10),transparent 60%),
 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240'%3E%3Cg fill='none' stroke='%2300d4ff' stroke-opacity='.09'%3E%3Cpath d='M0 40h80l20 20h60M120 0v40l40 40v60M240 160h-60l-20 20v60M40 240v-80l30-30h50'/%3E%3Ccircle cx='160' cy='60' r='3'/%3E%3Ccircle cx='160' cy='140' r='3'/%3E%3Ccircle cx='120' cy='130' r='3'/%3E%3C/g%3E%3C/svg%3E"),
 linear-gradient(rgba(31,107,255,.05) 1px,transparent 1px) 0 0/32px 32px,linear-gradient(90deg,rgba(31,107,255,.05) 1px,transparent 1px) 0 0/32px 32px,#060c18;background-attachment:fixed}
a{color:var(--cyan);text-decoration:none}a:hover{text-decoration:underline}
.wm{display:grid;grid-template-columns:62px 250px minmax(0,1fr);height:100vh}
.rail{background:rgba(3,7,16,.96);border-right:1px solid rgba(0,212,255,.18);display:flex;flex-direction:column;align-items:center;padding:10px 0;gap:4px}
.rail .logo svg{width:42px;height:42px;filter:drop-shadow(0 0 6px rgba(0,212,255,.6));margin-bottom:10px}
.rail a{width:46px;height:46px;border-radius:12px;display:flex;align-items:center;justify-content:center;color:#8fb4e0;position:relative}
.rail a svg{width:24px;height:24px}.rail a:hover{background:rgba(0,212,255,.10);color:#fff;text-decoration:none}
.rail a.on{background:linear-gradient(135deg,#1f6bff,#00a8e0);color:#fff;box-shadow:0 0 14px rgba(0,212,255,.45)}
.rail a span{position:absolute;left:54px;white-space:nowrap;background:#0b1730;border:1px solid #24406b;padding:3px 8px;border-radius:6px;font-size:.8rem;display:none;z-index:5}
.rail a:hover span{display:block}.rail .bas{margin-top:auto}
.volet{background:var(--panneau);border-right:1px solid rgba(0,212,255,.14);overflow:auto;padding:14px 10px}
.marque b{display:block;color:#fff;font-size:1.05rem}.marque small{color:#8fd6ff;font-size:.74rem}.marque{padding:0 8px 10px}
.qui{margin:0 8px 12px;padding:6px 10px;border-radius:8px;background:rgba(0,212,255,.07);border:1px solid rgba(0,212,255,.25);font-size:.8rem;color:#bfe7ff;word-break:break-all}
.volet h6{margin:14px 10px 4px;font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;color:#5fd8ff;opacity:.8}
.dossiers a{display:flex;justify-content:space-between;align-items:center;padding:7px 10px;border-radius:8px;color:#c4d4ee;border-left:3px solid transparent;margin-bottom:1px}
.dossiers a:hover{background:rgba(0,212,255,.08);text-decoration:none;color:#fff}
.dossiers a.on{background:linear-gradient(90deg,rgba(31,107,255,.85),rgba(0,184,230,.45));border-left-color:var(--cyan);color:#fff}
.dossiers a i{font-style:normal;font-weight:800;color:#7fe3ff;font-size:.82rem}.dossiers a.on i{color:#fff}
.dossiers a.n1{padding-left:24px}.dossiers a.n2{padding-left:38px}
.main{display:flex;flex-direction:column;min-width:0;height:100vh}
.barre{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:10px 14px;border-bottom:1px solid rgba(0,212,255,.16);background:rgba(4,10,22,.7)}
.barre h1{font-size:1.15rem;margin:0 10px 0 0;color:#fff}.barre form{margin:0;display:inline}.barre .esp{flex:1}
.cherche input{width:260px}
.zone{flex:1;display:grid;grid-template-columns:minmax(0,1fr);min-height:0}
.zone.lecture{grid-template-columns:minmax(330px,42%) minmax(0,1fr)}
.liste{overflow:auto;border-right:1px solid rgba(0,212,255,.12)}
.lecteur{overflow:auto;padding:16px 20px;background:rgba(6,13,28,.55)}
.page{overflow:auto;padding:18px 22px}
table.msgs{width:100%;border-collapse:collapse}
table.msgs td{padding:8px 8px;border-bottom:1px solid #132545;vertical-align:top;cursor:pointer}
table.msgs tr:hover td{background:rgba(0,212,255,.05)}table.msgs tr.sel td{background:rgba(31,107,255,.22)}
table.msgs tr.nonlu .exp,table.msgs tr.nonlu .suj{font-weight:800;color:#fff}table.msgs tr.nonlu td:first-child{box-shadow:inset 3px 0 0 var(--cyan)}
table.msgs .exp{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
table.msgs .suj{display:block;color:#c8d6ee;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
table.msgs .dt{white-space:nowrap;color:var(--muted);font-size:.8rem;text-align:right}
table.msgs a.l{color:inherit;display:block}table.msgs a.l:hover{text-decoration:none}
.ic{display:inline-block;width:16px;height:16px;vertical-align:-3px;margin-left:4px}
.drap{color:#ff5c7a}.imp{color:#ffc35a;font-weight:900}.pjc{color:#8fd6ff}
.chk{width:30px}.chk input{margin:2px 0 0}
.vide{padding:40px;text-align:center;color:var(--muted)}
.entete-msg h2{margin:0 0 10px;font-size:1.25rem;color:#fff}
.meta{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;font-size:.88rem;color:#c8d6ee;margin-bottom:12px}.meta b{color:var(--muted);font-weight:600}
.actions{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 14px}.actions form{margin:0}
.corps{background:#fff;color:#111;border-radius:10px;overflow:hidden;border:1px solid #24406b}
.corps iframe{width:100%;border:0;height:62vh;display:block;background:#fff}
.texte{white-space:pre-wrap;word-wrap:break-word;font:14px/1.5 system-ui,sans-serif;padding:14px 16px;color:#111;background:#fff}
.cite1{color:#1f4fbf}.cite2{color:#127a3d}.cite3{color:#8a3d9a}
.pjs{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.pjs a{padding:6px 10px;border-radius:8px;border:1px solid #24406b;background:rgba(8,18,38,.85);font-size:.85rem}
.bandeau{padding:8px 12px;border-radius:8px;border:1px solid rgba(255,195,90,.5);background:rgba(255,195,90,.08);margin:0 0 10px;font-size:.88rem}
.card{background:var(--card);border:1px solid rgba(0,212,255,.16);border-radius:12px;padding:18px;margin-bottom:16px;box-shadow:0 10px 30px rgba(0,0,0,.35)}
h2{font-size:1.05rem;color:#fff;margin:0 0 10px}h2::before{content:"";display:inline-block;width:8px;height:8px;margin:0 9px 2px 0;transform:rotate(45deg);background:var(--cyan);box-shadow:0 0 8px var(--cyan)}
.entete-msg h2::before{display:none}
label{display:block;font-weight:600;margin:10px 0 4px}.help{color:var(--muted);font-weight:400;font-size:.85rem}
input[type=text],input[type=email],input[type=password],input[type=date],input[type=time],input[type=number],input[type=search],select,textarea{width:100%;padding:8px 10px;border:1px solid #24406b;border-radius:8px;background:rgba(4,10,22,.8);color:var(--fg);font:inherit}
input:focus,select:focus,textarea:focus{outline:2px solid var(--cyan);box-shadow:0 0 12px rgba(0,212,255,.3)}
textarea{min-height:220px;font:14px/1.5 ui-monospace,Menlo,Consolas,monospace}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0 14px}
.ligne{display:grid;grid-template-columns:90px 1fr;gap:8px;align-items:center;margin-bottom:6px}.ligne label{margin:0;text-align:right;color:var(--muted)}
button,.btn{display:inline-flex;align-items:center;gap:6px;background:linear-gradient(135deg,#1f6bff,#00a8e0);color:#fff;border:0;border-radius:8px;padding:7px 13px;font:inherit;font-weight:600;cursor:pointer;box-shadow:0 4px 14px rgba(31,107,255,.3)}
button:hover,.btn:hover{background:linear-gradient(135deg,#3a80ff,#19c4f5);text-decoration:none;color:#fff}
button.sec,.btn.sec{background:rgba(10,20,40,.85);color:var(--fg);border:1px solid #2a4a7a;box-shadow:none}button.sec:hover,.btn.sec:hover{background:#13264a}
button.danger{background:linear-gradient(135deg,#d70a53,#ff3d7f)}button.mini,.btn.mini{padding:4px 9px;font-size:.82rem}
.btn svg,button svg{width:16px;height:16px}
.nouveau{width:100%;justify-content:center;margin:0 0 6px;padding:10px}
.flash{padding:9px 13px;border-radius:8px;margin:10px 14px 0;border:1px solid #24406b;border-left-width:5px;background:var(--card)}.flash.ok{border-left-color:var(--ok)}.flash.ko{border-left-color:var(--ko)}
.mdp{position:relative;display:block}.mdp input{padding-right:44px!important}
.oeil{position:absolute;right:4px;top:50%;transform:translateY(-50%);padding:6px 8px;background:transparent!important;box-shadow:none!important;color:var(--muted);border-radius:6px;line-height:0}
.oeil:hover{background:rgba(0,212,255,.12)!important;color:#fff}.oeil svg{width:20px;height:20px}.oeil .barre-oeil{display:none}.oeil[aria-pressed=true] .barre-oeil{display:inline}
table.t{width:100%;border-collapse:collapse}table.t td,table.t th{padding:7px 9px;border-bottom:1px solid #17294a;text-align:left;vertical-align:top}table.t th{color:#6fcff5;font-size:.78rem;text-transform:uppercase;letter-spacing:.04em}
.mois{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}.mois .j{min-height:96px;border:1px solid #17294a;border-radius:8px;padding:4px 6px;background:rgba(8,18,38,.6);font-size:.8rem}
.mois .j.hors{opacity:.4}.mois .j.auj{border-color:var(--cyan);box-shadow:0 0 10px rgba(0,212,255,.3)}.mois .j b{color:#fff}
.mois .ev{display:block;margin-top:3px;padding:2px 5px;border-radius:5px;background:linear-gradient(90deg,rgba(31,107,255,.8),rgba(0,184,230,.5));color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mois .nomj{text-align:center;color:#6fcff5;font-size:.75rem;text-transform:uppercase}
.fait{text-decoration:line-through;color:var(--muted)}.retard{color:var(--ko);font-weight:700}
.accueil{max-width:500px;margin:7vh auto 3vh;padding:0 14px}.accueil .card{padding:26px 28px;border-color:rgba(0,212,255,.35);box-shadow:0 0 40px rgba(0,212,255,.12),0 20px 50px rgba(0,0,0,.5)}
.entete{display:flex;align-items:center;gap:14px;margin-bottom:16px}.entete svg{width:70px;height:70px;flex:0 0 70px;filter:drop-shadow(0 0 10px rgba(0,212,255,.6))}
.entete .t{font-size:1.5rem;font-weight:800;color:#fff;line-height:1.1}.entete .s{color:#8fd6ff;font-size:.85rem;margin-top:4px}
.entete .d{margin-left:auto;text-align:right;color:#ff3d7f;font-weight:800;font-size:1.2rem;line-height:1}.entete .d small{display:block;color:#ff9fbf;font-weight:400;font-size:.72rem;margin-top:4px}
.trait{height:1px;background:linear-gradient(90deg,var(--cyan),rgba(31,107,255,.3),transparent);margin:0 0 14px}
.pastilles{display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin:14px auto 0}
.pastilles span{padding:3px 11px;border-radius:99px;border:1px solid rgba(0,212,255,.45);background:rgba(6,20,44,.8);color:#cdeeff;font-size:.76rem;font-weight:600}
.pied{text-align:center;color:#6f89b3;font-size:.78rem;margin-top:10px}
.liens{display:flex;justify-content:space-between;gap:10px;margin-top:14px;font-size:.9rem}.liens a{color:var(--accent,#00d4ff)}.force{height:6px;border-radius:4px;background:#14284a;margin:6px 0 2px;overflow:hidden}.force i{display:block;height:100%;width:0;background:#d70a53;transition:width .2s}.regles-mdp{margin:6px 0 0;padding-left:18px;font-size:.85rem;color:var(--muted)}.regles-mdp li.ok{color:var(--ok)}.flash.ok.haut{border-left-color:var(--ok)}.securite{font-size:.8rem;color:var(--muted);margin-top:14px;border-top:1px solid #1d3358;padding-top:10px}.flash.haut{margin:0 0 10px}.unique{border:1px solid #1d3358;border-left:4px solid var(--accent,#00d4ff);border-radius:8px;padding:10px 12px;margin:0 0 14px;font-size:.88rem}.unique p{margin:6px 0 0;color:var(--muted)}.unique b{color:inherit}.bouton-premiere{display:block;text-align:center;margin-top:12px;padding:10px;border-radius:8px;border:1px solid var(--accent,#00d4ff);color:var(--accent,#00d4ff);font-weight:600;text-decoration:none}.bouton-premiere:hover{background:rgba(0,212,255,.08)}.rail button.sortie{width:46px;height:46px;justify-content:center;padding:0}.cc{display:none}
.barre select{width:auto;max-width:220px;padding:5px 8px}.ic svg,.pjs svg{width:16px;height:16px;vertical-align:-3px}.pjs a{display:inline-flex;gap:6px;align-items:center}
.fichier{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.fichier input[type=file]{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden}.fichier input[type=file]:focus-visible+label{outline:2px solid var(--cyan)}
.pagin{display:flex;gap:8px;align-items:center;justify-content:flex-end;padding:8px 12px;color:var(--muted);font-size:.85rem}
@media(max-width:1000px){.zone.lecture{grid-template-columns:1fr}.zone.lecture .liste{display:none}}
@media(max-width:760px){.wm{grid-template-columns:52px 1fr}.volet{display:none}.cherche input{width:150px}}
@media print{.rail,.volet,.barre,.actions,.liste{display:none!important}.wm{display:block}body{background:#fff;color:#000}.lecteur{overflow:visible}.corps iframe{height:auto}}
'''

JS = r'''
document.addEventListener('submit',function(e){var m=e.target.getAttribute('data-confirm');if(m&&!window.confirm(m)){e.preventDefault();}});
var OEIL='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path class="barre-oeil" d="M3 3l18 18"/></svg>';
document.querySelectorAll('input[type=password]').forEach(function(i){var w=document.createElement('span');w.className='mdp';i.parentNode.insertBefore(w,i);w.appendChild(i);
 var b=document.createElement('button');b.type='button';b.className='oeil';b.innerHTML=OEIL;b.setAttribute('aria-pressed','false');b.title='Afficher le mot de passe';w.appendChild(b);
 b.addEventListener('click',function(){var v=i.type==='password';i.type=v?'text':'password';b.setAttribute('aria-pressed',v?'true':'false');b.title=v?'Masquer le mot de passe':'Afficher le mot de passe';i.focus();});
 if(i.form){i.form.addEventListener('submit',function(){i.type='password';});}});
var T=document.getElementById('tout');if(T){T.addEventListener('change',function(){document.querySelectorAll('input[name=u]').forEach(function(c){c.checked=T.checked;});});}
document.querySelectorAll('tr[data-href]').forEach(function(r){r.addEventListener('click',function(e){if(e.target.tagName==='INPUT'||e.target.closest('a'))return;location.href=r.getAttribute('data-href');});});
document.querySelectorAll('[data-lot]').forEach(function(b){b.addEventListener('click',function(){var f=document.getElementById('lot');if(!f)return;
 var ids=[].map.call(document.querySelectorAll('input[name=u]:checked'),function(c){return c.value;});if(!ids.length){alert('Cochez d\'abord un ou plusieurs messages.');return;}
 f.querySelector('[name=uids]').value=ids.join(',');f.querySelector('[name=do]').value=b.getAttribute('data-lot');
 var c=document.getElementById('lot-cible');if(b.getAttribute('data-lot')==='deplacer'){f.querySelector('[name=cible]').value=c?c.value:'';}
 if(b.getAttribute('data-confirm')&&!confirm(b.getAttribute('data-confirm')))return;f.submit();});});
var F=document.querySelector('form.ecrire');if(F){document.addEventListener('keydown',function(e){if(e.ctrlKey&&e.key==='Enter'){e.preventDefault();F.querySelector('button[value=envoyer]').click();}});
 var aj=document.getElementById('aj-cc');if(aj){aj.addEventListener('click',function(){document.querySelectorAll('.cc').forEach(function(x){x.style.display='grid';});aj.style.display='none';});}}
document.querySelectorAll('.fichier input[type=file]').forEach(function(i){i.addEventListener('change',function(){var n=i.parentNode.querySelector('.nom');if(n){n.textContent=[].map.call(i.files,function(f){return f.name;}).join(', ')||'aucun fichier';}});});
document.addEventListener('keydown',function(e){if(e.target.closest('input,textarea,select'))return;var k=e.key;
 var a=document.querySelector('[data-touche="'+k+'"]');if(a&&!e.ctrlKey&&!e.altKey&&!e.metaKey){e.preventDefault();a.click();}});
(function(){if(location.pathname==='/mot-de-passe'&&location.search&&history.replaceState){history.replaceState(null,'',location.pathname);}
 var n=document.getElementById('nmdp');if(!n)return;var c=document.getElementById('nmdp2'),j=document.querySelector('.force i'),L=document.querySelectorAll('.regles-mdp li');
 function maj(){var v=n.value,cl=[/[a-z]/,/[A-Z]/,/[0-9]/,/[^A-Za-z0-9]/].filter(function(r){return r.test(v);}).length;
  var ok={long:v.length>=12,types:cl>=3||v.length>=16,suite:!/(.)\1{3,}/.test(v),pareil:!!c&&c.value.length>0&&c.value===v};
  L.forEach(function(li){li.className=ok[li.getAttribute('data-r')]?'ok':'';});
  var p=Math.min(100,v.length*4+cl*10);if(!ok.long)p=Math.min(p,35);j.style.width=p+'%';j.style.background=p<50?'#d70a53':(p<80?'#e0a100':'#1fbf75');}
 n.addEventListener('input',maj);if(c)c.addEventListener('input',maj);maj();})();
'''

EMBLEME = ('<svg viewBox="0 0 100 100" aria-hidden="true"><polygon points="50,4 90,27 90,73 50,96 10,73 10,27" fill="#07142b" stroke="#00d4ff" stroke-width="5"/>'
           '<polygon points="50,14 81,32 81,68 50,86 19,68 19,32" fill="none" stroke="#5a78ff" stroke-opacity=".7" stroke-width="2"/>'
           '<rect x="27" y="33" width="46" height="31" rx="4" fill="none" stroke="#fff" stroke-width="4.5"/>'
           '<path d="M29 36 L50 52 L71 36" fill="none" stroke="#fff" stroke-width="4.5" stroke-linejoin="round"/>'
           '<path d="M61 57 h18 v9 l-9 9 l-9-9 z" fill="#d70a53" stroke="#fff" stroke-width="2"/>'
           '<path d="M65 64 l3.5 3.5 l6-7" fill="none" stroke="#fff" stroke-width="2.2"/></svg>')


def icone(nom):
    p = {
        'courrier': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
        'calendrier': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
        'contacts': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
        'taches': '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M3 6l1.5 1.5L7 5M3 12l1.5 1.5L7 11M3 18l1.5 1.5L7 17"/>',
        'reglages': '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
        'regles': '<path d="M4 4h16l-6 8v6l-4 2v-8z"/>',
        'aide': '<circle cx="12" cy="12" r="10"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01"/>',
        'sortie': '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
        'ecrire': '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
        'drapeau': '<path d="M4 22V4M4 4h13l-2 4 2 4H4"/>',
        'trombone': '<path d="M21 12.5l-8.5 8.5a6 6 0 0 1-8.5-8.5l9-9a4 4 0 0 1 5.7 5.7l-9 9a2 2 0 0 1-2.8-2.8l8.5-8.5"/>',
    }[nom]
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % p


def e(x):
    return html.escape(str(x if x is not None else ''), quote=True)


def entete():
    return ('<div class="entete">%s<div><div class="t">MCIE Webmail</div><div class="s">version %s · messagerie de MCIE Mail Server</div></div>'
            '<div class="d">debian<small>13 « trixie »</small></div></div><div class="trait"></div>') % (EMBLEME, VERSION)


def pied():
    return ('<div class="pastilles">%s</div><div class="pied">Courrier · Calendrier · Contacts · Tâches · MARTINS CIE</div>'
            % ''.join('<span>%s</span>' % p for p in ('IMAP', 'SMTP', 'Sieve', 'TLS', 'Debian 13')))


def doc(titre, corps, classe=''):
    return ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s · MCIE Webmail</title><link rel="stylesheet" href="/static/app.css"><link rel="icon" href="/static/icone.svg"></head>'
            '<body class="%s">%s<script src="/static/app.js"></script></body></html>') % (e(titre), classe, corps)


def compte_unique(domaine):
    """Explication du compte unique, affichée à la connexion, sur les pages publiques et dans l'aide."""
    return ('<div class="unique"><b>Un seul compte pour tout le site %s</b>'
            '<p>Connectez-vous avec <b>votre compte habituel</b> : le même identifiant et le même mot de passe que pour '
            'l\'ensemble des services du site <b>%s</b>. C\'est un <b>compte unique</b> : changer votre mot de passe ici le change partout.</p>'
            '<p>Vous ne vous êtes jamais connecté à la messagerie ? Cliquez sur <b>Première connexion</b> : un lien vous est envoyé '
            'à votre adresse d\'inscription pour activer votre boîte.</p></div>') % (e(domaine), e(domaine))


def page_connexion(msg='', domaines=(), adresse='', liaison=False, info=''):
    dom = domaines[0] if domaines else 'exemple.fr'
    exemple = 'prenom.nom@%s' % dom
    f = ('<form method="post" action="/connexion">'
         '<label for="adresse">Adresse e-mail</label><input type="text" inputmode="email" id="adresse" name="adresse" autocomplete="username" autocapitalize="none" spellcheck="false" required autofocus placeholder="%s" value="%s">'
         '<label for="mdp">Mot de passe</label><input type="password" id="mdp" name="mdp" autocomplete="current-password" required>'
         '<p class="help">%s Tout le reste (serveurs, ports, chiffrement) est déjà réglé.</p>'
         '<button>Se connecter</button></form>') % (e(exemple), e(adresse), e(
        'Votre identifiant habituel, votre adresse d\'inscription ou votre adresse de messagerie, et votre mot de passe habituel.' if liaison
        else 'Votre adresse e-mail (ou seulement « prenom.nom » : le domaine est ajouté) et le mot de passe de votre boîte.'))
    if liaison:
        f = f.replace('<label for="adresse">Adresse e-mail</label>', '<label for="adresse">Identifiant ou adresse e-mail</label>')
    f += ('<a class="bouton-premiere" href="/premiere-connexion">Première connexion</a>'
          '<div class="liens"><a href="/mot-de-passe-oublie">Mot de passe oublié ?</a><a href="/aide">Aide et guides</a></div>')
    c = '<div class="accueil"><div class="card">%s%s%s%s%s</div>%s</div>' % (entete(), '<div class="flash ko haut">%s</div>' % e(msg) if msg else '',
                                                                 '<div class="flash ok haut">%s</div>' % e(info) if info else '', compte_unique(dom), f, pied())
    return doc('Connexion', c)

MESURES = ('Mesures de sécurité : le lien n\'est envoyé qu\'à l\'adresse d\'inscription enregistrée dans l\'annuaire ; il est à usage unique, '
           'valable 30 minutes (24 heures pour une première connexion) et annule le lien précédent ; les demandes sont limitées ; la réponse est la même que le compte '
           'existe ou non ; le mot de passe est transmis chiffré à l\'annuaire et n\'est jamais conservé par la messagerie ; un e-mail vous confirme chaque changement.')


def page_demande(nature, msg='', envoye=False):
    """Première connexion / mot de passe oublié : saisie de l'identifiant, puis réponse identique dans tous les cas."""
    titre = 'Première connexion' if nature == 'premiere' else 'Mot de passe oublié'
    intro = ('Pour activer votre boîte aux lettres, indiquez votre identifiant, votre adresse d\'inscription ou votre nouvelle adresse de messagerie. '
             'Vous recevrez à votre <b>adresse d\'inscription</b> un lien pour choisir votre mot de passe. Il s\'agit de votre <b>compte habituel, unique pour l\'ensemble du site</b> : '
             'le mot de passe choisi servira pour tous ses services.' if nature == 'premiere' else
             'Indiquez votre identifiant, votre adresse d\'inscription ou votre adresse de messagerie. Vous recevrez à votre <b>adresse d\'inscription</b> '
             'un lien pour choisir un nouveau mot de passe. Votre mot de passe actuel reste valable tant que vous n\'en avez pas choisi un autre. '
             'Le compte étant <b>unique pour l\'ensemble du site</b>, le nouveau mot de passe s\'appliquera à tous ses services.')
    if envoye:
        f = ('<div class="flash ok haut">Si un compte correspond, un e-mail vient d\'être envoyé à son adresse d\'inscription. Ouvrez-le et cliquez sur le lien '
             '(pensez à regarder dans les courriers indésirables).</div><p><a class="btn" href="/connexion">Retour à la connexion</a></p>')
    else:
        f = ('<p>%s</p><form method="post" action="%s"><label for="ident">Identifiant ou adresse e-mail</label>'
             '<input type="text" id="ident" name="ident" autocomplete="username" autocapitalize="none" spellcheck="false" required autofocus maxlength="200">'
             '<button>Recevoir le lien</button></form><div class="liens"><a href="/connexion">Retour à la connexion</a>%s</div>') % (
            intro, '/premiere-connexion' if nature == 'premiere' else '/mot-de-passe-oublie',
            '<a href="/mot-de-passe-oublie">Mot de passe oublié ?</a>' if nature == 'premiere' else '<a href="/premiere-connexion">Première connexion</a>')
    c = '<div class="accueil"><div class="card">%s<h2>%s</h2>%s%s<p class="securite">%s</p></div>%s</div>' % (
        entete(), titre, '<div class="flash ko haut">%s</div>' % e(msg) if msg else '', f, MESURES, pied())
    return doc(titre, c)


def regles_mdp():
    return ('<div class="force" aria-hidden="true"><i></i></div><ul class="regles-mdp">'
            '<li data-r="long">au moins 12 caractères (128 au plus)</li>'
            '<li data-r="types">3 types parmi minuscules, majuscules, chiffres, symboles — ou une phrase de passe de 16 caractères et plus</li>'
            '<li data-r="suite">pas de répétition (aaaa) ni de suite évidente (12345, azert), pas votre nom ni votre identifiant</li>'
            '<li data-r="pareil">les deux saisies sont identiques</li></ul>')


def page_mdp(info, jeton, msg='', fait=False):
    """Choix du mot de passe à partir du lien reçu par e-mail."""
    if fait:
        corps = ('<div class="flash ok haut">%s</div><p>Connectez-vous avec votre identifiant, votre adresse d\'inscription ou <b>%s</b>, et ce mot de passe.</p>'
                 '<p><a class="btn" href="/connexion">Se connecter</a></p>') % (e(msg), e(info or ''))
        titre = 'Mot de passe enregistré'
    elif not info:
        titre = 'Lien invalide'
        corps = ('<div class="flash ko haut">Ce lien est invalide, déjà utilisé ou expiré.</div><p>Refaites une demande :</p>'
                 '<div class="liens"><a href="/premiere-connexion">Première connexion</a><a href="/mot-de-passe-oublie">Mot de passe oublié</a></div>')
    else:
        titre = 'Première connexion' if info['type'] in ('premiere', 'invitation') else 'Nouveau mot de passe'
        corps = ('%s<p>Compte <b>%s</b> — boîte <b>%s</b>.</p><p class="help">C\'est votre compte habituel, unique pour l\'ensemble du site : ce mot de passe servira pour tous ses services.</p><form method="post" action="/mot-de-passe" autocomplete="off">'
                 '<input type="hidden" name="j" value="%s"><input type="text" name="username" value="%s" autocomplete="username" hidden>'
                 '<label for="nmdp">Nouveau mot de passe</label><input type="password" id="nmdp" name="mdp" autocomplete="new-password" required minlength="12" maxlength="128">'
                 '<label for="nmdp2">Confirmez le mot de passe</label><input type="password" id="nmdp2" name="mdp2" autocomplete="new-password" required minlength="12" maxlength="128">'
                 '%s<button>Enregistrer mon mot de passe</button></form>'
                 '<p class="help">Conseil : une phrase de passe (4 ou 5 mots sans rapport entre eux, avec un chiffre ou un symbole) est facile à retenir et difficile à deviner. '
                 'N\'utilisez ce mot de passe nulle part ailleurs ; un gestionnaire de mots de passe peut le retenir pour vous.</p>') % (
            '<div class="flash ko haut">%s</div>' % e(msg) if msg else '', e(info['login']), e(info['boite']), e(jeton), e(info['boite']), regles_mdp())
    c = '<div class="accueil"><div class="card">%s<h2>%s</h2>%s<p class="securite">%s</p></div>%s</div>' % (entete(), titre, corps, MESURES, pied())
    return doc(titre, c)


def cadre(utilisateur, rail_actif, volet, barre, contenu, flash=(), titre='Courrier', csrf=''):
    rail = '<div class="rail"><a class="logo" href="/" title="MCIE Webmail">%s</a>' % EMBLEME
    for cle, url, lib, touche in (('courrier', '/', 'Courrier', 'g'), ('calendrier', '/calendrier', 'Calendrier', ''), ('contacts', '/contacts', 'Contacts', ''),
                                  ('taches', '/taches', 'Tâches', ''), ('regles', '/regles', 'Règles et absence', ''), ('reglages', '/reglages', 'Réglages', ''), ('aide', '/aide', 'Aide et guides', '')):
        rail += '<a href="%s"%s>%s<span>%s</span></a>' % (url, ' class="on"' if cle == rail_actif else '', icone(cle), e(lib))
    rail += ('<form method="post" action="/deconnexion" class="bas"><input type="hidden" name="csrf" value="%s">'
             '<button class="sec mini sortie" title="Déconnexion">%s</button></form></div>') % (e(csrf), icone('sortie'))
    fl = ''.join('<div class="flash %s">%s</div>' % ('ok' if ok else 'ko', e(t)) for ok, t in flash)
    v = ('<div class="volet"><div class="marque"><b>MCIE Webmail</b><small>version %s</small></div><div class="qui">%s</div>%s</div>'
         % (VERSION, e(utilisateur), volet))
    return doc(titre, '<div class="wm">%s%s<div class="main"><div class="barre">%s</div>%s%s</div></div>' % (rail, v, barre, fl, contenu))


GUIDES_DIRS = ('/opt/mcie-webmail/guides', '/usr/share/doc/mcie-mail-server', '/opt/mc-email-admin/guides')
GUIDES = (('mcie-mail-manuel-3-mcie-webmail', 'Manuel 3 — MCIE Webmail', 'Se connecter, première connexion, mot de passe oublié, courrier, calendrier, contacts, tâches, règles, réglages.'),
          ('mcie-mail-10-webmail', 'Guide 10 — Webmail', 'Guide détaillé de la messagerie web et de ses réglages.'))


def guide_fichier(nom):
    import os
    if not re.fullmatch(r'mcie-mail-[a-z0-9-]+\.(pdf|html)', nom or ''):
        return None
    for d in GUIDES_DIRS:
        f = os.path.join(d, nom)
        if os.path.isfile(f):
            return f
    return None


def page_aide(connecte=False, domaine='exemple.fr'):
    lignes = ''
    for base, titre, desc in GUIDES:
        liens = ' '.join('<a href="/aide/%s.%s">%s</a>' % (base, x, x.upper()) for x in ('html', 'pdf') if guide_fichier('%s.%s' % (base, x)))
        lignes += '<tr><td><b>%s</b><br><small>%s</small></td><td>%s</td></tr>' % (e(titre), e(desc), liens or '<small>non installé</small>')
    faq = ('<h3>Questions fréquentes</h3><ul>'
           '<li><b>Quel compte utiliser ?</b> Votre compte habituel du site %s : identifiant et mot de passe uniques pour tous les services.</li>' % e(domaine) +
           '<li><b>Première connexion</b> : sur la page de connexion, bouton « Première connexion », saisissez votre identifiant ou votre adresse d\'inscription ; '
           'un lien vous est envoyé par e-mail pour choisir votre mot de passe (12 caractères minimum).</li>'
           '<li><b>Mot de passe oublié</b> : même principe, le lien est valable 30 minutes et ne sert qu\'une fois.</li>'
           '<li><b>Changer de mot de passe</b> : Réglages › Mon mot de passe.</li>'
           '<li><b>Absence</b> : Règles et absence › Réponse automatique.</li>'
           '<li><b>Smartphone / Thunderbird</b> : IMAP 993 (SSL), SMTP 587 (STARTTLS), mêmes identifiants que le webmail.</li></ul>')
    c = ('<div class="accueil"><div class="card" style="max-width:760px">%s<h2>Aide et guides</h2>%s'
         '<table class="tab"><tr><th>Guide</th><th>Ouvrir</th></tr>%s</table>%s<p><a href="/">%s</a></p></div>%s</div>'
         % (entete(), compte_unique(domaine), lignes, faq, 'Retour au courrier' if connecte else 'Retour à la connexion', pied()))
    return doc('Aide', c)
