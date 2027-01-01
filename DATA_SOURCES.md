# DATA_SOURCES — 검토용 데모 v3.4 문제은행의 출처와 확인 범위

- 문제은행: `data/question_bank.json` · 버전 `3.4-review-demo-2026-12-30` · **184문항**, 분야 15개
- 구성: 이번에 새로 쓴 문항 169개 + v3.0에서 이용 조건을 확인해 다시 쓴 문항 15개
- 모든 문항의 검토 상태는 `draft_unreviewed`(AI 초안·외과 전문의 검토 전)입니다. 어떤 문항도 전문가 검토 완료로 표시하지 않았습니다.
- 교재(교수님 제공 PDF) 근거 문항, 교재 사진 유래 문항, 족보, 크롤링 자료는 넣지 않았습니다. 뺀 문항과 이유는 `검토자료/검토목록_공유데모제외.csv`에 있습니다.

## 분야별 문항 수

| 분야 | 문항 수 |
|---|---|
| 수액·전해질 | 4 |
| 외상·출혈 | 29 |
| 수술 부위·연부조직 감염 | 15 |
| 복강 내 감염·C. difficile | 16 |
| 상처 치유 | 5 |
| 급성 충수염 | 16 |
| 담낭·담도 | 13 |
| 장폐색·대장 응급 | 18 |
| 게실염 | 10 |
| 급성 췌장염 | 11 |
| 위·식도 응급 | 14 |
| 탈장 | 7 |
| 급성 장간막 허혈 | 9 |
| 항문직장 응급 | 11 |
| 수술 후 통증 | 6 |
| 합계 | 184 |

## 문항을 만든 방법

1. PMC에 공개된 지침 원문(XML)을 NCBI E-utilities로 내려받아 섹션별로 읽었습니다. 라이선스는 원문 XML의 `license` 표기(CC BY 4.0)에서 확인했습니다.
2. 권고 문장을 바탕으로 가상 환자 상황, 선택지 5개, 정답 해설, 오답 해설을 한국어로 **새로 썼습니다.** 지침의 문장·표·그림, 다른 시험 문제나 해설은 옮기지 않았습니다.
3. 각 근거는 원문을 옮기지 않은 한국어 요약이며, 위치는 `짧은 출처 · 원문 섹션 경로 · 권고 번호`로 적었습니다. 온라인 지침에는 인쇄 쪽수가 없어 쪽수는 적지 않았습니다(지어내지 않음).
4. 근거 위치 확인: 영문 검색어(원문에서 짧게 뽑은 구절)가 실제로 그 섹션에 있는지, 권고 번호가 그 구절 가까이에 있는지를 스크립트로 확인했습니다. 결과는 `검토자료/evidence_check_oa.csv`에 있습니다. **의미가 맞는지는 사람이 확인해야 합니다.**
   - 권고 번호까지 확인된 근거 112개, 번호 없이 섹션만 확인한 근거 411개, 실패 0개
5. 기계 점검(`검토자료/qc_report.json`): 형식·참조 무결성, 같은 선택지 문구, "모두 옳다"류 선택지, 정답 선택지의 근거 연결, 오답 해설 누락, 같은 분야 안의 지문·정답 유사도, 정답 근거 공유 여부, 정답 번호 분포.
   - 문제(problems) 0건, 사람이 볼 중복 의심 6건, 문장 틀만 비슷한 경고 32건
   - 정답 번호 분포: 1번 37, 2번 38, 3번 37, 4번 36, 5번 36
   - 근거가 직접 연결되지 않은 오답 선택지가 있는 문항 69개(일반 원리로 배제하며, 해설에 그렇게 밝힘)
6. 정답이 하나로 읽히도록, 작성할 때 오답마다 틀린 이유를 따로 쓰고 가능한 곳은 근거에 연결했습니다. 정답과 해설이 같은 근거를 가리키는지도 함께 맞췄습니다. 이는 작성자(AI)의 자기 점검이며, 별도 사람의 독립 검토나 외과 전문의 검토는 아직 하지 않았습니다.

## 출처 목록

