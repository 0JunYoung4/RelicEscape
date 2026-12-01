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
# 유물 통로의 할로우 나이트풍 지면 기둥

- 사용자 요청: 땅에서 솟은 직사각형 기둥을 이끼·덩굴로 둘러싸고 맵과 조화시킨다. 후속으로 어제 참고한 할로우 나이트 느낌을 명시했다.
- 보관된 `docs/references/green-cavern-style/reference-01.png`, `reference-04.png`와 기존 맵을 참조해 내장 imagegen으로 v2 생성. v1의 사선 돌 결을 단순한 어두운 손그림 면·둥근 잎·깔끔한 윤곽으로 교체했다.
- `assets/terrain/green-cavern-ground-pillar-v2*`: 원본, 투명 경계 크롭 PNG, 충돌 기준점 JSON, 정확한 생성 프롬프트. v1은 비교 초안으로 보존한다.
- `moss_art.py`: 벽 두 장/윗면/모서리 덧붙이기 대신 전용 기둥을 한 번 그린다. `collision_rect` [64,69,681,1496]으로 기존140×242에 정렬.
- `lower_caves.py`: 기둥을 바닥보다 먼저 렌더하여 밑동이 자연스럽게 묻히도록 변경. 미사용 구형 기둥 로드 제거. 같은 파일에서 별도로 진행 중인 보스 접근 구간 변경은 보존했다.
- 검증: 기존 벽 이동16개·전투방9개·유물 시작2개=27개 통과. 최종 v2를 실제 SDL에서 로드해 통로/기둥 위 서기/확대3장 시각 검토, 낙하 후 y242 착지 및40프레임 지지 확인. 장시간 수동 플레이는 하지 않았다.
- `memoc search/grep/work --from-git`는 로컬 래퍼의 npx 부재로 실패했다. 직접 최소 메모리/작업 기록을 갱신했으며 위키 변경은 없다.
- 다음 이슈: 상단 덩굴 위로 이동할 때 위치가 갑자기 바뀌는 제보는 별도 미해결.
