# 플랜B B-03-04 — 정면 표정 1차 조형

[Blender 편집본](viya_front_expression.blend) · [원화·초안·수정 비교](viya_expression_review.jpg) · [검수 기록](inspection.json)

프로듀서는 원화의 도도하고 성숙한 분위기에 비해 초안이 날렵하게만 보인다고 평가했다. 기준 정면 원화와 [Tripo 원출력](../head_draft/viya_head_raw.glb)을 대조했다. 윗눈꺼풀을 미세하게 내리고 기존 윗눈선과 붉은 갈색 홍채를 재질에서 강조했다. 코끝 돌출을 줄이고 볼과 턱끝을 작게 조정했다. 입술 채도와 아랫입술 광택은 낮게 잡았다.

같은 카메라·조명으로 정면, 양 사선, 양 측면, 후면과 55도 고각을 전후 각 1회 렌더링했다. 정면에서 윗눈선과 입매를 더 분명히 읽을 수 있다. 원화의 기울어진 눈높이와 선의 선명도에는 차이가 있다. 고각에서는 앞머리가 여전히 한쪽 눈을 가린다. 프로듀서가 기본 얼굴형의 실패를 확인했다. B-03-04를 중단하고 이 편집본은 검수 이력으로 보존한다.

Blender 4.3.2에서 저장 파일을 다시 열어 Basis 정점·면 인덱스·UV가 Tripo 원출력과 일치하고 2048×2048 색상 텍스처가 포함된 것을 확인했다. 차이는 셰이프 키와 정점 마스크로 조정할 수 있다. 정점 1,254개가 움직였고 비교 시 법선 방향이 90도를 넘게 꺾인 삼각형은 0개였다. 안구와 머리는 기존 흉상 메시 안에 있다. 이번 외부 생성 및 크레딧 차감은 0이다.

이 폴더에서 비교 렌더를 재현한다. 비교판의 표기에는 Noto Sans CJK와 Pillow가 필요하다.

```sh
blender -b --python-exit-code 1 --python refine_front.py -- ../head_draft/viya_head_raw.glb ./review --samples 30
python make_review.py ../../../../../../../assets/characters/plan_b_viya/candidate_03/references/front.png review review/viya_expression_review.jpg
```
