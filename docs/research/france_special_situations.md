# French small-cap special situations: playbook

_Research note, 29 Nov 2026. Scope: French listed issuers, €20m–1bn, long only. The tool shortlists; a human decides. "Verify" means a secondary source, or a point not confirmed against primary text._

## Rules that set the payoff (precise thresholds)

- **Disclosure (regulated market):** 5, 10, 15, 20, 25, 30, 33⅓, 50, 66⅔, 90, 95% of capital or voting rights (VR), within 4 trading days. **Euronext Growth: 50% and 90% only.** A company transferred to Growth keeps the regulated-market regime for 3 years.
- **Declaration of intent (L.233-7 VII):** at 10, 15, 20 and 25%, filed within 5 trading days. It sets objectives for the next 6 months: financing, acting alone or in concert, stopping or continuing purchases, seeking control or not, strategy, unwinding of derivatives, board seats. A change needs a new reasoned declaration, which restarts the 6 months.
- **Mandatory offer:** crossing 30% of capital or VR, or adding >1% within 12 months while between 30% and 50%. Euronext Growth: 50%. Price ≥ highest price the bidder paid in the prior 12 months. Voluntary offers lapse below 50% (seuil de caducité).
- **Procedures:** a normal offer runs 25 trading days (35 max) and, if successful, reopens for ≥10 trading days (RG 232-4) unless the bidder squeezes out directly. OPAS (simplified, typically bidder already ≥50%): 10 trading days. A competing cash offer must be ≥102%.
- **Squeeze-out (retrait obligatoire, RO):** possible within 3 months of closing if untendered shares are ≤10% of capital and VR (PACTE 2019, was 95%). Paid at the offer price, with an expert fairness attestation. A later OPR-RO can be priced differently. An OPR must exceed the 60-day VWAP (RG 236-7).
- **Independent expert (RG 261-1):** required if the bidder already controls the target, management has deals with the bidder, there are related transactions or several security classes, and for any RO. An ad hoc committee (≥3 members, independent majority) proposes the expert. Minorities' letters to the expert must be answered in the report.
- **AMF conformity (= visa):** appeal to the Paris Court of Appeal (pôle 5-7) within 10 days. Décret 2026-559 (29 Jun 2026) set 15 days for pre-offer and RO-date decisions. Appeals delay deals but rarely win on price.
- **Base rates (EY):** median premium to the last price was 42.9% (2023), 29.7% (2024) and 25.7% (2025). In 2025: 45.6% vs the 12-month average, but only **10.2% vs the expert's value**. 18 offers in 2025 (36 in 2024); 71% ended in delisting. Minorities wrote to the expert in 45% of 2025 offers (25% in 2024). **No French dataset on bump frequency exists.** By my count, at least 2 of 18 in 2025 were raised (Believe, Tarkett), both controller OPR-ROs, before conformity.

**What to extract.** Note d'information: price and premia (spot, 20/60/120-day VWAP, 12-month high), 12-month purchases and prior offers, any conditional top-up (complément de prix), 12-month intentions (RO, delisting, merger, dividends), reinvestment and management packages. Note en réponse: the expert's range by method, the answers to minority letters, the board's reasoned opinion, directors' tender intentions.

## (a) Situation table

