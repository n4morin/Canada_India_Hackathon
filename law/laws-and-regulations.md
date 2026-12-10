# Laws, Regulations & Responsible AI — Reference

> Pitch and design reference, not legal advice. Status checked as of **December 10, 2026**. ⚠️ = new, changing, or confirmed only from secondary sources.

## TL;DR

- **Medical device:** Under Health Canada's 2019 SaMD guidance, both an in-hospital heart-attack early-warning model and an insulin dosing recommender fail the "non-device clinical decision support" exclusion. Both would likely be **Class III** if ever sold. Automated prescribing is not legally allowed: in Ontario only authorized clinicians can prescribe or order insulin.
- **No licence needed for the hackathon.** Health Canada only regulates software that is sold.
- **Binding this week:** the **Health Data Nexus Data Use Agreement (DUA)** and **guideline copyright**.
  - The DUA forbids taking individual-level data or derivations out of the workspace, except aggregates covering ≥10 people unless T-CAIREM expressly permits otherwise. **Get written permission to export the model artifact.** Never send Health Data Nexus data to the Cohere API.
  - Diabetes Canada guidelines are "all rights reserved"; indexing them requires written consent. Elsevier reserves text-and-data-mining and AI rights on the Canadian Journal of Cardiology (CCS guidelines). Index your own paraphrased summaries with short quotes and links, or get permission.

---

## 1. Summary: what applies and why

Canada regulates clinical software through the **Food and Drugs Act** and the **Medical Devices Regulations**. Health Canada's **SaMD guidance** decides whether software is a device, and its risk table decides the class. ML software adds the **Pre-market Guidance for ML-Enabled Medical Devices (Feb 2025)**: GMLP, SGBA Plus, transparency, Predetermined Change Control Plans (PCCPs) and post-market monitoring.

Hospital data in Ontario is governed by **PHIPA**, enforced by the IPC, which has issued AI guidance: AI scribes (Jan 2026) and joint principles with the Ontario Human Rights Commission (Jan 2026). Hospitals also fall under **Bill 194 / EDSTA**; its AI duties are enacted but waiting on a regulation. Canada has **no federal AI statute**: AIDA died, and Bill C-36 (June 2026) is a privacy bill, not an AI act. **CPSO and CMPA** keep the physician accountable for AI-supported decisions.

For India: the **DPDP Act/Rules**, the **ICMR AI ethics guidelines** and CDSCO's **July 2026 medical device software guidance**. Internationally: **FDA CDS criteria**, the **EU AI Act** and **WHO** guidance.

---

## 2. Canada

