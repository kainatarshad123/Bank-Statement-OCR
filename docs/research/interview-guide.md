# StatementFlow AI — User Interview Guide

## 1. Purpose

This guide is used to interview accountants, bookkeepers, auditors, freelancers, and businesses that process bank statements.

The goal is to understand their actual workflow before deciding the MVP scope.

The interview should help us learn:

* Which banks and statement formats appear most often
* How statements are currently converted
* Which extraction errors are most dangerous
* Which exports are required
* How much manual review is acceptable
* What privacy and security controls users expect
* Whether regional and multilingual support is commercially valuable

---

## 2. Interview Record

Complete this section before or immediately after the interview.

* Interview ID:
* Interview date:
* Participant role:
* Country:
* Organization type:
* Years of experience:
* Accounting software used:
* Approximate statements processed per month:
* Interviewer:
* Consent obtained:
* Notes anonymized:

Do not record private client names, complete account numbers, passwords, or confidential transaction details.

---

## 3. Current Workflow

1. Please walk me through the last bank statement you processed.
2. How did you receive the statement?
3. Was it a native PDF, scanned PDF, image, or password-protected PDF?
4. How many statements do you usually process each month?
5. How many pages does a typical statement contain?
6. Which banks appear most often?
7. Which countries and currencies do you work with?
8. Which languages appear in the statements?
9. Which transaction fields do you need?
10. What happens after the statement data is extracted?
11. How long does one statement usually take to complete?
12. Which step takes the most time?

---

## 4. Existing Tools

1. Which tools do you currently use?
2. Do you use spreadsheets, bank feeds, PDF converters, OCR software, or manual entry?
3. What works well in your current process?
4. What frequently fails?
5. How much manual correction is normally required?
6. Why do you sometimes need bank statements instead of bank feeds?
7. Have you stopped using any statement-conversion tool? Why?
8. Do you process statements one at a time or in batches?

---

## 5. Errors and Verification

1. Which extraction mistakes happen most often?
2. Which mistakes are most dangerous?
3. How do you confirm that every transaction was captured?
4. Do you compare opening and closing balances?
5. Do you validate running balances?
6. How do you detect duplicate transactions?
7. How do you handle multiline descriptions?
8. Do dates ever appear in confusing formats?
9. Would you prefer a missing value or an uncertain guessed value?
10. When should the system block export?
11. Who approves corrected transactions?
12. Do you need evidence showing where each extracted value came from?

---

## 6. Review Interface

1. Would it help to view the original PDF beside the transaction table?
2. Would highlighting the source row in the PDF make review faster?
3. Which fields should be editable?
4. Should low-confidence fields be shown with a warning?
5. Should users be able to filter only uncertain transactions?
6. Should duplicate warnings appear before export?
7. Should failed reconciliation block export?
8. Should users be allowed to manually override a failed validation?
9. Do you need a history of every correction?
10. Would keyboard shortcuts improve the review workflow?

---

## 7. Export Requirements

1. Which software receives the final data?
2. Which export format do you use most often?
3. Which columns are required?
4. Do you need CSV?
5. Do you need Excel?
6. Do you need JSON?
7. Do you need QuickBooks-compatible CSV?
8. Do you need Xero-compatible CSV?
9. Do you need QBO, OFX, or QFX?
10. Do different clients require different column mappings?
11. Should exports include full account numbers or masked values?
12. Should exports be blocked until all important warnings are resolved?

---

## 8. Regional and Multilingual Requirements

1. Which Pakistani banks do you work with?
2. Which South Asian banks do you work with?
3. Which Middle Eastern banks do you work with?
4. How often do statements contain Urdu and English together?
5. How often do statements contain Arabic and English together?
6. Are right-to-left descriptions difficult to review?
7. Do regional date formats create confusion?
8. Which currencies appear most often?
9. Do banks change statement layouts frequently?
10. Which regional bank statement is the hardest to process?

---

## 9. Privacy and Security

1. Are client bank statements allowed to be uploaded to cloud software?
2. Are external AI services permitted?
3. Would you require local or private-cloud processing?
4. How long may uploaded statements be retained?
5. Should files be deleted automatically?
6. Do you need proof that a file was deleted?
7. Should account numbers be masked?
8. Who should be allowed to view full account information?
9. Do you need a record of who viewed, edited, exported, or deleted a statement?
10. Are there contractual or regulatory restrictions on document processing?
11. Would the use of an external AI provider prevent adoption?
12. Which security concern would stop you from using the product?

---

## 10. Commercial Fit

1. What would make this product useful enough to adopt?
2. What would prevent you from using it?
3. Which single feature would save the most time?
4. What accuracy level would you expect?
5. How much manual review would be acceptable?
6. Would you prefer pricing per page, per statement, per user, or per month?
7. Who would approve the purchase?
8. Would privacy-first processing affect the buying decision?
9. Would support for regional banks affect the buying decision?
10. Would you prefer highly accurate support for fewer banks or basic support for many banks?

---

## 11. Quantitative Summary

Complete this after the interview.

* Statements processed per month:
* Average pages per statement:
* Average processing time per statement:
* Average correction time:
* Most common bank:
* Most common file type:
* Most common currency:
* Most common language combination:
* Most important export:
* Most dangerous extraction error:
* Minimum acceptable accuracy:
* Maximum acceptable review time:
* Required retention period:
* Cloud processing allowed:
* External AI allowed:
* Local deployment preferred:
* Purchase decision-maker:
* Strongest adoption reason:
* Strongest objection:

---

## 12. Interview Findings Summary

After the interview, write a short anonymized summary.

### Main workflow

Describe how the participant currently processes bank statements.

### Main pain points

List the most important problems they experience.

### Required features

List the features they consider necessary.

### Security requirements

List their document-handling and privacy expectations.

### Product opportunity

Explain where StatementFlow AI could provide measurable value.

### Important quotation

Record one useful quotation without including personal or client-identifying information.

---

## 13. Interview Status

Use one of the following values:

* `planned`
* `scheduled`
* `completed`
* `cancelled`
* `findings_documented`

The interview is not considered complete until the notes have been anonymized and the findings have been summarized.
