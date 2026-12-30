# 7주차 실습 시작하기

**읽기**　HTML 파일을 브라우저에서 직접 열면 인터넷에 연결하지 않아도 한글 본문, 표, 식, 예제 코드를 볼 수 있다. 원 논문과 튜토리얼에서 인용한 구조도 일곱 장과 교안의 계산·실측 그림 여섯 장은 파일 안에 들어 있다. 그림이 작으면 브라우저나 PDF 뷰어에서 확대한다. 노트북을 편집할 때는 그림이 있는 설명 셀의 첨부 파일을 유지한다. 사진·영상과 모형을 이용한 출력은 노트북에서 직접 만든다. 원문 링크를 열거나 자료를 처음 받을 때에는 인터넷 연결이 필요하다.

**실습 순서**　수업에서는 1장부터 5장의 분류기 비교까지 01–06번을 진행한다. ‘수업 결과의 기록’ 다음에 있는 ‘필수 자습 A’에서 같은 모형의 오분류를 분석하고 실습편 A로 이어간다. 6장과 실습 B1–B5, 7장과 실습 B6–B8을 차례로 공부한다. 실습 C에서는 8장의 좌표 변환과 평가를 먼저 익히고, 세 탐지기의 구조를 공부한 뒤 해당 모형을 실행한다. D·E 앞에서는 각각 9·10장을 읽는다. 실습 F에서 앞서 구현한 함수를 종합해 새 사진을 평가한다. 두 노트북은 각각 새 커널에서 맨 위부터 실행한다. 각 파일의 사본에 풀이를 남긴다. 예측을 먼저 적고 해당 셀을 실행한 뒤 실제 관측과 비교한다. 교사용 지도서는 두 과정을 한 파일에서 차례로 실행한다. 지도서를 학생에게 배포하지 않는다.

## 1. 파이썬 환경 선택

이 실습에서 **커널**은 노트북의 코드를 실행하는 파이썬이다. 학교에서 준비한 환경이라면 첫 수업 전에 두 노트북의 사본과 `check_week07.py`를 같은 폴더에 저장한다. 편집기에서 지정된 커널을 선택한 뒤 3절에서 자료를 확인한다. 설치와 원본 자료 준비는 한 환경에서 한 번만 한다. 실습편을 열 때에는 같은 환경에서 새 커널을 시작한다.