| Name | What it says | Relevance (T1 insulin / T2 MI) | URL |
|---|---|---|---|
| **Food and Drugs Act + Medical Devices Regulations (SOR/98-282)** | Defines "device". Classes I (lowest) to IV (highest). Class II–IV need a Medical Device Licence. | Both: legal basis for any future licence. | https://laws-lois.justice.gc.ca/eng/acts/F-27/ · https://laws-lois.justice.gc.ca/eng/regulations/SOR-98-282/ |
| **SaMD: Definition and Classification (Health Canada, 2019)** | Software is a device if it has a medical purpose, including "prognostic and predictive information". CDS is excluded only if it meets **all four** criteria (see §5). Only software that is sold is regulated. | Both: decides device status and class. | https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance-document.html |
| **SaMD: Classification Examples (2022)** | A "diabetic emergency" treatment recommender is **Class III**. A label-based dose calculator whose manual inputs the user can independently check is **not a device**. | T1: closest analogues. T2: "alerts if immediate intervention needed → Class III". | https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance/examples.html |
| **Pre-market Guidance for ML-Enabled Medical Devices (Feb 2025)** | GMLP, risk management (ISO 14971), representative and independent train/tune/test data, SGBA Plus, performance testing, transparency/labelling, optional PCCP, post-market monitoring. | Both: deployment checklist. | https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/pre-market-guidance-machine-learning-enabled-medical-devices.html |
| **GMLP: 10 guiding principles (Health Canada/FDA/MHRA, 2021)** | Multidisciplinary expertise, secure software, representative data, independent train/test sets, reference standards, fit for intended use, human-AI team performance, clinically relevant testing, clear user information, monitoring and retraining risk management. | Both: map each to a repo artifact. | https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/good-machine-learning-practice-medical-device-development.html |
| **Transparency for MLMD: guiding principles (2024)** | Tell users who it's for, how it works, how it performs (incl. subgroups), its limitations, and when to seek human review. | Both: model card + UI "why" panel. | https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/transparency-machine-learning-guiding-principles.html |
| **PCCP for MLMD: guiding principles (2023)** | Pre-specify planned model changes, how they're validated, and how impact is assessed. | Both: retraining plan. | https://www.fda.gov/medical-devices/software-medical-device-samd/predetermined-change-control-plans-machine-learning-enabled-medical-devices-guiding-principles |
| **PHIPA (Ontario, 2004)** | Health information custodians may not collect or use more PHI than reasonably necessary (s.30). Research use needs a research plan and REB approval (s.44). IPC can impose penalties. | Both: data minimization is a legal duty. | https://www.ontario.ca/laws/statute/04p03 |
| **IPC: AI Scribes Key Considerations + Checklist (Jan 2026)** | PIA, lawful training data, accuracy, bias mitigation, vendor contracts, human review of outputs, monitoring. | Both: Stage 2 note extraction is scribe-adjacent. | https://www.ipc.on.ca/en/media/6177/download |
| **IPC–OHRC Principles for Responsible Use of AI (Jan 2026)** | Valid and reliable; safe; privacy-protective; human-rights-affirming; transparent; accountable. A named person must be able to pause or shut it down. | Both: ethics frame for the pitch. | https://www.ohrc.on.ca/sites/default/files/OHRC-IPC%20joint%20principles%20for%20responsible%20use%20of%20AI.pdf |
| **Bill 194 / EDSTA (2024)** ⚠️ | In force Jan 2025. Ontario can require hospitals to disclose AI use, keep an accountability framework, manage risk and ensure human oversight. AI regulation not yet prescribed. | Both: future hospital-buyer duty. | https://www.canlii.org/en/on/laws/stat/so-2024-c-24-sch-1/latest/so-2024-c-24-sch-1.html |
| **PIPEDA** | Federal private-sector privacy law; applies to a commercial vendor. | Commercialization, not the demo. | https://laws-lois.justice.gc.ca/eng/acts/P-8.6/ |
| **Federal AI law status** ⚠️ | AIDA died Jan 2025. Bill C-36 (June 2026) is a privacy bill with automated-decision transparency; not in force. No federal AI act. | Pitch line: "We design to the MLMD guidance and IPC principles." | https://www.parl.ca/legisinfo/ |
| **CPSO: Using AI in Clinical Practice (Aug 2025)** | Physician remains ultimately accountable; must review AI output, check for bias, inform patients, protect PHI. | Both: human-in-the-loop is a professional requirement. | https://www.cpso.on.ca/Physicians/Policies-Guidance/Advice-to-the-Profession/Using-Artificial-Intelligence-in-Clinical-Practice |
| **CMPA: Considerations for adopting AI** | Cautious adoption; assess liability, privacy, bias, consent. AI liability not settled in courts. | Both. | https://www.cmpa-acpm.ca/en/education-events/good-practices/the-healthcare-system/considerations-for-adopting-and-implementing-artificial-intelligence-ai-in-healthcare |
| **Regulated Health Professions Act, 1991 (Ontario)** | Prescribing is a controlled act reserved to authorized professionals. | T1: tool may *draft* an order; a clinician signs it. | https://www.ontario.ca/laws/statute/91r18 |
| **Pan-Canadian AI for Health Guiding Principles (Jan 2025)** | Person-centricity; EDI; privacy and security; safety and oversight; accountability; transparency; AI literacy; robust data practices; Indigenous-led governance. | Both: national values frame. | https://www.canada.ca/en/health-canada/corporate/transparency/health-agreements/pan-canadian-ai-guiding-principles.html |
| **SGBA Plus** | Analyze sex, gender and other identity factors. MLMD guidance asks for it in data and performance. | Both: report sex-stratified metrics, especially for MI. | https://www.canada.ca/en/health-canada/corporate/transparency/corporate-management-reporting/heath-portfolio-sex-gender-based-analysis-policy.html |
| **TCPS 2 (2022)** | Secondary use of identifiable data needs REB review; anonymous data may be exempt. | Both. | https://ethics.gc.ca/eng/policy-politique_tcps2-eptc2_2022.html |
| **OCAP®** | First Nations ownership, control, access and possession of their data. | Don't infer or use Indigenous identity without community-governed approval. | https://fnigc.ca/ocap-training/ |

