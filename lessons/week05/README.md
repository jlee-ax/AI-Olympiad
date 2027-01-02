# 5주차 · 군집화와 차원 축소

**개정판 R5**의 수업용과 필수 자습용은 각각 별도의 노트북입니다. PDF에서 수식과 그림을 읽고, 같은 제목의 노트북에서 예제를 실행하고 답안을 작성할 수 있습니다. HTML은 내려받은 뒤 브라우저에서 열면 인터넷 연결 없이 읽을 수 있습니다.

## 학생용

| 교안 | 내용 | 읽기 | 실습 |
|---|---|---|---|
| 수업 · 01–05 | K-평균의 목적함수와 갱신, 군집 수 선택, 정사영과 주성분 분석 | [PDF](R5/week05_clustering.pdf) · [HTML](R5/week05_clustering.html) | [노트북](R5/week05_clustering.ipynb) |
| 필수 자습 · 06–15 | 초기화와 표준화, 차원 제약과 예측, 이웃 보존, 밀도·계층·그래프 기반 군집화 | [PDF](R5/week05_dimension_reduction.pdf) · [HTML](R5/week05_dimension_reduction.html) | [노트북](R5/week05_dimension_reduction.ipynb) |

**군집 수와 엘보 방법**은 수업용 3쪽과 자습용 5–6쪽에서 다룹니다. 자습용 31쪽에서는 군집 수에 따른 제곱합을 직접 계산하고 중심 하나를 추가하는 비용에 따라 선택이 달라지는 이유를 분석합니다.

노트북은 각각 새 커널에서 첫 셀부터 순서대로 실행합니다. 검증에 사용한 환경은 Python 3.12, NumPy 2.3.5, Matplotlib 3.10.8, scikit-learn 1.8.0, umap-learn 0.5.11입니다.

## 교사용 해설

| 해설 | 읽기 | 실행 |
|---|---|---|
| 수업 · 01–05 | [PDF](R5/week05_class_teacher.pdf) · [HTML](R5/week05_class_teacher.html) | [노트북](R5/week05_class_teacher.ipynb) |
| 자습 · 06–15 및 군집 수 선택 실습 | [PDF](R5/week05_study_teacher.pdf) · [HTML](R5/week05_study_teacher.html) | [노트북](R5/week05_study_teacher.ipynb) |

## 별도 복습 문제와 이전 판

[복습 문제 은행](review/)은 교안의 01–15번과 별개의 자료입니다. 이 폴더 바로 아래에 있는 기존 교안 세 권은 복습 문제의 출처를 확인할 수 있도록 원래 경로에 보존했습니다. 개정판 네 권은 [R5 폴더](R5/)에 있습니다.
