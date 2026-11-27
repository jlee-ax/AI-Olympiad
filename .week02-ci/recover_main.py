from pathlib import Path
import json

root = Path.cwd()
source = root / "lessons/week02/build_week02.py"
code = source.read_text()
def change(previous, revised):
    global code
    if code.count(previous) != 1:
        raise ValueError(previous[:100])
    code = code.replace(previous, revised)

change("### 자료 계약 → 분할 → 훈련 통계 → 예측 → 평가\n\n새로 만든 센서 기록으로 모델이 **처음 보는 개체**의 이상 여부를 예측합니다. 각 행의 뜻과 예측 시점에 보이는 열을 정하고, 독립된 개체를 나눈 뒤, 알려진 훈련 행으로만 결측을 채우고 표준화를 배웁니다. 고정 규칙과 기준 모델의 예측을 혼동행렬로 확인하고, 행별 점수와 개체별 점수의 차이도 계산합니다.", """같은 예측 결과라도 **무엇을 한 단위로 채점하느냐**에 따라 선택할 모델이 달라질 수 있습니다. 이번 주에는 문제의 입력과 정답이 언제 주어지는지 확인하고, 훈련에 쓸 자료를 정한 다음, 명세가 요구하는 점수로 두 후보를 비교합니다.""")
change("4. 양성 기준을 정해 TP/FP/FN/TN과 정확도·정밀도·재현율을 계산하고 분모 0을 해석한다.\n5. 새 자료에서 같은 결정을 이유와 함께 독립적으로 적용한다.", """4. 혼동행렬과 0–1 손실을 계산하고, 지표마다 어떤 행을 분모로 세는지 설명한다.
5. 새 명세에 맞춰 행과 개체 중 어느 단위로 채점할지 정하고, 선택한 후보로 정답 없이 예측한다.""")
change("전문가의 판정은 예측 **후**에만 정답으로 확인됩니다. 같은 개체가 여러 번 등장할 수 있습니다.", """전문가 판정은 예측 후에 도착합니다. 예를 들어 시각 3에 측정했더라도 판정이 시각 6에 도착하면, 시각 5에 모델을 학습할 때는 그 행을 정답 있는 훈련 자료로 쓸 수 없습니다. 이미 수집된 검증 정답은 예측을 채점할 때만 씁니다. 같은 개체가 여러 번 등장할 수 있습니다.""")
change("작은 합성 자료는 안정적인 성능 추정용이 아닙니다.", "작은 합성 자료로 실제 성능을 추정하기는 어렵습니다.")
change("## 3. 양성을 정하고 예측을 셉니다 · 비코딩", "## 3. 혼동행렬과 분류 손실")
change("**참/거짓은 정답과 맞는지**, 양성/음성은 **예측이 어느 쪽인지**를 나타냅니다.", "TP와 TN은 실제 라벨과 예측이 일치한 경우, FP와 FN은 일치하지 않은 경우입니다. 양성과 음성은 실제 라벨에도, 예측 라벨에도 쓰는 이름입니다.")
change("**직접 해보기**: 예측을 종이에 표시하고 네 칸과 세 분수를 다시 구하세요. 이후 위 예측 중 d1만 `-1`로 고치면 무엇이 바뀌나요? 실제 정답이 `0` 미상인 행을 정답 비교에 포함하면 무엇을 모른 채 맞고 틀림을 정하게 되나요?", """한 행의 **0–1 손실**은 맞히면 0, 틀리면 1입니다. 위 네 행의 손실은 `[0, 1, 1, 1]`이므로 평균 손실은 $3/4$입니다. 같은 행을 같은 가중치로 비교하면 평균 0–1 손실은 $1-\\text{정확도}$입니다. 손실은 작을수록 좋고 정확도는 클수록 좋습니다. 학습에서 줄이는 손실과 검증에서 후보를 고르는 점수는 각각 정합니다. 3주차에는 수치 예측에서 오차의 크기를 반영하는 손실을 배웁니다.

**직접 해보기**: d1의 예측을 `-1`로 바꾸고 혼동행렬과 평균 0–1 손실을 다시 구하세요. 실제 정답이 미상인 행에는 이 손실을 계산할 수 있을까요?""")
change('print("정답이 알려진 행 수:", known.sum())', '''print("정답이 알려진 행 수:", known.sum())
known_losses = (truth_with_unknown[known] != predictions[known]).astype(int)
print("행별 0–1 손실:", known_losses.tolist(), "평균:", known_losses.mean())
assert np.isclose(known_losses.mean(), 1 - (truth_with_unknown[known] == predictions[known]).mean())''')
change("어느 하나가 언제나 옳지는 않습니다. 문제의 채점 단위와 분모를 확인하세요.", """행별 정확도는 개체별 정확도를 각 개체의 행 비율 $n_g/\\sum_h n_h$로 가중한 평균입니다. 개체별 평균의 가중치는 모두 $1/G$입니다. 모든 개체의 행 수가 같으면 두 수식은 같아집니다. 두 후보를 각각 계산할 때는 **같은 검증 행과 같은 평가 단위**를 사용하세요.""")
change("원문에서는 훈련과 공개 test에 같은 여섯 로봇이 등장하고 행은 시간 순서의 에피소드가 아닌 독립 snapshot입니다.", "훈련과 공개 평가에 같은 여섯 로봇이 등장합니다. 각 행은 독립적으로 제공되는 한 시점의 관측입니다.")
change("따라서 이 원문을 이 교안의 새 개체 분할이나 보충의 시계열 예측으로 해석하지 않습니다.", """문제에서 요구하는 출력은 입력 순서대로 각 행의 다음 행동 번호를 쓴 JSON 목록입니다. 공개 개발 파일에는 정답이 있지만, 채점 실행에서 받는 숨은 평가 파일에는 정답이 없습니다. 훈련할 때 읽을 정답과 예측을 제출할 때 읽을 입력을 구별해야 합니다.""")
change("## 6. 두 명세를 읽고 혼자 해결하기", "## 6. 두 명세로 분할과 채점 방법 결정하기")
change("표의 정답은 각 시각 뒤에 도착하며, 5까지의 정답은 학습 전에 모두 도착합니다. 여덟 행을 훈련과 검증에 빠짐없이 배정하세요.", """표에서 시각 5 전의 네 행은 정답이 모두 시각 5까지 도착했습니다. 별도 기록 a3은 A에서 시각 3에 측정했고 `x=100`이지만, 정답은 시각 6에 도착합니다. 학습 시각에 쓸 수 있는 기록과 검증에 쓸 기록을 각각 고르세요.""")
change("점수는 검증에서 **실제 이상 행 중 이상을 찾아낸 비율**입니다.", "채점에서 네 기기는 각각 같은 비중을 가집니다. 기기 안의 행은 똑같이 셉니다.")
change("| rY | R | Y | 4 | -1 |", """| rY | R | Y | 4 | -1 |
| rY2 | R | Y | 6 | -1 |
| rY3 | R | Y | 7 | -1 |
| rY4 | R | Y | 8 | -1 |
| rY5 | R | Y | 2 | -1 |""")
change("| tY | T | Y | 8 | -1 |", "| tY | T | Y | 8 | +1 |")
change("| uY | U | Y | 결측 | -1 |", "| uY | U | Y | 결측 | +1 |")
change("""**선택형 1.** 어떤 별도 자료에서 라벨 `0`이 판정 미상이라면, 이 지도학습 예제에서 `-1,+1,0` 중 정답이 알려진 라벨은?
- 가. `-1,+1`  나. `-1,0`  다. `0,+1`  라. 세 종류 모두

**선택형 2.** TP=2, FN=1, FP=3, TN=4일 때 재현율은?
- 가. 2/3  나. 2/5  다. 2/10  라. 4/7

**짧은 서술.** 후보 둘을 비교할 때 같은 검증 행을 쓰고 선택한 설정을 고정해야 하는 이유를 설명하세요.

""","")
change("각 명세의 예측 대상, 사용할 수 있는 입력, 훈련·검증 행 ID를 쓰세요. 명세 가에서 기기와 시간 조건을 코드로 확인하고, 명세 나에서 기기 ID가 양쪽에 등장하는 것이 무엇을 평가하는지 설명하세요. 서로 다른 합당한 분할이 가능한 새 자료라면 이유를 밝히세요.", """명세별로 예측 대상, 사용할 입력, 훈련·검증 행 ID를 쓰세요. 가에서 a3을 어디에 둘지 판단하고, 만약 a3 정답이 정확히 시각 5에 도착하면 어떤 값이 달라지는지 확인하세요. 나에서 같은 기기가 양쪽에 등장하는 이유를 설명하세요.""")
change("같은 검증 ID 순서로 K와 R의 예측, 혼동행렬과 정확도·재현율을 구하세요. 각 명세가 요구한 점수로 후보를 선택하고 고정하세요. 선택 이유와 사용한 분모를 쓰고 손계산을 코드와 비교하세요.", """같은 검증 행에 K와 R을 적용해 혼동행렬을 만드세요. 명세가 요구한 점수를 계산해 각 후보를 선택하세요. 명세 나의 같은 예측 파일을 모든 **행**에 같은 비중을 두어 다시 채점하면 어느 후보가 선택되나요? 두 집계에서 분자와 분모를 쓰고 손계산을 코드와 비교하세요. 명세 가에서 선택한 후보의 평균 0–1 손실도 구하세요.""")
change("명세 나의 검증에 실제 이상이 하나도 없다면 요구 점수를 계산하고 후보를 순위 매길 수 있나요? 불가능하거나 정의되지 않는 경우 그 이유를 쓰세요.", """명세 나에서 U의 검증 행이 하나도 없다면 네 기기의 점수를 지금 자료로 모두 계산할 수 있는지 설명하세요. 관측된 세 기기의 평균을 냈다면 어떤 점수라고 써야 할까요?""")
change("이 노트북은 **측정 직후**에 그 측정값을 사용할 수 있는 계약이고, 보충은 **측정 전**에 예측하므로 같은 시각의 측정값을 쓸 수 없습니다. 계약이 달라진 것이며 어느 규칙을 모든 과제에 적용할 수는 없습니다.", """본문의 문제는 측정값을 받은 직후에 예측합니다. 보충편에서는 아직 측정하지 않은 시점의 값을 예측합니다. 각 요청에서 실제로 도착한 과거 관측을 고르고, 여러 시점의 예측을 한꺼번에 요청했을 때 어떤 관측을 더 이상 쓸 수 없는지 비교합니다.""")
change("국내 페이지는 IOAI 2026 기준으로 표시합니다. 이 단원은 전처리·평가·혼동행렬의 선수 연결에 초점을 둡니다.", "2027 기준의 데이터 사이언스 기초와 손실 함수 항목을 참고했습니다. 0–1 손실을 계산한 뒤 후속 주차에서 회귀와 신경망의 손실을 학습합니다.")
change("https://raw.githubusercontent.com/IOAI-official/IOAI-2026/main/Individual-Contest/2_Robot_Chasing/statement.md", "https://raw.githubusercontent.com/IOAI-official/IOAI-2026/d14eb7f88be370ca7a4c1a2d088f4abad3c1e363/Individual-Contest/2_Robot_Chasing/statement.md")
source.write_text(code)

