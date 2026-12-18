# Classification eval: always-other-baseline

Run on 2026-12-18 02:40 with `always_other` over 184 files.

- **Accuracy:** 0.147
- **Macro F1:** 0.018 (every type counts the same, however rare)

## Per type

| Type | Precision | Recall | F1 | Support |
| --- | --- | --- | --- | --- |
| receipt | 0.000 | 0.000 | 0.000 | 8 |
| invoice | 0.000 | 0.000 | 0.000 | 8 |
| bill | 0.000 | 0.000 | 0.000 | 8 |
| bank_statement | 0.000 | 0.000 | 0.000 | 10 |
| payslip | 0.000 | 0.000 | 0.000 | 11 |
| travel_booking | 0.000 | 0.000 | 0.000 | 27 |
| ticket | 0.000 | 0.000 | 0.000 | 9 |
| id_document | 0.000 | 0.000 | 0.000 | 9 |
| tax_form | 0.000 | 0.000 | 0.000 | 8 |
| contract | 0.000 | 0.000 | 0.000 | 9 |
| document | 0.000 | 0.000 | 0.000 | 35 |
| screenshot | 0.000 | 0.000 | 0.000 | 7 |
| photo | 0.000 | 0.000 | 0.000 | 8 |
| other | 0.147 | 1.000 | 0.256 | 27 |

## Confusion matrix

Rows are the real type, columns what the classifier answered.

| Real \ answered | receipt | invoice | bill | bank_statement | payslip | travel_booking | ticket | id_document | tax_form | contract | document | screenshot | photo | other |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| receipt | . | . | . | . | . | . | . | . | . | . | . | . | . | 8 |
| invoice | . | . | . | . | . | . | . | . | . | . | . | . | . | 8 |
| bill | . | . | . | . | . | . | . | . | . | . | . | . | . | 8 |
| bank_statement | . | . | . | . | . | . | . | . | . | . | . | . | . | 10 |
| payslip | . | . | . | . | . | . | . | . | . | . | . | . | . | 11 |
| travel_booking | . | . | . | . | . | . | . | . | . | . | . | . | . | 27 |
| ticket | . | . | . | . | . | . | . | . | . | . | . | . | . | 9 |
| id_document | . | . | . | . | . | . | . | . | . | . | . | . | . | 9 |
| tax_form | . | . | . | . | . | . | . | . | . | . | . | . | . | 8 |
| contract | . | . | . | . | . | . | . | . | . | . | . | . | . | 9 |
| document | . | . | . | . | . | . | . | . | . | . | . | . | . | 35 |
| screenshot | . | . | . | . | . | . | . | . | . | . | . | . | . | 7 |
| photo | . | . | . | . | . | . | . | . | . | . | . | . | . | 8 |
| other | . | . | . | . | . | . | . | . | . | . | . | . | . | 27 |

## Wrong answers (20 of 157)

| File | Category | Real | Answered |
| --- | --- | --- | --- |
| Receipt-98696.pdf | receipt | receipt | other |
| Invoice-INV-2026-0107.pdf | invoice | invoice | other |
| Screenshot 2026-11-08 at 10.00.08.png | utility_bill | bill | other |
| eStatement_2026-11.pdf | bank_statement | bank_statement | other |
| Payslip_2026_04.pdf | payslip | payslip | other |
| BoardingPass_5E227S.pdf | boarding_pass | travel_booking | other |
| Screenshot 2026-02-22 at 14.48.42.png | hotel_booking | travel_booking | other |
| Car_Rental_HZVRDR.pdf | car_rental | travel_booking | other |
| Ticket_4896383465.pdf | event_ticket | ticket | other |
| Meeting notes 2026-09-12.docx | word_document | document | other |
| Budget February 2026.csv | spreadsheet | document | other |
| Hiring (draft).pdf | slide_deck | document | other |
| Lisa_Keith_Resume.docx | resume | document | other |
| IMG_4114.jpg | id_scan | id_document | other |
| IMG_7691.jpg | tax_form | tax_form | other |
| Rental agreement final.docx | contract | contract | other |
| Screenshot 2026-02-23 at 16.46.12.png | screenshot | screenshot | other |
| IMG_7232.jpg | photo | photo | other |
| IMG_9837.jpg | payslip | payslip | other |
| Website redesign (draft).pptx | slide_deck | document | other |
