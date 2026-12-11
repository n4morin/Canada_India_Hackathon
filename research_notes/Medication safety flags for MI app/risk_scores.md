# Validated ischemic- and bleeding-risk scores for ED suspected NSTEMI (inputs to medication safety review)

Research date: 2026-12-11. Many primary guideline pages (PMC, ahajournals, jacc.org, the hendrickhealth.org guideline PDF) returned 403 or a bot check when fetched, so several class/level details come from secondary summaries and are labelled that way. Where a primary paper is linked by DOI but was **not opened in this session**, it is marked "(DOI, not fetched)". The variable lists for those scores are the standard published sets. Verify them against the primary paper before coding them.

**Important correction to the brief.** The synthetic note (`backend/examples/mr_shah_note.md`) contains several values the brief lists as "unknown":
- BP 148/92 mmHg
- Hemoglobin 118 g/L (11.8 g/dL)
- WBC 10.8 ×10⁹/L
- Platelets 264 ×10⁹/L
- Weight 94 kg
- Creatinine 186 µmol/L, eGFR 34
- Peripheral arterial disease (PAD) in the past history
- Home ASA 81 mg
- No oral anticoagulant (OAC), no NSAID, no steroid on the medication list
- Bibasilar crackles plus pulmonary vascular congestion on chest X-ray (suggests Killip II)
- ECG: "T-wave inversions and pathological Q waves. No ST-segment elevation." ST depression is not mentioned either way.

The analysis below uses the note's values.

---

## Q1. What each score needs, what it outputs, who it was validated in, and whether it is free to use

### Takeaway
For an ED NSTEMI patient, GRACE (in-hospital/6-month mortality; now GRACE 3.0) is the guideline-preferred ischemic/prognostic score. ARC-HBR is the guideline-referenced bleeding-risk framework. PRECISE-DAPT and CRUSADE are older or narrower bleeding tools. TIMI UA/NSTEMI is simple but has the weakest discrimination. None of these scores estimates the probability of MI. Each predicts a different outcome (death, ischemic events or bleeding).

### Cited Findings