p = root / "curriculum/course-task-readings.json"
readings = json.loads(p.read_text())
readings["robot_chasing"] = {
    "locator": "https://raw.githubusercontent.com/IOAI-official/IOAI-2026/d14eb7f88be370ca7a4c1a2d088f4abad3c1e363/Individual-Contest/2_Robot_Chasing/statement.md",
    "text": "IOAI 2026 individual task Robot Chasing, Task, Dataset, Output and Scoring. The training data and public evaluation include the same six robots. Rows are independent snapshots with no observation or action history. The hidden evaluation directory provides observations and does not provide labels. Every input row requires one action in input order. Scoring averages the six per-robot accuracies. The public set has exactly 600 rows per robot, so the row and robot averages coincide there. Unequal classroom group sizes expose the effect of choosing the wrong denominator; they are an adaptation, not a claim about the contest test set.",
}
p.write_text(json.dumps(readings, ensure_ascii=False, indent=2) + "\n")

p = root / "curriculum/course-harness.json"
old = p.read_text()
item = json.dumps({
    "file": "curriculum/course-task-readings.json", "key": "robot_chasing",
    "locator": readings["robot_chasing"]["locator"], "provenance": "primary_reading_note",
}, indent=2).replace("\n", "\n    ")
assert old.count('    "concepts": {') == 1
old = old.replace('    "concepts": {', '    "robot_chasing": ' + item + ',\n    "concepts": {')
needle = '        "metrics",\n        "icons"\n'
assert old.count(needle) == 1
old = old.replace(needle, '        "metrics",\n        "icons",\n        "robot_chasing"\n')
assert json.loads(old)["weeks"][1]["sources"][-1] == "robot_chasing"
p.write_text(old)

