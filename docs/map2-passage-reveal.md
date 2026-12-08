# 맵 2 정상 회랑과 엔딩 통로

## 본편 동선

첫 보스 격파 후 하단 A 착지대 오른쪽 봉인 통로와 다리를 건너 맵 2에 들어간다. 기존 상승로를 올라 정상 체크포인트에 도착하면 왼쪽으로 걸어 건물 내부 회랑에 들어갈 수 있다. 앞벽은 0.3초에 걸쳐 투명해지고, 밖으로 돌아오면 복원된다.

회랑은 왼쪽 끝 x=−2160까지 이어진다. 끝에는 첫 동굴의 문양을 사용한 석벽이 자리한다. 바닥에 서서 문양 가까이에서 `E`를 누르면 엔딩 화면이 열린다. 본편의 엔딩 화면에서 `Enter` 또는 `Esc`를 누르면 타이틀로 돌아간다. `main.py --map2-blockout`으로 같은 회랑을 직접 살펴볼 수 있다.

현재 구조의 배치와 문양 조사 범위는 [구간 JSON](../data/sections/map2-ascent.json)의 `ending_passage`에서 조정한다. 현재 화면과 경로 재생 기록은 다음 명령으로 `.cache/map2-ending-preview`에 저장한다.

```powershell
.\.venv\Scripts\python.exe tools/preview_map2_exterior.py
```

## 초기 회랑 구현 기록

2026-12-08 초기 구현에서 출입구를 외벽의 바닥·천장 단면에 연결했다. 바닥과 천장, 단면, 캐릭터를 화면에 유지하고 시야를 가리는 앞벽을 0.3초 동안 페이드했다. 아래 치수, 재생 기록, 캡처는 확장 이전 회랑의 구현과 검증을 기록한다.

[전체 맵](map2-underground-city/overview.png) · [외벽의 면과 기단](map2-facade-architecture.md) · [현재 이미지와 검수 기록](map2-underground-city/README.md)

### 설정과 실제 보행 공간

배치와 공개 경계는 [구간 JSON](../data/sections/map2-ascent.json)의 `boss_passage`, 페이드 시간은 [게임플레이 설정](../data/gameplay.json)의 `map2_passage.fade_duration`에서 관리한다. [맵 설정 검증](../map2_layout.py)은 유한한 범위, 양수 깊이, 여유값의 순서, 실제 바닥·천장·끝벽 ID와 연결 위치를 확인한다. 시간 설정도 기본값과 유효성 검증을 갖춘다.

| 설정 | 초기 값과 역할 |
| --- | --- |
| `boss_passage.bounds` | `[-720,3038,0,3300]`. 왼쪽 끝부터 외부 입구까지의 내부 공간. 보행선3038과 천장3300은 기존과 같다. |
| `entrance_bounds` | `[-150,3038,0,3300]`. 외벽에 연결된 출입구의 기준 범위. 끝 도착 검사와 분리한다. |
| `depth` | 96월드. 천장·바닥 단면의 깊이. 출입구 기준 왼쪽 끝에 더해 보이는 개구부는 x−246..0이 된다. |
| `reveal_margin` / `reset_margin` | 16 / 40월드. 캐릭터 몸통 왼쪽이 입구 x0에서16 이내로 들어오면 공개를 시작하고, 나올 때는40을 넘어야 복원한다. 경계에서 조금 움직여도 전환이 반복되지 않는다. |
| `floor` / `ceiling` / `end_wall` | `summit-passage-floor` / `summit-passage-ceiling` / `summit-passage-end`. 실제 내부 지형 참조. |
| `map2_passage.fade_duration` | 0.3초. 완전 불투명과 완전 공개 사이의 전환 시간. |

기존 `summit-passage-floor`만 왼쪽으로 연장하고 내부 천장과 끝벽을 추가했다. 바닥은 x−760..−252, y3010..3038이고, 천장은 x−760..−252, y3300..3328이다. 끝벽 x−760..−720이 회랑을 막는다. 기존 정상 발판 x−140..235와 왼쪽 외벽 상면이 이 바닥에 이어진다. 기존 충돌 객체21개 중 연결 바닥 하나만 바뀌고 객체 두 개가 추가되어 총23개다.

### 렌더 순서와 시간 기반 페이드

[회랑 렌더러](../map2_summit_art.py)는 같은 건물 정면을 바탕으로 내부 암부·기존 석재 벽·바닥·천장·입구 단면을 그린다. 캐릭터와 유물 등 플레이 요소를 그린 뒤, 보행선3038과 천장3300 사이의 앞벽만 마지막에 겹친다. 이 앞벽의 불투명도만 바뀌며 바닥·천장·단면과 건물의 나머지 면은 유지된다. 뒤쪽 도시와 동굴 배경의 형태도 그대로다.