---

## 3. India

| Name | What it says | Relevance | URL |
|---|---|---|---|
| **DPDP Act 2023 + DPDP Rules 2025** ⚠️ phased | Rules notified 13 Nov 2025. Consent Manager rules 13 Nov 2026; core duties (notice, security, breach reporting, rights, transfers) 13 May 2027. "Legitimate uses" include medical emergencies; research exemption when data isn't used for decisions about the individual. | An Indian pilot needs consent notice, safeguards and breach process by May 2027. | https://www.meity.gov.in/data-protection-framework |
| **ICMR Ethical Guidelines for AI in Biomedical Research & Healthcare (2023)** | Ten principles incl. autonomy, safety, trustworthiness, privacy, accountability, data quality, equity, non-discrimination, validity. Ethics-committee review; tell patients when AI is used. | Indian ethics frame. | https://www.icmr.gov.in/ethical-guidelines-for-application-of-artificial-intelligence-in-biomedical-research-and-healthcare |
| **CDSCO Medical Devices Rules 2017 + Medical Device Software Guidance (Jul 2026)** ⚠️ | Software regulated under classes A–D; classification, licensing, QMS, cybersecurity, Algorithm Change Protocol for AI/ML, post-market duties. | Likely class C/D for critical inpatient use (our inference). | https://cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/Guidance-document-on-Medical-Device-Software-under-MDR-2017.pdf |
| **ABDM Health Data Management Policy** | Purpose- and time-bound consent, privacy by design, data minimization. | If ingesting ABDM-linked records. | https://abdm.gov.in/publications/policies_regulations/health_data_management_policy |
| **NITI Aayog "Responsible AI for All" (2021)** | Safety, equality, inclusivity, privacy, transparency, accountability, positive human values. | National AI values. | https://www.niti.gov.in/sites/default/files/2021-02/Responsible-AI-22022021.pdf |

---

## 4. International

| Name | Key point | Relevance | URL |
|---|---|---|---|
| **FDA CDS Software guidance (revised Jan 2026)** | Non-device CDS must meet all 4 criteria. Time-critical use and level of automation weigh against criterion 4. | Both likely fail criterion 4 → devices. | https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software |
| **EU AI Act (Reg. 2024/1689)** ⚠️ | AI that is a notified-body medical device is high-risk: risk management, data governance, logging, transparency, human oversight. Omnibus moved this to 2 Aug 2028. | EU expansion path. | https://eur-lex.europa.eu/eli/reg/2024/1689/oj |
| **WHO: Ethics & Governance of AI for Health (2021)** | Autonomy; well-being and safety; transparency; accountability; equity; sustainability. | Both. | https://www.who.int/publications/i/item/9789240029200 |
| **WHO: Guidance on Large Multimodal Models (2024)** | Hallucination, automation bias, data protection; test, disclose, keep humans in control. | Stage 2 Cohere agent. | https://www.who.int/publications/i/item/9789240084759 |

---

## 5. Is our tool a medical device?

Step A (medical purpose): both pass. Step B (CDS exclusion, all four criteria needed):

| Criterion | Track 1: insulin recommender | Track 2: MI early warning |
|---|---|---|
| 1. No analysis of images/signals from IVD or monitoring devices | ⚠️ Borderline (glucose/lab values from IVDs) | ⚠️ Borderline (troponin from IVD; ECG waveforms fail outright) |
| 2. Displays or analyzes medical information | ✅ | ✅ |
| 3. Only informs (no immediate action) | ❌ Dose drives immediate action | ❌ Early-sign triage drives management |
| 4. Clinician can independently review the basis | ❌ ML dose can't be re-derived by hand | ❌ 50+ feature risk score can't be re-derived |
| **Device?** | **Yes** | **Yes** |
| **Likely class** | **Class III** (critical condition; matches "diabetic emergency" example) | **Class III** (critical + drive); Class II only if narrowly "inform", non-urgent |

**Track 1, prescribing vs recommending:**
- Auto-ordering = "treat", Class III, and conflicts with the RHPA controlled act of prescribing. Not deployable in Ontario.
- Recommending with clinician sign-off = still Class III, but accountability stays with the prescriber.
- Only non-device path: a transparent, guideline-only calculator with inputs and arithmetic shown. The ML value-add is what makes it a device.

