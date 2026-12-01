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
# 공벌레 바닥 등장 애니메이션

2026-11-22, Codex.

- 사용자는 바닥에서 기어 나오는 등장 모션을 공벌레부터 제작하도록 요청했다. 기존 moss-idle와 moss-crawl을 내장 imagegen 참조로 사용해 투명4×4/16프레임 시트를 제작했다. 정확한 프롬프트와 원본PNG 보존.
- 균열·돌조각→더듬이/머리→앞다리 지지와 앞쪽 껍질→뒷쪽 껍질과 뒷다리→중립 걷기 자세. 프레임당100ms, 총1.6초. 표시 폭164에 맞췄다. 그림 편집 없이 타일 영역과 접지점을 JSON으로 제공하고 분리된 돌조각을 접지 기준에서 제외했다.
- `Pillbug.begin_emergence`는 기존 phase를 emerge로 바꿔 위치 고정·이동/공격/피격 중단, 종료 후 crawl과0.65초 공격대기를 준다. `Health.check_contact`가 emerge를 건너뛰어 땅속 몸에 보이지 않는 접촉 피해를 받지 않는다. 중복 시작은 시간 리셋 없이 무시, 죽은 적 부활 없음.
- 중앙 조우 시작 때 전투방 공벌레2마리만 호출한다. 갤러리 공벌레와 골렘은 이번 등장 모션 대상이 아니다. 이동 중 방을 왕복하면 기존 시간·상태를 유지한다.
- `stone-pillbug-emerge-left-v1` PNG/JSON/프롬프트/확대GIF/투명APNG 및 `docs/pillbug-emergence-in-game.gif` 저장. 확대 GIF는 실제 SDL 방 바닥 위에서 등장→걷기까지 재생한다.
- 신규4개:30/60/120fps 접지·위치 고정/걷기 연결, 등장 중 검·접촉 피해 차단과 종료 후 복구, 중복시작/죽음, 중앙발동·아트선택·왕복 지속. 전체138개 통과. 접지점 보정 후 관련4개 재실행 통과, 확대 접지/정상 걷기 및 게임 장면 시각 검토.