code = source.read_text()
change("시각 3에 측정했고 `x=100`이지만, 정답은 시각 6에 도착합니다.", "시각 3에 측정했고 `x=100`입니다. 이 행의 정상 판정(`-1`)은 시각 6에 도착합니다.")
change("보충편에서는 아직 측정하지 않은 시점의 값을 예측합니다.", "보충편에서는 측정 전에 해당 시각의 이상 여부를 예측합니다.")
change('known_train = train[train["label"].isin([-1, 1])].copy()', """# 정답 도착 시각을 따로 기록합니다. 훈련을 마치는 시각은 5입니다.
label_arrivals = {"a1": 2, "a2": 3, "b1": 4, "b2": 5}
arrived_by_cutoff = train["row_id"].map(label_arrivals).le(5)
known_train = train[arrived_by_cutoff & train["label"].isin([-1, 1])].copy()""")
change('group_example = pd.DataFrame({', '''def evaluation_accuracy(rows, unit):
    table = pd.DataFrame(rows, columns=["group", "truth", "prediction"])
    correct = table["truth"].eq(table["prediction"])
    if table.empty:
        raise ValueError("정답이 있는 평가 행이 필요합니다.")
    if unit == "sample":
        return float(correct.mean())
    if unit == "group":
        return float(correct.groupby(table["group"]).mean().mean())
    raise ValueError("채점 단위는 sample 또는 group입니다.")

group_example = pd.DataFrame({''')
change('assert np.isclose(group_accuracy["mean"].mean(), .4)', '''assert np.isclose(group_accuracy["mean"].mean(), .4)
rows_for_scoring = list(zip(group_example["robot"], [1] * len(group_example), group_example["correct"]))
assert np.isclose(evaluation_accuracy(rows_for_scoring, "sample"), 2 / 3)
assert np.isclose(evaluation_accuracy(rows_for_scoring, "group"), .4)''')
source.write_text(code)