---

## 6. Design features we build because of these rules

- [ ] **Clinician approves every insulin recommendation** (draft order: approve/modify/reject). RHPA, CPSO, CMPA, IPC–OHRC, EU AI Act.
- [ ] **Alert, don't act (Track 2):** risk + suggested work-up, no automatic orders. Health Canada "drive" vs "treat", FDA criterion 4.
- [ ] **Show per-patient risk drivers** (SHAP top-k) + cited guideline passages. Transparency for MLMD, ICMR trustworthiness.
- [ ] **Model card:** intended use/users, exclusions (pediatrics, pregnancy, DKA/ICU if not in training data), data provenance, performance, limitations. MLMD labelling, GMLP #9.
- [ ] **Audit log per call:** model version, schema version, inputs (synthetic only), output, retrieved guideline IDs, LLM prompt/response, clinician decision, timestamp. MLMD post-market, PCCP, EU AI Act, EDSTA.
- [ ] **Flag missing/imputed features**; abstain ("insufficient data") below a threshold. GMLP data quality, WHO LMM guidance.
- [ ] **Clinician confirms LLM-extracted covariates** before the model runs. IPC AI-scribe guidance, CPSO.
- [ ] **Sex-stratified performance** (AUROC, calibration, sensitivity at alert threshold; hypoglycemia rate for T1). SGBA Plus, OHRC, ICMR.
- [ ] **Independent held-out test set; report calibration**, not just AUROC. GMLP #4, #8.
- [ ] **No PHI leaves HDN.** Only model + schema, with written T-CAIREM permission. Cohere sees synthetic notes only. HDN DUA, PhysioNet rule, PHIPA s.30.
- [ ] **Privacy-safe export:** XGBoost `min_child_weight` so every leaf reflects ≥10 patients; no training rows or per-patient SHAP in the artifact. HDN DUA.
- [ ] **Data minimization:** schema has only needed variables; no identifiers or free text. PHIPA s.30, DPDP, ABDM.
- [ ] **Kill switch + named owner.** IPC–OHRC, EDSTA.
- [ ] **"AI-generated" banner + patient-notice text.** CPSO, IPC–OHRC, ICMR.
- [ ] **PCCP stub:** retraining triggers, validation protocol, rollback. Health Canada MLMD, CDSCO.
- [ ] **Guideline RAG compliance:** link-out citations, short quotes, licence register per source. Diabetes Canada terms, Elsevier/CCS terms, Copyright Act fair dealing.

---

## 7. Pitch-slide talking points

1. **"We know what we are: a Class III medical device in waiting."** Built to Health Canada's Feb 2025 ML-device guidance from day one: GMLP, model card, PCCP, logging.
2. **"AI recommends; clinicians decide."** Every dose is a draft order a prescriber signs. We show the *why*: risk drivers + guideline citations.
3. **"Privacy by architecture."** Patient data never left Health Data Nexus; the LLM only saw synthetic notes. PHIPA, IPC Jan 2026 guidance, India's DPDP Act.
4. **"Fair for every patient."** Performance reported separately for women and men (SGBA Plus). Evidence on sex differences in MI symptoms is mixed (AHA 2016 vs High-STEACS 2019), so we measure rather than assume.
5. **"Built for Canada and India."** One governance design maps to Health Canada + CDSCO, PHIPA + DPDP, and Canadian + ICMR ethics frameworks.

---

## 8. Data and licensing: what the team must do this week

**Health Data Nexus (T-CAIREM):**
- DUA: no sharing of access, no removal of individual-level data, no derivations stored outside HDN except graphics/aggregates covering ≥10 participants unless expressly permitted. Research use only.
- **A trained model is arguably a derivation. Get written permission from T-CAIREM/organizers before exporting it.**
- PhysioNet (2023): its credentialed DUA prohibits sending data through third-party APIs (OpenAI, ChatGPT, etc.). Keep Cohere on synthetic notes.
- HDN hosts **GEMINI-Vital Heart Attack** (v1.0.0), a fully synthetic dataset of 15,000 encounters for early MI identification. Useful for Track 2 testing.

