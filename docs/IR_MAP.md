# IR map · 2026-12-01

224 companies (the 224-name French universe). One reviewable file per company in `ir_maps/<ISIN>.yaml`: correct a map by writing under `manual:` (e.g. `manual: {website: example.com}`); the mapper never overwrites it. Rules-based first pass; LLM page classification for the gaps is the next step.

| | Companies |
|---|---|
| Website verified (names the company) | 191 (85%) |
| Investor-relations page found | 177 (79%) |
| Press releases **and** reports pages found (SPEC Phase 3 target: 90%) | 170 (76%) |
| Press releases page | 180 (80%) |
| Reports page | 172 (77%) |
| Presentations page | 81 (36%) |
| Calendar page | 144 (64%) |
| Webcasts page | 44 (20%) |
| Analyst coverage page | 47 (21%) |
| Shareholding page | 47 (21%) |
| Governance page | 140 (62%) |
| Email alerts page | 49 (22%) |
| RSS feed | 70 (31%) |
| Webcast/replay links seen | 128 (57%) |
| JavaScript-only site (needs a browser) | 3 (1%) |

## Webcast hosts seen
youtube.com (145), channel.royalcast.com (54), edge.media-server.com (49), player.vimeo.com (38), youtu.be (18), solocal.com (10), vimeo.com (9), inventivapharma.com (8), medincell.com (7), lectra.com (6), info.verimatrix.com (6), ab-science.com (5), event.summitcast.com (4), viavid.webcasts.com (4), cellectis.com (4)

