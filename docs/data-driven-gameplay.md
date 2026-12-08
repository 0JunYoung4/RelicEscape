# 게임 설정과 맵 배치 변경 방법

자주 조정하는 수치와 배치는 `data/`의 JSON에 두고, 파이썬은 해당 데이터를 읽어 동작을 계산한다. 기본값은 분리 직전과 동일하다. 값을 편집한 뒤 **게임을 완전히 종료하고 다시 실행**해야 반영된다. 게임 안의 R 키로는 파일을 다시 읽지 않는다.

| 바꿀 것 | 파일과 키 |
| --- | --- |
| 이동·점프·벽타기·히트박스 | `gameplay.json` → `player` |
| 공격 명중 시 주인공 반동·지상 마찰 | `gameplay.json` → `player.attack_recoil_speed`, `attack_recoil_duration`, `attack_recoil_ground_friction` ([지상·공중 비교](attack-recoil.md)) |
| 방패 정면 방어 시 주인공 추가 반동 | `gameplay.json` → `shield.block_recoil_multiplier` (기본1.25, 일반 명중보다25% 긴 거리·지상 마찰 유지, [동작](attack-recoil.md)) |
| 방패 방어 불꽃의 크기 | `gameplay.json` → `shield.block_spark_scale` (기본2.0). 재생 시간·접점은 시트 JSON의 프레임 시간·pivot을 사용한다. [제작·연결](shield-block-sparks.md) |
| 주인공 공격 후딜레이 | `gameplay.json` → `player.attack_recovery_duration` (기본0.12초, [입력 예약과 공격 간격](attack-timing.md)) |
| 플레이어 체력, HUD 칸 수, 가시·접촉 피해, 유물 귀환 제한 | `gameplay.json` → `health`, `relic.return_mark_duration`. 기본 `max_health` 100점과 `hud_cells` 10칸을 사용한다. 공벌레 접촉과 골렘 수정탄은 `health.contact_damage` 10점을 공유한다. |
| 주인공 피격 경직·넉백·히트스톱·섬광·무적 점멸·진동 | `gameplay.json` → `player_hit` ([동작과 검증](player-hit-feedback.md)) |
| 첫 유물 안내의 페이드와 읽기 대기 | `gameplay.json` → `relic_tutorial.fade_in_seconds` (0.65), `minimum_read_seconds` (1.2), `fade_out_seconds` (0.45). [동작과 검수](relic-tutorial.md) |
| 지역명·보스명 표시 시간 | `gameplay.json` → `title_cards`의 `area_*`와 `boss_*`. 각각 페이드인·유지·페이드아웃 시간을 초 단위로 지정합니다. 글자와 장식 PNG는 [제작 스크립트](../tools/bake_title_cards.py)로 다시 만들 수 있습니다. |
| 자동 저장·실패 재시도 간격 | `gameplay.json` → `save.autosave_interval`, `save.write_retry_interval` (기본 각5초) |
| 적 체력·피해·공격 간격, B1 점프·집게 회복 | `gameplay.json` → `golem`, `pillbug`, `shield`, `boss`, `rockfall` |
| 하단 카메라, 레일 속도, 석궁, A구간 봉인 제한 시간 | `gameplay.json` → `route_camera`, `rail`, `launcher`, `seal` |
| 유물 위치, 전투방 발판과 바닥문 | `map1-layout.json` → `gallery`, `combat` |
| 하단 A 지형·리프트, B 지형·레일, C 석등·보스방 입구 | `map1-layout.json` → `route_a`, `route_b`, `route_c` |
| 전투방 낙하 착지대의 오른쪽 표지판 | `map1-layout.json` → `route_a.landing_sign_position`, `route_a.landing_sign_width` (원화 좌표와 폭) |
| A 연결부의 밟는 버튼 텍스처·눌림·후광·화살표 | `data/pressure-plate-art.json` → `crop`, `height`, `pressed_scale`, `pulse_period`, `marker_*` ([상태별 안내](pressure-plates.md)) |
| 하단 A/B/C의 공통 배경·중경색·연결 바닥 | `data/lower-route-depth.json` → `pivot`, `recess_*`, `wall_*`, `midground_tint`, `*_seam_width`, `seam_depth` ([연결부 미술](lower-route-continuity.md)) |
| 첫 동굴 추락 착지방의 레이어·시차·안개·카메라 | `data/landing-chamber.json` → `layers`, `back_fog`, `middle_fog`, `camera_zoom`, `descent_blend` |
| 맵2 통로 앞벽 공개 시간 | `gameplay.json` → `map2_passage.fade_duration` (기본0.3초, 유한한 양수). [공개·반전·저장 검수](map2-passage-reveal.md) |
| 맵2 문양 조사 후 귀환 연출 | `gameplay.json` → `opening_return`의 카메라 이동, 흔들림, 붕괴 후 대기와 등장 시간. [시작 동굴 귀환 연출](map2-passage-reveal.md#시작-동굴-귀환-연출) |
| 맵2 연결 통로·공개 경계·좁은 외벽 음영 | `sections/map2-ascent.json` → `boss_passage`, `facade_architecture.buildings`. 내부 공간·입구·끝 도착과 미술 가장자리를 분리한다. |
| 다리와 맵 2 입구 오브젝트 | 기존 `data/sections/bridge.json`과 [구간 맵 에디터](section-map-editor.md) |
| 봉인 통로의 사선광·천장 | `data/sections/bridge.json` → `bridge-approach.exit_lights` (`angle`은 각도), `roof` ([장벽 해제 순서와 화면](bridge-approach.md)) |

예를 들어 유물 흔적을 3초에서 4초로 조정하려면 `gameplay.json`의 `relic.return_mark_duration`만 바꾼다. A구간 압력판은 별도 제한 시간(`seal.seal_window`)을 쓴다. 전투방 중앙 발판 높이는 `combat.center_platform_heights`의 바닥과 윗면 값으로 조절한다. 렌더링과 충돌이 같은 발판 좌표를 읽지만, 점프가 닿는지는 플레이해서 확인한다.

맵 좌표는 기본적으로 월드 단위이고 직사각형은 `[왼쪽, 아래, 오른쪽, 위]`다. 예외로 A 지형의 사각형은 원본 이미지의 `[왼쪽, 위, 오른쪽, 아래]` 픽셀이고, `rail_bend_radius`만 월드 단위다. B 레일은 `[시작X, 시작Y, 끝X, 끝Y]`, 굽은 조각은 끝에 `중심X, 중심Y`를 추가한다. 이어지는 점은 정확히 일치해야 하며 곡선은 90도다. B 두 번째 레일의 5번 조각은 비밀방 정박 구간이다.

두 설정은 `version: 1`을 사용한다. 잘못된 키, 값 타입, 역전된 충돌 박스나 이어지지 않는 레일은 시작 시 파일과 키를 표시하고 중단한다. 설정 파일만 검사하려면 프로젝트 루트에서 다음을 실행한다.

```powershell
.\.venv\Scripts\python.exe -c "import game_config, map1_layout; print('Config OK')"
```

플레이어 상태 전환, 충돌 해소, 보스 패턴 순서, 애니메이션 프레임 및 아트 원본에 묶인 좌표는 파이썬이나 기존 아트 메타데이터에 남겨 둔다. 새 밸런스 값은 기존 설정의 관련 묶음에 추가하고, 표시·판정이 같은 원본을 참조하게 한다.
