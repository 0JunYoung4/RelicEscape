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
# 착지방 전체 안개

- 현재착지맵전체에안개를추가해달라는후속요청. 기존원경/중경안개의반경·색·농도를확대해양끝에서도끊기지않게했다.
- back8000/1900·RGB68/104/115·alpha80, middle6500/520·RGB83/122/133·alpha60. 바닥가까이짙고위로옅어지며플레이지형/천장/배우앞에는덮지않는다.
- 기존JSON과누락설정기본값을함께갱신했다. 실제중앙/양끝·추락39/왕복72프레임과기존SDL/설정검사2개확인. 전체화면장시간성능은미측정.
- [현재화면·재현](../../../../docs/landing-chamber-depth.md). 작업전존재한tmp/bridge-seal-review는수정하지않았다.
