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
# 돌 몬스터 명중 반동과 체력 표시 제거

2026-11-22, Codex.

- 사용자 요청에 따라 공벌레 체력바를 제거했다. 내부 체력·공격력·피격·처치 처리는 유지한다.
- `Pillbug.check_strike`의 실제 명중 여부를 `LowerCaves.update_pillbugs`에서 받아 `Player.recoil_from_hit`에 전달한다.
- 베기당 한 번, 공격 반대 방향으로 0.12초 선형 감속 반동. 초속 360으로 시작해 총 21.6 월드 단위(기본 0.5배 화면 약 11px) 이동한다. 빗나감·같은 베기의 재접촉·죽은 적에는 추가 반동이 없다.
- 반동 중 가로 입력보다 밀림을 우선하고 끝나면 입력을 복원한다. 지형 충돌·점프·중력 유지, 성공한 순간이동·안전 복구 시 해제한다.
- README 및 해당 메모리 갱신. 새 회귀 검사 4개 포함 전체 92개 테스트 통과(37.966초), `git diff --check` 통과. SDL dummy/software 검사이며 직접 조작감 평가는 하지 않았다.