| ID | 자료 | 저자·학술지·연도 | 식별자 | 이용 조건(확인한 범위) | 쓰인 문항 수 |
|---|---|---|---|---|---|
| SRC-PMC7386163 | Diagnosis and treatment of acute appendicitis: 2020 update of the WSES Jerusalem guidelines | Di Saverio Salomone 외 · World Journal of Emergency Surgery : WJES · 2020; 15:27 | doi:10.1186/s13017-020-00306-3 · PMC7386163 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 16 |
| SRC-PMC6567462 | 2019 WSES guidelines for the management of severe acute pancreatitis | Leppäniemi Ari 외 · World Journal of Emergency Surgery : WJES · 2019; 14:27 | doi:10.1186/s13017-019-0247-0 · PMC6567462 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 11 |
| SRC-PMC8447593 | Anorectal emergencies: WSES-AAST guidelines | Tarasconi Antonio 외 · World Journal of Emergency Surgery : WJES · 2021; 16:48 | doi:10.1186/s13017-021-00384-x · PMC8447593 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 11 |
| SRC-PMC5504840 | The management of intra-abdominal infections from a global perspective: 2017 WSES guidelines for management of intra-abdominal infections | Sartelli Massimo 외 · World Journal of Emergency Surgery : WJES · 2017; 12:29 | doi:10.1186/s13017-017-0141-6 · PMC5504840 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 10 |
| SRC-PMC6295010 | 2018 WSES/SIS-E consensus conference: recommendations for the management of skin and soft-tissue infections | Sartelli Massimo 외 · World Journal of Emergency Surgery : WJES · 2018; 13:58 | doi:10.1186/s13017-018-0219-9 · PMC6295010 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 10 |
| SRC-PMC7206757 | 2020 update of the WSES guidelines for the management of acute colonic diverticulitis in the emergency setting | Sartelli Massimo 외 · World Journal of Emergency Surgery : WJES · 2020; 15:32 | doi:10.1186/s13017-020-00313-4 · PMC7206757 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 10 |
| SRC-PMC5562999 | Splenic trauma: WSES classification and guidelines for adult and pediatric patients | Coccolini Federico 외 · World Journal of Emergency Surgery : WJES · 2017; 12:40 | doi:10.1186/s13017-017-0151-4 · PMC5562999 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 9 |
| SRC-PMC6090779 | 2017 WSES guidelines on colon and rectal cancer emergencies: obstruction and perforation | Pisano Michele 외 · World Journal of Emergency Surgery : WJES · 2018; 13:36 | doi:10.1186/s13017-018-0192-3 · PMC6090779 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 9 |
| SRC-PMC6947898 | Perforated and bleeding peptic ulcer: WSES guidelines | Tarasconi Antonio 외 · World Journal of Emergency Surgery : WJES · 2020; 15:3 | doi:10.1186/s13017-019-0283-9 · PMC6947898 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 9 |
| SRC-PMC7643471 | 2020 World Society of Emergency Surgery updated guidelines for the diagnosis and treatment of acute calculus cholecystitis | Pisano Michele 외 · World Journal of Emergency Surgery : WJES · 2020; 15:61 | doi:10.1186/s13017-020-00336-x · PMC7643471 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 9 |
| SRC-PMC9580452 | Acute mesenteric ischemia: updated guidelines of the World Society of Emergency Surgery | Bala Miklosh 외 · World Journal of Emergency Surgery : WJES · 2022; 17:54 | doi:10.1186/s13017-022-00443-x · PMC9580452 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 9 |
| SRC-PMC5545868 | 2017 update of the WSES guidelines for emergency repair of complicated abdominal wall hernias | Birindelli Arianna 외 · World Journal of Emergency Surgery : WJES · 2017; 12:37 | doi:10.1186/s13017-017-0149-y · PMC5545868 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 7 |
| SRC-PMC6886230 | Kidney and uro-trauma: WSES-AAST guidelines | Coccolini Federico 외 · World Journal of Emergency Surgery : WJES · 2019; 14:54 | doi:10.1186/s13017-019-0274-x · PMC6886230 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 7 |
| SRC-PMC5241998 | Pelvic trauma: WSES classification and guidelines | Coccolini Federico 외 · World Journal of Emergency Surgery : WJES · 2017; 12:5 | doi:10.1186/s13017-017-0117-6 · PMC5241998 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 6 |
| SRC-PMC6006983 | Bologna guidelines for diagnosis and management of adhesive small bowel obstruction (ASBO): 2017 update of the evidence-based guidelines from the world society of emergency surgery ASBO working group | ten Broek Richard P. G. 외 · World Journal of Emergency Surgery : WJES · 2018; 13:24 | doi:10.1186/s13017-018-0185-2 · PMC6006983 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 6 |
| SRC-PMC6394026 | 2019 update of the WSES guidelines for management of Clostridioides (Clostridium) difficile infection in surgical patients | Sartelli Massimo 외 · World Journal of Emergency Surgery : WJES · 2019; 14:8 | doi:10.1186/s13017-019-0228-3 · PMC6394026 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 6 |
| SRC-PMC6544956 | Esophageal emergencies: WSES guidelines | Chirica Mircea 외 · World Journal of Emergency Surgery : WJES · 2019; 14:26 | doi:10.1186/s13017-019-0245-2 · PMC6544956 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 6 |
| SRC-PMC9494880 | Postoperative pain management in non-traumatic emergency general surgery: WSES-GAIS-SIAARTI-AAST guidelines | Coccolini Federico 외 · World Journal of Emergency Surgery : WJES · 2022; 17:50 | doi:10.1186/s13017-022-00455-7 · PMC9494880 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 6 |
| SRC-GONZALEZ2016 | Wound healing - A literature review | Gonzalez ACO, Costa TF, Andrade ZA, Medrado ARAP · Anais Brasileiros de Dermatologia 2016;91(5):614–620 · 2016 | doi:10.1590/abd1806-4841.20164741; PMC5087220 | Creative Commons Attribution Non-Commercial (페이지 표기, 버전 번호 없음) | 5 |
| SRC-PMC7106618 | Liver trauma: WSES 2020 guidelines | Coccolini Federico 외 · World Journal of Emergency Surgery : WJES · 2020; 15:24 | doi:10.1186/s13017-020-00302-7 · PMC7106618 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 5 |
| SRC-PMC8190978 | 2020 WSES guidelines for the detection and management of bile duct injury during cholecystectomy | de’Angelis Nicola 외 · World Journal of Emergency Surgery : WJES · 2021; 16:30 | doi:10.1186/s13017-021-00369-w · PMC8190978 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 5 |
| SRC-WHO-SSI2018 | Global guidelines for the prevention of surgical site infection, second edition | World Health Organization · WHO, Geneva · 2018 (2018-12-01 게시) | ISBN 978-92-4-155047-5 | CC BY-NC-SA 3.0 IGO (WHO 출판물 페이지에서 확인) | 4 |
| SRC-PMC10186802 | WSES consensus guidelines on sigmoid volvulus management | Tian Brian W. C. A. 외 · World Journal of Emergency Surgery : WJES · 2023; 18:34 | doi:10.1186/s13017-023-00502-x · PMC10186802 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 3 |
| SRC-SP-HYPONA | Hyponatremia (StatPearls) | Rout P, Afzal M · StatPearls Publishing (NCBI Bookshelf) · 최종 업데이트 2026-06-19 (페이지 표기) | NCBI Bookshelf NBK470386 | CC BY-NC-ND 4.0 (페이지의 Copyright 항목에서 확인) | 3 |
| SRC-SP-HYPERK | Hyperkalemia (StatPearls) | Simon LV, Rout P · StatPearls Publishing (NCBI Bookshelf) · 최종 업데이트 2025-12-01 (페이지 표기) | NCBI Bookshelf NBK470284 | CC BY-NC-ND 4.0 (페이지의 저작권 표기에서 확인) | 2 |
| SRC-EUTRAUMA2023 | The European guideline on management of major bleeding and coagulopathy following trauma: sixth edition | Rossaint R, et al. · Critical Care 2023;27:80 · 2023 | doi:10.1186/s13054-023-04327-7; PMC9977110 | CC BY 4.0 (출판사 PDF 첫 쪽의 라이선스 문구를 검색 결과로 확인) | 1 |
| SRC-NHSN-SSI2026 | Surgical Site Infection (SSI) Event — NHSN Patient Safety Component Manual, Chapter 9 | CDC National Healthcare Safety Network · U.S. CDC · January 2026 판 | pscmanual/9pscssicurrent.pdf | 문서 자체에는 이용 조건 표기 없음. CDC 웹사이트 정책 페이지(cdc.gov/other/agencymaterials.html)는 대부분의 CDC 자료가 공공 영역이라 허가 없이 사용 가능하다고 밝히며, 출처 표기·기관 보증 아님 고지·실질 내용 변경 금지를 요청함. | 1 |
| SRC-PMC12087068 | Meta-analysis of the optimal needle length and decompression site for tension pneumothorax and consensus recommendations on current ATLS and ETC guidelines | Ahmad Suhaib J. S. 외 · World Journal of Emergency Surgery : WJES · 2025; 20:39 | doi:10.1186/s13017-025-00613-7 · PMC12087068 | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) — PMC 원문 XML의 라이선스 표기에서 확인 | 1 |