직접 설치할 때에는 압축을 풀고 `prepare_week07.py`가 있는 폴더에서 터미널을 연다. 아래 명령은 새 폴더에 환경을 만드는 과정이다. **Linux x86-64, CPython 3.12, CPU** 환경용이며 [uv](https://docs.astral.sh/uv/getting-started/installation/)를 사용한다. 실습 환경과 원본 자료에 약 2 GB가 필요하며 내려받은 파일의 캐시와 작업 공간을 별도로 확보한다. 노트북 편집기와 커널은 별개다. 편집기는 기존 JupyterLab이나 VS Code의 Jupyter 확장 등을 이용한다.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python --require-hashes -r requirements-linux-cpu.txt
uv pip check --python .venv/bin/python
```

검증한 구성은 CPython 3.12.16, PyTorch 2.9.1+cpu, torchvision 0.24.1+cpu, scikit-learn 1.8.0, NumPy 2.3.5, OpenCV headless 4.13.0.92, timm 1.0.22, Transformers 4.57.3이다. 전체 버전과 지문은 함께 제공한 파일에 있다. 이 파일은 Linux용 CPU 설치 파일을 직접 지정한다. Windows나 macOS에서 같은 설치 명령을 검증하지 않았다. 별도 컴퓨터에서 설치하기 어렵다면 준비된 Linux 실습 환경에 접속해 그 환경의 커널을 선택한다.

## 2. 사진·영상·가중치 준비

손글씨 숫자는 scikit-learn에 포함돼 있다. 보행자 자료와 영상, 사전 학습한 모형의 가중치는 별도로 준비한다. 원본 자료와 가중치는 이 교안에 들어 있지 않다.

먼저 `--list`로 출처와 파일 목록을 확인한다. 원 제공자의 조건에 따라 교육용으로 사용할 수 있는 환경에서만 `--fetch`를 실행한다. 이미 맞는 파일은 재사용하며 지문이 다른 기존 파일은 덮어쓰지 않는다.

```bash
.venv/bin/python -I -B prepare_week07.py --list
.venv/bin/python -I -B prepare_week07.py --fetch
.venv/bin/python -I -B prepare_week07.py --verify
```

마지막 줄이 `Verified 12 files.`이면 336,486,796바이트의 파일 12개가 모두 일치한다. 파일은 선택한 환경의 `share/koai-week07`에 둔다. `PennFudanPed.zip`은 노트북에서 직접 읽으므로 풀지 않는다. 첫 준비 뒤에는 `--verify`만으로 연결 없이 확인할 수 있다. 수업용 손글씨 파일만 실행할 때는 이 자료를 받지 않아도 된다.

- [Penn-Fudan 보행자 사진과 주석](https://www.cis.upenn.edu/~jshi/ped_html/)과 [OpenCV 예제 영상](https://github.com/opencv/opencv/blob/5728f796f6860246134066b4338c31c612adde77/samples/data/vtest.avi)은 원본과 주석·영상의 권리 및 이용 범위를 각각 확인한다. 영상은 보행자 추론 관찰에만 사용한다.
- [ResNet-18](https://docs.pytorch.org/vision/0.24/models/generated/torchvision.models.resnet18.html)과 [SSDLite](https://docs.pytorch.org/vision/0.24/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)는 torchvision에서 제공하는 가중치를 쓴다.
- [ViT-Tiny](https://huggingface.co/timm/vit_tiny_patch16_224.augreg_in21k_ft_in1k/tree/7d3afdd0cf93ad84d986eb2d6bcc5812ebd0b106), [DETR](https://huggingface.co/facebook/detr-resnet-50/tree/1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b), [YOLOv4-tiny](https://github.com/AlexeyAB/darknet/releases/tag/yolov4)의 모형 설명과 배포 조건도 따로 확인한다. 코드의 라이선스만으로 사진이나 가중치를 재배포할 권리까지 확인되지는 않는다.
- 소형 U-Net과 분류 헤드, 손글씨 분류기 두 개는 노트북에서 학습한다. 실습 결과를 다른 사람에게 전할 때는 출처·자료 사용 조건과 정답 공개 범위를 확인한다.

## 3. 노트북에서 커널 확인

VS Code 등에서 `.venv/bin/python`을 커널로 직접 지정할 수 있다. 기존 JupyterLab에 커널 이름을 등록하려면 준비한 환경에서 다음을 한 번 실행한 뒤 **KOAI 07 CPU**를 선택한다.

```bash
.venv/bin/python -m ipykernel install --user --name koai07-cpu --display-name "KOAI 07 CPU"
```

처음 출력되는 파이썬 경로와 PyTorch 버전을 확인한다. 교안과 다른 환경의 결과가 섞이지 않게 한다.

| 증상 | 확인할 것 |
|---|---|
| 모듈을 찾지 못한다 | 커널의 `sys.executable`이 설치에 사용한 경로인지 확인한다. 커널을 바꾸면 처음부터 실행한다. |
| 자료를 찾지 못하거나 지문이 다르다 | 선택한 커널의 파이썬으로 `prepare_week07.py --verify`를 실행한다. 다른 버전의 파일을 별도로 보관한 뒤 원본 경로를 재확인한다. |
| `IProgress not found` 경고가 보인다 | 진행 표시 위젯을 찾지 못한 경우다. 다음 줄의 파일 지문과 출력이 정상인지 확인한다. 이 경고만으로 패키지 버전을 바꿀 필요는 없다. |
| DETR이 일부 기록을 사용하지 않는다 | 고정 배치 정규화에서 제외하는 `num_batches_tracked` 네 개만 나타나는지 확인한다. 코드의 검사가 실패하면 그대로 진행하지 말고 가중치와 버전을 대조한다. |
| 원본을 받을 수 없다 | `--list`에 있는 원 출처와 접속 권한을 확인한다. 파일을 직접 준비했다면 같은 이름과 하위 폴더를 유지하고 지문을 검증한다. |
| 영상이 열리지 않는다 | 먼저 파일 지문을 확인하고 지정한 OpenCV 패키지의 동영상 디코더를 사용하고 있는지 확인한다. |
| 함수가 `None`을 반환한다 | 풀이를 작성할 자리다. 문항에서 요구한 반환값과 순서를 확인한다. |
| 새 사진 결과가 나오지 않는다 | 필수 자습 22번에서 기준과 근거를 먼저 기록했는지 확인한다. |

교안은 개발용 사진과 손글씨 자료로 실행된다. 최종 평가용 별도 자료를 불러오거나 성적을 전송하지 않는다.


## 4. 직접 작성한 코드의 검산

`check_week07.py`와 노트북 두 개를 같은 폴더에 둔다. `from check_week07 import check, example`을 실행한 뒤 직접 작성한 함수를 검사한다. 예를 들어 05번의 함수 이름은 `conv_trace`다.

```python
from check_week07 import check, example
args, expected = example(5, 1)
print(args, expected)
print(conv_trace(*args))
check(5, conv_trace)
```

`example`의 첫 인수는 문항 번호, 둘째 인수는 1부터 시작하는 예제 번호다. 11번의 예제에는 가중치, 편향, 배치별 자료와 학습률이 들어 있다. `check(11, update_head)`가 이 값으로 새 분류층을 준비하고, 반환한 손실과 실제로 바뀐 가중치·편향을 모두 비교한다. `check`는 커널에서 실행한 파이썬 함수를 사용하므로 코드를 고쳤다면 함수 정의부터 다시 실행한다.

| 문항 | 검산 명령 | 새 입력에서 확인할 성질 |
|---|---|---|
| 05 | `check(5, conv_trace)` | 입력 채널 수, 비대칭 보폭과 끝에 남는 칸 |
| 06 | `check(6, pair_report)` | ID의 순서, 동점과 큰 로짓 |
| 08 | `check(8, transfer)` | 홀수 크기의 구역과 가장자리의 합 |
| 10 | `check(10, retrieve)` | 영벡터와 유사도 동점 |
| 11 | `check(11, update_head)` | 배치의 크기와 이전 기울기의 영향 |
| 13 | `check(13, legal13)` | 원본 좌표, 자료형과 한도 경계 |
| 15 | `check(15, det_match)` | 범주, 경계값, 후보와 정답의 순서 |
| 18 | `check(18, mask_scores)` | 무시하는 위치와 전경의 범주 |
| 20 | `check(20, augment)` | 자른 뒤 남은 화소의 위치 |
| 21 | `check(21, shared_values)` | 파일, 원본, 장소에 따른 중복 |

다른 문항에서는 모형을 직접 실행한 결과와 계산 근거를 함께 남긴다. 새 입력에서 얻은 결과, 예측과 어긋난 조건, 수정 후 확인한 근거를 같은 답안에 적는다. 예제에서 소수 출력의 허용 오차를 만족해도 순위, ID, 개수와 판정은 정확해야 한다.
