"""7주차 공개 검산. 노트북에서 from check_week07 import check 를 실행한다.

예를 들어 05번은 check(5, conv_trace)로 검사한다. 문항의 입력과 다른 작은
입력을 사용한다. 결과가 일치해도 일반적인 증명과 실험 결과의 해석은 별도로 남긴다.
"""
import copy
import math
import numbers


def _compare(want, got, path):
    if type(want) is bool:
        if got is want:
            return
        raise AssertionError(f"{path}는 불리언 {want}여야 합니다. 반환값은 {got!r}입니다.")
    if isinstance(want, dict):
        if not isinstance(got, dict) or want.keys() != got.keys():
            raise AssertionError(f"{path}의 반환 항목을 확인하세요. 필요한 키는 {list(want)}입니다.")
        for key in want:
            _compare(want[key], got[key], f"{path}.{key}")
        return
    if isinstance(want, list):
        if not isinstance(got, list) or len(want) != len(got):
            raise AssertionError(f"{path}에는 길이가 {len(want)}인 리스트가 필요합니다.")
        for i, value in enumerate(want):
            _compare(value, got[i], f"{path}[{i}]")
        return
    if isinstance(want, numbers.Real):
        if (isinstance(got, numbers.Real) and not isinstance(got, bool) and math.isfinite(got)
                and (want == got if isinstance(want, int)
                     else math.isclose(want, got, abs_tol=1e-6, rel_tol=1e-6))):
            return
    elif want == got:
        return
    raise AssertionError(f"{path}의 값이 다릅니다. 예상값 {want!r}, 반환값 {got!r}")


def _update(fn, weight, bias, pieces, rate):
    import torch
    with torch.random.fork_rng(devices=[]):
        layer = torch.nn.Linear(len(weight[0]), len(bias), dtype=torch.float64)
    with torch.no_grad():
        layer.weight.copy_(torch.tensor(weight, dtype=torch.float64))
        layer.bias.copy_(torch.tensor(bias, dtype=torch.float64))
        for p in layer.parameters():
            p.grad = torch.full_like(p, 0.25)
    batches = [(torch.tensor(x, dtype=torch.float64), torch.tensor(y)) for x, y in pieces]
    pristine = copy.deepcopy(batches)
    loss = fn(layer, batches, rate)
    if loss is None:
        return None
    if type(loss) is not float:
        raise AssertionError("갱신 전 평균 손실을 파이썬 float로 반환하세요.")
    if (len(pristine) != len(batches) or
            any(not torch.equal(x, u) or not torch.equal(y, v)
                for (x, y), (u, v) in zip(pristine, batches))):
        raise AssertionError("입력 특징과 정답이 바뀌었습니다.")
    return {"loss":float(loss), "weight":layer.weight.detach().tolist(), "bias":layer.bias.detach().tolist()}


def example(number, case=1):
    """입력 인수와 예상 결과를 복사해 반환한다. 사례 번호는 1부터 시작한다."""
    if number not in CASES or case < 1 or case > len(CASES[number]):
        raise ValueError("문항 번호와 사례 번호를 확인하세요.")
    return copy.deepcopy(CASES[number][case-1])


def check(number, fn):
    """공개 예제에서 전체 반환값과 입력 보존 여부를 확인한다."""
    if number not in CASES:
        raise ValueError(f"공개 검산이 있는 문항 번호는 {sorted(CASES)}입니다.")
    if not callable(fn):
        raise TypeError("두 번째 인수에 함수 이름을 전달하세요.")
    for i in range(1, len(CASES[number]) + 1):
        args, answer = example(number, i)
        old = copy.deepcopy(args)
        try:
            value = _update(fn, *args) if number == 11 else fn(*args)
            if value is None:
                raise AssertionError("반환값이 없습니다. 함수를 구현하고 정의한 셀을 다시 실행하세요.")
            if args != old:
                raise AssertionError("원래 입력이 바뀌었습니다. 복사본을 이용하세요.")
            _compare(answer, value, "결과")
        except Exception:
            print(f"{number:02d}번 · 사례 {i}의 입력을 example({number}, {i})로 확인하세요.")
            raise
    print(f"{number:02d}번 · 공개 사례 {len(CASES[number])}개에서 결과가 일치합니다.")