| Situation | What to read (document + fields) | Payoff shape | Key risks | Detection in AMF feed (DILA type code / title keywords) |
|---|---|---|---|---|
| OPR / OPR-RO by a ≥90% controller | Draft note d'information (price, VWAP premia, RO intent); note en réponse (expert range, minority-letters section) | Floor ≈ offer price; bumps of +5–12% seen; 2–6 months | No bump; appeal delay (Tarkett: about 5 months); thin float | 009005 "dépôt d'un projet d'offre publique de retrait"; 009007 "augmente le prix", "relèvement"; 009006 "mise à disposition de la note" |
| OPA/OPAS with RO intent, bidder short of 90% (holdout) | Shares targeted vs held; complément de prix if 90% is reached; tender commitments; intentions | Convex only if the bidder needs 90%; otherwise a stranded minority | Bidder waits years; the later OPR can be lower (Tarkett: €20 in 2021, €17 in 2025) | 009005/009006/009007 "intention de mettre en œuvre un retrait obligatoire", "résultat", "réouverture"; 023000 crossings of 90% |
| OPAS by a controller, no RO | Premium vs expert DCF; dividend and listing intentions | Low; minorities mostly do not tender | Post-offer illiquidity; dividend squeeze | "non suivie d'un retrait obligatoire", "offre publique d'achat simplifiée" |
| Block sale, exclusive talks or third-party bid with mandatory follow-on | Block price, CVR/earn-out, same-price mandatory OPAS, conditions (merger control, foreign-investment screening) | Spread to block price, plus competing-bid option (≥102%) | Conditions fail; no RO | 001002/001006 "négociations exclusives", "participation majoritaire", "offre publique obligatoire"; 009007 "contrôle des concentrations" |
| Control creep: intent declarations, concerts, pacts, derogations, OPRA, holding reorganisations | Intent: "control?", "continue purchases?", board seats, debt financing, cash-settled swaps. AMF derogations (reclassement into a holding); pact clauses; OPRA size and whether the controller tenders | Positive skew: 25–30% median premium if a bid comes | No bid in the horizon; intent can be revised | 023000 "déclaration d'intention", "action de concert"; 001006 "offre publique de rachat"; 006000 monthly share counts (to compute float); BDIF "dérogation", "pacte" |
| Transfer to Euronext Growth | BALO AGM resolution; Euronext notice; 3-year carry-over wording | Dip on index/fund exits; often a precursor to delisting | Weaker disclosure; after 3 years a controller can creep to 50% without an offer | 001002 "transfert … Euronext Growth"; BALO avis de réunion |
| Index review / ABB / lock-up expiry | Euronext review release; ABB release (size, discount, residual stake, new lock-up); IPO prospectus (engagements de conservation) | Short dip and recovery (ABB discounts of 4–15%) | Repeat sellers create a lasting overhang | "intégrer les indices"; "construction accélérée d'un livre d'ordres"; "placement accéléré"; 023000 downward crossings |
| Rights issue with DPS / sponsor recapitalisation | Prospectus: price, ratio, discount to TERP, backstop, 29.99% caps, AMF derogations, pro-forma leverage | High variance; can multi-bag if sponsor-backed | A second raise; covenants | 001006 "maintien du droit préférentiel de souscription"; prospectus visa; BALO |
| Sauvegarde accélérée / debt-for-equity (legacy equity) | Lock-up agreement, affected-party classes, post-money split, warrants for legacy holders, reverse split | Legacy equity −99%+; post-emergence equity volatile | Cross-class cram-down of shareholders | "conciliation", "mandat ad hoc", "sauvegarde accélérée", "classes de parties affectées", "accord de lock-up", "regroupement"; BODACC |

**Type-code caveat.** The codes come from this project's Sept–Nov 2026 DILA sample. The XSD defines INF_STP_PRI only as a 6-character string, and I found no official label list. Issuers misfile (Unify's OPRA as 001006; the Voyageurs note en réponse as 001002), so always fall back to title keywords. AMF D&I decisions (conformité, calendrier, résultat, dérogation) are on BDIF (e.g. 225C1153); check whether each also appears in the DILA feed.

## (b) Cases 2023–2026

- **Believe (2024–25):** OPA at €15 (2024). OPR-RO filed at €15.30 in April 2025 and raised to **€17.20 (+12.4%)** in June 2025. The AMF cited minority objections, which the expert (Finexsi) answered. Squeezed out in August 2025 at 98.67%.
- **Tarkett (2025):** OPR-RO at €16, raised to **€17** in April 2025 (the 2021 OPAS had been €20). An individual minority shareholder appealed; the Court of Appeal dismissed the appeal on 20 Nov 2025. The offer reopened and the RO followed in December 2025.
- **Eurobio Scientific (2024–26):** 2024 OPA at €25.30, plus €1.25 if 90% was reached; it was not. 2026 OPR-RO at €25.30, raised to **€26.55** on 26 Oct 2026. Holdouts got the 2024 conditional price two years later. Pending.
- **Waga Energy (2025):** EQT mandatory OPAS at €21.55 plus a CVR of up to €2.15. EQT reached **85.88%**, so no RO; the stock remains listed.
- **Low-ball controller OPAS that minorities ignored:**
  - **Boiron (2024):** €39.64 (€50 with special dividend); about 0.6m of 4.1m targeted shares tendered; family at 79%.
  - **Altamir (2025):** €28.50; 5.4% acquired of 20.2% targeted.
  - **Pizzorno (2026):** Paprec at €62.50, no RO, expert addendum; 65,391 shares tendered.
  - **Augros, UTI Group (2024–25):** RO threshold missed.