[PassageReveal](../map2_passage.py)은 경과 시간 `dt / fade_duration`만큼 현재 불투명도를 이동시킨다. 진입하면1에서0, 밖으로 나오면0에서1로 움직이며 도중에 방향을 바꾸면 현재 값에서 역전한다. 프레임 수에 의존하지 않고0..1을 벗어나지 않는다. 내부 벽의 명암은 캐릭터와 바닥이 보이는 정도로 남겨, 공개된 공간이 완전한 검은 구멍처럼 보이지 않게 한다.

| 실제 상태 | 캡처 |
| --- | --- |
| 정상 도착, 앞벽 불투명1 | [summit.png](map2-underground-city/summit.png) |
| 입구 진입 중, 앞벽 약0.56 | [passage-fading.png](map2-underground-city/passage-fading.png) |
| x−480.4 내부 보행, 앞벽0 | [entrance-interior.png](map2-underground-city/entrance-interior.png) |
| x−695.4 끝쪽 도착, 앞벽0 | [left-passage.png](map2-underground-city/left-passage.png) |
| 외부 복귀, 앞벽1 | [passage-returned.png](map2-underground-city/passage-returned.png) |

### 국소 이동 경계와 카메라

구간 전체 `bounds=[-360,-420,1840,4000]`와 `camera_settings.bounds=[-400,-220,1920,3800]`는 그대로다. [상승로 런타임](../map2_ascent.py)의 `apply_player_bounds`가 캐릭터의 x/y가 회랑 안일 때만 왼쪽 이동 범위를 연다. 회랑을 벗어나면 기존 경계−360과 `WORLD_MARGIN=64`를 적용하므로 하층의 실제 왼쪽 이동한계−296을 유지한다. 구간 전체를 넓혀 외벽 뒤로 우회하는 동선을 만들지 않는다.

상승로의 카메라 x−400, 줌0.5, 높이 추적 설정은 유지한다. 회랑 안에서만 입구로부터 왼쪽 이동한 거리만큼 목표 x를 옮겨 내부를 따라간다. 나올 때는 기존 응답 속도로 원래 구도로 복귀한다. 원경·중경의 원점과 기존 시차0.25/0.60, 붙어 있는 발판·장치의 플레이 변환은 바꾸지 않는다.

### 저장·복구·도착 상태

바닥에 서서 저장한 내부 위치는 [기존 저장 구조](../save_state.py)의 현재 포즈와 `resume_safe`로 복원한다. 저장 포즈의 범위를 검사하기 전에 회랑의 국소 이동 경계를 적용하고, 실제 지형과 겹치지 않으며 발이 지지되는지 확인한다. 위치가 복원되면 앞벽은 대기 없이 공개 상태로 초기화한다. 앞벽 불투명도는 저장 항목으로 추가하지 않고 위치에서 다시 결정한다.

R 또는 사망 재시작은 기존 `spawn_pose`를 사용한다. 정상 체크포인트를 획득했다면 `(220,3038,0)`의 외부로 돌아가고 앞벽은 즉시 불투명해진다. 유물 복귀·차폐문·체크포인트의 기존 진행 저장은 유지한다.

`boss_door.bounds=[-700,3038,-600,3300]`는 회랑 끝쪽 도착 검사다. 도착하면 `door_reached`를 기록하지만 `boss_door.implemented=false`는 유지한다. 보스방 로딩이나 새 전투는 추가하지 않았다. 도착 기록은 밖으로 나와도 남기 때문에 앞벽 페이드 조건으로 사용하지 않는다.

### 검수 증거

관련 검사96개를 통과했다. [진입 전·중·후 비교](map2-underground-city/passage-state-comparison.png), [페이드 도중 실제 방향 반전](map2-underground-city/passage-reversal.webp), [반전 상태 수치](map2-underground-city/passage-reversal.json), [상하좌우 카메라 이동](map2-underground-city/attachment-camera-motion.webp)을 보관한다.

[입력 재생 기록](map2-underground-city/verification.json)은 경로 중 포즈를 강제로 옮기지 않고 석궁·유물 이동, 발판 상승, 레일, 장치실·차폐문·유물 복귀, 엄폐 상승과 정상 진입을 재생한다. 회랑 끝 도달까지1,581프레임, 외부 복귀까지1,761프레임이며 각 캡처의 위치·카메라·앞벽 불투명도를 기록했다. 정상 체크포인트와 끝 도착을 확인했다.

[통로 검사](../tests/test_map2_passage.py)는 시간 분할에 따른 페이드 동등성, 경계 여유와 반전·초기화, 실제 SDL 플레이어의 왕복·끝벽 충돌·하층 경계, 내부 저장 복원, 메인 루프의 R 재시작을 확인한다. [기존 상승로 검사](../tests/test_map2_ascent.py)와 [통합 저장 검사](../tests/test_map2_integration.py)도 함께 검수한다. 실제 키보드 전체화면 장시간 플레이와 하드웨어 성능은 이 기록의 검증 범위에 포함하지 않는다.
