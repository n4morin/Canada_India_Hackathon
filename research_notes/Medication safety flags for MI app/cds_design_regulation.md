# Medication-safety CDS for an ED MI app: presentation best practice and regulatory line (Canada primary, US comparison)

Scope: how an ED heart-attack decision-support prototype should show medication *review* flags (no prescribing, no doses, no start/stop orders; "DRAFT – requires clinician approval"; each flag guideline-cited; deterministic Python rules, LLM only phrases and attaches retrieved citations). Research date: December 2026.

## 1. Alert fatigue: override rates, what reduces it, and what it implies for a maximum number of flags

### Takeaway
Clinicians override most drug alerts (49–96% in the classic review), largely because alerts have low positive predictive value. Two things are proven to help: tiering by severity, so that only the most severe alerts interrupt, and cutting the number and repetition of alerts. Acceptance drops about 30% for each extra reminder in an encounter, which supports a small, hard cap on flags (for example 3–4), shown in severity order and not repeated.

### Cited Findings
- A 2006 JAMIA systematic review of 17 papers found that clinicians override drug safety alerts in 49% to 96% of cases. Overriding is often justified, and adverse drug events after overridden alerts are not always preventable. — [van der Sijs et al., JAMIA 2006 (PMC1447540)](https://pmc.ncbi.nlm.nih.gov/articles/PMC1447540)
- A later review cites van der Sijs for the 49–96% figure and notes that alert positive predictive values are "below or near 50%, which can be considered as very low". — [JMIR Med Inform 2018](https://medinform.jmir.org/2018/1/e3/PDF)
- A 2020 systematic review of override appropriateness found average override rates of 46.2%–96.2%. Drug–drug interaction (DDI) overrides were often inappropriate, while drug-duplication, drug-allergy and formulary overrides were often appropriate. The authors name those as the first targets for revising alerts. — [Poly et al., JMIR Med Inform 2020 (PMC7400042)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7400042/)
- An inpatient study found a 73.3% override rate for allergy, interaction and duplicate alerts. Most duplicate, allergy and formulary-substitution overrides were judged appropriate. — [Wong/Bates et al., JAMIA 2018 (crossref record)](https://api.crossref.org/works/10.1093%2FJAMIA%2FOCX115); [PMC7646870](https://pmc.ncbi.nlm.nih.gov/articles/PMC7646870)
- **Tiering by severity:** two inpatient sites used the same DDI knowledge base. One tiered alerts by severity, with only the top tier interruptive; the other did not. The study reviewed 71,350 alerts. The most severe alerts were accepted 100% of the time at the tiered site versus 34% at the non-tiered site. Compliance was also higher overall, 29% versus 10% (p<0.001). I did not verify the 29% vs 10% split against the full text. — [Paterno et al., JAMIA 2009;16(1):40 "Tiering Drug–Drug Interaction Alerts by Severity Increases Compliance Rates"](https://academic.oup.com/jamia/article/16/1/40/865495)
- **Number and repetition of alerts:** each additional reminder per encounter cut the likelihood of acceptance by 30%. Each 5-percentage-point rise in the share of repeated reminders for the same patient cut it by about 10%. There was no evidence of an effect from workload alone. — [Ancker et al., BMC Med Inform Decis Mak 2017 (PMC5387195)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5387195/); summary at [AHRQ PSNet](https://psnet.ahrq.gov/issue/effects-workload-work-complexity-and-repeated-alerts-alert-fatigue-clinical-decision-support). PSNet's wording can be read as saying repeats had no effect. The abstract separates within-patient repeats, which mattered, from desensitization over time, which did not.
- A JAMIA systematic review of interactive CDS design concluded that redesigning how users interact with alerts and tailoring alerts to the user's role may reduce alert fatigue. — [Hussain, Reynolds & Zheng, JAMIA 2019 (eScholarship PDF)](https://escholarship.org/content/qt4v79x7m6/qt4v79x7m6.pdf)
- A 2026 systematic review found that most studies never define "alert fatigue" operationally, so override rate is an imperfect proxy for it. — [Ray-Wilson et al. 2026 (MetroHealth PDF)](https://www.metrohealth.org/globalassets/metrohealth-documents/population-health-research-institute/ray-wilson-et-al-2026-alert-fatigue-systematic-review.pdf)
- Health Canada's 2025/2026 machine-learning-enabled medical device (MLMD) guidance names alarm fatigue as a risk that manufacturers must address. — [Health Canada MLMD pre-market guidance](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/pre-market-guidance-machine-learning-enabled-medical-devices.html)

### Inferences
- The project plan's cap of 4 flags is defensible, and 3 may be better. Ancker's roughly 30% drop in acceptance per added reminder means that a 5th or 6th flag probably lowers attention to the 1st. Sorting by severity and truncating, with an "N more lower-priority notes" expander, follows the Paterno tiering result.
- Use a small number of tiers, for example "Review before contrast/cath", "Consider for antiplatelet decision" and "Informational". None of them should be a modal pop-up. A review-only, non-prescribing prototype has no justification for interruptive alerts, and interruptive, time-critical alerts are also what push software toward device status (section 5).
- Specificity matters more than coverage. Flags such as "already on ASA" fall into the duplicate category that clinicians override as appropriate, so they should be passive and informational. Flags tied to a patient-specific threshold, such as eGFR <45 together with metformin or an SGLT2 inhibitor before possible contrast, are higher-PPV and should rank higher.
- Do not repeat the same flag across re-scores or what-if runs for the same patient. De-duplicate per session.

### Gaps
- No ED-specific or ACS-specific evidence was found for an optimal number of simultaneous flags. "3–4" is an inference from Ancker and tiering studies, not a tested threshold.
- I could not open the full Paterno text to confirm the moderate-tier figures, because the PMC page was blocked.

## 2. CDS Five Rights and applying them in the ED

### Takeaway
Osheroff's CDS Five Rights, adopted by AHRQ and CMS, say CDS should deliver the right information to the right person in the right format through the right channel at the right time. In the ED this means patient-specific, cited flags for the treating physician, shown passively inside the MI risk view at the point where antiplatelet, contrast or cath decisions are made, not as pop-ups.

### Cited Findings
- The Five Rights framework (Osheroff) asks CDS to provide "the right information, to the right people, through the right channels, in the right formats, at the right times". It is used by AHRQ and by CMS/ONC eCQI resources. — [eCQI Resource Center – CDS](https://ecqi.healthit.gov/cds); [Campbell, "The five rights of clinical decision support" (PMC3316472)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3316472)
- **Information:** evidence-based and relevant to the situation, detailed enough to act on but not so detailed that it overloads the user. **Person:** whoever can act on it. **Format:** alerts, order sets, flowsheets, dashboards, reference information. **Channel:** the EHR, a mobile device or a portal. **Time:** at the point of decision or need in the workflow. — [OSU SMART Toolkit: Designing Effective EHR Alerts](https://smart.osu.edu/the-toolkit/ehr-alerts/); [CIO summary](https://www.cio.com/article/2985341/the-5-rights-of-clinical-decision-support.html)
- AHRQ's CDS Innovation Collaborative extends the framework with patient priorities, preferences and values ("patient-centered CDS"). — [AHRQ CDSiC infographic](https://cdsic.ahrq.gov/sites/default/files/2024-05/Patient%20Centered%20CDS%20Infographic_508_1.pdf)

### Inferences (ED application for this app)
- **Right information:** one sentence per flag saying what was found, why it matters and what to review. It should show the triggering inputs (for example "eGFR 34; metformin on med list; angiography may involve contrast") and one guideline citation. No doses and no orders.
- **Right person:** the ED physician or cardiology consult. Pharmacist review is the natural escalation path; flags could carry a "for pharmacist review" tag.
- **Right format:** a passive card or panel inside the risk view, ordered by tier, each with a "DRAFT – requires clinician approval" label and approve/edit/dismiss buttons with a reason, which feeds the audit log. Avoid modals.
- **Right channel:** within the app or SBAR note. The SBAR transfer note is a natural place to carry approved flags to cardiology.
- **Right time:** when the MI work-up points toward antiplatelet loading, anticoagulation or an invasive strategy, not at triage. Avoid timing that implies the software is driving an immediate treatment action, which matters for regulation (section 5).

### Gaps
- No primary source applying the Five Rights specifically to ED chest-pain or ACS medication CDS was found.

## 3. Explainability, trust, acceptance and automation bias

### Takeaway
Showing the basis of a recommendation matters for trust and for regulation, since both the FDA and Health Canada focus on whether the clinician can review it independently. But explanations do not reliably protect clinicians from wrong advice. Incorrect CDS raises commission errors, and in a JAMA RCT, explanations did not rescue clinicians from a biased model. Design must reduce over-reliance, not only add explanations.

### Cited Findings
- A systematic review of automation bias (74 included studies from 13,821 screened) found that automation bias is mediated by user factors (cognitive style, task experience) and by trust and confidence. Mitigations included training, emphasizing user accountability, and design factors such as where advice sits on the screen. — [Goddard, Roudsari & Wyatt, JAMIA 2012;19(1):121 (PMC3240751)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3240751)
- The same review is cited as finding that incorrect decision support increased the risk of commission errors by 26% compared with no decision support. It also distinguishes omission errors (missing problems the system did not flag) from commission errors (acting on wrong advice). — [Goddard et al. 2012](https://academic.oup.com/jamia/article/19/1/121/732254). This figure comes from secondary citation; I did not verify it in the full text.
- In an e-prescribing experiment with 120 participants, a significant share of participants switched from correct to incorrect answers after receiving incorrect CDS advice. — [Lyell et al., BMC Med Inform Decis Mak 2017](https://link.springer.com/content/pdf/10.1186/s12911-017-0425-5.pdf)
- Jabbour et al., a randomized clinical vignette study in JAMA (2023;330(23):2275), included 457 hospitalist clinicians. Baseline diagnostic accuracy was 73%. A standard AI model improved accuracy by 2.9 percentage points, or 4.4 points with explanations. A systematically biased model reduced accuracy by 11.3 points, and still by 9.1 points when explanations were shown. The explanations failed to protect clinicians even though they visibly highlighted irrelevant features. — [Jabbour et al., JAMA 2023 (PMC10731487)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10731487)
- Health Canada's MLMD guidance asks manufacturers to describe the clinical user's role and to address automation bias. Labelling should explain how to interpret outputs, state limitations and known failure modes, and give performance results including subgroups. It suggests a "structured summary of the key ML system information" in labelling. — [Health Canada MLMD pre-market guidance](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/pre-market-guidance-machine-learning-enabled-medical-devices.html)
- The FDA's January 2026 CDS guidance moves its assessment of automation-bias risk to two factors: how much the software automates, and how time-critical the clinician's decision is. — [DLA Piper summary, Jan 2026](https://www.dlapiper.com/en-nl/insights/publications/2026/01/fda-updates-its-clinical-decision-support-and-general-wellness-guidances-key-points)

### Inferences
- For each flag, show the **triggering inputs and the rule** in plain words, for example "Rule: eGFR <45 AND (metformin OR SGLT2 inhibitor) AND invasive strategy possible". Also show the **retrieved guideline passage** (quote plus document and section), not just a citation ID. This is what lets the clinician "independently review the basis", and it is checkable in a way a heatmap is not.
- Because explanations alone do not stop automation bias, also:
  - phrase flags as questions or "review" items, not conclusions;
  - require an explicit approve, edit or dismiss action with a reason;
  - show "inputs that were missing or imputed", for example when no med reconciliation was done;
  - never show a confidence or probability on a medication flag, which matches the project's rule that only the ML model outputs probabilities.
- Showing that a flag was *not* raised because data were missing (an omission-error guard) is as important as showing the flags that were raised.

### Gaps
- No study was found on clinician acceptance of LLM-*phrased* (rule-generated) medication flags compared with templated text.

## 4. Rules engine vs LLM for medication safety; hybrid designs

### Takeaway
Evidence on LLMs used alone for drug-interaction or medication tasks is mixed to poor. One evaluation found GPT-4o identified the DDI pair correctly only 54.7% of the time and produced hallucinations in formulation tasks. Results vary widely with task design. The best-supported pattern is a hybrid: a deterministic or structured knowledge source decides, and RAG plus a human reviewer ("co-pilot") does the rest. This supports the planned design of Python rules decide and the LLM phrases and cites only.

### Cited Findings
- An arXiv analysis of LLM medication management, *"Large language models management of medications: three performance analyses"*, reports that GPT-4o identified the correct DDI pair with 54.7% accuracy. It found about 1.14 hallucinations per medication in a drug-formulation task and concluded that performance on basic medication tasks was "consistently poor". — [arXiv 2502.06890](https://arxiv.org/abs/2502.06890v1); [AITopics summary](https://aitopics.org/doc/arxivorg:3D6EF234). Note: preprint. The search tool's summary says arXiv 2502.06890 is a DDI-prediction study, which may be a different paper from this medication-management analysis, so the attribution is uncertain.
- A medRxiv preprint (2024) found GPT-4 identified and described DDIs accurately at a high rate but "performed less favorably when knowledge was applied to a clinical case". — [medRxiv 2024.06.29.24309701](https://www.medrxiv.org/content/10.1101/2024.06.29.24309701.full.pdf)
- An early (2023) evaluation of ChatGPT's ability to predict and explain common DDIs had mixed results; it predates current models. — [PMC10105894](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10105894/)
- A 2025/2026 DDI identification study found performance varied by task structure and interaction severity, and measured reliability through self-consistency across repeated runs, a sign of run-to-run variability. — [PMC12772686](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12772686/)
- A JMIR 2025 pharmacogenomics study found that LLM errors and hallucinations came from conflicting genotype classifications and from "model-generated information beyond the scope of the guidelines". This is the failure that grounding in retrieved guideline text is meant to prevent. — [PMC12413144](https://pmc.ncbi.nlm.nih.gov/articles/PMC12413144/table/T2)
- **Hybrid / co-pilot evidence:** Ong et al. built a RAG-LLM CDSS for medication safety and compared LLM alone, pharmacist plus LLM (co-pilot) and pharmacist alone. In the 12-specialty preprint, the co-pilot significantly improved medication-error identification accuracy when used by junior pharmacists, notably for severe drug-related problems. RAG improved recall in several categories "at the expense of lower precision". The final paper covers 16 specialties in *Cell Reports Medicine* (2025). — [arXiv 2402.01741](https://arxiv.org/abs/2402.01741); [Ong et al., Cell Rep Med 2025 (PMC12629785)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12629785/)
- A 2025 RAG preprint on drug contraindications reported accuracy of 0.94 (age group), 0.87 (pregnancy) and 0.89 (concomitant drugs) after adding retrieval, a significant gain over no retrieval. — [arXiv 2508.06145](https://www.arxiv.org/abs/2508.06145)

### Inferences
- An LLM should never *decide* whether a medication flag fires. Its documented weaknesses are poor accuracy on applied clinical cases, hallucination, run-to-run inconsistency and drift beyond the guideline's scope, and these are exactly the failures a safety flag cannot tolerate. Deterministic Python rules give reproducible, testable, auditable triggers.
- The LLM's role should be limited to:
  - (a) rephrasing a rule-generated flag from fixed fields: finding, inputs, concern, review action;
  - (b) attaching a passage selected by retrieval and reranking, using Cohere native `documents=` citations.
- Enforce these limits in code:
  - drop any flag whose citation does not map to a retrieved chunk;
  - reject LLM text containing numbers that look like doses (mg, units), probabilities or imperative verbs ("start", "stop", "give", "hold");
  - fall back to a templated sentence if the LLM output fails validation, so a flag is never lost because phrasing failed.
- Ong's finding that RAG lowered precision argues for the rules engine to stay the precision gate, with RAG supplying only explanation and citation.
- Log rule ID, inputs, retrieved chunk IDs, the LLM output and the clinician action. This supports the audit-log requirement and Health Canada's transparency expectations.

### Gaps
- I could not open Ong et al. (PMC blocked by cookies), so the head-to-head accuracy, recall and precision numbers for the three arms are not reported here.
- No published study specifically evaluates Cohere models on medication safety.

## 5. Regulation: Health Canada (primary) and US FDA (comparison); design choices for a prototype

### Takeaway
In both jurisdictions, decision-support software is excluded from device regulation when it:
- does not analyze images or signals;
- displays or analyzes patient information and reference material such as guidelines;
- only *supports* a clinician;
- does not replace clinical judgement, with the clinician able to review the basis.

Time-critical outputs that drive immediate action, single directive treatment outputs, dosing, and opaque ML risk outputs all push toward device status. The medication-flag module, as designed (review-only, cited, transparent rules, no doses, no orders), fits the non-device pattern. The ML MI-probability component in an ED is the part most likely to be treated as a device if ever commercialized.

### Cited Findings — Health Canada
- **Guidance Document: Software as a Medical Device (SaMD): Definition and Classification** (effective 2019-12-18) uses the IMDRF SaMD definition. Whether software is regulated depends on the manufacturer's labelled intended use; Health Canada decides when it disagrees with the manufacturer. — [Health Canada SaMD guidance](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance-document.html)
- **Section 2.2 exclusion criteria (all four must be met):**
  1. not intended to acquire, process or analyze a medical image or a signal from an IVD device;
  2. intended to display, analyze or print medical information about a patient or other medical information, *such as drug labelling or clinical guidelines*;
  3. only intended to *support* a health care professional, patient or caregiver in making decisions about prevention, diagnosis or treatment;
  4. not intended to *replace the clinical judgement* of a health care professional when making a diagnosis or treatment decision for an individual patient.

  The guidance says the criteria are a "foundation for an analysis", not a rigid list. — [Health Canada SaMD guidance §2.2](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance-document.html)
- On criterion 2, the guidance describes drug-interaction alert software whose alert "functions as a convenient mechanism for health care professionals" to match patient information with reference information. It says Health Canada does not intend to regulate such software. — [same](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance-document.html)
- On criterion 3, "informing clinical/patient management" implies information that will *not* trigger an immediate or near-term action. "Treating or diagnosing" implies immediate or near-term action. — [same](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance-document.html)
- **Classification:** most SaMD falls under Rule 10. Rule 10(1) software that monitors physiological processes is Class II. Rule 10(2) applies where erroneous readings could result in immediate danger, which makes it Class III. Rule 12 is the fallback: any other active device is Class I. "Critical" situations can be time-critical; "serious" situations are not time-critical. — [same](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance-document.html); [Classification examples](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/software-medical-device-guidance/examples.html)
- **Pre-market guidance for machine learning-enabled medical devices:**
  - Finalized 2025-02-05, after an August 2023 draft. The Health Canada page now shows a publication date of 2026-04-01, consistent with a March–April 2026 revision package. — [Health Canada MLMD guidance](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/pre-market-guidance-machine-learning-enabled-medical-devices.html); [BLG, Feb 2025](https://www.blg.com/en/insights/2025/02/health-canadas-evolving-regulatory-framework-for-machine-learning-enabled-medical-devices); [NSF, Apr 2026](https://www.nsf.org/au/en/life-science-regulatory-news/new-health-canada-guidance-documents-medical-devices-published-march-april-2026)
  - It applies to Class II–IV MLMD licence applications and does not address software outside the device definition.
  - It expects good machine learning practice (GMLP) across the lifecycle, SGBA Plus subgroup data, and transparency labelling: intended use, how to interpret outputs, training data, subgroup performance, limitations and failure modes.
  - It also expects a description of the user's role and level of autonomy, attention to automation bias and alarm fatigue, and optional predetermined change control plans (PCCPs: change description, change protocol, impact assessment). — [Health Canada MLMD guidance](https://www.canada.ca/en/health-canada/services/drugs-health-products/medical-devices/application-information/guidance-documents/pre-market-guidance-machine-learning-enabled-medical-devices.html)

### Cited Findings — US FDA
- The non-device CDS criteria come from FD&C Act §520(o)(1)(E), added by 21st Century Cures Act §3060. Software must meet **all four**:
  1. it does not acquire, process or analyze a medical image, an IVD signal, or a pattern or signal from a signal acquisition system;
  2. it displays, analyzes or prints medical information, such as patient information, peer-reviewed studies or clinical guidelines;
  3. it supports or provides recommendations to a health care professional about prevention, diagnosis or treatment;
  4. it enables the health care professional to independently review the basis for the recommendations, so that they do not rely primarily on them.

  The criteria wording is paraphrased from the statute and is summarized on FDA pages. — [FDA: Your Clinical Decision Support Software: Is It a Medical Device?](https://www.fda.gov/medical-devices/software-medical-device-samd/your-clinical-decision-support-software-it-medical-device); [Goodwin, Oct 2022](https://www.goodwinlaw.com/en/insights/publications/2022/10/10_17-fda-issues-final-clinical-decision)
- **2022 final guidance (Sept 2022):** software that gives "a specific preventive, diagnostic, or treatment output or directive", or that addresses a time-critical decision, failed criterion 3. Time-critical alarms such as stroke or sepsis alerts were treated as device functions. Some commentators place the time-critical issue under criterion 4, but FDA materials tie it to criterion 3. — [Goodwin](https://www.goodwinlaw.com/en/insights/publications/2022/10/10_17-fda-issues-final-clinical-decision); [FDA 2026 webinar transcript](https://www.fda.gov/media/191560/download)
- **January 2026 revised guidance** (issued Jan 6, re-issued Jan 29, 2026) replaces the 2022 version:
  - It removes "not intended for time-critical decision-making" from the criterion 3 text, but time-criticality "is still a consideration".
  - It is more flexible on a single patient-specific recommendation: FDA intends to use enforcement discretion when only one option is clinically appropriate and the other criteria are met.
  - That discretion does *not* extend to time-sensitive risk situations, care-pathway recommendations for conditions needing immediate intervention, or predictions intended to drive immediate escalation of care.
  - Automation-bias risk is now judged by the level of automation and the time-criticality of the decision.
  - FDA can revoke enforcement discretion. — [FDA webinar transcript](https://www.fda.gov/media/191560/download); [DLA Piper, Jan 2026](https://www.dlapiper.com/en-nl/insights/publications/2026/01/fda-updates-its-clinical-decision-support-and-general-wellness-guidances-key-points)
- The FDA CDS FAQ (page current as of 06/29/2026) says software for time-critical decision-making does not meet the non-device CDS definition. Software used in such settings can still qualify if it only "automatically pulls up relevant patient information, such as recent lab results or medication history" when a clinician places an order. — [FDA CDS FAQs](https://www.fda.gov/medical-devices/software-medical-device-samd/clinical-decision-support-software-frequently-asked-questions-faqs)

### Inferences — design choices that keep the prototype on the right side
- **Medication flags (likely non-device in both jurisdictions):**
  - They meet the Health Canada criteria: no image or signal analysis; they display patient information against clinical guidelines; they support rather than replace judgement; and the triggering basis is shown.
  - They closely match Health Canada's own example of DDI alert software it does not intend to regulate, and the FDA FAQ's "pulls up medication history" example.
  - Keep them this way:
    - review-only wording;
    - visible rule, inputs and guideline excerpt (FDA criterion 4 / HC criterion 4);
    - no doses, no orders, no single directive ("do X now");
    - passive rather than interruptive display;
    - no claim in labelling or the pitch that the app "prevents" errors or is required before treatment.
- **Features that push toward device territory:**
  1. dosing calculations or dose recommendations (a specific treatment directive);
  2. start/stop/hold orders, or one-click order entry from a flag;
  3. interruptive, time-critical ED alerts meant to drive immediate escalation, for example "Activate cath lab" or "Give ticagrelor now";
  4. ML-derived outputs whose basis cannot be reviewed independently;
  5. analysis of raw ECG waveforms or signals, which fails criterion 1 in both jurisdictions;
  6. autonomous action without clinician sign-off.
- **The MI risk model:** an ML-derived probability of MI used in the ED for a time-critical diagnosis is the component most likely to be a device. In Canada it would probably be at least Class II, and possibly Class III if an erroneous output "could lead to immediate danger". For the pitch:
  - frame it as a prototype on synthetic data, not for clinical use;
  - show top drivers and imputed fields;
  - acknowledge that a real deployment would need a Health Canada MLMD submission covering GMLP, subgroup performance, transparency labelling and possibly a PCCP.
- Labelling every output "DRAFT – requires clinician approval" and logging clinician approve, edit or override actions supports the "does not replace clinical judgement" criterion. It is not a legal safe harbour by itself: intended use and actual function decide.

### Gaps
- I did not read the full text of the January 2026 FDA CDS guidance. Details rely on the FDA webinar transcript (seen in search snippets) and a law-firm summary.
- I could not confirm whether Health Canada's April 2026 MLMD page date reflects substantive changes or only a republication.
- No Health Canada guidance was found that specifically addresses LLM or generative-AI CDS.

## 6. Examples of medication CDS in ACS/cardiology

### Takeaway
Few published, well-regarded *antiplatelet* CDS implementations were found. Examples include pharmacogenomic clopidogrel CDS (Vanderbilt) and post-ACS lipid-therapy CDS trials (ZODIAC). Tiered DDI alerting, the commercial knowledge-base model used by vendors, is the best-evidenced general pattern.

### Cited Findings
- Vanderbilt studied antiplatelet prescribing and clinician interactions with CYP2C19 pharmacogenomic CDS over three years in patients who had coronary stenting. — [PMC4899238](https://pmc.ncbi.nlm.nih.gov/articles/PMC4899238)
- ZODIAC is a cluster-randomized trial of a decision-support system for lipid-lowering therapy after ACS. — [ZODIAC (Univ. Padova PDF)](https://www.research.unipd.it/retrieve/439eeadd-33a0-44c6-b445-316d6ea65776/ZODIAC.pdf)
- A review of cardiovascular CDS implementation covers barriers, unintended consequences and strategies for success. — [PMC7771814](https://pmc.ncbi.nlm.nih.gov/articles/PMC7771814)
- Severity-tiered DDI alerting using a shared commercial interaction knowledge base is the evidence-supported vendor pattern. — [Paterno et al., JAMIA 2009](https://academic.oup.com/jamia/article/16/1/40/865495)

### Inferences
- An "already on ASA → note for antiplatelet decision" flag works best as context for the clinician's DAPT and bleeding-risk decision, not as a recommendation. Showing CKD and age next to the antiplatelet note supports bleeding-risk thinking without the app computing a DAPT or PRECISE-DAPT score or naming a P2Y12 agent.

### Gaps
- No published EHR implementation of PRECISE-DAPT or DAPT-score CDS in ACS was found in this search.
- No vendor documentation (Epic, Lexicomp, First Databank) on tiering levels was retrieved; vendor tiering is described here only via the Paterno study.
