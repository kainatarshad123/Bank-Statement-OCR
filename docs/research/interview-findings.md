# StatementFlow AI — Interview Findings

## 1. Purpose

This document combines anonymized findings from interviews with accountants, bookkeepers, auditors, freelancers, and businesses that process bank statements.

The goal is to identify repeated patterns instead of making product decisions from one participant’s opinion.

No private client names, account numbers, passwords, transaction descriptions, or confidential financial information should be stored in this document.

---

## 2. Research Status

| Measure              | Current value |
| -------------------- | ------------: |
| Target interviews    |            10 |
| Interviews planned   |             0 |
| Interviews scheduled |             0 |
| Interviews completed |             0 |
| Findings documented  |             0 |

### Phase status

`Not started`

The interview research should not be marked complete until at least 10 relevant participants have been interviewed and their findings have been anonymized.

---

## 3. Participant Distribution

| Participant type             | Target | Completed |
| ---------------------------- | -----: | --------: |
| Small accounting firm owners |      3 |         0 |
| Independent bookkeepers      |      3 |         0 |
| Freelance accountants        |      2 |         0 |
| Auditors or audit assistants |      1 |         0 |
| Small-business finance staff |      1 |         0 |

At least four participants should regularly process Pakistani, South Asian, or Middle Eastern bank statements.

---

## 4. Interview Summary Table

Add one row after each completed interview.

| Interview ID | Participant role | Country  | Statements per month | Common banks | Main export | Main pain point       | Cloud allowed | External AI allowed |
| ------------ | ---------------- | -------- | -------------------: | ------------ | ----------- | --------------------- | ------------- | ------------------- |
| Example only | Bookkeeper       | Pakistan |                   40 | HBL, Meezan  | XLSX        | Manual row correction | Unknown       | Unknown             |

Delete the example row when real interview findings are added.

---

## 5. Current Workflow Findings

Document repeated workflow patterns here.

### How statements are received

Track the frequency of:

* Native PDFs
* Scanned PDFs
* Password-protected PDFs
* PNG files
* JPG files
* Email attachments
* Client portal downloads
* WhatsApp images
* Printed statement scans

### How statements are currently processed

Track the frequency of:

* Manual spreadsheet entry
* Copy and paste
* Bank-provided CSV
* PDF conversion tools
* OCR tools
* Bank feeds
* Outsourced data entry
* Custom scripts
* Accounting software imports

### Typical workflow

Document the most common sequence, for example:

```text
Receive statement
→ Open PDF
→ Enter or convert transactions
→ Correct formatting
→ Check balances
→ Remove duplicates
→ Import into accounting software
→ Reconcile account
```

This sequence is only an initial example and must be replaced or confirmed using interview evidence.

---

## 6. Workload Findings

Complete after enough interviews have been conducted.

| Measure                          |      Minimum |       Median |      Maximum |
| -------------------------------- | -----------: | -----------: | -----------: |
| Statements processed per month   | Not measured | Not measured | Not measured |
| Pages per statement              | Not measured | Not measured | Not measured |
| Processing time per statement    | Not measured | Not measured | Not measured |
| Manual corrections per statement | Not measured | Not measured | Not measured |
| Review time per statement        | Not measured | Not measured | Not measured |

---

## 7. Bank and Regional Findings

### Most frequently mentioned banks

| Rank | Bank           | Country | Mentions | Common layout type | Priority notes |
| ---: | -------------- | ------- | -------: | ------------------ | -------------- |
|    1 | Not identified | —       |        0 | —                  | —              |
|    2 | Not identified | —       |        0 | —                  | —              |
|    3 | Not identified | —       |        0 | —                  | —              |
|    4 | Not identified | —       |        0 | —                  | —              |
|    5 | Not identified | —       |        0 | —                  | —              |

Do not choose the first bank-specific parsers until this table contains interview and dataset evidence.

### Languages mentioned

Track:

* English
* Urdu-English
* Arabic-English
* Arabic
* Urdu
* Other regional languages