**GRACE (1.0 / 2.0)**
- It has eight variables: age, heart rate, systolic BP, creatinine, cardiac arrest at admission, ST deviation, abnormal cardiac enzymes and Killip class. It is described as "the most robust in evaluating the risk of adverse outcomes in patients with ACS" — [EuroIntervention review](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)
- In-hospital mortality bands are ≤108 = low (<1%), 109–140 = intermediate (1–3%) and >140 = high (>3%) — [EuroIntervention review](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)
- The 2023 ESC guideline says that among prognostic models, GRACE "offers the best discriminative performance" — [search summary of ESC 2023 text, uniklinik-ulm copy](https://www.uniklinik-ulm.de/fileadmin/default/09_Sonstige/Klinische-Chemie/Downloads/ESC_Guideline_ACS_2023.pdf)
- Primary sources:
  - Granger et al., Arch Intern Med 2003 (in-hospital model) — [DOI, not fetched](https://doi.org/10.1001/archinte.163.19.2345)
  - Fox et al., BMJ Open 2014 (GRACE 2.0, non-linear, 6-month/1-/3-year horizons) — [DOI, not fetched](https://doi.org/10.1136/bmjopen-2013-004425)
- GRACE 2.0 "has limited discriminatory performance and underestimates in-hospital mortality in female patients with NSTE-ACS" — [Wenzl et al., Lancet 2022, via UCL repository](https://discovery.ucl.ac.uk/id/eprint/10156043/1/Ambler_Sex-specific%20evaluation%20and%20redevelopment%20of%20the%20GRACE%20score%20in%20non-ST-segment%20elevation%20acute%20coronary%20syndromes%20in%20populations%20from%20the%20UK%20and%20Switzerland_VoR.pdf)

**GRACE 3.0 (the newer score)**
- It is a machine-learning, sex-disaggregated in-hospital mortality model for NSTE-ACS. It uses the GRACE variables and was developed in 386,591 patients from England, Wales and Northern Ireland. External validation (Swiss cohort) gave an AUC of 0.91 in men and 0.87 in women — [Wenzl et al., Lancet 2022, UCL repository](https://discovery.ucl.ac.uk/id/eprint/10156043/1/Ambler_Sex-specific%20evaluation%20and%20redevelopment%20of%20the%20GRACE%20score%20in%20non-ST-segment%20elevation%20acute%20coronary%20syndromes%20in%20populations%20from%20the%20UK%20and%20Switzerland_VoR.pdf)
- A 2025 Lancet Digital Health extension added a 1-year mortality model and an individualised estimate of the effect of early invasive management. It was validated in Sweden, Switzerland, Germany, Denmark, Spain, the Netherlands and Czechia, with better discrimination than GRACE 2.0 — [PubMed 41107201](https://pubmed.ncbi.nlm.nih.gov/41107201/); [EurekAlert release](https://www.eurekalert.org/news-releases/1102370)
- The official calculator is at www.grace-3.com: "The online tool is free of charge and now available for clinical use." It models non-linear effects and sex differences — [University of Zurich CMC news](https://www.cmc.uzh.ch/en/news/news160.html)

**TIMI for UA/NSTEMI (Antman, JAMA 2000)**
- It has seven binary variables, one point each:
  - age ≥65
  - ≥3 CAD risk factors
  - known CAD with ≥50% stenosis
  - aspirin use in the past 7 days
  - ≥2 anginal episodes in 24 h
  - ST deviation ≥0.5 mm
  - positive cardiac marker
- The outcome is a 14-day composite of all-cause death, new or recurrent MI, or severe recurrent ischaemia needing urgent revascularisation. Event rates are 0–1 points = 4.7%, 2 = 8.3%, 3 = 13.2%, 4 = 19.9%, 5 = 26.2% and 6–7 = 40.9% — [EuroIntervention review](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)
- Primary source: [Antman et al., JAMA 2000 (DOI, not fetched)](https://doi.org/10.1001/jama.284.7.835). The derivation population was UA/NSTEMI trial patients (TIMI 11B / ESSENCE). This detail comes from general knowledge and was not confirmed in this session.

**CRUSADE bleeding score (Subherwal, Circulation 2009)**
- It uses 8 baseline predictors of in-hospital major bleeding in community-treated NSTEMI patients (CRUSADE registry). The derivation cohort was n=71,277 and the validation cohort n=17,857 — [Subherwal 2009 PDF (Sanofi campus mirror)](https://www.campus.sanofi/dam/jcr:4fec5cfa-4f86-4845-8197-a3062279d865/01%20Subherwal%202009%20CRUSADE.pdf)
- The point range is 1–100. Discrimination: c = 0.71 in derivation and 0.70 in validation. Major bleeding ranged from 3.1% (score ≤20, very low risk) to 19.5% (score >50, very high risk) — [same source](https://www.campus.sanofi/dam/jcr:4fec5cfa-4f86-4845-8197-a3062279d865/01%20Subherwal%202009%20CRUSADE.pdf); [WashU news](https://source.washu.edu/2009/04/new-tool-calculates-risk-of-bleeding-in-heart-attack-patients/)
- The standard 8 variables are baseline hematocrit, creatinine clearance (Cockcroft-Gault), heart rate, sex, signs of heart failure at presentation, prior vascular disease, diabetes and systolic BP — [Subherwal et al., DOI, not fetched](https://doi.org/10.1161/CIRCULATIONAHA.108.828541). The search snippet confirmed hematocrit, CrCl, HR and SBP as candidate predictors. The full final list was not shown in the text retrieved here.

**PRECISE-DAPT (Costa, Lancet 2017)**
- It has 5 items: age, creatinine clearance, hemoglobin, white blood cell count and previous spontaneous bleeding. It was derived in 14,963 patients on DAPT after coronary stenting, pooled from 8 RCTs. The outcome is out-of-hospital TIMI major or minor bleeding. The c-index was 0.73 in derivation, 0.70 in PLATO validation and 0.66 in BernPCI validation. A score ≥25 means high bleeding risk, and longer DAPT increased bleeding only in patients with a score ≥25 — [search summary of Costa et al. 2017 (Erasmus repository)](https://repub.eur.nl/pub/98633); [LVTS PDF](https://lvts.fr/wp-content/uploads/2017/03/PRECISE-DAPT.pdf)
- A 4-item version without prior bleeding has also been tested — [search summary, Erasmus repository](https://repub.eur.nl/pub/125485/Repub_125485.pdf)
- Its intended use is to decide **DAPT duration after PCI**, not ED triage.

**ARC-HBR (Urban et al., Circulation / EHJ 2019)**
- Major criteria are those expected to carry ≥4% one-year BARC 3 or 5 bleeding risk after PCI on their own; minor criteria carry <4%. A patient is high bleeding risk (HBR) if they have ≥1 major or ≥2 minor criteria — [validation study (Bern)](https://boris-portal.unibe.ch/items/3b5a8461-4c44-4b2a-b18f-1fa4c5a6b33c); [search summary of PMC9724924 table](https://pmc.ncbi.nlm.nih.gov/articles/PMC9724924/table/T1)
- Criteria confirmed in search snippets:
  - Major: Hb <11 g/dL; severe/end-stage CKD (eGFR <30)
  - Minor: age ≥75; moderate CKD (eGFR 30–59); Hb 11–12.9 g/dL in men or 11–11.9 g/dL in women
  - Source: [PMC9724924 table](https://pmc.ncbi.nlm.nih.gov/articles/PMC9724924/table/T1)
- Thrombocytopenia (<100 ×10⁹/L) is listed as a **major** criterion. Caution: the only snippet seen comes from a JCS-vs-ARC comparison, so verify it — [PMC7356748 table](https://pmc.ncbi.nlm.nih.gov/articles/PMC7356748/table/jcm-09-01963-t001)
- Other standard ARC-HBR criteria (from the consensus; [Urban et al. 2019, DOI, not fetched](https://doi.org/10.1161/CIRCULATIONAHA.119.040167)):
  - Major:
    - long-term oral anticoagulation
    - spontaneous bleeding needing hospitalisation or transfusion in the past 6 months (or recurrent)
    - chronic bleeding diathesis
    - liver cirrhosis with portal hypertension
    - active malignancy in the past 12 months
    - previous spontaneous ICH, or traumatic ICH in the past 12 months
    - brain AVM
    - moderate/severe ischaemic stroke in the past 6 months
    - non-deferrable major surgery on DAPT
    - recent major surgery or trauma in the past 30 days
  - Minor:
    - long-term oral NSAID or steroid use
    - first spontaneous bleed in the past 12 months that does not meet the major criterion
    - ischaemic stroke that does not meet the major criterion
- A validation study found that "all major and the majority of minor ARC-HBR criteria identify in isolation patients at HBR" — [Bern validation (via search)](https://boris-portal.unibe.ch/items/3b5a8461-4c44-4b2a-b18f-1fa4c5a6b33c)
- ARC-HBR is a **binary classification (HBR yes/no)**, not a probability.

### Inferences
- **ED availability:**
  - GRACE, TIMI and ARC-HBR are computable from triage data plus first labs.
  - CRUSADE needs hematocrit, which is often reported with the CBC but is missing from this note.
  - PRECISE-DAPT is computable at presentation but is only meaningful after PCI, for the DAPT-duration decision.
- **Licensing:**
  - GRACE 1.0 point tables and TIMI/CRUSADE point systems are published in journals and are widely re-implemented (MDCalc, QxMD, open R packages such as RiskScorescvd under MIT, [CRAN mirror](https://erised.las.iastate.edu/CRAN/web/packages/RiskScorescvd/RiskScorescvd.pdf)).
  - GRACE 3.0 is free to *use* via its official website, but I found no licence permitting the model to be re-implemented or embedded.
  - For a hackathon, the safest option is to link out to grace-3.com, or to compute the published GRACE 1.0 in-hospital nomogram and label it as such.

### Gaps
- I could not open the grace-3.com terms page (it returned only a title) or a gracescore.org licence. Embedding rights are unknown.
- The full ARC-HBR consensus table was not opened (PMC was blocked). The thrombocytopenia classification and the wording of the non-lab criteria should be checked against Urban 2019.
- The CRUSADE final variable weights were not retrieved; the Duke PDF was image-only.

---

## Q2. What the 2023 ESC and 2025 ACC/AHA guidelines recommend (class/level)

### Takeaway
ESC 2023 recommends established risk scores (e.g., GRACE) for prognosis at **Class IIa, LoE B**. It uses **ARC-HBR** as its bleeding-risk definition, and PRECISE-DAPT appears only as an additional tool. The 2025 ACC/AHA guideline lists GRACE among its risk-stratification tools and ties early invasive timing (<24 h, Class 2a) to "high risk". I could not retrieve its exact bleeding-score recommendation. CRUSADE is not a recommended tool in either.

### Cited Findings
- ESC 2023: use of "established risk scores (e.g. GRACE risk score)" for estimating prognosis is **Class IIa, Level B** — [search summary of ESC 2023 text](https://www.uniklinik-ulm.de/fileadmin/default/09_Sonstige/Klinische-Chemie/Downloads/ESC_Guideline_ACS_2023.pdf); [EuroIntervention review: "GRACE for prognosis (ESC): Class IIa"](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)
- ESC 2023 early invasive strategy (<24 h) for high-risk NSTE-ACS is **Class IIa, LoE A**. "High risk" includes GRACE >140, dynamic ST/T changes, transient ST elevation, or **confirmed NSTEMI diagnosis**. This was downgraded from Class I in 2020 — [EuroIntervention](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome); [PMC11012418 commentary (search summary)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11012418)
- ESC 2023 cites ARC-HBR in a footnote of recommendation table 5.4. PRECISE-DAPT is mentioned only as an additional tool, for ACS patients who need OAC — [PMC11012418 (search summary)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11012418)
- ESC 2023 uses ARC-HBR to gate decisions:
  - P2Y12 pretreatment "may be considered" (IIb, C) when early invasion is not possible **and the patient is not HBR per ARC-HBR**
  - in HBR patients, single antiplatelet therapy (SAPT) may be considered after 1 month (IIb, B)
  - Source: [Netherlands Heart Journal NVVC endorsement](https://link.springer.com/article/10.1007/s12471-024-01896-2)
- ESC 2023 default DAPT is a P2Y12 inhibitor plus aspirin for 12 months, Class I, LoE A, "unless there is HBR" — [search summary of Springer/uhasselt comparison](https://documentserver.uhasselt.be/bitstream/1942/42285/2/Antithrombotic%20therapy%20in%20patients%20with%20acute%20coronary%20syndrome_%20similarities%20.pdf)
- ACC/AHA 2025: "In patients with NSTE-ACS who are at high risk of ischemic events, it is reasonable to choose an early invasive strategy (within 24 hours)." This is **2a, B-R**. The guideline includes a risk-tool table that contains GRACE — [JACC guideline page (search snippet)](https://www.jacc.org/doi/10.1016/j.jacc.2024.11.009); [EuroIntervention](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)
- ACC/AHA 2025 recommends DAPT for ≥12 months in patients at low bleeding risk, with "several strategies" for higher bleeding risk, and radial access to reduce bleeding — [AHA newsroom](https://newsroom.heart.org/news/acc-aha-issue-new-acute-coronary-syndromes-guideline)
- Very high risk (refractory angina, haemodynamic or electrical instability): immediate invasive strategy (<2 h), **Class I** in both guidelines — [EuroIntervention](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)

### Inferences
- For Mr. Shah, the guideline trigger for early invasive timing is "confirmed NSTEMI" (rising hs-troponin with an ischemic ECG), not a GRACE number. Even so, GRACE is the score both guidelines name.
- Neither guideline names CRUSADE in a current recommendation (see Q4).

### Gaps
- I could not retrieve the exact 2025 ACC/AHA COR/LOE for a GRACE-type risk score, or whether it names ARC-HBR or PRECISE-DAPT. The PDF and the ahajournals/jacc pages returned 403.
- The exact ESC 2023 recommendation wording and class for bleeding-risk *assessment* was not retrieved (the 10 MB PDF was too large to fetch).
- The CCS 2023 antiplatelet focused update was not researched in this session. It is a local document in the repo's guideline set (`Building/guidelines/pdfs/`), so check it there.

---

## Q3. Mr. Shah: which inputs are missing, and which ARC-HBR criteria does he meet

### Takeaway
On the synthetic note, Mr. Shah meets **2 ARC-HBR minor criteria** (eGFR 34 and Hb 11.8 g/dL in a man), which **meets the ARC-HBR definition of high bleeding risk**. This is stronger than "eGFR is one minor criterion". GRACE is computable except that ST depression needs confirming. TIMI and CRUSADE each have one or two unknowns.

### Cited Findings
- ARC-HBR minor criteria: eGFR 30–59 and Hb 11–12.9 g/dL in men. HBR = ≥2 minor criteria — [PMC9724924 table (search summary)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9724924/table/T1); [Bern validation](https://boris-portal.unibe.ch/items/3b5a8461-4c44-4b2a-b18f-1fa4c5a6b33c)
- Mr. Shah's values come from the synthetic note `backend/examples/mr_shah_note.md`: Hb 118 g/L, eGFR 34, platelets 264, age 64, no OAC/NSAID/steroid listed, and no bleeding history mentioned.

**ARC-HBR, criterion by criterion**

| Criterion | Status | Basis |
|---|---|---|
| eGFR 30–59 (minor) | **MET** | eGFR 34 |
| Hb 11–12.9 g/dL in a man (minor) | **MET** | Hb 11.8 g/dL |
| Age ≥75 (minor) | not met | age 64 |
| eGFR <30 or Hb <11 (major) | not met | |
| Thrombocytopenia <100 (major) | not met | platelets 264 |
| Long-term OAC (major) | not met | none on medication list |
| Chronic NSAID or steroid (minor) | not met | not on list; ask about OTC NSAIDs |
| Prior bleeding, ICH, stroke, malignancy, cirrhosis, bleeding diathesis, recent surgery/trauma | **UNKNOWN** | not documented; absence is not stated as negative |
| **Result** | **HBR = YES** | 2 minor criteria met; unknowns can only add criteria |

**GRACE**

| Input | Value | Note |
|---|---|---|
| Age | 64 | |
| HR | 98 | |
| SBP | 148 | |
| Creatinine | 186 µmol/L | |
| Killip class | II | crackles plus congestion on chest X-ray; needs clinician confirmation |
| Cardiac arrest at admission | no | |
| Elevated enzymes | yes | |
| ST deviation | **ambiguous** | "No ST elevation" ≠ "no ST depression". T-wave inversion alone is not ST deviation in GRACE. The clinician must confirm. |

**TIMI UA/NSTEMI**

| Item | Point | Note |
|---|---|---|
| Age ≥65 | 0 | age 64 |
| ≥3 risk factors | 1 | HTN, DM, dyslipidemia; former smoker and father's MI at 58 are borderline under the usual definitions |
| Known CAD ≥50% | unknown / 0 | PAD is not CAD |
| ASA in past 7 days | 1 | |
| ≥2 anginal episodes in 24 h | **unknown** | no chest pain; how to treat anginal-equivalent dyspnea is undefined |
| ST deviation | **unknown** | |
| Positive marker | 1 | |
| **Total** | **≥3** | 2 items unknown |

**CRUSADE**

| Input | Value |
|---|---|
| Hematocrit | **missing** (only Hb reported; do not impute Hct ≈ 3×Hb silently) |
| CrCl | computable: Cockcroft-Gault (140−64)×94 / (0.815×186) ≈ 47 mL/min (arithmetic on note values) |
| HR | 98 |
| Sex | male |
| Signs of heart failure | yes |
| Prior vascular disease | yes (PAD) |
| Diabetes | yes |
| SBP | 148 |

**PRECISE-DAPT**

| Input | Value |
|---|---|
| Age | 64 |
| CrCl | ≈47 |
| Hb | 11.8 |
| WBC | 10.8 |
| Prior spontaneous bleeding | unknown |

All inputs except prior bleeding are present, but the score applies only after PCI.

### Inferences
- **Recommended handling of missing inputs:**
  1. **Point-sum scores (GRACE, TIMI, CRUSADE, PRECISE-DAPT):** refuse to output a single number when a required input is missing. Show "Cannot compute — missing: X" with an editable field. Optionally show the bounded range: compute the minimum and maximum over the unknown items and label it "range, incomplete". This mirrors the existing `imputed_fields` warning pattern and never shows a number built on hidden imputation.
  2. **Rule-based classification (ARC-HBR):** evaluate each criterion as met, not met or unknown. Return "HBR" when ≥1 major or ≥2 minor are *met*, even if others are unknown, because unknowns can only add criteria. Return "not HBR" only if the unknowns could not change the result. Otherwise return "indeterminate — check: …".
  3. **Ambiguous text items (ST deviation, Killip, angina episodes):** require clinician confirmation, and do not let the LLM decide.
- This fits the CLAUDE.md rule that `med_safety.py` should use deterministic Python rules first. ARC-HBR is ideal for that: binary thresholds, no probability.

### Gaps
- No published rule addresses how to score TIMI's "anginal episodes" when the patient presents with an anginal equivalent and no chest pain.

---

## Q4. Is CRUSADE still recommended, or superseded by ARC-HBR / PRECISE-DAPT?

### Takeaway
CRUSADE is effectively superseded in current guidelines. ESC 2023 frames bleeding risk around ARC-HBR, with PRECISE-DAPT as an add-on. CRUSADE remains a valid, published in-hospital bleeding score for NSTEMI, but the c-statistic is modest (~0.70) and it predates contemporary radial access and P2Y12 practice.

### Cited Findings
- ESC 2023 references ARC-HBR for bleeding-risk stratification and PRECISE-DAPT only as an additional tool. CRUSADE was not cited in the retrieved summaries — [PMC11012418 (search summary)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11012418); [NVVC endorsement](https://link.springer.com/article/10.1007/s12471-024-01896-2)
- CRUSADE c-statistic was 0.70 in validation, and the score was derived in US community NSTEMI registry patients — [Subherwal 2009 PDF](https://www.campus.sanofi/dam/jcr:4fec5cfa-4f86-4845-8197-a3062279d865/01%20Subherwal%202009%20CRUSADE.pdf)
- There is debate that ARC-HBR could be improved by re-weighting or adding criteria — [search summary of ARC-HBR review](https://pmc.ncbi.nlm.nih.gov/articles/PMC11012418)

### Inferences
- **Use for the app:** ARC-HBR as the primary bleeding flag (deterministic). PRECISE-DAPT shown only as "for DAPT-duration discussion after PCI". CRUSADE optional or legacy, and only if hematocrit is available.

### Gaps
- I did not find an explicit "CRUSADE is no longer recommended" statement. The conclusion rests on CRUSADE being absent from current recommendation tables.

---

## Q5. Can guideline scores be shown separately from the ML MI probability, and how do other CDS tools present them?

### Takeaway
Yes, if they are labelled by their own outcome:
- GRACE: mortality prognosis
- TIMI: 14-day composite events
- ARC-HBR: bleeding-risk class

None of them is an MI probability. To respect the team rule strictly, show score points and band/category, not a percentage.

### Cited Findings
- GRACE outputs in-hospital mortality bands, and TIMI outputs 14-day composite event rates. These are different outcomes from "MI within 6 h" — [EuroIntervention](https://eurointervention.pcronline.com/article/diagnosis-risk-stratification-and-early-management-of-non-st-segment-elevation-acute-coronary-syndrome)
- Third-party calculators (QxMD) attach a disclaimer: "All content and tools are for educational use only" — [QxMD GRACE](https://qxmd.com/calculate/calculator_262/grace?embed=1)
- The official GRACE 3.0 tool is presented as a free web calculator for individual baseline risk at presentation — [UZH CMC](https://www.cmc.uzh.ch/en/news/news160.html)

### Inferences
- **Suggested UI pattern:** a separate "Guideline scores (not MI probability)" panel. Each row has:
  - score name and version
  - outcome predicted
  - points and band
  - inputs used, with missing or confirmed flags
  - primary citation
- Avoid showing the GRACE % mortality, or label it explicitly "GRACE-estimated in-hospital death risk (published nomogram)". A % that is not the ML MI probability could confuse clinicians and would conflict with the spirit of the rule that "LLM text must never state a probability". The LLM must not compute or restate scores; Python computes them deterministically.
- Medication-safety linkage, as a DRAFT flag with no doses: "ARC-HBR: high bleeding risk (eGFR 30–59 + Hb 11–12.9 g/dL). Relevant to antiplatelet intensity/duration and access-site choice — clinician review." Cite ESC 2023 (ARC-HBR footnote, IIb SAPT after 1 month) or the CCS 2023 antiplatelet update.

### Gaps
- I did not find published examples of a commercial CDS (Epic or others) showing ML risk and GRACE side by side. No evidence was found on how clinicians interpret two adjacent risk numbers.
