---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-01T07:45:49
updated: 2026-12-01T07:45:49
status: active
tags:
  - memoc
  - memoc/worklog
---
# B1 천장 암석 파쇄 시안

- `ceiling-rock-v2/ceiling-boulder.png`를 기존 균열에 따라 여덟 조각으로 나눴다. 큰 조각은 회전하며 흩어지고 작은 자갈과 먼지가 뒤따른다.
- 같은 폴더의 `ceiling-boulder-shatter-sheet.png`는 6열 × 4행, 셀 664 × 504의 투명 시트다. JSON에 25fps와 셀 좌상단 기준 충돌점 (332, 264)를 기록했다.
- `ceiling-boulder-shatter-preview.gif`로 낙하 직전부터 등딱지에 닿아 부서지는 동작을 확인했다. 시트는 첫 접촉 프레임부터 재생한다.
- 사용자 수정 요청으로 내장 ImageGen에서 독립적인 돌 파편 아홉 개를 새로 생성했다. `debris-v1/`에 개별 투명 PNG와 3 × 3 아틀라스를 저장하고 알파를 확인했다.
- 파쇄 시트 v2와 미리보기 GIF를 이 아홉 개의 PNG로 다시 제작했다. 처음에는 온전한 바위가 닿고 다음 프레임부터 독립 파편이 회전하며 등딱지 경사를 타고 양옆으로 튄다. 24프레임과 충돌 기준점, 원본 자산 경로를 검증했다.