- **Voyageurs du Monde:** OPRA in 2024, then an OPR at €180 by the founders' holding with PE backers (Sept 2026). A two-step delisting; pending.
- **Clariane:** 2024 reserved issue at €2.60 and DPS issue at **€1.11** (3-for-2, 43% below TERP). Nov 2026: HLD–Crédit Agricole Assurances concert; HLD mandatory OPAS at **€4.60** (+38.3%), no RO. Pending.
- **Lumibird (Nov 2026):** Thales in exclusive talks for 51.6% at €30.10 plus up to €2.56 in supplements; same-price mandatory OPAS, RO if possible.
- **Fnac Darty (2026, mid-cap):** EP Group OPA at €35 (after the €1 dividend) took it to 69.3%. Reopened until 25 Nov 2026; no RO intended.
- **Vivendi / CIAM (2025–26):** the Court of Appeal found control in April 2025, and the AMF required an offer in July 2025. After cassation and remand, the Court of Appeal rejected CIAM's claims in July 2026; CIAM is appealing. CIAM litigates large caps; Phitrust does governance resolutions, not bumps; I found no ADAM small-cap action in 2023–26. **Data are thin on organised small-cap bumpitrage**: pressure runs through letters to the expert and appeals.
- **Restructurings:**
  - **Orpea/Emeis:** non-reinvesting holders diluted to about 0.04%; exited safeguard February 2026; around €10 in October 2026.
  - **Atos:** 10,000:1 reverse split (April 2025); +92% in 2025 to €50.43, around €35 by April 2026.
  - **Casino:** November 2026 plan leaves shareholders <0.1%.
- **ABBs:** HLD sold 4.4% of Exosens at a 4% discount (April 2026). An OVHcloud holder sold about 3% at a 15.3% discount (October 2026; verify).

## (c) Top 5 for this investor

1. **Control-creep pre-bid baskets** (intent declarations, concerts, derogations, OPRAs, holding reorganisations, holders at 29.9%). Highest absolute-return potential (25–30% median premia plus re-rating), fully readable from the feed.
2. **Sponsor-backstopped recapitalisations, after the dilution.** DPS or new equity anchored by a strong sponsor (Clariane). Uses credit skills. Never hold legacy equity into a sauvegarde accélérée.
3. **Holdouts where the bidder needs 90%.** Convex, but can stall (Waga) or be repriced lower (Tarkett).
4. **OPR-RO bump arbitrage.** Low-risk cash-plus sleeve: +5–12% bumps, floored at the offer price.
5. **Forced-flow dips** (Growth transfers, index deletions, PE ABBs). Tactical, small edge: little passive money tracks CAC Small, and the PEA-PME 150 changes only at its March review.

**De-prioritise:** controller OPAS with no RO (Boiron, Altamir, Pizzorno).

## (d) Notes on forced flows and free sources

- **PEA-PME:** since 15 Jun 2024 (Loi 2024-537), eligible if market cap is below €2bn now or at one of the last 4 fiscal year-ends, assessed at purchase. Changes are now rarely forced flows in this band. SIIC shares are not PEA-eligible (verify).
- **Growth transfer:** market cap below €1bn, AGM approval, about 2 months' notice (Gérard Perrier, Sept 2026; Vantiva, vote 23 Sept 2026).
- **Index reviews:** CAC family quarterly (annual in September), implemented after the third-Friday close.
- **Free sources:** DILA AMF feed and DILA BALO/BODACC/JORF open data (Licence Ouverte); BDIF public PDFs; Court of Appeal ruling PDFs; company sites (expert reports); Euronext press releases (live.euronext.com robots.txt blocks AI crawlers on /product and company-news).
- **Not freely structured:** ABB discounts, lock-up calendars, passive AUM by index.

## Sources

