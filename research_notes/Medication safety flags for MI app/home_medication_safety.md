# Home-medication safety flags for suspected NSTEMI going to coronary angiography

Scope note: these notes are for a decision-support app that raises "review" flags only. Doses appear below only where a source states them, as context for the developer. The app must not show them to the user as orders.

Example patient (synthetic): 64M, eGFR 34 (CKD G3b), T2DM, crackles, NT-proBNP 1240, on perindopril, amlodipine, bisoprolol, indapamide, metformin, empagliflozin, weekly semaglutide, glargine, atorvastatin, ASA 81 mg, pantoprazole.

## 1. Metformin with eGFR 30-44 and iodinated contrast (coronary angiography)

### Takeaway
The sources disagree. Radiology guidance (CAR 2022, ACR, ESUR 2018) says metformin can continue when eGFR is above 30 with no AKI. The older FDA label wording says to stop it at the time of or before contrast when eGFR is 30-60, when the patient has heart failure, or when contrast is given intra-arterially, then recheck eGFR at 48 h. Mr. Shah meets three FDA triggers (eGFR 34, heart-failure signs, intra-arterial contrast), and his creatinine may be acutely raised. A "review metformin around contrast" flag is justified. The flag should name the source disagreement, not pick one rule.

### Cited Findings
- **CAR 2022 (Canada), Rec 16:** "We do not recommend stopping metformin before contrast injection, and/or retesting kidney function afterward, for patients with eGFR >30 mL/min/1.73 m2." — [CAR Guidance on CA-AKI, Macdonald et al. 2022, Can J Kidney Health Dis / Can Assoc Radiol J 73(3):499-514](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf)
- **CAR 2022, Rec 17:** if eGFR ≤30 or AKI, metformin "should be held at the time of, or prior to, ICM administration". It should not be restarted for at least 48 h, and only if kidney function is stable (<25% rise from baseline creatinine) and the clinical team has reassessed ongoing use. — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf)
- **CAR 2022 supersedes the 2012 CAR rule:** the earlier CAR rule was to stop metformin at contrast when eGFR <45 and restart after ≥48 h if renal function was stable. The 2011 CAR consensus said to stop on the day of contrast, withhold 48 h, and restart after re-evaluation. — [CAR 2022 comparison table](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf); [Queen's consensus summary](https://radiology.queensu.ca/source/Radiology/Consensus_Guidelines.pdf)
- **Canadian product monograph is stricter than CAR:** CAR notes that the Glucophage monograph (CPS) says to stop metformin at the time of or before any planned contrast exposure, withhold it for 48 h, and restart only after kidney function is confirmed stable. CAR says this "has gradually been superseded by less restrictive recommendations". — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf)
- **ACR Manual (as summarized by CAR):** with eGFR >30 and no AKI, metformin need not be stopped and kidney function need not be retested afterward. — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf). Institutional summaries add a third ACR trigger: hold metformin for an arterial catheter study with a high chance of emboli to the renal arteries. — [Univ. of Toledo policy citing ACR](https://www.utoledo.edu/policies/utmc/radiology/pdfs/3364-135-131.pdf); [UIC Drug Info FAQ 2023](https://dig.pharmacy.uic.edu/faqs/2023-2/september-2023-faqs/what-are-current-best-practices-on-holding-metformin-prior-to-and-post-contrast-administration)
- **ESUR 2018 (as summarized by CAR):** continue metformin when baseline eGFR >30, except in patients with AKI or patients receiving intra-arterial contrast with first-pass renal exposure. — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf); [ESUR PC-AKI Part 2, Eur Radiol 2018](https://link.springer.com/doi/10.1007/s00330-017-5247-4)
- **ESUR definition relevant to coronary angiography:**
  - First-pass renal exposure covers injections "into the left heart, the thoracic and suprarenal abdominal aorta, and selectively into the renal arteries".
  - Second-pass exposure includes catheters "directly in the ... coronary ... arteries" and "is considered to have no higher risk than IV CM administration".
  - Source: [ESUR PC-AKI Part 1, van der Molen et al., Eur Radiol 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5986826/)
- **ESUR risk thresholds:** the risk of PC-AKI is very low at eGFR ≥30 after IV or second-pass intra-arterial contrast. Evidence on first-pass intra-arterial contrast conflicts. Preventive measures are recommended at eGFR <30 for IV or second-pass contrast (Level C), and at a higher threshold (eGFR <45) for first-pass intra-arterial contrast. — [ESUR Part 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC5986826/). Caveat: the eGFR <45 first-pass wording was read from a truncated text extract.
- **FDA 2016 Drug Safety Communication / US label:**
  - Stop metformin "at the time of or before an iodinated contrast imaging procedure" in four groups: eGFR 30-60; liver disease; alcoholism; heart failure; or "patients who will be administered intra-arterial iodinated contrast".
  - "Re-evaluate eGFR 48 hours after the imaging procedure; restart metformin if renal function is stable."
  - Starting metformin at eGFR 30-45 is not recommended. For patients already on it whose eGFR falls below 45, assess the benefit and risk of continuing.
  - Source: [FDA DSC (search snippet; page returned 404 on fetch)](https://www.fda.gov/drugs/drug-safety-and-availability/fda-drug-safety-communication-fda-revises-warnings-regarding-use-diabetes-medicine-metformin-certain); [FDA label PDF](https://fda.gov/media/96771/download)
- **Evidence base:** a 2021 systematic review found no association between continuing metformin during contrast and CI-AKI, lactic acidosis or renal decline. It found the evidence insufficient for eGFR 30-60 with intra-arterial first-pass exposure. — [Eur Radiol 2021 meta-analysis](https://link.springer.com/content/pdf/10.1007/s00330-021-08395-7.pdf)
- **Metformin is not itself nephrotoxic.** The concern is lactic acidosis if CA-AKI develops. CAR says this risk is "exceptionally low in the absence of other concurrent acute medical conditions such as sepsis and/or AKI". — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf); [Merck Manual](https://www.merckmanuals.com/en-ca/professional/special-subjects/principles-of-radiologic-imaging/radiographic-contrast-agents-and-contrast-reactions)

### Inferences
- Suggested flag trigger: metformin on med list AND planned iodinated contrast AND any of: eGFR <45 (or <60 under the FDA label); suspected AKI or no baseline creatinine; heart-failure signs; intra-arterial/left-heart procedure.
- Flag text: "Review metformin around contrast. Canadian radiology guidance (CAR 2022) supports continuing at eGFR >30 without AKI, but the product label advises holding at/before contrast with eGFR 30-60, heart failure or intra-arterial contrast, and rechecking eGFR at 48 h."
- Selective coronary injection counts as second-pass under ESUR. Left ventriculography counts as first-pass (left heart). So ESUR's classification of a full diagnostic catheterization is mixed.
- An acute ED creatinine of 186 µmol/L without a baseline means AKI cannot be excluded. Under every source, AKI moves the patient into the "hold" category.

### Gaps
- I could not open the ACR Manual on Contrast Media directly (the acr.org PDF URL returned HTML). I relied on CAR's summary and institutional summaries. I could not check for any 2024-2026 edition changes.
- I did not open the current Health Canada metformin product monograph. Its wording is quoted only via CAR.
- ESUR Part 2 metformin text was not read directly. ESUR may have released a newer version since 2018; not checked.

## 2. SGLT2 inhibitors (empagliflozin): euglycemic DKA in acute illness, fasting and procedures

### Takeaway
Canada's empagliflozin monograph is stricter than the US label. The Canadian monograph says treatment "should be interrupted" in patients hospitalized for acute serious medical illness. The FDA label gives a time window: stop empagliflozin at least 3 days before scheduled surgery. A patient admitted with suspected MI, fasting for angiography and possibly on reduced insulin meets the ketoacidosis risk factors. Flag: "review SGLT2i; check ketones regardless of glucose".

### Cited Findings
- **Health Canada Jardiance monograph (revised Jan 17, 2024):** "Treatment with JARDIANCE should be interrupted in patients who are hospitalized for major surgical procedures, serious infections, or acute serious medical illnesses. Monitoring of ketones should be performed in these patients, even after treatment with JARDIANCE has been interrupted." For scheduled surgery: "consider temporarily discontinuing JARDIANCE treatment prior to surgery." No specific number of days is given. — [Jardiance Product Monograph (Canada)](https://pdf.hres.ca/dpd_pm/00074306.PDF)
- **Same monograph, triggers and symptoms:** precipitants include "restricted food intake or severe dehydration", "increased insulin requirement due to an acute medical illness, surgery", and "insulin dose reduction". If symptoms occur, "regardless of blood glucose level", stop the drug and assess for ketoacidosis. Before restarting, make sure the risk factors have resolved. — [Jardiance PM](https://pdf.hres.ca/dpd_pm/00074306.PDF)
- **Monograph, volume and kidney:** consider temporary interruption for volume depletion, and "in any setting of reduced oral intake (such as acute illness or fasting)". Noted AKI risk factors include CHF, diuretics, ACE inhibitors and ARBs. — [Jardiance PM](https://pdf.hres.ca/dpd_pm/00074306.PDF)
- **FDA (label revision, DSC updated March 2022):** stop canagliflozin, dapagliflozin and empagliflozin at least 3 days before scheduled surgery, and ertugliflozin at least 4 days before. Restart when oral intake is back to baseline and other risk factors have resolved. Ketoacidosis can occur with glucose <250 mg/dL. — [FDA DSC](https://www.fda.gov/drugs/drug-safety-and-availability/fda-revises-labels-sglt2-inhibitors-diabetes-include-warnings-about-too-much-acid-blood-and-serious); [MDedge](https://mdedge.com/content/fda-advises-stopping-sglt2-inhibitor-treatment-prior-surgery). The US label also says to hold "for at least 3 days before surgery or procedures involving prolonged fasting, if possible". — [DailyMed Jardiance](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=5777b8a8-ada6-4950-8548-43a1de11f075)
- **Other timing sources:** an ACC review recommends 3-4 days across the class. One case report found euDKA about 75 h after the last empagliflozin dose, so the 3-day window is a minimum, not a guarantee. — [ACC 2022](https://www.acc.org/latest-in-cardiology/articles/2022/10/07/17/21/preoperative-cessation-of-sglt2i); [Cureus case, PMC9636563](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9636563/)
- **Diabetes Canada sick-day guidance (SADMANS):** SGLT2 inhibitors are listed with ACEi, ARBs, diuretics, metformin and NSAIDs as drugs to pause during dehydrating illness. The 2024 SGLT2i sheet says to stop the SGLT2i if the patient cannot stay hydrated, and restart when eating and drinking normally. — [Diabetes Canada Appendix 8](https://guidelines.diabetes.ca/appendices/appendix8); [Diabetes Canada SGLT2i sheet 2024](https://guidelines.diabetes.ca/getmedia/cd461fac-89f5-4b4f-9339-0b4530661e74/SGLT2i-medication-sheet-2024.pdf)
- **Heart-failure nuance:** a Saskatchewan provincial sick-day document says decompensated HF does not by itself count as a "sick day" for SGLT2i, even when hospitalized, unless there is cardiogenic shock or AKI. This is provincial, not Health Canada or Diabetes Canada. — [Saskatchewan publication](https://publications.saskatchewan.ca/api/v1/products/129458/formats/155986/download)
- **ESC 2023 ACS:** SGLT2i and GLP-1 RA lower the risk of new ACS events, HF and renal impairment independent of HbA1c. This matters for the long-term choice, not for the acute hold decision. — [ESC 2023 ACS Guidelines, Eur Heart J 2023;44:3720](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)

### Inferences
- Suggested flag trigger: SGLT2i on list AND (admitted/acute illness OR NPO for a procedure OR insulin being reduced). Flag text: "Review empagliflozin: euglycemic DKA risk with acute illness/fasting. Canadian monograph advises interruption in hospitalized acute serious illness; check ketones even if glucose is normal."
- Tension to show the clinician: the patient has HF signs, where SGLT2i has long-term benefit. The Saskatchewan note suggests HF alone is not a reason to hold. The acute MI plus fasting context is what drives the flag.
- An emergency angiogram cannot follow a "3 days before" rule. The flag should say "consider ketone monitoring", not imply the procedure must be delayed.

### Gaps
- I did not find a Health Canada advisory that gives a specific number of days before procedures. The monograph says "consider" without a number.
- I did not find Diabetes Canada perioperative or in-hospital chapter text on how many days to hold SGLT2i before procedures. Not verified.

## 3. GLP-1 RAs (weekly semaglutide) and aspiration risk with sedation

### Takeaway
The 2023 ASA consensus said to hold weekly GLP-1 RAs for one week before elective procedures. The October 2024 multi-society guidance (ASA, AGA, ASMBS, ISPCOP, SAGES) partly replaced that with shared decision-making. Patients without elevated risk can continue. Higher-risk patients have options: a 24-h liquid diet, gastric ultrasound, rapid-sequence induction, or holding the drug. For urgent angiography under moderate sedation, the flag is "aspiration risk: inform the procedural/sedation team". Holding is moot, because a weekly drug cannot be cleared in time.

### Cited Findings
- **Multi-society guidance:** published online October 29, 2024, jointly in Surg Obes Relat Dis, Clin Gastroenterol Hepatol and Surg Endosc. The societies call it guidance, not a formal evidence-based guideline. — [Surgical Endoscopy 2024, doi 10.1007/s00464-024-11263-2](https://link.springer.com/article/10.1007/s00464-024-11263-2); [ACP Gastroenterology summary](https://gastroenterology.acponline.org/archives/2024/11/22/8.htm)
- **Higher-risk features named in the guidance:**
  - Escalation phase rather than maintenance.
  - "Higher dose: The higher the dose of GLP-1RA, the more likely the risk of gastrointestinal side effects".
  - GI symptoms such as nausea, vomiting, abdominal pain, dyspepsia and constipation.
  - Other conditions that delay gastric emptying, such as gastroparesis. Diabetes with autonomic neuropathy is relevant here.
  - Source: [Surg Endosc 2024](https://link.springer.com/article/10.1007/s00464-024-11263-2)
- **Continuation and mitigation:**
  - "GLP-1RA therapy may be continued pre-operatively in patients without elevated-risk of delayed gastric emptying and aspiration."
  - Higher-risk patients may have a "preoperative liquid diet for at least 24 h".
  - When retained gastric contents are a concern, "point-of-care gastric ultrasound could be used". Teams can also weigh rapid-sequence induction against cancelling the procedure.
  - If the drug is held, "it is suggested to follow the original guidance of the American Society of Anesthesiologists, holding the day of surgery for daily formulations, and a week prior to surgery for weekly formulations".
  - Holding the drug must be weighed against the risk of hyperglycemia.
  - Source: [Surg Endosc 2024](https://link.springer.com/article/10.1007/s00464-024-11263-2)
- **ASA 2023 (superseded in part):** recommended holding injectable GLP-1 RAs for 1 week and oral ones for 1 day before all procedures needing anesthesia. — [Drugs.com news summary](https://www.drugs.com/news/guidance-issued-safe-glp-1-ras-perioperative-period-122216.html); [News-Medical](https://www.news-medical.net/news/20241030/New-guidance-balances-GLP-1-risks-and-benefits-for-surgery.aspx)
- **GI societies 2023:** the AASLD/ACG/AGA/ASGE/NASPGHAN statement said there were "no data to support stopping GLP-1 agonists prior to elective endoscopy". — cited in [Surg Endosc 2024](https://link.springer.com/article/10.1007/s00464-024-11263-2)
- **Aspiration reports:** there are reports of pulmonary aspiration in patients on GLP-1 RAs undergoing procedural sedation or general anesthesia. — [Surg Endosc 2024](https://link.springer.com/article/10.1007/s00464-024-11263-2)

### Inferences
- Semaglutide 1 mg weekly is a high maintenance dose for diabetes, which is a "higher dose" risk feature. A flag is reasonable even without GI symptoms.
- Suggested flag text: "GLP-1 RA (weekly): possible delayed gastric emptying. Inform sedation/procedural team; multi-society 2024 guidance lists mitigation options (e.g., gastric ultrasound, airway plan)." Do not say "stop".
- None of the guidance addresses emergency procedures or cardiac-cath-lab moderate sedation specifically. Applying it there is an extrapolation.

### Gaps
- I found no cardiology or SCAI-specific statement on GLP-1 RAs before cath-lab sedation.
- No Canadian (Canadian Anesthesiologists' Society) position was checked.
- The ASA 2023 statement was confirmed only through secondary sources and through the 2024 guidance's own citation.

## 4. ACE inhibitors and thiazide-type diuretics with contrast; hydration in heart failure

### Takeaway
Canadian guidance (CAR 2022, Recs 18-19) recommends against routinely stopping ACEi/ARBs or diuretics around contrast. A meta-analysis found that stopping ACEi/ARB before coronary angiography did not reduce AKI. Hydration is advised for eGFR <30 (CAR, ACR-NKF), or "should be considered" in at-risk patients (ESC 2023). Volume expansion carries pulmonary-edema risk in a patient with crackles and a raised NT-proBNP. The flag should be "volume status / hydration plan review", not "hold ACEi".

### Cited Findings
- **CAR 2022, Rec 18:** "We do not recommend routinely discontinuing RAS inhibitors (ACEi and ARBs) prior to, or after, ICM administration." The evidence: a meta-analysis of holding ACEi/ARB before coronary angiography showed no AKI reduction (RR 1.48, 95% CI 0.84-2.60). — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf)
- **CAR 2022, Rec 19:** "We do not recommend routinely discontinuing diuretics prior to, or after, ICM administration." It notes that stopping diuretics "can precipitate fluid overload" and a risk of pulmonary edema. The case for holding them "is considered weak". — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf)
- **CAR 2022 on hydration:**
  - Rec 8: no oral or IV hydration for eGFR >30, IV or IA.
  - Rec 10: for eGFR ≤30 with IA contrast, hydration is left to practitioner judgment because evidence is insufficient.
  - Rec 20: creatinine 48-72 h after IA contrast when eGFR ≤30.
  - Rec 2a: emergencies should not be delayed for eGFR.
  - Rec 2b: with pre-existing AKI, weigh the risk of worsening AKI against diagnostic and therapeutic benefit.
  - Source: [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf)
- **ACR-NKF 2020 consensus (IV contrast):** IV normal saline prophylaxis is indicated for AKI or eGFR <30 when not on dialysis. For eGFR 30-44, prophylaxis may be considered in individual high-risk cases at the ordering clinician's discretion. The risk of modern IV contrast has been "overstated". — [Davenport et al., Radiology 2020;294:660](https://pubs.rsna.org/doi/full/10.1148/radiol.2019192094); [RSNA news](https://www.rsna.org/news/2020/January/Contrast-Media-Consensus-Statement). The consensus covers IV contrast. Intra-arterial use is outside its main scope.
- **KDIGO (as tabulated):** uses a higher prophylaxis threshold of eGFR <45. — [ACR-NKF PMC table](https://pmc.ncbi.nlm.nih.gov/articles/PMC7525144/table/tbl1)
- **ESC 2023 ACS:**
  - "Hydration during and after angiography should be considered in patients at risk of contrast-induced nephropathy, especially in patients with acute kidney injury and/or CKD with eGFR <30" (IIa B).
  - Low- or iso-osmolar contrast "at the lowest possible volume" is recommended (I A).
  - Assess eGFR in all ACS patients (I C).
  - Apply the same diagnostic and therapeutic strategies in CKD (I C).
  - The text says evidence on IV hydration is "somewhat conflicting".
  - Source: [ESC 2023 ACS](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)
- **Jardiance PM:** lists diuretics, ACEi, ARBs and CHF as AKI predisposing factors alongside SGLT2i. — [Jardiance PM](https://pdf.hres.ca/dpd_pm/00074306.PDF)
- **Sick-day context:** Diabetes Canada SADMANS lists ACEi and diuretics as drugs to pause in dehydrating illness. This is for outpatients who are volume-depleted, not for congested inpatients. — [Diabetes Canada Appendix 8](https://guidelines.diabetes.ca/appendices/appendix8)

### Inferences
- Suggested flag trigger: ACEi/ARB and/or diuretic AND contrast planned AND eGFR <45. Flag text: "Review volume status before contrast: guidance does not support routinely holding ACEi/diuretics (CAR 2022 Recs 18-19); hydration decisions need care given signs of congestion."
- Mr. Shah's eGFR is 34, above the ≤30 threshold in CAR and ACR-NKF but below the KDIGO and ESUR first-pass <45 thresholds. The thresholds disagree, so show the disagreement.
- Combining perindopril, indapamide, empagliflozin and contrast stacks several AKI risk factors (all named in the Jardiance PM). A reasonable flag is "kidney-risk medication cluster; recheck creatinine".

### Gaps
- I did not find a source specific to HF-guided hydration (e.g., the POSEIDON LVEDP-guided protocol), nor guidance on hydration volume in Killip II patients.
- ACC/AHA 2025 ACS CKD and contrast recommendations were not extracted.

## 5. Beta-blockers in acute MI with heart-failure signs (Killip II+)

### Takeaway
Both major guidelines warn against starting or escalating beta-blockade early when acute HF is present. ACC/AHA 2025 lists acute HF (Killip II-IV), low-output state or shock risk as contraindications to early (<24 h) oral beta-blocker. It says use should be discontinued if HF worsens or shock signs develop. ESC 2023 limits IV beta-blockers to patients without acute HF and with SBP >120. COMMIT showed excess cardiogenic shock, concentrated in the first day and in higher Killip classes. Neither guideline gives an explicit rule for continuing a chronic home beta-blocker (bisoprolol). Flag: "review home beta-blocker in context of HF signs / shock risk".

### Cited Findings
- **ACC/AHA/ACEP/NAEMSP/SCAI 2025 ACS guideline, 4.6 (Class 1, LOE A):** "In patients with ACS without contraindications, early (<24 hours) initiation of oral beta-blocker therapy is recommended to reduce risk of reinfarction and ventricular arrhythmias." The listed contraindications include "acute HF [Killip class II-IV], evidence of low cardiac output state or at risk for cardiogenic shock, PR interval >0.24 ..., second- or third-degree heart block without a cardiac pacemaker, severe bradycardia, active bronchospasm". "Use should be discontinued in those with new or worsening HF symptoms or signs of cardiogenic shock." Patients can be reassessed after 24 h. — [2025 ACC/AHA ACS Guideline, Rao et al., JACC 2025;85(22):2135-2237 / Circulation, doi 10.1161/CIR.0000000000001309](https://doi.org/10.1161/CIR.0000000000001309)
- **Same guideline on COMMIT:** COMMIT enrolled 45,852 patients and used high-dose IV-then-oral metoprolol. It reduced reinfarction and VF but increased cardiogenic shock, "mainly during the first 24 hours". The guideline favours a low oral dose with slow escalation as blood pressure and heart rate permit. — [2025 ACC/AHA ACS](https://doi.org/10.1161/CIR.0000000000001309)
- **COMMIT primary report:** cardiogenic shock was 5.0% with metoprolol vs 3.9% with placebo. The authors suggest starting in hospital only once the patient is haemodynamically stable. — [COMMIT, Lancet 2005, PubMed 16271643](https://pubmed.ncbi.nlm.nih.gov/16271643/)
- **COMMIT by Killip class:** about 75% of patients were Killip I, 20% Killip II and 5% Killip III. Excess shock was largest in Killip III. Summaries disagree on the Killip II subgroup: the ACC summary gives shock at 7.9% vs 6.5%, and WikiJournalClub reports no net benefit or harm. — [ACC COMMIT summary](https://www.acc.org/Latest-in-Cardiology/Clinical-Trials/2011/08/07/19/11/COMMITCCS2--Metoprolol); [WikiJournalClub](https://www.wikijournalclub.org/wiki/COMMIT); [MDedge](https://mdedge.com/internalmedicinenews/article/12796/cardiology/commit-has-mixed-results-v-blocker-mi-investigator)
- **ESC 2023 ACS:**
  - IV beta-blockers "should be considered at the time of presentation in patients undergoing PPCI with no signs of acute heart failure, an SBP >120 mmHg, and no other contraindications" (IIa A). This applies to STEMI; i.v. beta-blockers in suspected NSTE-ACS "has not been tested".
  - Long term: beta-blockers are recommended for LVEF ≤40% (I A), and routine use regardless of LVEF "should be considered" (IIa B).
  - For AF rate control, IV beta-blockers are recommended only "in the absence of acute HF or hypotension" (I C).
  - Source: [ESC 2023 ACS](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)
- **Long-term uncertainty:** ACC/AHA 2025 notes an RCT that did not confirm long-term benefit after discharge in lower-risk patients with preserved LVEF who had been revascularized. More trials are ongoing. — [2025 ACC/AHA ACS](https://doi.org/10.1161/CIR.0000000000001309)

### Inferences
- Mr. Shah has crackles and NT-proBNP 1240, which is roughly Killip II. Under ACC/AHA 2025 that counts as a contraindication to *initiating* early beta-blocker. He is already taking bisoprolol, so the clinical question is whether to continue, reduce or pause it. The guidelines do not answer that directly.
- Suggested flag text: "Home beta-blocker + signs of heart failure: review for hypotension/low-output/shock risk before continuing or adjusting (ACC/AHA 2025 §4.6; COMMIT shock signal)." No stop/start wording.
- Possible deterministic trigger: beta-blocker on list AND (crackles/pulmonary congestion OR SBP <100-120 OR HR <60 OR PR >0.24 s OR shock signs).

### Gaps
- I found no verified guideline text on continuing a chronic home beta-blocker during acute HF or MI. ESC HF guidelines may address continuation in acute HF, but this was not checked.
- Newer trials (REDUCE-AMI, REBOOT, BETAMI-DANBLOCK, 2024-2025) affect long-term beta-blocker use after MI with preserved EF. Not researched here. Any 2025 ESC update was not checked.

## 6. Insulin and hyperglycemia in ACS

### Takeaway
ESC 2023, ACC/AHA-era practice and Diabetes Canada all treat persistent hyperglycemia above about 11 mmol/L in ACS, and all stress avoiding hypoglycemia. Diabetes Canada gives a range of 7.0-10.0 mmol/L (Grade C, Level 2). ESC gives no numeric target. Flag: glucose ≥11 mmol/L on insulin → "glucose management plan review; avoid hypoglycemia, especially while NPO with basal insulin".

### Cited Findings
- **ESC 2023 ACS, Recommendation Table 15:**
  - Assess glycaemic status at initial evaluation in all ACS patients (I B).
  - "frequently monitor blood glucose levels in patients with known diabetes mellitus or hyperglycaemia (defined as glucose levels ≥11.1 mmol/L or ≥200 mg/dL)" (I C).
  - "Glucose-lowering therapy should be considered in patients with ACS with persistent hyperglycaemia, while episodes of hypoglycaemia should be avoided" (IIa C).
  - The text warns that "the risk of hypoglycaemia-related events when using intensive insulin therapy should not be neglected".
  - Source: [ESC 2023 ACS](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)
- **Diabetes Canada 2018 CPG Ch. 27 (ACS), Rec 2.1:** "People with ACS and a random BG of >11.0 mmol/L on admission may be treated to achieve BG levels in the range of 7.0–10.0 mmol/L followed by strategies to achieve recommended BG targets long term" (Grade C, Level 2). "Insulin therapy may be required to achieve these targets" (Grade D, Consensus). Rec 2.2: a protocol and staff training "to minimize the likelihood of hypoglycemia" (Grade D, Consensus). — [Diabetes Canada Ch. 27, Tardif, L'Allier, Fitchett](https://www.diabetes.ca/for-professionals/full-guidelines/chapter-27)
- **Jardiance PM:** be cautious when reducing insulin doses in patients on an SGLT2i, because of ketoacidosis risk. — [Jardiance PM](https://pdf.hres.ca/dpd_pm/00074306.PDF)

### Inferences
- Suggested trigger: glucose >10-11 mmol/L, OR insulin on list AND NPO for a procedure → flag "glucose plan review (target range per Diabetes Canada 7-10 mmol/L in ACS); hypoglycemia risk with basal insulin while fasting".
- Interaction to show: reducing basal insulin while NPO raises euDKA risk on an SGLT2i. That links flags 2 and 6.

### Gaps
- I did not verify a Diabetes Canada in-hospital/perioperative chapter on adjusting basal insulin while NPO.
- The ESC 2023 diabetes-CVD guideline's inpatient glucose section was not extracted.
- The ACC/AHA 2025 ACS guideline had no glycemic recommendation found by keyword search.

## 7. PPI with dual antiplatelet therapy (pantoprazole)

### Takeaway
A PPI with DAPT is a Class I, LOE A recommendation for patients at high GI-bleeding risk (ESC 2023; ACC/AHA 2025). The clopidogrel interaction is mainly with omeprazole and esomeprazole (CYP2C19). Pantoprazole has the lowest interaction potential, and trials show no clear ischemic harm. A home pantoprazole is therefore a "note: appropriate GI protection; low clopidogrel interaction", not a problem flag. Raise a flag only if omeprazole or esomeprazole is combined with clopidogrel.

### Cited Findings
- **ESC 2023:** "A proton pump inhibitor in combination with DAPT is recommended in patients at high risk of gastrointestinal bleeding" (I A). Omeprazole and esomeprazole "may reduce the pharmacodynamic response to clopidogrel, though there is no strong evidence that this results in an increased risk of ischaemic events". There is "no interaction" with aspirin, prasugrel or ticagrelor. — [ESC 2023 ACS](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)
- **ACC/AHA 2025 (Class 1, LOE A):** "In patients at high risk of gastrointestinal bleeding, a proton pump inhibitor (PPI) is recommended in combination with DAPT, oral anticoagulants, or both". The interaction is "most pronounced with omeprazole". A placebo-controlled RCT (COGENT) showed no ischemic difference and fewer GI bleeds. — [2025 ACC/AHA ACS](https://doi.org/10.1161/CIR.0000000000001309)
- **FDA 2009:** warning against combining clopidogrel with omeprazole. Pantoprazole reduces clopidogrel exposure by about 14% (at 80 mg). — [PMC review](https://pmc.ncbi.nlm.nih.gov/articles/PMC4110685); [NHS SPS](https://www.sps.nhs.uk/articles/using-clopidogrel-with-proton-pump-inhibitors-ppis/)
- **NHS SPS (UK):** avoid omeprazole and esomeprazole with clopidogrel; use lansoprazole, pantoprazole or rabeprazole instead. — [NHS SPS](https://www.sps.nhs.uk/articles/using-clopidogrel-with-proton-pump-inhibitors-ppis/)
- **Conflicting observational data:** a 2023 consensus paper reported higher MACE with omeprazole, esomeprazole, lansoprazole and pantoprazole (not rabeprazole) alongside clopidogrel. — [PMC10703758](https://pmc.ncbi.nlm.nih.gov/articles/PMC10703758)

### Inferences
- Rule: PPI present AND antiplatelet likely → informational note "GI protection consistent with ESC/ACC Class I in high bleeding risk". Flag only omeprazole/esomeprazole + clopidogrel.
- CKD G3b and age 64 contribute to bleeding-risk scoring (ARC-HBR, per ESC text), which strengthens the case for continuing the PPI.

### Gaps
- I did not verify the CCS 2023 antiplatelet focused update's PPI wording. It may be in the team's RAG corpus.

## 8. Existing low-dose aspirin when an aspirin loading dose is considered

### Takeaway
Both ESC 2023 and ACC/AHA 2025 recommend an aspirin loading dose as early as possible in ACS. ACC/AHA 2025 states explicitly that the loading dose should be given even to patients already on aspirin. Flag (informational): "Patient already on low-dose ASA. Guidance indicates loading is still given in ACS; clinician to confirm last dose and decide." No dose in app output.

### Cited Findings
- **ACC/AHA 2025:** aspirin "should be initiated with a loading dose ... in patients with ACS without an absolute contraindication as soon as possible on presentation irrespective of final management strategy". Table: "Loading dose should be administered for patients already on aspirin therapy." Non-enteric-coated, chewed for faster onset. Low-dose maintenance afterward. — [2025 ACC/AHA ACS](https://doi.org/10.1161/CIR.0000000000001309)
- **ESC 2023:** "Aspirin treatment is started with a loading dose (LD) as soon as possible, followed by maintenance treatment"; maintenance 75-100 mg daily. — [ESC 2023 ACS](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)
- **Related (P2Y12 pre-treatment):** ESC 2023 does not recommend routine P2Y12 pre-treatment in NSTE-ACS when early invasive angiography (<24 h) is planned. Pre-treatment may be considered if angiography is delayed beyond 24 h, according to bleeding risk. — [ESC 2023 ACS](https://repisalud.isciii.es/bitstreams/439d0dca-aeba-4f2f-96a0-552103e51a0f/download)
- **NSAIDs:** ACC/AHA 2025 advises avoiding non-aspirin NSAIDs for ischemic pain because of increased MACE. — [2025 ACC/AHA ACS](https://doi.org/10.1161/CIR.0000000000001309)

### Inferences
- The flag must be phrased qualitatively ("already on ASA; guideline notes loading still applies; clinician decision"). Numeric doses from these sources must not be surfaced.

### Gaps
- I did not verify CCS 2023 antiplatelet focused update wording on aspirin loading in patients already on aspirin.

## Cross-cutting notes (superseded or conflicting guidance)
- **Metformin and contrast:** CAR 2012 (hold at eGFR <45) is superseded by CAR 2022 (hold only at ≤30 or AKI). The FDA label (2016) and the Canadian monograph (as quoted by CAR) remain stricter. — [CAR 2022](https://broomedocs.com/wp-content/uploads/2022/08/CAR-contrast-associated-kidney-injury-guideline-2022.pdf); [FDA DSC](https://www.fda.gov/drugs/drug-safety-and-availability/fda-drug-safety-communication-fda-revises-warnings-regarding-use-diabetes-medicine-metformin-certain)
- **GLP-1 RA:** ASA 2023 (blanket 1-week hold) is superseded in part by the 2024 multi-society guidance (risk-based). — [Surg Endosc 2024](https://link.springer.com/article/10.1007/s00464-024-11263-2)
- **SGLT2i:** the Canadian monograph ("interrupt" in hospitalized acute serious illness) is stricter than the US label (≥3 days before scheduled surgery). — [Jardiance PM](https://pdf.hres.ca/dpd_pm/00074306.PDF); [FDA](https://www.fda.gov/drugs/drug-safety-and-availability/fda-revises-labels-sglt2-inhibitors-diabetes-include-warnings-about-too-much-acid-blood-and-serious)
- **Prophylaxis thresholds:** CAR and ACR-NKF use eGFR <30. KDIGO uses <45. ESUR uses <30 for IV or second-pass contrast and <45 for first-pass intra-arterial. ESC 2023 says hydration "should be considered" in at-risk patients, especially eGFR <30.
- **Overall gap:** research stopped early at the coordinator's request. Not verified:
  - ACR Manual primary text.
  - ESUR 2018 Part 2 metformin wording.
  - CCS guideline wording on PPI and aspirin.
  - Guidance on continuing a home beta-blocker in acute HF.
  - Diabetes Canada perioperative insulin guidance.
