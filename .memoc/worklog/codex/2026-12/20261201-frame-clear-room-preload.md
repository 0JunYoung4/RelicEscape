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
# 전체 방의 밝은 여백 수정과 방 전환 로딩 개선

- `render_frame.clear_frame()`으로 타이틀·저장·로딩·오프닝·추락·하단 방·보스의 물리 여백을 검정으로 초기화한다. 화면 비율3종, HUD·암전·유물 안내를 포함한63상태에서 검정 픽셀을 확인했다.
- 본편/CLI는 사전 로딩을 기본으로 사용한다. 기존 준비에 빠진 착지방/유물 미술을 포함한7단계를 실행하며 `--no-preload-regions`로 개발용 지연 로딩을 사용할 수 있다. 편집기/직접 run 기본은 유지한다.
- 저장 복원에 `lower_factory`를 주입해 사용 전 준비 lower를1회 소비한다. 사전 생성된 A에도 저장된 봉인 해제 상태를 적용한다. saved R에서 B1객체를 유지하고 다음enter가 새health를 연결한다. 전역텍스처캐시/게임플레이상태공유는 추가하지 않는다.
- SDL dummy/software, Python3.10.11 독점 단발측정에서 기존 A진입3.615초·B1진입11.185초가 사전준비후0.000158/0.01035초였다. 기존9구간의 enter/firstdraw/repeatdraw 추가이미지/텍스처생성0회. 시작준비21.212초로 비용은 이동했으며 실기기FPS검증은 아니다. 일반방 사망/R의freshLower 초기화는 남는다.
- `test_frame_clear.py`7개, `test_region_preload.py`6개, `test_save_state.py`12개, `test_save_main.py`5개, `test_b1_main_flow.py`1개 통과. 별도 display/B1display/save_menu/opening/opening_cutscene 기존묶음도 통과했다.

`memoc` 래퍼는 로컬 런타임과 `npx` 부재로 실행할 수 없어 `rg` 검색과 직접 상태·작업기록 갱신을 사용했다. 위키 변경은 없다. 동시에 진행되는 신규맵2/다리 변경은 이 작업커밋에서 제외한다.
