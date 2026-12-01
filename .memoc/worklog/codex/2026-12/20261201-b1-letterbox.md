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
# 보스방 진입 후 밝은 화면 여백 수정

- 원인: 본편 B1이 상속하는 `B1RoarStage._draw_room()`의 `pico.clear_canvas()`가 전체 출력을 RGB200/200/210으로 지웠다. 16:9 게임 영역 밖의 상하·좌우 여백에 밝은 회색이 남았다.
- 수정: 일반 맵과 같은 검정 SDL clear로 교체했다. 기존 카메라·게임 영역·전투 동작은 유지한다.
- 회귀 검사: `tests/test_b1_display.py`에서 1280×800, 800×600, 1440×720의 진입/전투 포효 여백을 실제 SDL 픽셀로 확인한다. 수정 전 6조건 모두 회색으로 실패했고 수정 후 모두 검정으로 통과했다. 여백 읽기에는 물리 viewport와 scale 복원이 필요하다.
- 검증: `test_b1_display.py` 1개, `test_display.py` 6개, `test_b1_roar_camera.py` 4개, `test_b1_main_flow.py` 1개 총12개 통과. 실행은 `.venv/Scripts/python.exe -m unittest discover -s tests -p <파일명>`이다.
- 실제 `main.draw_b1` SDL1280×800 캡처 전후 상하40px 여백은 회색→검정이며 게임 영역 RGB 차이는 없다. 로컬 캡처는 `.cache/b1-letterbox/`에 두었다. 실제 노트북 실기기 검증은 하지 않았다.
- 다른 작업의 다리/오른쪽 출구/저장 코드와 문서 변경은 포함하지 않는다.

`memoc` 래퍼는 로컬 런타임과 `npx` 부재로 실행할 수 없어 `rg`로 메모리를 검색하고 상태 파일과 작업 기록을 직접 갱신했다. 위키 변경은 없다.