### Currencies mentioned

Track:

* PKR
* AED
* SAR
* USD
* GBP
* EUR
* Other currencies

---

## 8. File-Type Findings

| File type                    | Mentions | Difficulty reported | MVP priority |
| ---------------------------- | -------: | ------------------- | ------------ |
| Native PDF                   |        0 | Not measured        | Undecided    |
| Scanned PDF                  |        0 | Not measured        | Undecided    |
| Password-protected PDF       |        0 | Not measured        | Undecided    |
| PNG                          |        0 | Not measured        | Undecided    |
| JPG                          |        0 | Not measured        | Undecided    |
| Mixed native and scanned PDF |        0 | Not measured        | Undecided    |

---

## 9. Error Findings

### Most common errors

Track repeated reports of:

* Missing transactions
* Duplicate transactions
* Incorrect dates
* Debit and credit reversal
* Missing decimal points
* Incorrect negative signs
* Broken multiline descriptions
* Incorrect running balances
* Missing opening balance
* Missing closing balance
* OCR confusion between digits and letters
* Repeated page headers treated as transactions
* Transactions split across pages

### Most dangerous errors

Rank errors according to:

1. Financial impact
2. Difficulty of detection
3. Frequency
4. Time required to correct
5. Risk of incorrect accounting import

| Rank | Error type     | Mentions | Financial impact | Detection difficulty | Proposed system response |
| ---: | -------------- | -------: | ---------------- | -------------------- | ------------------------ |
|    1 | Not identified |        0 | Unknown          | Unknown              | Undecided                |

---

## 10. Verification and Reconciliation Findings

Document whether users currently verify:

* Opening balance
* Closing balance
* Running balances
* Total debits
* Total credits
* Transaction count
* Statement period
* Duplicate transactions
* Page continuity
* Missing pages

### Export-blocking expectations

Record how many participants believe export should be blocked for:

| Condition                    | Yes | No | Depends |
| ---------------------------- | --: | -: | ------: |
| Failed reconciliation        |   0 |  0 |       0 |
| Missing transaction date     |   0 |  0 |       0 |
| Missing amount               |   0 |  0 |       0 |
| Possible duplicate           |   0 |  0 |       0 |
| Low-confidence description   |   0 |  0 |       0 |
| Unsupported statement layout |   0 |  0 |       0 |

---

## 11. Review Interface Findings

Track demand for:

* PDF and table split view
* Transaction-to-source highlighting
* Field-level editing
* Confidence indicators
* Low-confidence filtering
* Duplicate warnings
* Reconciliation summary
* Keyboard shortcuts
* Bulk approval
* Correction history
* Export preview
* Right-to-left text support

| Feature                          | Requested by | Not needed by | Priority  |
| -------------------------------- | -----------: | ------------: | --------- |
| PDF and table split view         |            0 |             0 | Undecided |
| Source bounding-box highlighting |            0 |             0 | Undecided |
| Editable transaction table       |            0 |             0 | Undecided |
| Confidence indicators            |            0 |             0 | Undecided |
| Reconciliation summary           |            0 |             0 | Undecided |
| Duplicate warnings               |            0 |             0 | Undecided |

---

## 12. Export Findings

| Export format             | Mentions | Required for MVP | Notes |
| ------------------------- | -------: | ---------------- | ----- |
| CSV                       |        0 | Undecided        |       |
| XLSX                      |        0 | Undecided        |       |
| JSON                      |        0 | Undecided        |       |
| QuickBooks-compatible CSV |        0 | Undecided        |       |
| Xero-compatible CSV       |        0 | Undecided        |       |
| QBO                       |        0 | Undecided        |       |
| OFX                       |        0 | Undecided        |       |
| QFX                       |        0 | Undecided        |       |

The final MVP export list must be based on usage frequency and implementation complexity.

---

## 13. Privacy and Security Findings

Track participant expectations regarding:

* Cloud processing
* Local processing
* Private-cloud deployment
* External AI services
* Account-number masking
* Encryption
* Automatic deletion
* Deletion confirmation
* User access controls
* Tenant isolation
* Audit logs
* Data residency
* Retention periods

| Requirement           | Required | Preferred | Not important | Unknown |
| --------------------- | -------: | --------: | ------------: | ------: |
| Automatic deletion    |        0 |         0 |             0 |       0 |
| Account masking       |        0 |         0 |             0 |       0 |
| No external AI        |        0 |         0 |             0 |       0 |
| Local processing      |        0 |         0 |             0 |       0 |
| Audit history         |        0 |         0 |             0 |       0 |
| Deletion confirmation |        0 |         0 |             0 |       0 |

---

## 14. Commercial Findings

Track:

* Preferred pricing model
* Expected accuracy
* Maximum acceptable review time
* Purchase decision-maker
* Main adoption reason
* Main objection
* Current cost of manual processing
* Current converter costs
* Interest in regional bank support
* Interest in privacy-first processing

### Pricing preferences

| Pricing model       | Mentions |
| ------------------- | -------: |
| Per page            |        0 |
| Per statement       |        0 |
| Per user            |        0 |
| Monthly allowance   |        0 |
| Annual subscription |        0 |
| Usage credits       |        0 |

---

## 15. Repeated Pain Points

Only add a pain point after it has been supported by interview evidence.

| Rank | Pain point     | Number of participants | Severity | Frequency | Product implication |
| ---: | -------------- | ---------------------: | -------- | --------- | ------------------- |
|    1 | Not identified |                      0 | Unknown  | Unknown   | Undecided           |

---

## 16. Product Requirements Emerging from Interviews

Do not treat a requested feature as an approved requirement immediately.

For each candidate requirement, record:

| Candidate requirement | Evidence | Participant count | MVP decision | Reason |
| --------------------- | -------- | ----------------: | ------------ | ------ |
| Not identified        | —        |                 0 | Undecided    | —      |

Possible decisions:

* `MVP`
* `Post-MVP`
* `Rejected`
* `Needs more research`

---

## 17. User Personas

Create personas only after repeated patterns appear.

### Persona 1

* Name: To be defined
* Role:
* Organization:
* Monthly statement volume:
* Main workflow:
* Main pain:
* Required exports:
* Security concerns:
* Success definition:

### Persona 2

* Name: To be defined
* Role:
* Organization:
* Monthly statement volume:
* Main workflow:
* Main pain:
* Required exports:
* Security concerns:
* Success definition:

### Persona 3

* Name: To be defined
* Role:
* Organization:
* Monthly statement volume:
* Main workflow:
* Main pain:
* Required exports:
* Security concerns:
* Success definition:

Personas must be based on evidence and must not be invented from assumptions.

---

## 18. Primary Segment Decision

Complete after interviews are analyzed.

* Selected primary segment:
* Evidence:
* Statement volume:
* Most important pain:
* Most important export:
* Main purchase reason:
* Main security requirement:
* Reasons other segments were deprioritized:

Current decision:

`Not selected`

---

## 19. Research Conclusions

This section should answer:

1. Is the problem frequent enough to justify development?
2. Which users experience the greatest pain?
3. Which banks should be supported first?
4. Which file types belong in the MVP?
5. Which exports belong in the MVP?
6. What accuracy is required?
7. What must block export?
8. Which security requirements are mandatory?
9. Is regional multilingual support commercially important?
10. Is privacy the main differentiator or a baseline requirement?

Current conclusion:

`Insufficient evidence — interviews not yet completed`

---

## 20. Status Rule

This document must not state that user research is complete until:

* At least 10 relevant participants have been interviewed
* Notes have been anonymized
* Quantitative summaries have been updated
* Repeated patterns have been identified
* The initial primary segment has been selected
* Bank and export priorities have supporting evidence
* Security expectations have been documented
* Contradictory findings have been recorded