## 이용 조건 메모

- CC BY 4.0 자료: 출처를 밝히면 재사용·변경이 허용됩니다. 앱의 "연결된 근거 자료" 탭과 이 문서에 출처를 표시했습니다.
- v3.0에서 다시 쓴 문항 가운데 StatPearls(CC BY-NC-ND 4.0), WHO SSI 지침(CC BY-NC-SA 3.0 IGO), Gonzalez 2016(CC BY-NC) 근거 문항은 **비영리** 조건이 있습니다. 이 데모는 비영리 교육·검토용입니다. 상업적으로 쓰려면 이 문항들을 빼야 합니다. ND 조건 자료는 원문을 고쳐 배포하지 않도록 근거를 원문 인용 없이 요약만 두었습니다.
- CDC NHSN 자료는 문서 자체에 이용 조건 표기가 없고, CDC 웹사이트 정책 페이지 기준으로 판단했습니다(v3.0 기록).
- 지침의 최신성(이후 개정 여부)은 확인하지 않았습니다. 일부 지침은 2017~2019년판입니다.

## 공유 데모에서 뺀 문항

- 모두 128개: 기존 문항 8, 교재 근거 AI 초안 120
- 이유: 출처의 이용 범위가 확인되지 않았거나(교재 사진 유래, CC 표기 없는 학술지), 교수님 제공 교재를 근거로 만든 내부용이라 웹 재배포 권한을 가정할 수 없거나, 근거 보완이 필요한 문항.
