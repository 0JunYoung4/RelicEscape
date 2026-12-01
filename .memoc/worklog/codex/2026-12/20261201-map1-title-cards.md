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
# 녹색 동굴과 잊혀진 수호자 타이틀

- 인트로에서 일어나 조작을 되찾을 때 녹색 동굴을 중앙에 3.35초 표시한다. B1 첫 포효 때 잊혀진 수호자를 하단에 2.55초 표시한다. 보스 이름은 재도전 시 다시 표시한다.
- Windows 바탕체와 구간별 장식을 투명 PNG로 굽는다. `tools/bake_title_cards.py`에 글자와 장식 원본이 있고 `gameplay.json`의 `title_cards`에서 표시 시간을 조절한다.
- SDL 게임 루프에서 두 타이틀의 등장·유지·퇴장·소멸을 각각 캡처했다. B1 본편과 설정 검사 8개 통과. 전체 검사 468개 중 실패·오류 5개는 변경 전 `main.py`에서 재현했다.
