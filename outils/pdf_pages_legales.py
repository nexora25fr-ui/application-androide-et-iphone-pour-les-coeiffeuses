# Prépare la version imprimable (dossier pour le conseil juridique) des pages légales.
# À lancer depuis la racine du dépôt : python3 outils/pdf_pages_legales.py
# Produit documents/pages-legales-imprimables.html ; le PDF est ensuite tiré de cette page
# (Chromium / Playwright, format A4 : voir la fin de ce fichier).
import re
import runpy

T = runpy.run_path("outils/pages_legales.py")  # régénère aussi www/legal/ (contenu identique)
SITE = "https://nexora-carnet-salon.onrender.com/legal/"


def absolu(corps: str) -> str:
    """Liens internes → adresses complètes, pour qu'elles se lisent sur papier."""
    return re.sub(r'href="(conditions|vente|confidentialite)\.html"', lambda m: f'href="{SITE}{m.group(1)}.html"', corps)


DOCS = [("conditions", "Conditions d’utilisation", T["CONDITIONS"]),
        ("vente", "Conditions de vente et de paiement", T["VENTE"]),
        ("confidentialite", "Politique de confidentialité", T["CONFIDENTIALITE"])]
POINTS = [
    "Le statut de NEXORA : éditeur d’une place de marché qui encaisse pour le compte des vendeurs et des salons, garde l’argent jusqu’à la réception (« argent protégé ») puis le reverse, commission déduite. Ce schéma est-il compatible avec la réglementation de la BCEAO sur les services de paiement, et à quelles conditions ?",
    "L’acompte de réservation conservé par le salon quand la cliente ne vient pas, et remboursé quand le salon annule.",
    "La commission (8 %, 5 % pour un Salon Pro), les options payantes (Salon Pro, « À la une ») payées d’avance sans renouvellement automatique, et la confirmation de réception d’office 7 jours après l’expédition.",
    "La limitation de responsabilité de l’éditeur, qui n’est ni le vendeur des produits ni le prestataire des coiffures.",
    "Les données personnelles : hébergement aux États-Unis (Render), formalités éventuelles auprès de l’APDP, durées de conservation, anonymisation à la suppression du compte.",
    "Les photos de coiffures publiées par les salons (droit à l’image des clientes).",
    "Le droit applicable, le règlement des litiges et la juridiction compétente.",
    "Les mentions d’identité de l’éditeur (entreprise individuelle, RCCM, IFU, siège, contact).",
]

docs_html = "".join(
    f'<section class="doc"><p class="sur">Document {i} sur 3 · en ligne : {SITE}{cle}.html</p><h1>{titre}</h1>{absolu(corps)}</section>'
    for i, (cle, titre, corps) in enumerate(DOCS, 1))

HTML = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>NEXORA Coiffure · Pages légales · {T['MAJ']}</title>
<link rel="stylesheet" href="../www/fonts/fonts.css">
<style>
@page{{size:A4;margin:22mm 24mm 22mm 24mm}}
*{{box-sizing:border-box}}
body{{font:10.5pt/1.55 Figtree,system-ui,sans-serif;color:#1e1319;margin:0}}
h1{{font:400 26pt/1.1 'Instrument Serif',Georgia,serif;color:#5a1846;margin:0 0 10pt}}
h2{{font-size:12pt;margin:16pt 0 4pt;color:#3a0f2e;break-after:avoid}}
p,li{{orphans:3;widows:3}} ul{{padding-left:16pt}} li{{margin:2pt 0}}
a{{color:#1e1319;text-decoration:none}}
a[href^="http"]::after{{content:" (" attr(href) ")";color:#6c5d67;font-size:9pt;word-break:break-all}}
.note{{border-left:2.5pt solid #7a2a5e;padding:2pt 10pt;color:#4a3d45}}
.doc{{break-before:page}}
.sur{{font-size:9pt;color:#6c5d67;margin:0 0 4pt}}
.couv{{min-height:240mm;display:flex;flex-direction:column}}
.couv .marque{{font-weight:700;letter-spacing:.08em;color:#5a1846;font-size:11pt}}
.couv h1{{font-size:40pt;margin:40mm 0 6pt}}
.couv .sous{{font-size:13pt;color:#4a3d45;margin:0}}
.cadre{{border:1pt solid #d9ccd4;border-radius:6pt;padding:10pt 14pt;margin-top:14pt}}
.cadre b{{display:block;margin-bottom:2pt}}
.bas{{margin-top:auto;font-size:9pt;color:#6c5d67}}
ol.points li{{margin:5pt 0}}
.lignes{{margin-top:8pt}} .lignes div{{border-bottom:.6pt solid #cdbfc8;height:9mm}}
</style></head><body>
<section class="couv">
<p class="marque">NEXORA COIFFURE</p>
<h1>Pages légales</h1>
<p class="sous">Conditions d’utilisation · Conditions de vente et de paiement · Politique de confidentialité</p>
<div class="cadre"><b>Version du {T['MAJ']} — document de travail soumis au conseil juridique</b>
Textes tels qu’ils sont publiés dans l’application et sur {SITE}conditions.html. Ils décrivent le fonctionnement réel de l’application ; les taux et prix sont ceux réglés par défaut.</div>
<div class="cadre"><b>Éditeur</b>{T['EDITEUR']}<br>Siège : {T['SIEGE']}<br>{T['IMMATRICULATION']}<br>Directeur de la publication : Christophe G. Kanontin</div>
<p class="bas">Sommaire : 1. Conditions d’utilisation · 2. Conditions de vente et de paiement · 3. Politique de confidentialité · Annexe : points soumis à votre avis.</p>
</section>
<section class="doc"><p class="sur">Note au conseil juridique</p><h1>Points soumis à votre avis</h1>
<p>Merci de relire l’ensemble et d’indiquer vos corrections directement sur ce document (marges prévues pour l’annotation) ou en citant le document et le numéro de section. Nous souhaitons en particulier votre avis sur :</p>
<ol class="points">{''.join(f'<li>{p}</li>' for p in POINTS)}</ol>
<h2>Vos observations</h2><div class="lignes">{'<div></div>' * 9}</div>
</section>
{docs_html}
</body></html>
"""
open("documents/pages-legales-imprimables.html", "w", encoding="utf-8").write(HTML)
print("documents/pages-legales-imprimables.html")

# Tirage du PDF (Node + Playwright) :
#   node -e "const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage();
#   await p.goto('file://'+process.cwd()+'/documents/pages-legales-imprimables.html');await p.evaluate(()=>document.fonts.ready);
#   await p.pdf({path:'documents/NEXORA-Coiffure-pages-legales.pdf',format:'A4',printBackground:true,displayHeaderFooter:true,
#   headerTemplate:'<span></span>',footerTemplate:'<div style=\"font-size:8px;width:100%;text-align:center;color:#6c5d67\">NEXORA Coiffure · Pages légales · page <span class=pageNumber></span> / <span class=totalPages></span></div>',
#   margin:{top:'22mm',bottom:'22mm',left:'24mm',right:'24mm'}});await b.close()})()"
