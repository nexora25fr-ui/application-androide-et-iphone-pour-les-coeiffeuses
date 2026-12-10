# Régénère les pages légales de www/legal/ (à lancer depuis la racine du dépôt : python3 outils/pages_legales.py).
import html
MAJ="10 décembre 2026"
CONTACT='<a href="https://nexora-store-djl2.onrender.com/#contact">page Contact de la boutique NEXORA</a>'
# Identité de l'éditeur (NEXORA). Après une modification, relancer ce script depuis la racine du dépôt.
EDITEUR="NEXORA, entreprise individuelle de Christophe G. Kanontin"
SIEGE="Tokan, Abomey-Calavi, Bénin"
WHATSAPP='<a href="https://wa.me/2290196394414">+229 01 96 39 44 14</a>'
IMMATRICULATION="RCCM RB/ABC/25 A 129410 · IFU 0202214085796"
IDENTITE=f"""<h2>Éditeur</h2>
<p><b>{EDITEUR}</b><br>Siège : {SIEGE}<br>{IMMATRICULATION + "<br>" if IMMATRICULATION else ""}Directeur de la publication : Christophe G. Kanontin<br>
Contact : WhatsApp {WHATSAPP} ou via la {CONTACT}<br>Hébergement : Render Services, Inc., San Francisco, États-Unis</p>
"""
DOCS={"conditions":"Conditions d’utilisation","vente":"Conditions de vente et de paiement","confidentialite":"Politique de confidentialité"}
def page(cle,corps):
    nav=" · ".join(f'<a href="{k}.html"{" aria-current=page" if k==cle else ""}>{t}</a>' for k,t in DOCS.items())
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{DOCS[cle]} · NEXORA Coiffure</title><meta name="theme-color" content="#5a1846">
<style>
:root{{color-scheme:light dark;--bg:#fff;--ink:#22151e;--mute:#6c5d67;--line:#efe6eb;--plum:#5a1846;--pink:#7a2a5e}}
@media (prefers-color-scheme:dark){{:root{{--bg:#140c12;--ink:#f6edf3;--mute:#b8a7b1;--line:#2e2029;--plum:#401131;--pink:#e3a3ca}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
header{{background:var(--plum);color:#fff;padding:22px max(5vw,16px)}}header a{{color:#ecd3e3}}header h1{{margin:8px 0 2px;font:400 clamp(28px,6vw,40px)/1.1 Georgia,serif}}
header p{{margin:0;color:#ecd3e3;font-size:14px}}main{{max-width:760px;margin:0 auto;padding:8px max(5vw,16px) 40px}}
h2{{font-size:19px;margin:28px 0 6px}}p,li{{max-width:68ch}}a{{color:var(--pink)}}nav{{font-size:14px;color:var(--mute);margin-top:10px}}
nav a[aria-current]{{font-weight:700;text-decoration:none;color:#fff}}.note{{border-left:3px solid var(--pink);padding:4px 12px;color:var(--mute)}}
footer{{max-width:760px;margin:0 auto;padding:0 max(5vw,16px) 40px;color:var(--mute);font-size:14px}}
</style></head><body>
<header><a href="../">‹ Retour à l’application</a><h1>{DOCS[cle]}</h1><p>NEXORA Coiffure · dernière mise à jour : {MAJ}</p><nav>{nav}</nav></header>
<main>{corps}</main>
<footer>{EDITEUR} · {SIEGE}{" · " + IMMATRICULATION if IMMATRICULATION else ""}<br>Questions, demandes ou réclamations : WhatsApp {WHATSAPP} ou via la {CONTACT}.</footer>
</body></html>
"""
CONDITIONS=f"""{IDENTITE}
<h2>1. L’application</h2>
<p>« NEXORA Coiffure » est une application éditée par <b>NEXORA</b> (« l’éditeur »). Elle propose :</p>
<ul><li>un <b>carnet de salon</b> (agenda, fiches clientes, caisse, tarifs), utilisable sans compte ;</li>
<li>un <b>réseau</b> qui met en relation des salons de coiffure et des maquilleuses, des vendeurs de mèches et de produits capillaires et cosmétiques, et des clientes : annuaire, catalogues, vitrines de salons, demandes de rendez-vous, commandes et paiements.</li></ul>
<p>Utiliser le réseau implique d’accepter les présentes conditions, les <a href="vente.html">conditions de vente et de paiement</a> et la <a href="confidentialite.html">politique de confidentialité</a>.</p>

<h2>2. Comptes</h2>
<ul><li>L’inscription est <b>gratuite</b>, avec un numéro de téléphone et un mot de passe. Un numéro ne peut servir qu’à un seul compte.</li>
<li>Vous vous engagez à donner des informations exactes (nom, pays, ville, numéro) et à garder votre mot de passe secret. Toute action faite depuis votre compte est réputée faite par vous.</li>
<li>Le service est réservé aux personnes majeures, ou aux mineurs autorisés par leur représentant légal.</li>
<li>Vous pouvez <b>supprimer votre compte</b> à tout moment depuis l’application (Compte, ou Réseau pour un salon), sauf tant qu’une commande, une vente ou un acompte est en cours, afin de ne léser personne.</li></ul>

<h2>3. Le carnet du salon</h2>
<p>Les données du carnet (rendez-vous, fiches et notes de vos clientes, encaissements) restent <b>sur votre appareil</b>. Pensez à faire des sauvegardes (Tarifs → Sauvegarde) : l’éditeur ne peut pas récupérer un carnet perdu avec un téléphone. Avec Salon Pro, une copie est aussi sauvegardée en ligne. Le salon reste responsable des informations qu’il note sur ses clientes et doit les avoir obtenues avec leur accord.</p>

<h2>4. Règles pour les vendeurs</h2>
<ul><li>Chaque boutique est <b>vérifiée par l’administration</b> avant d’apparaître dans l’annuaire.</li>
<li>Le vendeur s’engage à proposer des produits <b>authentiques, conformes à leur description et à leurs photos</b>, à afficher des prix exacts, à tenir le stock à jour (« Épuisé ») et à livrer ou remettre les commandes payées.</li>
<li>Sont interdits : les contrefaçons, les produits dangereux ou illégaux, les fausses photos, et le fait d’inciter les acheteurs à payer en dehors de l’application pour une commande passée dans l’application.</li></ul>

<h2>5. Règles pour les salons et les clientes</h2>
<ul><li>Le salon publie une vitrine exacte (prestations, prix, horaires) et honore les rendez-vous qu’il accepte.</li>
<li>Les photos de la galerie d’un salon montrent des coiffures qu’il a réalisées. Le salon doit avoir l’accord des personnes reconnaissables sur ses photos et retire une photo dès qu’une personne le demande.</li>
<li>La cliente honore ses rendez-vous ou les annule le plus tôt possible. Les règles d’acompte figurent dans les <a href="vente.html">conditions de vente</a>.</li></ul>

<h2>6. Contenus publiés</h2>
<p>Vous restez propriétaire des textes et photos que vous publiez (fiches, catalogues, vitrines). Vous autorisez l’éditeur à les afficher dans l’application et à les présenter dans le réseau, pour la durée de leur publication. Vous garantissez avoir le droit de les publier.</p>

<h2>7. Rôle de l’éditeur</h2>
<p>L’éditeur fournit l’outil et organise le paiement protégé, mais <b>il n’est ni le vendeur des produits, ni le prestataire des coiffures</b>. Chaque vendeur et chaque salon est responsable de ce qu’il vend ou réalise. L’éditeur fait de son mieux pour que le service soit disponible, mais ne garantit pas une disponibilité permanente (maintenance, panne, connexion).</p>

<h2>8. Suspension</h2>
<p>En cas de non-respect de ces règles (fraude, contrefaçon, impayés, comportement abusif), l’administration peut suspendre une boutique, une vitrine ou un compte, après avoir, quand c’est possible, contacté la personne concernée.</p>

<h2>9. Modifications et droit applicable</h2>
<p>Ces conditions peuvent évoluer ; la date de mise à jour figure en haut de la page et les changements importants sont signalés dans l’application. Elles sont soumises au droit applicable au siège de l’éditeur. En cas de désaccord, une solution amiable est recherchée d’abord via la {CONTACT} ; à défaut, les tribunaux compétents du siège de l’éditeur sont saisis, sauf règle impérative contraire du pays de l’utilisateur.</p>
"""
VENTE=f"""
<p class="note">Les taux et prix indiqués « par défaut » sont ceux en vigueur à la date ci-dessus ; les montants exacts sont toujours affichés dans l’application avant de payer.</p>

<h2>1. Paiement dans l’application</h2>
<p>Les commandes, les acomptes de réservation et les options payantes se paient dans l’application, par <b>Mobile Money ou carte bancaire</b>, via le prestataire de paiement <b>CinetPay</b>. L’éditeur ne voit ni ne conserve vos numéros de carte. Un paiement n’est considéré comme reçu qu’après vérification auprès de CinetPay.</p>
<p>Le paiement en ligne est disponible dans les monnaies que CinetPay encaisse (franc CFA d’Afrique de l’Ouest et d’Afrique centrale, franc guinéen, franc congolais, dollar). Pour les boutiques et salons d’autres pays, le contact se fait directement entre les parties, et l’éventuelle transaction se fait <b>hors de l’application</b>, sous leur seule responsabilité.</p>

<h2>2. Prix et monnaies</h2>
<p>Les prix sont fixés par chaque vendeur ou salon, dans la monnaie de son pays. Les montants précédés de « ≈ » sont des <b>conversions indicatives</b> dans la monnaie de l’acheteur ; le montant payé est celui affiché dans la monnaie du vendeur. Le franc CFA est converti à sa parité fixe avec l’euro (1 € = 655,957 F CFA). Les montants en franc CFA sont arrondis aux 5 F supérieurs, comme l’exige le paiement en ligne.</p>

<h2>3. Commandes de mèches et de produits : argent protégé</h2>
<ol><li>L’acheteur passe commande et paie. Le vendeur voit alors la commande et les coordonnées de l’acheteur ; l’acheteur voit celles du vendeur.</li>
<li>Le vendeur prépare la commande, l’expédie ou la tient prête au retrait, puis la marque « expédiée ».</li>
<li>L’acheteur <b>confirme la réception</b> dans l’application. Sans confirmation ni problème signalé <b>7 jours après l’expédition</b>, la réception est considérée comme confirmée.</li>
<li>Après la réception, le montant revient au vendeur, déduction faite de la commission, et lui est versé sur le numéro Mobile Money qu’il a indiqué.</li></ol>
<p><b>Problème</b> (produit non reçu, non conforme, quantité manquante) : l’acheteur le signale avant de confirmer la réception. Le versement est alors bloqué, et l’administration examine la situation avec les deux parties. Elle décide soit de payer le vendeur, soit d’annuler la vente et de rembourser l’acheteur.</p>

<h2>4. Commission</h2>
<p>L’inscription est gratuite. Sur chaque vente payée dans l’application, le réseau retient une <b>commission de 8 %</b> par défaut, <b>à la charge du vendeur</b>, déduite du montant qui lui est versé. L’acheteur ne paie aucun frais en plus du prix affiché. Le taux en vigueur est indiqué au vendeur dans son espace avant toute vente.</p>

<h2>5. Acomptes de réservation</h2>
<ul><li>Un salon peut demander un acompte (par exemple 30 %) pour les prestations à partir d’un certain prix (5 000 F CFA par défaut). Le taux est affiché sur sa vitrine.</li>
<li>La cliente paie l’acompte <b>après que le salon a accepté</b> sa demande ; le rendez-vous est alors confirmé. L’acompte est <b>déduit du prix</b> le jour du rendez-vous.</li>
<li>Si la cliente <b>ne vient pas ou annule</b>, l’acompte reste acquis au salon.</li>
<li>Si le <b>salon annule</b>, l’acompte est <b>remboursé intégralement</b> à la cliente.</li>
<li>Une fois la date passée, l’acompte est versé au salon, déduction faite d’une commission de 8 % (5 % pour un Salon Pro).</li></ul>

<h2>6. Options payantes</h2>
<ul><li><b>Salon Pro</b> : par défaut 3 000 F CFA pour 1 mois, 8 000 F CFA pour 3 mois, 30 000 F CFA pour 1 an. Un mois est offert à l’inscription d’un salon. Salon Pro comprend la sauvegarde en ligne du carnet, la vitrine affichée en premier avec le badge Pro, jusqu’à 12 photos de coiffures sur la vitrine (3 en version gratuite) et la commission réduite sur les acomptes. Les périodes sont <b>payées d’avance, sans renouvellement automatique</b> : à la fin de la période, le salon repasse en version gratuite sans perdre son carnet ; ses photos au-delà de 3 sont masquées, pas effacées.</li>
<li><b>À la une</b> (boutique ou salon placé en tête de l’annuaire et des recherches) : par défaut 10 000 F CFA par mois pour une boutique, 5 000 F CFA pour un salon.</li>
<li>Les prix sont affichés dans la monnaie de chaque pays (conversion arrondie au-dessus). Une option payée est activée immédiatement et n’est pas remboursable, sauf si elle n’a pas pu être fournie.</li>
<li>Lorsque la loi du pays de l’utilisateur prévoit un droit de rétractation, il s’applique dans les conditions de cette loi.</li></ul>

<h2>7. Versements et remboursements</h2>
<p>Les versements aux vendeurs et aux salons, et les remboursements aux acheteurs et aux clientes, sont effectués par l’administration du réseau, sur le numéro Mobile Money indiqué, dans les meilleurs délais une fois les conditions ci-dessus remplies. Chaque versement est enregistré avec sa référence.</p>
"""
CONFIDENTIALITE=f"""
<h2>1. Qui est responsable de vos données</h2>
<p>{EDITEUR} ({SIEGE}), éditeur de NEXORA Coiffure, est responsable des données du réseau (comptes, boutiques, vitrines, demandes, commandes, paiements). Pour les fiches de clientes qu’un salon tient dans son carnet, c’est <b>le salon</b> qui en est responsable ; quand il utilise la sauvegarde en ligne (Salon Pro), NEXORA les héberge pour son compte et ne les utilise pas à d’autres fins.</p>

<h2>2. Données que nous traitons</h2>
<ul><li><b>Compte</b> : nom, numéro de téléphone, pays, ville, quartier, rôle (salon, vendeur, cliente) ; le mot de passe n’est jamais conservé en clair (empreinte chiffrée « scrypt »).</li>
<li><b>Vendeurs</b> : fiche de la boutique, catalogue et photos, numéro où recevoir les versements.</li>
<li><b>Salons</b> : vitrine (nom, adresse ou repère, horaires, prestations et prix), photos de la galerie, réglage d’acompte, numéro où recevoir les versements ; avec Salon Pro, la sauvegarde du carnet.</li>
<li><b>Clientes et acheteurs</b> : demandes de rendez-vous (date, prestation, note), commandes (articles, adresse de livraison, note).</li>
<li><b>Fréquentation</b> : nombre de visites d’une boutique ou d’une vitrine et nombre d’apparitions dans les recherches, comptés par jour <b>sans enregistrer qui regarde</b>. Seul le titulaire de la boutique ou du salon voit ces chiffres.</li>
<li><b>Paiements</b> : montant, monnaie, référence de transaction et statut transmis par CinetPay. Nous ne recevons pas vos numéros de carte.</li></ul>
<p>Le carnet utilisé <b>sans Salon Pro reste sur votre appareil</b> : nous n’y avons pas accès.</p>

<h2>3. Pourquoi</h2>
<p>Pour faire fonctionner le service (comptes, annuaire, réservations, commandes, paiements, versements), prévenir la fraude et les abus, tenir la comptabilité exigée par la loi, et vous contacter au sujet de vos commandes ou de votre compte. <b>Nous ne vendons pas vos données</b> et ne les utilisons pas pour de la publicité.</p>

<h2>4. Qui voit quoi</h2>
<ul><li>Tout le monde : les boutiques validées, leurs catalogues et les vitrines des salons, sans numéro de téléphone tant que le paiement en ligne est ouvert.</li>
<li>Après un paiement : le vendeur voit le nom et le numéro de l’acheteur, et l’acheteur voit le WhatsApp du vendeur, pour organiser la livraison. De même entre un salon et une cliente après acceptation, et paiement de l’acompte s’il est demandé.</li>
<li>L’administration du réseau, pour la validation, les litiges, les versements, l’assistance (mot de passe oublié) et la sécurité : elle voit la liste des comptes avec leur nom, rôle, téléphone, ville, date d’inscription, dernière activité et nombre d’appareils connectés, et peut bloquer un compte en cas d’abus.</li>
<li>Nos prestataires techniques : <b>Render</b> (hébergement du serveur et de la base de données, aux États-Unis), <b>CinetPay</b> (paiements), <b>GitHub</b> (distribution de l’application). Vos données peuvent donc être hébergées hors de votre pays ; nous ne travaillons qu’avec des prestataires qui les protègent.</li></ul>

<h2>5. Combien de temps</h2>
<ul><li>Tant que votre compte existe. À sa suppression, le compte est <b>anonymisé</b> (nom, téléphone, ville effacés), la boutique et son catalogue sont effacés, la vitrine est retirée, ses photos effacées, et la sauvegarde en ligne du carnet est supprimée.</li>
<li>Les commandes, acomptes et paiements passés sont conservés, sans nom ni téléphone, pendant la durée exigée par la réglementation comptable applicable.</li></ul>

<h2>6. Sécurité</h2>
<p>Connexions chiffrées (HTTPS), mots de passe protégés par empreinte « scrypt », sessions par jeton dont seule l’empreinte est conservée, verrouillage après plusieurs mots de passe erronés, accès d’administration protégé. En cas de mot de passe oublié, l’administration vérifie que la demande vient bien du titulaire du numéro, puis lui envoie par WhatsApp un code à usage unique valable 24 heures ; changer de mot de passe déconnecte les autres appareils.</p>

<h2>7. Vos droits</h2>
<p>Vous pouvez accéder à vos données, les corriger, les supprimer (directement : <b>Compte → Supprimer mon compte</b>, ou Réseau pour un salon), vous opposer à un traitement ou demander une copie, par WhatsApp au {WHATSAPP} ou via la {CONTACT}. Vous pouvez aussi saisir l’autorité de protection des données de votre pays (par exemple l’APDP au Bénin, l’ARTCI en Côte d’Ivoire, la CDP au Sénégal, la CNIL en France).</p>

<h2>8. Stockage sur votre appareil</h2>
<p>L’application n’utilise pas de cookies publicitaires. Elle enregistre sur votre appareil votre carnet, votre session de connexion et quelques réglages (pays, derniers taux de change), pour fonctionner même sans réseau.</p>
<p>Si vous activez les <b>alertes de rendez-vous</b>, l’application programme des notifications sur votre téléphone ; elles sont calculées sur l’appareil, sans passer par nos serveurs. Les rappels envoyés par WhatsApp ou SMS partent du téléphone du salon, quand il choisit de les envoyer.</p>
"""
for cle,corps in (("conditions",CONDITIONS),("vente",VENTE),("confidentialite",CONFIDENTIALITE)):
    open(f"www/legal/{cle}.html","w",encoding="utf-8").write(page(cle,corps))
open("www/legal/index.html","w",encoding="utf-8").write(page("conditions",CONDITIONS))
print("ok")