**Clinical guidelines in RAG:**
- **Diabetes Canada CPG:** personal, non-commercial licence; indexing or merging with other data requires written consent. Ask guidelines@diabetes.ca, or index your own summaries with short quotes and deep links.
- **CCS guidelines (CJC/Elsevier):** open access to read; reproduction via Elsevier. Some items are CC BY-NC-ND 4.0. Elsevier reserves text-and-data-mining and AI rights. Check each article's licence.
- **Fair dealing** (Copyright Act s.29) may cover short excerpts in a non-commercial demo, not bulk indexing.

---

## 9. Caveats

- Class III is a reasoned estimate, not a Health Canada ruling. Intended-use wording ("inform" vs "drive") can change the class.
- ⚠️ EDSTA AI duties await regulation. Bill C-36 is not law. EU Omnibus dates and CDSCO's final guidance were confirmed mainly via law-firm/industry summaries.
- DPDP 13 May 2027 date reflects the Rules as notified; watch for amendments.
- Not verified: a current CMA AI policy statement; licence terms on 2025 Diabetes Canada guideline updates.

---

## 10. Sources

- Health Canada guidance index: https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents.html
- SaMD classification examples (PDF): https://www.canada.ca/content/dam/hc-sc/documents/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance/examples/examples.pdf
- IPC AI scribes news release: https://www.ipc.on.ca/en/media-centre/news-releases/ipc-releases-new-guidance-ai-scribes-help-protect-patient-privacy
- IPC AI scribe checklist: https://www.ipc.on.ca/en/resources/ai-scribes-checklist-key-considerations-health-sector
- IPC AI privacy considerations for hospitals: https://ipc.on.ca/en/media/5916/download
- Bill 194 as passed: https://www.ola.org/sites/default/files/node-files/bill/document/pdf/2024/2024-11/b194ra_e.pdf
- Fasken on Bill 194: https://www.fasken.com/en/knowledge/2024/12/ontarios-cyber-security-legislation-for-health-institutions-receives-royal-assent
- Gowling WLG on Bill C-36: https://gowlingwlg.com/en-de/insights-resources/articles/2026/ottawa-tables-long-awaited-federal-privacy-reform-legislation
- CPSO AI advice: https://www.cpso.on.ca/Physicians/Policies-Guidance/Advice-to-the-Profession/Using-Artificial-Intelligence-in-Clinical-Practice
- CMPA AI considerations: https://www.cmpa-acpm.ca/en/education-events/good-practices/the-healthcare-system/considerations-for-adopting-and-implementing-artificial-intelligence-ai-in-healthcare
- Covington on FDA CDS 2026 revision: https://www.cov.com/news-and-insights/insights/2026/01/5-key-takeaways-from-fdas-revised-clinical-decision-support-cds-software-guidance
- QLE on EU AI Act Omnibus: https://www.qle.be/the-qle-regulatory-brief/ai-acts-digital-omnibus-is-now-law-ai-medical-devices-get-until-2-august-2028-but-notified-bodies-face-a-28-january-2028-deadline
- Digital Health News on CDSCO software guidance: https://www.digitalhealthnews.com/cdsco-unveils-final-medical-device-software-guidance-bringing-greater-regulatory-clarity-for-digital-health-innovators
- PIB on DPDP Rules 2025: https://pib.gov.in/PressReleasePage.aspx?PRID=2190655
- Health Data Nexus governance: https://healthdatanexus.ai/about/governance/ · Start: https://healthdatanexus.ai/about/start/
- Health Data Nexus sample DUA: https://healthdatanexus.ai/content/sleeplab/view-dua/1.0/
- PhysioNet guidance on LLM use: https://www.physionet.org/news/2023/
- Diabetes Canada terms of use: https://guidelines.diabetes.ca/terms-of-use
- CCS guideline policies: https://ccs.ca/app/uploads/2021/07/Gui-development-Proc_policies.pdf
- CJC open-access options: https://www.sciencedirect.com/journal/canadian-journal-of-cardiology/publish/open-access-options
- Elsevier generative AI FAQ: https://www.elsevier.support/dataasaservice/news/faqs-on-the-commercial-use-of-elsevier-content-with-generative-ai
- Copyright Act: https://laws-lois.justice.gc.ca/eng/acts/C-42/
- CDSCO medical devices: https://cdsco.gov.in/opencms/opencms/en/Medical-Device-Diagnostics/