## Needs a manual look (no verified website)
- LOGIC INSTRUMENT (FR0000044943): LLM proposed logic-instrument.com: not verified on the site (ir_website.v1)
- MAUREL ET PROM (FR0000051070): LLM proposed mauretprom.com: not verified on the site (ir_website.v1)
- HIGH CO (FR0000054231): LLM proposed high-co.fr: not verified on the site (ir_website.v1)
- TELEVISION FRANCAISE (T.F.1) (FR0000054900): LLM proposed groupe-tf1.fr, tf1.fr: not verified on the site (ir_website.v1)
- MARIE BRIZARD WINE & SPIRITS (FR0000060873): mariebrizard.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- CATERING INTL SERVICES (FR0000064446): no verified website: review by hand
- HERIGE (FR0000066540): LLM proposed herige.com, herige.fr: not verified on the site (ir_website.v1)
- EGIDE (FR0000072373): LLM proposed egide.com: not verified on the site (ir_website.v1)
- IT LINK SA (FR0000072597): link.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- IMERYS SA (FR0000120859): LLM proposed imerys.com: not verified on the site (ir_website.v1)
- COMPAGNIE LEBON (FR0000121295): LLM proposed compagnie-lebon.com: not verified on the site (ir_website.v1)
- KAUFMAN & BROAD SA (FR0004007813): LLM proposed kaufmanbroad.fr: not verified on the site (ir_website.v1)
- SWORD GROUP (FR0004180578): LLM proposed sword-group.com: not verified on the site (ir_website.v1)
- VALERIO TX (FR0010095596): valerio.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- NEXITY (FR0010112524): LLM proposed groupe.nexity.fr, nexity.fr: not verified on the site (ir_website.v1)
- CATANA GROUP (FR0010193052): catana.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- ETHERO (FR0010424697): no verified website: review by hand
- FOUNTAINE PAJOT SA (FR0010485268): LLM proposed fountaine-pajot.com: not verified on the site (ir_website.v1)
- VOLTALIA SA- REGR (FR0011995588): LLM proposed voltalia.com: not verified on the site (ir_website.v1)
- GROUPE PARTOUCHE SA-REGR (FR0012612646): LLM proposed groupe-partouche.com: not verified on the site (ir_website.v1)
- GROUPE GUILLIN (FR0012819381): LLM proposed groupe-guillin.com: not verified on the site (ir_website.v1)
- WE CONNECT (FR0013079092): no verified website: review by hand
- GENSIGHT BIOLOGICS SA (FR0013183985): LLM proposed gensight-biologics.com: not verified on the site (ir_website.v1)
- EUROBIO-SCIENTIFIC (FR0013240934): LLM proposed eurobioscientific.com: not verified on the site (ir_website.v1)
- ARAMIS GROUP SAS (FR0014003U94): LLM proposed aramis-group.com, aramisauto.com: not verified on the site (ir_website.v1)
- E-PANGO SAS (FR0014004339): pango.fr (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- DEEZER SA (FR001400AYG6): LLM proposed deezer.com: not verified on the site (ir_website.v1)
- ARVERNE GROUP SA (FR001400JWR8): no verified website: review by hand
- LATECOERE (FR001400JY13): LLM proposed latecoere.com: not verified on the site (ir_website.v1)
- L.D.C. SA (FR001400SF56): LLM proposed groupe-ldc.com: not verified on the site (ir_website.v1)
- COMPAGNIE DU CAMBODGE (FR001400SUB7): cambodge.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- ODYSSEE TECHNOLOGIES (FR001400U4P9): odyssee-group.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- N4 GROUP SACA (FR001401BD72): no verified website: review by hand

## Email-alert sign-up pages (for you to subscribe a dedicated mailbox; SPEC §3.6)
- VICAT: https://www.vicat.com/a-propos-de-nous/vision/lancer-une-alerte
- JACQUET METALS SA: https://www.jacquetmetals.com/index.php/recevoir-les-communiques/
- ICADE: https://www.icade.fr/groupe/alerte-fraude
- AKWEL: https://akwel-automotive.com/engagements/procedure-dalerte/
- DEKUPLE: https://investor.dekuple.com/#alert
- PEUGEOT INVEST: https://www.peugeot-invest.com/newsletter
- LACROIX GROUP: https://www.lacroix-group.com/alert-procedure/
- IPSOS: https://www.ipsos.com/en/our-alert-system
- FLEURY MICHON SA: https://www.fleurymichon.fr/dispositif-dalerte
- SAVENCIA SA: https://savencia.com/ligne_alerte_savencia/
- EURAZEO SE: https://www.eurazeo.com/fr/metiers/private-debt/asset-based-finance
- WENDEL: https://mailchi.mp/wendelgroup.com/9vlyr6e9jj
- SEB SA: https://www.groupeseb.com/fr/inscription-newsletter
- LAGARDERE SA: https://www.lagardere.com/alerte-e-mail/
- BELGRANO: https://belgranogroup.com/compagnie/newsletter/
- COHERIS SA: https://corporate.coheris.com/societe/portail-investisseurs/inscriptions-reglementees/
- VOYAGEURS DU MONDE: https://www.voyageursdumonde.fr/voyage-sur-mesure/newsletter
- NEURONES: https://www.neurones.net/fr/abonnement
- VALNEVA SE: https://www.youtube.com/channel/UCqg4kgG6Nk8BXaCfAowxR4Q
- NETGEM SA: https://www.actusnews.com/clients/abonnement/NETGEM?LANGUE=EN&bootstrap=1
- LINEDATA SERVICES: https://linedata.integrityline.app/
- GENFIT: https://ir.genfit.com/resources/email-alerts
- WALLIX GROUP: https://www.wallix.com/support-services/alerts/
- INNATE PHARMA SA: https://investors.innate-pharma.com/English/investors/resources/investor-email-alerts/default.aspx
- CLARIANE SE: https://www.clariane.com/espace-investisseurs/newsletter-actionnaires
- CELLECTIS: https://www.cellectis.com/en/investors/shareholders-meetings/#modal-subscribe
- STREAMWIDE: https://www.streamwide.com/en/newsletter/
- KALRAY SADIR: https://www.kalrayinc.com/subscription
- VENTE-UNIQUE.COM SA: https://www.actusnews.com/clients/abonnement/VENTEUNIQUECOM
- 74SOFTWARE SA: https://www.74software.com/publications/shareholder-area/subscribe-to-the-mailing-list
- AMOEBA SAS: https://amoeba-nature.com/investisseur/alerte-publication/
- CROSSJECT: https://crossject.com/fr/newsletter-2/
- OSE IMMUNO: https://www.ose-immuno.com/newsletters/
- POXEL SA: https://www.poxelpharma.com/en_us/investors/news-events/email-alerts
- MAAT PHARMA SACA: https://www.maatpharma.com/newsletter/
- SHOWROOMPRIVE: https://investors.showroomprivegroup.com/index.php#ancre-36
- NICOX SA: https://www.nicox.com/contact-us#alerts
- INVENTIVA SA: https://inventivapharma.com/investors/governance/#shareholder-newsletter
- TFF GROUP: http://phplist.phieconeo.fr/?p=subscribe&id=3
- THERMADOR GROUPE: https://www.thermador-groupe.fr/sinscrire-a-la-newsletter/
- ROCHE BOBOIS SA: https://www.finance-roche-bobois.com/fr/alerte-publication.html
- CLARANOVA SE: https://whistleblowersoftware.com/secure/claranova
- EXPLOSIFS PROD. CHI: https://www.epc-groupe.com/dispositif-d-alerte
- HAFFNER ENERGY SA: https://www.haffner-energy.com/newsletter-investors/
- EUROAPI SASU: https://www.euroapi.com/en/media/subscribe
- ICAPE HOLDING SA: https://www-2.icape-group.com/newsletter
- PLANISWARE SA: https://planisware.com/streamline
- SEMCO TECHNOLOGIES SAS: https://fr.surveymonkey.com/r/8CTNFR7?survey_format=CLASSIC&lang=en
- LE SLIP FRANCAIS SA: https://www.leslipfrancais.fr/pages/inscription-newsletter