p = Path("lessons/week02/teacher_validate_contracts.py")
s = p.read_text()
s = s.replace('prompt = "".join(book["cells"][19]["source"])', 'prompt = "".join(next(cell["source"] for cell in book["cells"] if cell["id"] == "823ff075"))')
s = s.replace('"rX", "rY", "sX", "sY", "tX", "tY", "uX", "uY",', '"rX", "rY", "rY2", "rY3", "rY4", "rY5", "sX", "sY", "tX", "tY", "uX", "uY",')
s = s.replace('assert len(rows) == 16', 'assert len(rows) == 20')
s = s.replace('b_val = ["rY", "sY", "tY", "uY"]', 'b_val = ["rY", "rY2", "rY3", "rY4", "rY5", "sY", "tY", "uY"]')
start, end = s.index("assert a_pred == b_pred"), s.index("assert [-1, -1]")
s = s[:start] + '''assert a_pred == {"K": [-1] * 4, "R": [1] * 4}
assert b_pred == {"K": [-1] * 8, "R": [1, 1, 1, 1, -1, 1, 1, 1]}
assert a_scores == {"K": (0.75, 0.0), "R": (0.25, 1.0)}
assert b_scores == {"K": (0.625, 0.0), "R": (0.5, 1.0)}


def group_scores(ids, predictions):
    groups = {}
    for rid, pred in zip(ids, predictions, strict=True):
        group, _, _, actual = rows[rid]
        groups.setdefault(group, []).append(actual == pred)
    by_group = {key: sum(values) / len(values) for key, values in groups.items()}
    return sum(by_group.values()) / len(by_group), by_group


b_group = {name: group_scores(b_val, predictions) for name, predictions in b_pred.items()}
assert b_group == {
    "K": (0.25, {"R": 1.0, "S": 0, "T": 0, "U": 0}),
    "R": (0.8, {"R": 0.2, "S": 1.0, "T": 1.0, "U": 1.0}),
}
assert "U" not in group_scores(b_val[:-1], b_pred["R"][:-1])[1]
subset = [0, 5, 6, 7]
subset_ids = [b_val[i] for i in subset]
subset_predictions = [b_pred["R"][i] for i in subset]
assert group_scores(subset_ids, subset_predictions)[0] == metrics(
    [rows[i][3] for i in subset_ids], subset_predictions)[0]
assert 1 - a_scores["K"][0] == 0.25
assert all(token in prompt for token in ("a3", "x=100", "시각 6에 도착"))
history = [(int(rows[rid][1]), 5, rows[rid]) for rid in a_train]
late_row = ("A", "3", 100.0, -1)
def history_at(records, cutoff):
    return [record for measured, arrived, record in records
            if measured < cutoff and arrived <= cutoff]
assert fit_statistics(history_at(history + [(3, 6, late_row)], 5)) == a_stats
assert fit_statistics(history_at(history + [(3, 5, late_row)], 5))[0] == 22
''' + s[end:]
s = s.replace('"a_accuracy_selection": "K", "b_recall_selection": "R",', '''"a_accuracy_selection": "K", "a_zero_one_loss": 0.25,
    "b_sample_selection": "K", "b_group_selection": "R",
    "b_sample_scores": {name: item[0] for name, item in b_scores.items()},
    "b_group_scores": {name: item[0] for name, item in b_group.items()},
    "late_label_excluded_mean": 2.5, "exact_cutoff_label_included_mean": 22,''')
p.write_text(s)

p = Path("lessons/week02/teacher_validate_week02.py")
s = p.read_text()
needle = "assert np.isclose(group_example.correct.mean(), 2/3) and np.isclose(group_accuracy['mean'].mean(), .4)"
assert s.count(needle) == 1
s = s.replace(needle, needle + '''
assert known_losses.tolist() == [1, 1, 0] and np.isclose(known_losses.mean(), 2/3)
assert int(train.loc[arrived_by_cutoff, "row_id"].eq("b2").sum()) == 1
new_eval_rows = [("x", 0, 0), ("x", 0, 0), ("x", 1, 1), ("y", 1, 0)]
assert np.isclose(evaluation_accuracy(new_eval_rows, "sample"), 3/4)
assert np.isclose(evaluation_accuracy(new_eval_rows, "group"), 1/2)''')
p.write_text(s)
guide = Path(".week02-ci/guide.md").read_text()
ref = Path(".week02-ci/teacher-snippets.md")
if ref.is_file():
    guide += "\n" + ref.read_text()
Path("lessons/week02/teacher-notes.md").write_text(guide)