CASES = {5: [[[{'b': [0.5],
        'pad': [0, 0],
        'stride': [1, 1],
        'w': [[[[1, -2]]]],
        'x': [[[1, -1, 2], [0, 3, 4]]]}],
      {'parameters': 3, 'unused': [0, 0], 'y': [[[3.5, -4.5], [-5.5, -4.5]]]}],
     [[{'b': [4, -3],
        'pad': [1, 0],
        'stride': [2, 3],
        'w': [[[[1, 2]], [[0, -1]]], [[[-1, 0]], [[2, 2]]]],
        'x': [[[1, 2, 3, 4], [5, 6, 7, 8]], [[-2, 3, 0, 1], [1, 0, -2, 4]]]}],
      {'parameters': 10, 'unused': [1, 2], 'y': [[[4.0], [21.0]], [[-3.0], [-6.0]]]}],
     [[{'b': [2],
        'pad': [0, 1],
        'stride': [2, 2],
        'w': [[[[-1], [1]]]],
        'x': [[[1, 2], [2, 4], [3, 6]]]}],
      {'parameters': 3, 'unused': [1, 1], 'y': [[[2.0, 4.0]]]}]],
 6: [[[{'cnn': [[41, [1, 1, 4]], [6, [0, 3, 0]]],
        'ids': [41, 6],
        'mlp': [[6, [0, 0, 0]], [41, [1, 2, 0]]],
        'truth': [1, 0]}],
      {'accuracy': [1.0, 0.0],
       'cases': [0, 2, 0, 0],
       'different': [41, 6],
       'loss': [0.7531091265562451, 3.0949229564209606],
       'pred': [[41, 1, 2], [6, 0, 1]]}],
     [[{'cnn': [[99, [0, 0, 1199]]], 'ids': [99], 'mlp': [[99, [0, 1199, 0]]], 'truth': [0]}],
      {'accuracy': [0.0, 0.0],
       'cases': [0, 0, 0, 1],
       'different': [99],
       'loss': [1199.0, 1199.0],
       'pred': [[99, 1, 2]]}],
     [[{'cnn': [[1, [1, 1]], [4, [2, 2]], [9, [1, 0]]],
        'ids': [4, 9, 1],
        'mlp': [[9, [0, 1]], [1, [1, 1]], [4, [1, 2]]],
        'truth': [0, 0, 1]}],
      {'accuracy': [0.0, 0.6666666666666666],
       'cases': [0, 0, 2, 1],
       'different': [4, 9],
       'loss': [1.1065568518654636, 0.5665186828793711],
       'pred': [[4, 1, 0], [9, 1, 0], [1, 0, 0]]}]],
 8: [[[{'maps': [[[2, 0, 1], [0, 1, 0], [1, 1, 2]], [[0, 0.5]]], 'truth': [6, 2]}],
      {'counts': [8.0, 0.5],
       'mean_relative_error': 0.5416666666666666,
       'pooled': [[[3.0, 1.0], [2.0, 2.0]], [[0.5]]],
       'score': 0.5817778142098083}],
     [[{'maps': [[[0.0]]], 'truth': [2]}],
      {'counts': [0.0], 'mean_relative_error': 1.0, 'pooled': [[[0.0]]], 'score': 0.36787944117144233}],
     [[{'maps': [[[2, 0, 1], [0, 1, 0], [1, 2, 1]], [[0.5, 0]]], 'truth': [6, 2]}],
      {'counts': [8.0, 0.5],
       'mean_relative_error': 0.5416666666666666,
       'pooled': [[[3.0, 1.0], [3.0, 1.0]], [[0.5]]],
       'score': 0.5817778142098083}]],
 10: [[[{'gallery': [[6, [0, 1]], [9, [0, 0]], [4, [0, -2]], [1, [0, 2]]], 'query': [0, 1]}],
       {'excluded': [9], 'ranking': [[1, 1.0], [6, 1.0], [4, -1.0]]}],
      [[{'gallery': [[6, [0, 1]], [9, [0, 0]], [4, [0, -2]], [1, [0, 2]]], 'query': [0, 0]}],
       {'excluded': [1, 4, 6, 9], 'ranking': []}],
      [[{'gallery': [[6, [0, 1]], [9, [0, 0]], [4, [0, -2]], [1, [0, 2]]], 'query': [2, -1]}],
       {'excluded': [9],
        'ranking': [[4, 0.4472135954999579], [1, -0.4472135954999579], [6, -0.4472135954999579]]}]],
 11: [[[[[0.2, -0.4], [-0.1, 0.3]],
        [0.1, -0.1],
        [[[[1.0, -2.0], [0.0, 1.0], [-1.0, 2.0]], [0, 0, 1]], [[[-1.0, 1.0]], [1]]],
        0.2],
       {'bias': [0.11300583814430543, -0.11300583814430544],
        'loss': 0.42149442159839934,
        'weight': [[0.2311279758520871, -0.4156317092004621],
                   [-0.1311279758520871, 0.3156317092004621]]}],
      [[[[0.2, -0.4], [-0.1, 0.3]], [0.1, -0.1], [[[[2.0, 0.0]], [1]]], 0.2],
       {'bias': [-0.03799489622552249, 0.03799489622552249],
        'loss': 1.1711006659477778,
        'weight': [[-0.07598979245104498, -0.4], [0.17598979245104499, 0.3]]}],
      [[[[0.2, -0.4], [-0.1, 0.3]],
        [0.1, -0.1],
        [[[[1.0, -2.0]], [0]], [[[0.0, 1.0], [-1.0, 2.0], [-1.0, 1.0]], [0, 1, 1]]],
        0.2],
       {'bias': [0.11300583814430543, -0.11300583814430544],
        'loss': 0.42149442159839934,
        'weight': [[0.2311279758520871, -0.4156317092004621],
                   [-0.1311279758520871, 0.3156317092004621]]}]],
 13: [[[8, 10, [4, 5, 5, 10]], True],
      [[8, 10, [4, 4, 5, 10]], False],
      [[8, 10, [4, 9, 5, 11]], False],
      [[8, 10, [0, 2, 1, 2]], False],
      [[8, 10, [4, 5, 5, 9.0]], False],
      [[8, 10, [1, 2, 3]], False],
      [[8, 10, [7, 9, 8, 10]], True]],
 15: [[[{'min_iou': 0.5,
         'min_score': 0.5,
         'pred': [[0, 0.5, [-1, 0, 1, 1]],
                  [1, 0.8, [0, 0, 3, 1]],
                  [0, 0.5, [1, 0, 2, 1]],
                  [0, 0.8, [5, 0, 6, 2]]],
         'size': [3, 4],
         'truth': [[0, [0, 0, 2, 1]]]}],
       {'fn': [], 'fp': [1, 2], 'ignored': [3], 'matches': [[0, 0, 0.5]]}],
      [[{'min_iou': 0.5,
         'min_score': 0.5,
         'pred': [[0, 0.5, [-1, 0, 1, 1]],
                  [1, 0.8, [0, 0, 3, 1]],
                  [0, 0.5, [1, 0, 2, 1]],
                  [0, 0.8, [5, 0, 6, 2]]],
         'size': [3, 4],
         'truth': []}],
       {'fn': [], 'fp': [1, 0, 2], 'ignored': [3], 'matches': []}],
      [[{'min_iou': 0.5,
         'min_score': 0.5,
         'pred': [[0, 1.0, [0, 0, 0.1, 1]]],
         'size': [3, 4],
         'truth': [[0, [0, 0, 0.2, 1]]]}],
       {'fn': [], 'fp': [], 'ignored': [], 'matches': [[0, 0, 0.5]]}],
      [[{'min_iou': 0.5,
         'min_score': 0.5,
         'pred': [[0, 1.0, [0, 0, 0.09999999999999999, 1]]],
         'size': [3, 4],
         'truth': [[0, [0, 0, 0.2, 1]]]}],
       {'fn': [0], 'fp': [0], 'ignored': [], 'matches': []}]],
 18: [[[{'pred': [[1, -1, 1, 4]], 'truth': [[-2, -1, 0, 4]]}],
       {'correct': 2,
        'credit': 51,
        'inter': 2,
        'iou': 1.0,
        'possible': 101,
        'union': 2,
        'valid': 3,
        'weighted': 0.504950495049505}],
      [[{'pred': [[2, -1, 1, 4]], 'truth': [[-2, -1, 0, 4]]}],
       {'correct': 2,
        'credit': 51,
        'inter': 2,
        'iou': 1.0,
        'possible': 101,
        'union': 2,
        'valid': 3,
        'weighted': 0.504950495049505}],
      [[{'pred': [[1, -1, 0, 4]], 'truth': [[-2, -1, 0, 4]]}],
       {'correct': 3,
        'credit': 101,
        'inter': 2,
        'iou': 1.0,
        'possible': 101,
        'union': 2,
        'valid': 3,
        'weighted': 1.0}],
      [[{'pred': [[-1, 0]], 'truth': [[-1, -2]]}],
       {'correct': 1,
        'credit': 1,
        'inter': 0,
        'iou': 1.0,
        'possible': 1,
        'union': 0,
        'valid': 1,
        'weighted': 1.0}]],
 20: [[[{'crop': [0, 1, 3, 4], 'flip': True, 'ids': [[7, 7, 0, 4], [1, 0, 7, 0], [0, 1, 0, 0]]}],
       {'boxes': [[1, 2, 2, 3, 3], [4, 0, 0, 1, 1], [7, 1, 0, 3, 2]],
        'count': 3,
        'lost': [],
        'mask': [[4, 0, 7], [0, 7, 0], [0, 0, 1]],
        'partial': [1, 7]}],
      [[{'crop': [2, 0, 3, 1], 'flip': False, 'ids': [[7, 7, 0, 4], [1, 0, 7, 0], [0, 1, 0, 0]]}],
       {'boxes': [], 'count': 0, 'lost': [1, 4, 7], 'mask': [[0]], 'partial': []}],
      [[{'crop': [1, 0, 2, 4], 'flip': False, 'ids': [[7, 7, 0, 4], [1, 0, 7, 0], [0, 1, 0, 0]]}],
       {'boxes': [[1, 0, 0, 1, 1], [7, 2, 0, 3, 1]],
        'count': 2,
        'lost': [4],
        'mask': [[1, 0, 7, 0]],
        'partial': [1, 7]}]],
 21: [[[[{'clip': 'A', 'origin': 'r2', 'role': 'train', 'site': 'b'},
         {'clip': 'B', 'origin': 'r1', 'role': 'valid', 'site': 'a'},
         {'clip': 'C', 'origin': 'r2', 'role': 'valid', 'site': 'b'},
         {'clip': 'D', 'origin': 'r3', 'role': 'train', 'site': 'a'}],
        'clip'],
       []],
      [[[{'clip': 'A', 'origin': 'r2', 'role': 'train', 'site': 'b'},
         {'clip': 'B', 'origin': 'r1', 'role': 'valid', 'site': 'a'},
         {'clip': 'C', 'origin': 'r2', 'role': 'valid', 'site': 'b'},
         {'clip': 'D', 'origin': 'r3', 'role': 'train', 'site': 'a'}],
        'origin'],
       ['r2']],
      [[[{'clip': 'A', 'origin': 'r2', 'role': 'train', 'site': 'b'},
         {'clip': 'B', 'origin': 'r1', 'role': 'valid', 'site': 'a'},
         {'clip': 'C', 'origin': 'r2', 'role': 'valid', 'site': 'b'},
         {'clip': 'D', 'origin': 'r3', 'role': 'train', 'site': 'a'}],
        'site'],
       ['a', 'b']]]}
