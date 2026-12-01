# 보스방 연결부의 밟는 버튼

A 연결부의 레일 전원 버튼과 봉인문 압력판 두 개를 같은 석재 장치로 표현한다. 별도 투명 PNG의 낮은 상판·받침·검은 틈으로 누르는 구조를 보여 주고, 민트색 이중 아래 화살표와 국소 후광으로 밟는 위치를 안내한다.

![밟기 안내가 있는 전원 버튼](pressure-plates/01-power-waiting.png)

![하단을 밟은 뒤 상단을 강조하는 상태](pressure-plates/05-seal-upper-target.png)

## 상태와 안내

| 장치 | 작동 전 | 작동 후 |
| --- | --- | --- |
| 레일 전원 버튼 | 맥동하는 후광과 내려오는 화살표 | 낮아진 상판과 일정한 점등, 화살표 숨김 |
| 하단 봉인판 | 문이 잠겨 있으면 밟기 안내 | 3초 동안 점등하고 상단 압력판을 다음 목표로 강조 |
| 상단 봉인판 | 같은 석재 텍스처와 순서 표시 | 하단 타이머가 켜진 동안 강조, 봉인 해제 뒤 두 판 모두 일정한 점등 |

버튼은 플레이 지형과 같은 월드 변환으로 그리며, 몸체 아래쪽은 바닥에 묻는다. 빛은 버튼 주변에만 적용하고 캐릭터 앞에 큰 광막을 덮지 않는다. 안내 표식은 바닥으로 향하며 새로운 조작 키를 요구하지 않는다.

레일의 그림 여백에 안내가 가려지지 않도록 장치 표식은 레일 다음에 그린다. 원래 지형 이미지에 남아 있던 밝은 전원 버튼은 원본을 수정하지 않고 그 부분의 UV만 인접한 바닥으로 바꾼다. 교체 밖의 지형과 원본 알파, 목적지 조명은 유지한다. 관련 좌표는 `lower_route_a_art.py`의 원화 전용 상수다.

전원 버튼의 실제 겹침 범위, 봉인판의 중심 기준 반폭, 접지 조건, 3초 제한 시간과 문 개방 시간은 기존 데이터를 그대로 사용한다. 레일·공벌레 등장·카메라·충돌은 변경하지 않는다.

## 자산과 설정

- [원본 PNG](../assets/structures/map1-lower-route/pressure-plate-v1.png): 내장 `image_gen`으로 제작한 2172×724 RGBA. 원본 알파를 보존한다.
- [제작 프롬프트](../assets/structures/map1-lower-route/pressure-plate-v1.prompt.txt): 원본 생성 지시와 참고 ID.
- [미술 설정](../data/pressure-plate-art.json): 원본 crop, 접지 높이, 눌림 표현, 색, 후광과 화살표 크기·주기. 기본값과 입력 검증을 제공한다.
- [공통 렌더러](../pressure_plate_art.py), [A 연결부 상태 연결](../lower_route_a.py).

원본의 실제 형태는 좌상단 기준 `(33, 275, 2140, 583)` 부근이다. 이미지의 투명 여백은 설정의 crop으로 제외하며 파일 픽셀이나 알파를 다시 칠하지 않는다. 모든 아트 설정은 게임을 다시 실행하면 반영된다.

## 참고와 미술 판단

- **HK-GP24**: 검은 윤곽과 선명한 플레이 접촉면, 절제한 녹색·청록색. 캐릭터나 원작 오브젝트는 복제하지 않는다.
- **SS-CK-06**: 큰 뒤 기계와 실제 접촉 장치의 구분. 낮은 상판과 어두운 기계 틈으로 버튼의 기능을 읽히게 한다.
- [기존 23종 장식](../assets/terrain/moss-grotto-floor-decor/README.md): 둥글고 깨진 석재, 짙은 청록 그림자와 제한된 이끼색을 직접 재질 기준으로 사용한다. 이번 작업에서는 장식 배치를 늘리지 않는다.

원본 PNG SHA256: `566b6aa512353fb2bb1729c4a7cbe04793a8ecb767eab3057fa0fe4a78f65362`.

## 실행 화면 재현

```powershell
.\.venv\Scripts\python.exe tools/preview_pressure_plates.py
.\.venv\Scripts\python.exe -m unittest tests.test_lower_route_a tests.test_lower_route_a_art tests.test_map1_layout tests.test_game_config
```

실제 SDL 렌더러의 기본 창 해상도 960×540, 카메라 0.45에서 전원 버튼 대기·가동, 하단 봉인판 대기·타이머, 상단 접근·봉인 해제를 촬영한다. [화면과 동작 기록](pressure-plates/)에서 확인할 수 있다. 전체화면에서 장시간 직접 조작한 감각과 성능은 별도로 측정하지 않았다.

[안내 효과 32프레임](pressure-plates/power-guidance.webp) · [판정·전원·문 개방 검증 결과](pressure-plates/verification.json). 기존 관련 검사 17개와 새 미술 설정의 기본값·오류 입력 검증을 확인한다.
