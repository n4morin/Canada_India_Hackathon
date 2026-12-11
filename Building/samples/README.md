# Sample documents

Demo files for the check stage. Each set is **one patient's note split across several files**:
upload a whole set together and the site joins them into a single note, then checks its
medication spellings against RxNorm.

## Mrs. Iyer — two PDFs (`mrs_iyer_part1_admission.pdf` + `mrs_iyer_part2_bloods_ecg.pdf`)

A printed admission note with a text layer (read without Cohere). Three misspelled
medications, each with a correction RxNorm vouches for: **metphormin** → metformin,
**amlodipene** → amlodipine, **pantoprazol** → pantoprazole.

## Mr. Singh — three scans (`mr_singh_scan1_admission.jpg`, `mr_singh_scan2_examination_ecg.jpg`, `mr_singh_scan3_bloods.jpg`)

The same idea as photos of a paper note, so every page goes through the Cohere Parse API.
Three misspelled medications: **lisinoprl** → lisinopril, **carvediol** → carvedilol,
**furosemiede** → furosemide.