- EY 2025: https://www.ey.com/content/dam/ey-unified-site/ey-com/fr-fr/insights/strategy-transactions/documents/ey-observatoire-des-operations-de-marche-2025.pdf
- EY 2024: https://ey.com/content/dam/ey-unified-site/ey-com/fr-fr/insights/strategy-transactions/documents/ey-etude-opa-20250203.pdf
- Alantra 2024: https://www.alantra.com/french-public-tender-offers-barometer-2024-13th-edition/
- Baker McKenzie: https://resourcehub.bakermckenzie.com/en/resources/global-public-ma-guide/europe-middle-east-and-africa/france/topics/effecting-a-takeover and https://resourcehub.bakermckenzie.com/en/resources/global-public-ma-guide/europe-middle-east-and-africa/france/topics/before-a-public-takeover-bid
- AMF RG 232-4: https://www.amf-france.org/sites/institutionnel/files/pdf/63982/en/Article-232-4-into-force-since-20190622_notes.pdf ; RG 261-1: https://www.amf-france.org/en/eli/fr/aai/amf/rg/article/261-1/20200208/notes
- AMF on squeeze-out: https://www.amf-france.org/sites/institutionnel/files/pdf/68933/fr/Dans_quelles_conditions_un_retrait_obligatoire_peut-il_etre_mis_en_place_.pdf ; thresholds: https://www.amf-france.org/fr/espace-professionnels/investisseurs-professionnels-mes-declarations/mes-relations-avec-lamf/franchissement-de-seuil
- L.233-7 (translation): https://french-business-law.com/rench-legislation-art/article-l233-7-of-the-french-commercial-code
- Décret 2026-559: https://www.weblex.fr/weblex-actualite/offre-publique-modification-des-delais-de-recours-contre-les-decisions-de-l-amf
- Tarkett, Court of Appeal 20 Nov 2025: https://www.cours-appel.justice.fr/sites/default/files/2025-11/Arr%C3%AAt%20RG%20n%C2%B0%2025-10127.pdf ; AMF 225C0943: https://bdif.amf-france.org/back/api/v1/documents/2025/225C0943/2766C94AB6689E31301176B6AB33C47F5BFA24283DFC719261629B63E795CE80.pdf
- Believe, AMF 225C1153: https://bdif.amf-france.org/back/api/v1/documents/2025/225C1153/8D4F4D57519FB0DBC66686235B1CC114E7A7C3F0DF2FC2535D4ADE7E847BCC04.pdf ; results: https://live.euronext.com/en/products/equities/company-news/2025-07-22-believe-results-public-buyout-offer-imminent
- Waga: https://eqtgroup.com/news/eqt-completes-tender-offer-on-waga-energy
- Boiron: https://www.easybourse.com/sante/news/1477017/boiron-pres-600.000-actions-apportees-opas.html
- Altamir: https://www.easybourse.com/financieres/news/1516091/plus-195-million-actions-altamir-apportees-opas.html
- Eurobio 2024: https://www.tradingsat.com/eurobio-scientific-FR0013240934/actualites/eurobio-scientific-eurobio-scientific-447-du-capital-apporte-a-l-offre-1128170.html
- Vivendi/CIAM: https://www.leclubdesjuristes.com/en-bref/la-cour-dappel-de-paris-demande-a-lamf-de-reexaminer-les-modalites-de-la-scission-de-vivendi-voir-la-decision-10401/ ; https://fr.themedialeader.com/scission-de-vivendi-bollore-obtient-gain-de-cause-en-appel/
- Growth transfers: https://www.tradingsat.com/euronext-NL0006294274/actualites/euronext-pourquoi-les-petites-et-moyennes-valeurs-a-paris-ont-parfois-interet-a-rejoindre-un-compartiment-plus-modeste-1131412.html ; https://kohenavocats.fr/2026/10/02/vantiva-septembre-2026-transfert-cotation-seuils-associes/
- PEA-PME: https://www.amf-france.org/fr/le-mediateur/journal-de-bord-du-mediateur/dossiers-du-mois/pea-pme-leligibilite-des-actions-au-regard-du-critere-de-taille-de-la-societe-emettrice-est ; https://www.ideal-investisseur.fr/placements/peapme-leligibilite-etendue-aux-entreprises-a-2-milliards-de-capitalisation-30423.html
- Indices: https://www.euronext.com/en/about/media/euronext-press-releases/euronext-announces-june-2025-quarterly-review-results-cacr ; https://live.euronext.com/sites/default/files/documentation/index-rules2/Euronext_PEA_PME_150_Index_Family_Rulebook.pdf
- ABBs: https://www.easybourse.com/international/news/1528489/un-actionnaire-cede-44-capital-exosens.html ; https://www.optionfinance.fr/info-financiere-en-continu/d/2026-10-23-un-actionnaire-dovhcloud-solde-3-du-capital-le-titre-devisse.html
- Clariane 2024: https://live.euronext.com/en/products/equities/company-news/2024-06-13-clariane-launches-share-capital-increase-preferential
- Atos: https://atos.net/fr/2025/communiques-de-presse/informations-financieres-communiques-de-presse_2025_04_24/atos-finalise-le-regroupement-de-ses-actions ; https://capital.com/fr-fr/market-updates/atos-stock-forecast-08-04-2026
- Orpea/Emeis: https://www.tradingsat.com/emeis-ex-orpea-FR001400NLM4/actualites/emeis-ex-orpea-la-dilution-massive-des-actionnaires-d-orpea-a-commence-1093483.html ; https://live.euronext.com/en/products/equities/company-news/2026-02-23-emeis-announces-its-early-exit-accelerated-safeguard-plan
- Casino: https://theedgemalaysia.com/node/825191
- DILA feed and docs: https://echanges.dila.gouv.fr/OPENDATA/AMF/ ; BALO: https://echanges.dila.gouv.fr/OPENDATA/BALO/ ; BODACC: https://echanges.dila.gouv.fr/OPENDATA/BODACC/ ; BDIF: https://bdif.amf-france.org
- 2026 filings in the DILA feed (uid): Clariane 135176_20261124; Lumibird 082461_20261127; Pizzorno 081807_20261012 and 082323_20261113; Voyageurs du Monde 008653_20260901; Eurobio 139983_20261026; Fnac Darty 133209_20261112.
