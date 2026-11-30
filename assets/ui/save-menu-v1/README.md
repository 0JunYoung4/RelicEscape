# 세이브 선택 UI 원화

내장 image_gen으로 **각각 별도 호출하여 제작한 투명 PNG 5종**이다. HK-WP-01의 균형 잡힌 석재 프레임과 작은 기능점, 프로젝트 석조 표지판의 청록 재질·굵은 윤곽을 참고했다. 원작의 고유 조형은 복제하지 않았다.

| 이미지 | 역할 | 정확한 생성 프롬프트 |
| --- | --- | --- |
| [save-slot-panel.png](save-slot-panel.png) | 세이브 기록 카드 | [프롬프트](save-slot-panel.prompt.txt) |
| [button-load.png](button-load.png) | 책·민트 유물 문양의 불러오기 버튼 | [프롬프트](button-load.prompt.txt) |
| [button-new.png](button-new.png) | 새싹 문양의 새 게임 버튼 | [프롬프트](button-new.prompt.txt) |
| [button-back.png](button-back.png) | 뒤로 버튼 | [프롬프트](button-back.prompt.txt) |
| [selection-cursor.png](selection-cursor.png) | 잎·화살촉 선택 커서 | [프롬프트](selection-cursor.prompt.txt) |

원본 픽셀과 알파는 그대로 보존한다. `save_menu.py`가 외형 경계만 읽어 화면 크기에 맞춰 그리며 선택·비활성은 색조로 표현한다. 정확한 한국어 버튼 이름과 저장 위치·시간 등 변하는 정보는 게임 폰트로 합성한다. 위치와 크기는 `data/save-menu.json`에 둔다.

[실제 메뉴 화면](../../../docs/save-menu-empty.png) · [저장 시스템](../../../docs/save-system.md)
