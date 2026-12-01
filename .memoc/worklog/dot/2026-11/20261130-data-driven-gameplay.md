---
memoc: true
type: worklog
scope: project-memory
tags:
  - memoc/worklog
  - memoc
updated: 2026-12-01T07:45:49
created: 2026-12-01T07:45:49
status: active
---
# 게임 밸런스와 맵 배치 분리

- 이동·전투·유물·레일·석궁 등 조정값은 `data/gameplay.json`에서 검증 후 읽는다.
- 갤러리·전투방·하단 A/B/C는 `data/map1-layout.json`을 읽는다. 다리/입구는 기존 구간 JSON을 사용한다.
- 원래 상수 및 파생 충돌·레일과 비교했다. 전체화면 수동 플레이는 미검증이다.
- 파일 예제와 남겨 둔 로직은 [설정 안내](../../../../docs/data-driven-gameplay.md)에 기록했다.
