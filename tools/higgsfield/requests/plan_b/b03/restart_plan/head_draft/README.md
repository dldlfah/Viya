# 플랜B B-03-03 — 비야 두상 초안

[원출력 GLB](viya_head_raw.glb) · [7각도 재질·형상 비교](viya_head_review.jpg) · [생성·검수 기록](generation.json)

B-03-02의 네 방향 이미지로 Tripo H3.1 Multiview를 한 건 실행했다. 작업 ID `c0f4a262-45ee-4d2a-9e07-17932813706f`. 견적 및 차감 15크레딧, 잔액 289→274. GLB 2.0에는 메시 객체 1개, 48,648삼각형과 2048×2048 내장 색상 텍스처 1장이 있다.

Blender 내 정면이 +X를 향해 카메라를 맞췄다. 양쪽 옆선에서 코·입·턱이 이어지고 짙은 웨이브가 입체로 읽힌다. 정면의 눈꺼풀·홍채 경계는 그림보다 흐리다. 55도 고각에서는 앞머리가 한쪽 눈을 많이 가린다. 눈·머리카락과 상부 복장이 같은 흉상 메시 객체에 들어 있다. 현재 판정은 얼굴형 미통과다. 원출력과 렌더는 검수 이력으로 보존한다.

이 디렉터리에서 아래 명령으로 Blender 4.3.2 비교를 재현할 수 있다. 판 구성에는 Pillow와 Noto Sans CJK가 필요하다.

```sh
blender -b --python-exit-code 1 --python render_head.py -- viya_head_raw.glb review --front-yaw 90
python make_board.py review ../viya_neutral_front.png viya_head_review.jpg
```
