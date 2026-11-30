# 첫 추락 착지방의 거리감

2026-12-01 적용. 첫 동굴의 문양벽 앞에서 바닥이 무너진 뒤 도착하는 큰 `landing` 방이다. 기존에는 바닥·천장·먼 벽·기둥이 불투명 그림 한 장으로 함께 움직였다. 원경·중경·플레이 지형을 독립 자산으로 분리했다.

![착지방 중앙](landing-depth-center.png)

## 레이어 구성

| 층 | 표현 | 수평 시차 | 단독 화면 |
| --- | --- | --- | --- |
| 원경 | 낮은 대비의 먼 암벽, 거대한 겹아치와 작은 뒤쪽 구조. 넓은 청회색 공기로 거리를 표현 | 0.25 | [원경](landing-depth-far.png) |
| 중경 | 좌우 폐기둥·무너진 아치·자연 암주. 원경 일부를 가리고 밑동은 얕은 안개 속에 묻음 | 0.60 | [중경](landing-depth-middle.png) |
| 플레이 영역 | 바닥 상면·거친 단면·출구와 가까운 천장. 배우와 같은 변환, 발 디딜 면을 선명하게 유지 | 1.00 | [지형](landing-depth-play.png) |
| 가장자리 전경 | 재사용한 작은 바위 군집을 낮고 어둡게 배치. 그림자와 약한 주변광으로 둘레 깊이를 보조 | 1.10 | [왼쪽](landing-depth-left.png) · [오른쪽](landing-depth-right.png) |

원경→뒤 안개/산란광→중경→얕은 공기층→플레이 지형/천장→배우→앞 바위 순서다. 뒤 광막이 배우나 가까운 천장을 덮지 않게 한다. 바닥 단면은 깊이에 따라 어둡게, 착지점 부근 상면은 약한 반사광으로 읽히게 한다. 천장 중앙의 추락 통로는 열어 두었다.

## 추락과 저장 재개

추락 배경은 원래 수직 통로를 유지하다가 원본 이미지 깊이1250~1390px에서 새 레이어로 서서히 전환한다. `OpeningCave.landing_scenery()`가 추락과 착지 이후에 같은 미술 객체를 공유한다. 기존 통로 이미지의 알파는 전환 후255로 복원한다.

착지와 저장 로드는 모두 카메라0.37을 사용한다. 방 폭4096, 바닥y0, 착지x2048, 오른쪽 상호작용 출구x3952.64를 유지했다. 플레이 자산의 원본 바닥행1421/1536이 월드y0에 대응한다. 이후 유물 통로로 이동하는 E 상호작용과 진행은 기존 규칙을 따른다.

[실제 추락·일어나기39프레임](landing-depth-fall.webp) · [착지방 좌우 보행72프레임](landing-depth-walk.webp)

## 설정과 확인

배치·색조·시차·공기층·천장 틈·카메라·전환 범위는 `data/landing-chamber.json`에 있다. 누락된 값은 기본값을 사용하고 유한 좌표·정렬된 범위·색·알파·플레이/천장 시차1.0을 검증한다. [개별 원본과 정확한 생성 프롬프트](../assets/terrain/landing-chamber-depth-v1/README.md)

관련28개 검사에서 새 설정과 SDL 상태/화면 양끝, 기존 동굴/추락, 저장 재개와 기본 시작을 확인했다. 실제 업데이트로 조사→붕괴→추락→착지→좌우 보행을 재현하고 중앙/양끝/단독 레이어를 검수했다. 전체화면 수동 장시간 플레이와 성능은 별도 측정하지 않았다.

```powershell
.\.venv\Scripts\python.exe tools/preview_landing_chamber_depth.py
.\.venv\Scripts\python.exe -m unittest tests.test_landing_chamber_art tests.test_opening_cave tests.test_opening_cutscene tests.test_save_state tests.test_save_main tests.test_relic_start
```
