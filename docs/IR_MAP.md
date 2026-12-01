# IR map · 2026-12-01

224 companies (the 224-name French universe). One reviewable file per company in `ir_maps/<ISIN>.yaml`: correct a map by writing under `manual:` (e.g. `manual: {website: example.com}`); the mapper never overwrites it. Rules-based first pass; LLM page classification for the gaps is the next step.

| | Companies |
|---|---|
| Website verified (names the company) | 186 (83%) |
| Investor-relations page found | 169 (75%) |
| Press releases **and** reports pages found (SPEC Phase 3 target: 90%) | 148 (66%) |
| Press releases page | 168 (75%) |
| Reports page | 155 (69%) |
| Presentations page | 78 (35%) |
| Calendar page | 140 (62%) |
| Webcasts page | 42 (19%) |
| Analyst coverage page | 46 (21%) |
| Shareholding page | 43 (19%) |
| Governance page | 131 (58%) |
| Email alerts page | 48 (21%) |
| RSS feed | 69 (31%) |
| Webcast/replay links seen | 125 (56%) |
| JavaScript-only site (needs a browser) | 3 (1%) |

## Webcast hosts seen
youtube.com (142), channel.royalcast.com (54), edge.media-server.com (49), player.vimeo.com (38), youtu.be (18), solocal.com (10), vimeo.com (9), inventivapharma.com (8), medincell.com (7), lectra.com (6), info.verimatrix.com (6), ab-science.com (5), event.summitcast.com (4), viavid.webcasts.com (4), cellectis.com (4)

## Needs a manual look (no verified website)
- GROUPE CRIT (FR0000036675): crit.fr (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- LOGIC INSTRUMENT (FR0000044943): no verified website: review by hand
- MAUREL ET PROM (FR0000051070): maurelprom.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- HIGH CO (FR0000054231): high.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- TELEVISION FRANCAISE (T.F.1) (FR0000054900): tf1info.fr (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- MARIE BRIZARD WINE & SPIRITS (FR0000060873): mariebrizard.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- CATERING INTL SERVICES (FR0000064446): no verified website: review by hand
- HERIGE (FR0000066540): no verified website: review by hand
- EGIDE (FR0000072373): egide.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- IT LINK SA (FR0000072597): link.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- FLEURY MICHON SA (FR0000074759): no verified website: review by hand
- GROUPE LDLC (FR0000075442): ldlc.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- IMERYS SA (FR0000120859): no verified website: review by hand
- COMPAGNIE LEBON (FR0000121295): no verified website: review by hand
- KAUFMAN & BROAD SA (FR0004007813): no verified website: review by hand
- SWORD GROUP (FR0004180578): no verified website: review by hand
- VALERIO TX (FR0010095596): valerio.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- NEXITY (FR0010112524): no verified website: review by hand
- CATANA GROUP (FR0010193052): catana.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- ETHERO (FR0010424697): no verified website: review by hand
- FOUNTAINE PAJOT SA (FR0010485268): fountaine-pajot.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- MEDIAN TECHNOLOGIES (FR0011049824): median.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- FIGEAC-AERO (FR0011665280): figeacaero.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- VOLTALIA SA- REGR (FR0011995588): no verified website: review by hand
- GROUPE PARTOUCHE SA-REGR (FR0012612646): partouche.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- GROUPE GUILLIN (FR0012819381): no verified website: review by hand
- WE CONNECT (FR0013079092): no verified website: review by hand
- GENSIGHT BIOLOGICS SA (FR0013183985): no verified website: review by hand
- EUROBIO-SCIENTIFIC (FR0013240934): no verified website: review by hand
- ARAMIS GROUP SAS (FR0014003U94): aramis.fr (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- E-PANGO SAS (FR0014004339): pango.fr (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- DEEZER SA (FR001400AYG6): deezer.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- ARVERNE GROUP SA (FR001400JWR8): no verified website: review by hand
- LATECOERE (FR001400JY13): latecoere.com (weak evidence: name not in domain, or a guess) has no investor-relations page: probably not the corporate site; review by hand
- L.D.C. SA (FR001400SF56): no verified website: review by hand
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
