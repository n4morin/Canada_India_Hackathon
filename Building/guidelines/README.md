# Guideline passages (heart attack decision support)

`passages.json` holds 15 short passages (quotes under 40 words, or empty when unverified) with a `verified` flag. Each `verified: true` entry was checked by fetching the page and seeing the quoted text. Quotes come from a fetch tool that extracts page text, so check them against the source before publishing.

## Sources used

- WHO: CVD fact sheet (31 July 2025), HEARTS technical package (13 July 2020 publication page).
- ESC: 2023 ESC ACS guideline. Primary full text was not accessible (subscription, fetch blocked). The verified ESC entries come from a Rev Esp Cardiol commentary on the 0h/1h algorithm, which is secondary.
- ACC/AHA: 2022 ACC Expert Consensus Decision Pathway for acute chest pain in the ED (PMC10691881, the 0/1 and 0/2 h algorithms and the 0 h rule-out thresholds). ACC "Ten Points to Remember" summary of the 2021 AHA/ACC chest pain guideline. AAFP summary of the 2021 AHA/ACC chest pain guideline (ECG timing and second troponin). 2025 ACC/AHA ACS guideline press release (AHA newsroom, 27 Feb 2025).
- CCS: only a secondary clinical reference (iatrox) that cites the CCS 2020 ACS guideline. Not verified against the CCS document.

## What could not be verified

- ESC 2023 ACS primary text (European Heart Journal, doi 10.1093/eurheartj/ehad191): paywalled, not fetched. No quotes or cutoffs taken from it.
- AHA 2021 chest pain guideline and 2025 ACS guideline full text (ahajournals.org, professional.heart.org): HTTP 403 to the fetch tool. PubMed records were also blocked (cookie gate).
- CCS 2020 ACS guideline primary text: not found in search. No CCS passage is marked verified.
- WHO: no passage on rule-in, rule-out, observation, troponin, or ECG. WHO material here is CVD burden and the HEARTS programme only.
- ESC rule-in and rule-out numeric cutoffs: the verified ESC commentary gives only the assay-specific caveat, and its table values were not quoted.

## Caveats

- Troponin cutoffs are assay specific (for example hs-cTnT and hs-cTnI differ, and ng/L units apply). A value is only meaningful with its assay name and units. Do not reuse a threshold for another assay.
- Quotes from secondary summaries (ACC point summaries, AAFP, the Rev Esp Cardiol commentary, the iatrox reference) describe the guidelines but are not guideline text. Confirm against the primary document before any clinical use.
- This is a hackathon research aid, not clinical guidance.
