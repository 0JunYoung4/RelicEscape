---
memoc: true
type: worklog
scope: project-memory
actor: codex
status: complete
created: 2026-11-30
updated: 2026-12-01T07:45:49
tags:
  - memoc
  - memoc/worklog
---
# 유물 이끼통로의 독립 레이어와 뒤 틈광

- 사용자 요청대로 유물통로의원/중/전경과뒤쪽입사광을 분리했다. 실제제단/유물/지형은기존판정에맞춘다.
- 내장image_gen으로far-cavern/midground-root PNG2종제작. SS-SH-06과SS-MG-02를직접열어뒤빛/뿌리겹침/낮은대비와중앙여백을참고하고프롬프트에기록했다.
- `GalleryScenery`의.25/.60/1.10수평시차와뒤안개·역광·중경차폐·일부면이읽히는근접식생을적용했다. 장식23종중4종재사용, 실제보행면위유물/배우영역은비운다.
- 원경틈이천장에가려져출처가약했던첫캡처를수정해원경을100월드내리고작은틈빛을집중했다. 제단의위빔은gallery전용backlit모드에서별도후광/작은반사광으로분리한다.
- 실제SDL 진입/기둥/유물·획득중/후/점프6장·단독4층·이동24프레임과기존runtime-shrine3장을갱신했다. 관련16개 검사통과, 신규6개최종재실행6.869초. 픽업검사는실제LowerCaves생성자로초기화해기존계약을확인한다. [명세](../../../../docs/relic-gallery-depth.md)
- memoc wrapper는npx부재로실행불가여서필요한기억만직접갱신하고링크를별도점검했다. 실시간그림자투사/수동전체화면/장시간성능은미측정이다.
