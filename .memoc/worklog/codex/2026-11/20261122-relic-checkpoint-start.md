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
# 첫 유물 획득 후 테스트 시작

2026-11-22, Codex.

- `main.py --after-relic`와 더블클릭용 `play-after-relic.cmd` 추가. 기본 동굴/기존 시험장 시작 유지, 두 CLI 모드는 상호 배타적으로 지정한다.
- 이끼 통로 유물 위치(RELIC_X=5346)에서 HP100·유물 소지·앞쪽 공벌레 처치 상태로 시작한다. 지형·카메라·스폰을 `LowerCaves.start_after_relic`에 모았다.
- R은 테스트 시작점으로 복귀해 체력·설치유물·적을 초기화한다. 이 모드에서 통로 사망도 유물 지점으로 복귀하며 전투방 사망은 해당 방에서 기존처럼 적을 초기화한다.
- 실제 게임 루프에서 테스트 모드 전달, 유물 설치, R 재시작과 설치 회수, 오른쪽 전투방 진입, 통로 사망 재시작을 검증했다. 관련 검사12개·전체117개·CLI help·py_compile·diff 검사 통과.
