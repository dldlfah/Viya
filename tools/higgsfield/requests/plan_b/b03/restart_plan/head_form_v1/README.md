# 플랜B B-03-03 비야 중립 두상 조형 시험

[Blender 편집 파일](viya_neutral_head_clay.blend) · [원화와 단색 비교](viya_head_clay_review.jpg) · [재개방 검수](inspection.json)

빈 조형 작업 파일을 열어 폭·깊이 단면과 눈확·귀의 연결면을 직접 지정한 새 기본 메시를 만들었다. 원화 정면은 볼에서 하관으로 좁아지는 흐름, 두 측면은 코끝·입술·턱끝의 앞뒤 관계를 보는 참조로 사용했다. 머리와 목은 하나의 편집 가능한 메시다. 눈 자리는 형태를 확인할 얕은 회색 면으로 막았다. 후속 안구·눈꺼풀 구조는 별도 공정이다. 작업 파일에는 원화 네 장이 내장되어 있다.

Blender 4.3.2에서 열린 경계·비다양체 모서리·면적이 퇴화한 면이 각각 0개다. 저장 파일을 별도로 열어 1,150정점·1,220면과 카메라 7개를 확인했다. 뷰포트 분할 2단계에서 정점을 공유하지 않는 삼각형 쌍의 교차는 검사를 통해 0쌍을 기록했다. 정면·양측면·양 사선·후면·55도 고각은 같은 기본형과 직교 카메라 배율로 렌더링했다. 비교판에는 얼굴을 볼 수 있는 6개 각도를 담았다.

**형태 검수 보류.** 양측면에서 입이 코끝보다 앞으로 나오지 않는다. 정면은 콧대 양옆의 골이 뚜렷하고, 45도에서는 눈 아래 볼과 턱이 넓고 평평한 한 면으로 읽힌다. 귀 뒤에서 목으로 내려가는 옆선도 원화의 작화에 비해 두껍다. 이 결과는 두상 구조 시험으로 보존한다. 다음 조형은 눈확에서 코 옆과 볼로 이어지는 굴곡, 광대 아래부터 턱끝까지 좁아지는 폭과 깊이에 집중한다. 얼굴 수용, 채색·머리카락, 리그와 게임 적용은 대기 중이다. 유료 제출·실차감 0.

## 재현

저장소 루트에서 Blender를 실행한다. 아래 명령은 편집 파일 하나와 각도별 PNG를 지정한 위치에 저장한다.

```sh
blender -b --python-exit-code 1 --python tools/higgsfield/requests/plan_b/b03/restart_plan/head_form_v1/build_head.py -- \
  tools/higgsfield/requests/plan_b/b03/restart_plan/head_workspace/viya_head_workspace.blend \
  /tmp/viya_neutral_head_clay.blend /tmp/viya_neutral_head_render
```

작업 파일에서 타임라인 1·20·40·60·80·100·120으로 검수 각도를 고른다. 원화는 각 카메라의 배경 이미지 표시를 켜서 참조한다. 분할 전 조절 메시 편집 방식은 [Blender Subdivision Surface 설명](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/subdivision_surface.html)을 따른다.
