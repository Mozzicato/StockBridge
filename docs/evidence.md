# StockBridge evidence brief

Published research and reporting that supports, or challenges, StockBridge's assumptions. Compiled 29 Nov 2026 from web sources. Verify figures against the full papers before quoting them on stage.

## 1. The problem is real and national

| Claim | Evidence | Source |
|---|---|---|
| Essential medicines are often unavailable | NBS 2023 National Health Facility Survey (3,330 facilities): availability of essential drugs, measured as the share that are **available and not expired**, was about **35%** (PHCs 34.3%, secondary facilities 50.6%; states range from 13.7% in Kebbi to 53.6% in Delta) | [Guardian](https://guardian.ng/news/only-35-of-sampled-nigerian-health-facilities-have-essential-drugs-nbs/), [TheCable](https://www.thecable.ng/nbs-only-34-essential-drugs-available-in-nigerias-primary-health-facilities/) |
| Hospitals feel it most | Pharmacists in the FCT: **69.5%** often experience stockouts of vital medicines; **85.2%** of those work in hospitals | [Challenges of Medicine Supply in Nigeria](https://www.researchgate.net/publication/372420425_Challenges_of_Medicine_Supply_in_Nigeria) |
| Patients are sent out to buy | Recurring reports of patients told to buy prescribed drugs outside (ATBUTH, Alimosho General Hospital, Ondo/Osun/Ekiti) | [Daily Trust](https://dailytrust.com/27-years-after-drug-shortages-out-of-pocket-payments-dog-health-scheme/), [Premium Times](https://www.premiumtimesng.com/health/health-news/849764-patients-stranded-across-nigeria-as-health-workers-strike-enters-third-month.html), [Eagle Online](https://theeagleonline.com.ng/patients-lament-shortage-of-staff-drugs-in-ondo-osun-ekiti-hospitals/) |
| Root causes inside hospitals | Southern Nigeria public hospital: underfunding, **poor inventory management**, delayed revolving-fund supply, **no electronic systems** | [PSN Nigerian Journal of Pharmacy 2023](https://psnnjp.org/index.php/home/article/view/423) |
| Supply chains have stockout and expiry loops | System-dynamics study of Nigeria's revolving-fund supply chain: low fill rates feed further stockouts and expiries; inaccurate inventory records and shipment delays contribute | [LJMU modelling paper](https://researchonline.ljmu.ac.uk/id/eprint/26497/3/A%20dynamic%20modelling%20approach%20to%20reduce%20revolving%20fund%20medicine%20stockouts%20in%20Nigeria.pdf), [multiple case study](https://researchonline.ljmu.ac.uk/id/eprint/18863/1/10-1108_JHLSCM-05-2022-0053.pdf) |

## 2. The oxytocin story is well grounded

| Claim | Evidence | Source |
|---|---|---|
| Maternal stakes | Nigeria had about **75,000 maternal deaths in 2023, ~28.7% of the global total** (UN estimates); maternal mortality ratio 993 per 100,000 | [Dawn (UN report)](https://www.dawn.com/news/1902684), [Gates Foundation](https://www.gatesfoundation.org/?p=76847) |
| Oxytocin quality is a crisis | National audit: **74.2% of oxytocin injection samples failed** assay standards (misoprostol 33.7%) | [Quality audits](https://www.researchgate.net/publication/322815755_Quality_medicines_in_maternal_health_Results_of_oxytocin_misoprostol_magnesium_sulfate_and_calcium_gluconate_quality_audits), [Ammerdorffer 2022](https://obgyn.onlinelibrary.wiley.com/doi/10.1002/ijgo.14197) |
| Cold chain is a cause | Oxytocin needs 2–8 °C; up to **40% of PHCs lack electricity** | [PMC 2025 modelling](https://pmc.ncbi.nlm.nih.gov/articles/PMC11973754/) |
| Cost | Quality-assured uterotonics in facility births could save ~**US$197M/year** (15%) | [PMC 2025 modelling](https://pmc.ncbi.nlm.nih.gov/articles/PMC11973754/) |

Do **not** say "PPH is Nigeria's leading cause of maternal death". No Nigeria-specific breakdown was found. Say instead: "haemorrhage is among the leading causes of maternal death globally".

**Implication for StockBridge:** the cold-chain hard check is not a nice-to-have. Moving oxytocin from a facility without verified cold storage could move a degraded drug. Keep the check, the temperature-log confirmation at dispatch, and the "no verified cold storage" rejection.

## 3. Redistribution works, but nobody has tooled it well

| Finding | Source |
|---|---|
| KwaZulu-Natal, South Africa: **68%** of inter-facility redistribution transactions were driven by overstock, short-dated or expired stock | [BMC Health Serv Res 2023](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10583440/) |
| Uganda (Mbale) has national redistribution guidelines, but only **about one third** of facilities complied. Staff said redistribution reduced expiries and stockouts. | [PMC 2023](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9976424/) |
| Ethiopia: expired products were **~98% of wastage value**; staff cite the **absence of transfer mechanisms between facilities** as a cause | [PubMed](https://pubmed.ncbi.nlm.nih.gov/42051380/) |
| Zambia: eLMIS expiry tracking credited with easier redistribution and reduced expiries (project reporting). GHSC-PSM built an analytics tool that flags stock-transfer opportunities for provincial offices | [JSI eSCMIS](https://publications.jsi.com/JSIInternet/Inc/Common/_download_pub.cfm?id=24924&lid=3), [GHSC-PSM Zambia analytics](https://www.ghsupplychain.org/sites/default/files/2020-11/Zambia_Advanced_Analytics_Tool_GHSCS2020_PPT.pdf) |

**Gap that StockBridge fills:** no rigorous before/after evaluation of a redistribution tool was found. Existing tools are public-sector and eLMIS-dependent (they need digital data that most Nigerian facilities don't have), and none covers **public–private** sharing or a **low-friction capture** layer. Our 90-day counterfactual simulation is a contribution in itself. Cite Zambia as prior art; it strengthens the pitch.

## 4. Paper records and connectivity justify the capture design

| Finding | Source |
|---|---|
| About **20,000 Nigerian primary health facilities still rely on paper stock records**; digital visibility largely ends at the LGA | [VillageReach 2026](https://www.villagereach.org/2026/08/21/bringing-nigerias-vaccine-last-mile-into-view/) |
| Bin cards present in only **68.1%** of facilities (six-state readiness study) | [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC13660913) |
| OpenLMIS in Nigeria: power and internet limits cause **parallel paper and electronic records** | [PMC qualitative evaluation](https://pmc.ncbi.nlm.nih.gov/articles/PMC13577329/) |
| Facilities reporting late in eLMIS had more stockouts (**25% vs 16.7%**) | [IJRISS 2026](https://repository.gyaanarth.com/pdfs/ijriss/vol10-iss1-pg6829-6838-202602_pdf.pdf) |
| Outdated stock records named as an inventory challenge (Jos) | [Jos supply chain study](https://www.researchgate.net/publication/354465572_Supply_chain_of_some_medicines_in_health_facilities_in_Jos_Nigeria_post_Federal_Ministry_of_Health_mapping_survey) |

These support three features: bin-card photo capture, offline-first operation, and the data-confidence score (stale data is a known, measurable risk).

## 5. Waste and disposal (the SDG 12.4 angle)

| Finding | Source |
|---|---|
| Lagos community pharmacies: only **23.4%** fully complied with national guidelines on disposing of expired drugs | [ResearchGate](https://www.researchgate.net/publication/365353300_Pharmaceutical_waste_management_in_community_pharmacies_in_Lagos_State_Nigeria) |
| Ibadan: some hospital pharmacists flush expired solid medicines; many practitioners use household waste | [BMC Health Serv Res 2025](https://link.springer.com/article/10.1186/s12913-025-13492-0) |
| Nigeria generated about **116 tonnes** of HIV and malaria pharmaceutical waste in 2018 alone (Global Fund estimate) | [GHSC-PSM](https://www.ghsupplychain.org/news/when-going-smoke-good-thing) |

## 6. Regulation and the buyer

- No explicit Nigerian rule governing **hospital-to-hospital transfers** was found. The FMoH National Drug Distribution Guidelines require public facilities and wholesalers to be **PCN-registered and licensed** ([guidelines](https://medbox.org/index.php/dl/5e148832db60a2044c2d36ca)). NAFDAC's Controlled Medicines Regulations 2019 tightly govern movement and returns of controlled medicines ([NAFDAC](https://www.nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/R_and_R_Guidelines/GENERAL/Controlled-Medicines-Regulations-2019.pdf)).
  - Product changes: facility verification = valid PCN premises registration; **exclude controlled medicines** from redistribution.
- **Likely buyer:** in 2024 Lagos announced a **Lagos State Essential Medicines Agency**, framed around improving the movement of drugs through facilities "so that we will never have a situation of stock out" ([Nairametrics](https://nairametrics.com/2024/05/24/lagos-state-to-establish-essential-medicines-agency-for-efficient-management-distribution-of-medicines/), [BusinessDay](https://businessday.ng/health/article/lagos-to-establish-essential-medicines-agency-for-easy-access-to-drugs/)), following a federal mandate for state drug-management agencies. Whether it has been set up is unconfirmed.

## 7. Evidence that challenges our demo

- **Magnesium sulphate in Lagos:** a study of 50 Lagos public facilities found **13 of 16 pre-eclampsia/eclampsia commodities highly available** ([JHLSCM](https://doi.org/10.1108/JHLSCM-05-2022-0055)). Our original "network-wide MgSO₄ shortage in Lagos" scenario contradicted this. **Fixed:** the escalation scenario now uses **malaria rapid diagnostic tests**, which were stocked out in **more than 50% of facilities in 5 states** ([Jos study](https://www.researchgate.net/publication/354465572_Supply_chain_of_some_medicines_in_health_facilities_in_Jos_Nigeria_post_Federal_Ministry_of_Health_mapping_survey)). MgSO₄ is now normally stocked.
- **Also implemented from this brief:** PCN premises-licence check on donors (a lapsed licence is rejected), and NAFDAC-controlled medicines (pethidine in the demo) are never matched or transferred.
- **The forecast backtest** found a plain 28-day mean as good as recency weighting (already disclosed in the notebook).

## 8. What online research could not close

- **Pharmacists sourcing stock via WhatsApp groups:** no study documents it. It is plausible and widely anecdotal, but present it as "what pharmacists tell us", not as a research finding.
- **Who can authorise an inter-facility transfer** in a Nigerian public hospital.
- **Hospital-level expiry rates** in naira or as a share of stock.

These need two or three short conversations. Interview script (10 minutes):
1. When you are about to run out of something critical, what do you do first? Who do you call or message?
2. Have you ever got stock from, or given stock to, another hospital? How was it approved and documented?
3. How often does stock expire on your shelves? What happens to it?
4. Do you keep a bin card for every item? How up to date is it on a typical day?
5. Would you share availability with nearby facilities if exact quantities stayed private? What would stop you?
