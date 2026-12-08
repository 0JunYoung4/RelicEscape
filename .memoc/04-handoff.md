---
memoc: true
type: state
scope: project-memory
created: 2026-11-05T03:23:05
updated: 2026-11-05T03:23:05
status: active
tags:
  - memoc
  - memoc/state
---
# Agent Handoff

Last synced: 2026-11-05T03:23:05

## What Changed

- 2026-12-08 맵 2 엔딩 연결. `ending_passage`는 정상부터 x−2160까지이며 앞벽 페이드와 위치 복원을 사용한다. 끝 문양 조사로 `Map2Ascent.update`가 `ending`을 반환하면 `main`이 저장하고 간단한 엔딩 화면을 연다. 후속 엔딩 연출 작업은 이 전환점에서 진행한다. [재현](../docs/map2-passage-reveal.md)

- 2026-12-08 Map2FacadeArt는 source_return96/return24 UV분리, left-orthographic-v2 기단을사용. Summit은 boss_passage.entrance_bounds와 depth96으로기존개구유지, bounds[-720,3038,0,3300] 불투명내부·상면선+앞벽만fade. PassageReveal(dt/GAMEPLAY.map2_passage.fade_duration=.3) 여유16/40·현재값반전. apply_player_bounds는내부에서만왼쪽확장; follow_camera snap에서reveal위치초기화. save_state는savedpose검사전에국소경계설정. 원본20objects/기믹/camera config/bg동일, 연결floor연장+ceiling/end2개. boss trigger끝으로이동·implementedFalse. 96검사·입력1581/왕복1761·저장/R/2축접합확인. 보스방·전체화면수동/실기기성능미구현/미측정. [재현](../docs/map2-passage-reveal.md)

- 2026-12-08 맵2 원경경로는 map2-ascent-background-v3, city_midground는 facade/tower 두 투명 자산이다. 기존 Map2LowerMidground를 디렉터리별 재사용하며 city→기존ruins 순서로 렌더한다. air_mix0 기본은기존로딩, .40은최초SDL텍스처생성때RGB만혼합/원alpha유지. 구간JSON에서city_midground만추가했고기존모든키동일. preview_map2_exterior가원경단독/중경합성/숨김/복사카메라시차webp도출력. 63검사와1501프레임검수완료. [현재](../docs/map2-underground-city/README.md)

- 2026-12-08 맵2 후경은 map2-ascent-background-v2, 오른쪽 돔은 exterior_roof 미술 설정이다. 오른벽 top2900, 돔은 비충돌 테라스 뒤쪽에 배치. 정상 문 PNG는 미사용이며 Map2SummitArt가 왼쪽 회랑을 렌더한다. 기존 발판·장치·카메라 유지, 회랑 끝 낙하 방지 바닥108 추가. tools/preview_map2_exterior.py로 입력1501프레임·전체/대표 카메라 재현. 다음 방은 기존처럼 미구현이며 수동 전체화면·성능은 미측정. [결과](../docs/map2-underground-city/README.md)

- 2026-12-01 방패불꽃은 shield_block_effect.ShieldBlockImpact를기존hit_impacts에추가. ShieldSoldier생성때시트미리읽음, frames.duration/pivot으로221ms·좌우정렬, scale은GAMEPLAY.shield.block_spark_scale2.0. 새정면block분기에서body정면x/겹침중간y로1회생성, 좌표/방향고정. HitImpact.duration=.23추가·공통목록은각duration으로소멸. enter는기존clear, 주인공다음/전경이전에그림. 관련61검사·SDL좌우22프레임/반동4상태17프레임확인, 전체화면장시간/성능미측정. [재현·자산](../docs/shield-block-sparks.md)

- 2026-12-01 방패추가반동: shield.block_recoil_multiplier 기본1.25/1이상검증. LowerCaves는방패check_strike전후last_swing변경+피해False로새정면방어만판별하고 -shield.direction으로반동. Player.recoil_strength는기존이동적분에만곱해지상45/공중135·시간.08/.24유지. 같은swing의active더강한세기만승격/타이머유지, 새swing일반명중은1로복귀. hurt/충돌/벽점프우선정책유지. 관련61검사·SDL4상태17프레임확인. 장시간수동·성능미측정. [설정·재현](../docs/attack-recoil.md)

- 2026-12-01 맵2 1단계는 map2_layout.py(구간 JSON 검증) / map2_ascent.py(기존 석궁·RailCarriage·Player 재사용) / data/sections/map2-ascent.json. main --map2-blockout 즉시 실행, 본편 A 홀 끝 진입/입구 왼쪽 홀 복귀. 저장 map2_ascent·map2_checkpoint 추가, 구형 저장 False 기본·활성 체크포인트 선복원. 함정은 판정 없는 표식이고 몬스터/보스방/엔딩 없음. SDL1091프레임 연속입력과10장 검증. 같은 왼벽18회로 레일없이 feet1970 도달했으나 다음발판/정상 우회는 확인못함. 수동전체화면·성능 미측정. 2단계 후경 이후는 별도 요청까지 진행하지 않는다. [기준·한계](../docs/map2-blockout-implementation.md)

- 2026-12-01 `render_frame.clear_frame`은 physical letterbox까지 검정 초기화, main/title/loading/save/opening/descent/lower/B1에서 호출한다. `test_frame_clear`7개/63상태, preload6·save_state12·save_main5·B1본편1 통과. main/CLI기본 preload=True, 직접run/편집기False유지·7단계에landing/gallery포함. `restore_state(lower_factory=make_lower)`는 미사용 prepared_lower만1회소비, 미리만든A는seal_height=0명시복원. savedR에서B1을버리지않고enter가새health바인딩. 기존9구간 추가IMG/texture0·시작준비21.2초는 dummy/software단발이며실기기FPS아님. 일반사망freshLower 비용은남음. [도구/측정/재현](../docs/runtime-performance.md#방-전환-로딩-개선-2026-12-01)

- 2026-12-01 bridge_approach.exit_lights는 background/play 타원광을 분리하고 roof는 출구로 상승, 복도 PNG 2개 제거. 후속 사선광은 angle(기본0/−180..180)로 회전, 주광28도·중심화면밖·opacity90/55·바닥50으로 광량축소. 렌더/편집기11검사·각도오류7종·SDL확인. SDL소프트웨어는 흰1px텍스처로 얇은 조명삼각형 오류 회피·blend/clip보존. bridge_sealed는 B1+bridge_release_seen(완료)까지 True; 해제중장벽/teleport유지·draw는release우선. 방밖age정지, 완료때terrain갱신, 미완료저장은앞쪽복원/재생. 관련29검사·SDL96프레임확인, 수동전체화면/성능미측정. [재현](../docs/bridge-approach.md)

- 2026-12-01 player.attack_cooldown_remaining은공격시animation.duration+GAMEPLAY.player.attack_recovery_duration(.12)로시작해게임dt차감. attack_time은기존모션끝None,애니late50ms예약은후딜끝소비·후딜late50ms입력추가예약. crouch/wall취소·teleport는대기유지,recover/take_hit은0. 기본값/잘못된값4종·46+29검사·본편정지중counter고정/재개감소통과. 장시간수동미확인. [재현](../docs/attack-timing.md)

- 2026-12-01 공격반동은 player.attack_recoil_speed900/duration.24/ground_friction3. recoil_remaining을속도비율로유지하고지상에서3배빨리소모해36/108월드. 착지다음갱신부터마찰·일반점프는유지·벽점프/막힘은취소·잔여dt입력복귀. 기존설정누락기본3·오류4종, 반동10·관련설정/피격/히트스톱과SDL17프레임확인. 장시간전체화면감각미확인. [재현](../docs/attack-recoil.md)

- 2026-12-01 피격: Health의 유효피해 이벤트를 apply_hit_reaction으로 한 번 소비, take_hitstop으로 본편/B1 시계에 연결. Player.hurt는 공격/예약/벽점프 취소·충돌 기반 감쇠넉백/상향반동, 발 앵커 회전과 flash/opacity·알파 복원. 렌더 shake는 HUD/실좌표와 분리. 새 Player/Health/VFX 검사와 실제 본편 좌우접촉/공중수정탄 캡처 확인, 전체화면 수동/장시간 성능 미측정. [설정·도구·검증](../docs/player-hit-feedback.md)

- 2026-12-01 `lower_route_backdrop.py`/`data/lower-route-depth.json`: A/B/C공통회랑1회·반전접합석벽·공통벽/부조pivot. lower_caves는전체배경/중경뒤전체지형으로정리, connection RGB환경색만변경·alpha유지. AB660/BC360폭바닥은A원화crop+양옆/하단fade·23종돌/이끼로연결, C기존690fade를BC폭/2로좁힘. 도형판정/카메라/버튼유지. 하단28/최종미술7·SDL6뷰/58프레임확인, 장시간수동/성능미측정. [재현](../docs/lower-route-continuity.md)

- 2026-12-01 `relic_tutorial.py`/main: 실제획득False→True에v2열기·전체정지, .65/1.2/새X/.45. firstdraw의실제viewport캡처(scale1로읽고복원)로정지배경,닫힘프레임1회복원후해제. 게임clock/저장playtime0·입력clear·진행저장계속, 보유load미표시. config기본값/검증·관련35검사·SDL99프레임/정지89·물리/논리해상도와resize확인. 전체화면장시간수동은미측정. [재현·화면](../docs/relic-tutorial.md)

- 2026-12-01 `pressure_plate_art.py`/`data/pressure-plate-art.json`: A전원/봉인판2개공통PNG·height36/contact.4·1.8초후광·아래화살표. 하단→상단안내·완료점등,원본alpha/crop유지. `lower_route_a_art`는구형베이지버튼90×38px만인접바닥UV치환. 안내는레일다음그림. 관련17검사·SDL6상태/32프레임;전체화면수동/성능미측정. [재현](../docs/pressure-plates.md)

- 2026-12-01 `LandingChamberArt`/`data/landing-chamber.json`: far.25→뒤fog/light→mid.60→midfog→play1/ceiling1→actor→near1.10. 새PNG3층·원본alpha유지. `OpeningCave.landing_scenery()`가캐시공유, draw_descent는oldshaftBLEND/alpha로1250~1390sourcepxcrossfade후255복원. `LowerCaves`landingenterzoom.37로save로드와일치. 원폭4096/floor0/door3952.64보존. 관련28검사·실제fall39/walk72/양끝뷰확인. [재현](../docs/landing-chamber-depth.md). 전체화면장시간/성능미측정.

- 2026-12-01 main기본전투시작을폐지하고타이틀→save_menu→opening으로연결. save_game는LOCALAPPDATA/RelicEscape/saves의3슬롯원자저장/검증/백업,save_state는영구진행/안전재개,autosave는5초·milestone·최종flush. savedR는로드,사망은진행보존재시도. image_gen개별UI5PNG·원본alpha유지. latest89검사와메뉴3상태/시작SDL확인. 개발용--opening/--after-relic/--combat/editor는세이브우회. 전체화면장시간/강제전원차단미시험. [현재명세](../docs/save-system.md)

- 2026-12-01 `bridge_approach` 진입·귀환은 하단 A 오른쪽만 사용한다. 전투방 직접 우측 전환과 출구 렌더링을 제거하고 오른쪽 벽 충돌을 유지했다. `save_state.validate_state`는 구형 combat 귀환을 route_a로 정규화한다. 통로0..1100/고정카메라−590,−315,.42와 다리1100..7180은 유지. 관련31개·저장/자동저장25개 및 SDL 하강/왕복96프레임 확인. 전체화면 수동·성능 미측정. [재현](../docs/bridge-approach.md)

- 2026-11-30 `gallery_scenery.py`를 MossCaveArt.gallery_scenery로lazy연결했다. 원경.25/중경.60/전경1.10, 기준x4386·light_x5526, bounds(3126,-400,7926,1200). 뒤광막→중경→지형/봉인석→기능후광→배우→천장/전경. `RelicShrine.draw_light(backlit=True)`는gallery만위빔을없애고작은반사광을남긴다. sharedMoss tint기본255로다른방보존. 유물5346/100·픽업135/.32·기둥/발판판정유지. 관련16개 검사와SDL6뷰/단독4층/이동24프레임확인. [재현](../docs/relic-gallery-depth.md). 수동전체화면/장시간성능미측정.

- 2026-11-30 시작 동굴은 큰 중경암반/로드/전용shade를 제거해 `draw_midground`가 안개0.30만 그린다. 기존 큰 전경4군집1.06+새 `near-small-stones.png` 작은6군집1.10. `near_face_shade(bounds,exposure)`는 높이/면방향별 주변반사광으로 일부윗면·측면만 드러내고 앞면/밑동은그늘로 남긴다. 원본alpha유지·직사입구광미적용. 관련9검사15.013초(p95>=10,p99<=32,역광차<=4)와최종SDL/이동확인. 중경PNG는보관용. [현재 화면](../docs/opening-cave-depth.md)

- 2026-11-30 시작 동굴은 `entrance_exposure`의 월드 광원장과 원경/중경/바닥/천장/벽별 shading을 사용한다. 근접 석순은 차폐된 고정 주변광14/21/28, 배경 광막은 중경 뒤. 바닥도 메시로 그리되 구간별left/right와UV를 잘라 붕괴 구멍을 보존한다. 조명 관련10개 검사(9개18.315초+구멍1개1.693초), 최종 SDL정지/이동을 확인했다. AGENTS/MAP_VISUAL_GUIDE의 상시 규칙으로 반영. 정적 노출/AO 근사이며 실시간 그림자 투사·성능 계측은 없다.

- 2026-11-30 시작 동굴에 `opening_cave_art.py`와 독립 PNG3종, 수평 시차0.45/0.75/1.06, 입구 산란광/지형 뒤 낮은 안개를 적용했다. 바닥 작은 장식은 삭제하고 근접 석순4군집의 밑동을 보행면 아래로 숨긴다. 좁고 낮은 동굴과 문양v7의1.0 페이드/명시적BLEND를 유지한다. `tools/preview_opening_cave_depth.py`가 실제 SDL입구·중앙·문양·점프·붕괴와 단독층/이동WebP를 재현한다. [명세](../docs/opening-cave-depth.md). 전체화면 수동 감각과 장시간 성능은 미측정이다.

- 2026-11-30 공통 `roar_camera_shake`는 포효0.72초부터2.7초간 진동하고0.25초에 감쇠한다. `B1EncounterStage.draw`는 _view/유물 보기 뒤 한 번 적용하며 독립 포효도 같은 함수를 쓴다. 낙하/착지 포함 가로±12·세로±9아트px 제한. 관련27개 검사와 갱신한 SDL 카메라 좌표/영상을 확인했다. 전체화면 수동 감각/성능은 미측정이다.

- 2026-11-30 포효0.72–1.07초는 입력/버퍼를 끄고 grounded crouch/공중 중력을 처리한다. 이후 방 전체폭4,820월드를9구역으로 나눠 무작위 순서·개별0.06–0.14초차로 낙하한다. 모든 그림자는 경직 뒤 시작해0.75초 예고한다. 관련39개 검사·경직/방 전체 SDL과 피격85/회피100 확인. 최신 도구3종은 `preview_b1_combat_roar.py`, `preview_b1_roar_rockfall.py`, `preview_b1_roar_room.py`. 전체화면 수동 감각/성능은 미측정이다.

- 2026-11-30 `Attack.ROAR`/`combat_roar`로 일반 공격3~5회 뒤 포효를 선택한다. 회복 뒤 선택·50% 은신 우선·2페이즈 인덱스 보존·조작 잠금 없음. 종료/사망/격파에 낙석 정리. 포효 집게19자세는 기존 JSON/빌더에 포함해224프레임/432판정이다. 관련37개 검사와 `preview_b1_combat_roar.py`의 실제 복귀를 확인했다. 전체화면 수동 감각/성능은 미측정이다.

- 2026-11-30 포효 낙석의 `start`는 발판 인자를 받지 않고 전부y=0으로 생성한다. 공중 발판은 돌을 막지 않으며 그림자/파편도 최하단이다. `shake_offset`은 낙하 중 진동→착지0.18초 충격을 계산한다. 관련18개 검사·SDL 피격85/회피100을 확인했다. 전체화면 수동 감각/성능은 미측정이다. 본편 첫 집게 사망 검사는 무작위 낙석을 정리해 목적을 분리했다.

- 2026-11-30 포효 낙석의 착지 나이를 기준으로 회전 파편8개(0.32초)와 진동(0.18초)을 계산한다. `RoarRockfall.shake_offset`은 동시 충돌을 합산하지 않아 그리기를 반복해도 진동이 재시작되지 않는다. 관련8개 검사·SDL 파편/피격85/회피100을 확인했다. 최신 도구는 착지 PNG와 진동 JSON도 기록한다. 전체화면 수동 감각/성능은 미측정이다.

- 2026-11-30 포효 돌 반폭60–90월드(이전40–60), 그림자 외곽 폭2.48×반폭/높이44·중심 폭2×반폭/높이28로 가독성을 높였다. 실제 착지면에 최대 농도로 그린다. 관련7개 검사·SDL 피격85/회피100을 확인했고 전체화면 수동 감각/성능은 미측정이다. `preview_b1_roar_rockfall.py`는 예고 정지 화면도 저장한다.

- 2026-11-30 포효 낙석4단계 완료: `tools/b1_roar_rockfall.py`는 시도마다 새 위치를 고르며0.75초 예고·1초 낙하·15 피해/기존 무적을 처리한다.0.72초부터 회피, 발판 차폐·사망/종료 정리를 적용했다. 실제 SDL 피격85/회피100·보스192와 관련30개 검사를 확인했다. 최신 미리보기는 `tools/preview_b1_roar_rockfall.py`; 전체화면 수동 감각과 성능은 미측정이다. [명세](../docs/b1-roar-rockfall-plan.md)

- 2026-11-30 B1 몸체 배율은 `tools/b1_body_scale.py`의 기존 돌판 폭130px 기준이다. 숨기기1.04·포효130/107배이며 알파128 이상의 발 끝을 프레임별 접지점으로 쓴다. 원본을 바꾸면 측정 기준을 재확인한다. [같은 카메라의 전후 비교](../docs/b1-body-scale.md), 관련4개 검사와 SDL 자세/동작을 확인했다. 전체화면 수동 감각·성능은 미측정이다.

- 2026-11-30 B1 도입은 `tools/b1_opening.py`의 충돌2.70초·기상 완료4.97초 뒤 포효로 이어진다. 초기 등딱지도 `shell-reveal-animation-v3.webp`의 닫힌 자세로 통일했다. 피격은 연출뿐이며 HP192 유지. `python tools/preview_b1_opening.py`로 실제 SDL GIF를 재생성한다. 관련4개 검사·장면별 접지/크기를 확인했고 전체화면 수동 감각·성능은 미측정이다. [현재 화면](../docs/b1-opening-rockfall-v2.gif)

- 2026-11-30 [B1 양 집게 피격](../docs/b1-claw-hitboxes.md): 평소에도 노출 집게에 지상·점프 베기 피해.205프레임의 개별 사각형을 프레임·좌우 방향에 맞춰 변환한다. 몸통 확대 없이 은신·공격 진행을 유지한다. 원본 포즈를 수정하면 `build_b1_claw_hitboxes.py`의 좌표도 재검수한다. 관련19개·SDL 명중 확인, 수동 감각/실기기 성능은 미측정이다.

- 2026-11-30 [몬스터 명중 표시](../docs/enemy-hit-feedback.md): 몸체0.07초·정지0.04초, 골렘 넉백70·공격 유지, 플레이어 반동25.2. 본편은 정지 가능한 게임 시계를 사용하며 단발 입력을 복귀 때 처리한다. SDL 캡처와 자동 검사로 확인했고 전체화면 수동 감각·실기기 성능은 미측정이다.

- 2026-11-29 [구간 편집·테스트](../docs/section-map-editor.md)의 기본 석교와 A 홀은 본편 배치를 사용한다. B~F 제작은 후속이다. 샘플에서는 기존 B1 봉인을 읽기 전용으로 표시한다.

- 2026-11-30 [본편 성채 A 입구홀](../docs/map2-layout-draft.md#본편-a-입구홀)은 석교와 같은 방에서 걸어 이어지는 지하 진입부다. 창 .72·안개 .86·동굴 .3으로 천장·보행면 앞뒤를 나눴다. A 배치 경계는 x=5,520이며 끝 x=7,180부터 B 하층 회랑을 연결할 수 있다.

- 2026-11-28 맵 2 작업을 시작할 때 [A~F 기본 구조안과 원본 도면](../docs/map2-layout-draft.md)을 참조한다. 다리→A 입구홀과 F 최종 보스방→처음 동굴을 양 끝 연결로 잡는다. 구역 치수·장치 세부 동작·체크포인트는 후속 설계 사항이다.

- 2026-11-27 [B1 격파 연출 계획](../docs/b1-hermit-crab-combat-design.md#격파-연출과-다리-장벽-해제-계획)에 4초 타임라인, 격파 자세, 도깨비불, 공간 반응과 사운드, 맵 2 장벽 연결을 정리했다. 구현 시 기존 행동트리의 체력 0 분기와 본편 `b1_cleared`를 잇고, 보스 위치·방향·파편과 첫 다리 방문 잔광을 같은 플레이 기록으로 보존한다. 전용 효과음 재생 경로와 SDL 화면 검증은 제작 단계에 진행한다.

- 2026-11-27 본편의 C↔B1 이동은 `main.py`와 `LowerCaves`에서 처리한다. `lower_route_c.py`는 석등이 켜진 뒤 기존 아치에 열린 통로를 그리고, 바닥에서 문까지 걸어오면 입장 판정을 제공한다. 전투에서는 본편의 플레이어·체력·유물 조작을 사용한다. 사망 시 암전 뒤 C 석등에서 다시 시작하고 격파하면 오른쪽 석문을 열어 C로 돌아간다. 같은 플레이 동안 격파가 유지된다. 맵 2 진입 연결은 후속이다. [본편 진행과 재도전](../docs/b1-hermit-crab-combat-design.md#본편-진행과-재도전)

- 2026-11-27 [B1 독립 조작 테스트](../docs/b1-hermit-crab-combat-design.md#기본-교전-조작-테스트)는 `play-b1-encounter.cmd`로 실행한다. `tools/b1_combat_tree.py`가 50% 은신과 2페이즈 공격 순서를 관리하고, `tools/b1_encounter_stage.py`가 중앙 집게·바위 충돌·재등장과 연속 낙하를 진행한다. 바닥 복귀와 얼굴 노출 뒤 2연속 낙하로 교전을 연다. 두 번째 낙하는 새 위치를 예고하며 두 번째 착지에 반격 시간이 열린다. 양쪽 레일은 `tools/b1_puzzle_rails.py`, 바위 파쇄는 `tools/b1_boulder_fx.py`가 맡는다.

- 2026-11-27 B 발판은 `lower_route_b_art.py`의 `lower-route-b-surfaces-v1`을 사용한다. 원래 공유 발판은 보존했다. `WAYMARKERS`는 x930/2660/3330, 높이190이며 렌즈와 바닥 조명은 동일 월드 변환이다. 카메라 조정은 `route_camera.py`, A/B 천장 위 노출 방지는 각 art 모듈이다. [비교·재현](../docs/b-passage-surfaces-camera.md). 전체229개 및 SDL B1207/A779/C565 검수, 전체화면 장시간 수동·추가 광원의 프레임 성능은 이번에 측정하지 않았다. 기존 잔랙 없음은 사용자의 직접 확인이다.

- 2026-11-27 성능 수정은 `input_events.py`, `render_mesh.py`, `lower_route_atmosphere.py`, `combat_scenery.py`와 `main`에 있다. 입력은 `poll_events`를 사용해 pico 내부 대기와 FPS 제목 갱신을 피하고 게임 루프가 프레임 대기를 담당한다. 고정 메시 정보는 캐시하되 카메라 정점은 매 호출 독립 생성한다. software의 얇은 클립 광원만 재사용 흰 텍셀 경로로 `width invalid`를 해결한다. [측정·재현](../docs/runtime-performance.md)과 [수치](../docs/runtime-performance-results.json). native10장 일치·전체측정1200화면 오류0. 소프트웨어 C 합성 병목 및 실제 전체화면 장시간 체감은 남은 확인 항목이다. 프로파일은 다른 테스트와 동시에 실행하지 않는다.

- 2026-11-26 C 최신 미술은 `lower_route_c_scenery.py`와 [별도 석벽 레이어](../assets/terrain/lower-route-c-wall-v1/README.md)다. C 문·석등·지형은 기존 `c-terrain.png`와 좌표를 유지한다. B/C 배경은 B 지형 전에 그리고 C는 x0~690에서 사라진다. 옛 C 먼 비석·아치·광막을 다시 덮지 않는다. `python -m tools.preview_lower_route_c_wall`로 기준값·SDL565·왕복·점프·석등·재시작을 재현한다. 관련52개 통과. 장시간 전체화면 수동 조작·기기별 성능은 미측정이다.

- 2026-11-26 B 최신 미술은 `lower_route_b_scenery.py`와 [별도 원화](../assets/terrain/lower-route-b-wall-v1/README.md)다. B 지형과 레일은 기존 렌더러로 그린다. `python -m tools.preview_lower_route_b_wall`가 추적한 geometry baseline과 SDL1207화면·두 레일·비밀방·양방향 연결을 재검수한다. A–B의 옛 far는 다시 덮지 않으며 C 배경은 새 C 렌더러가 담당한다. 장시간 전체화면 수동 조작과 기기별 성능은 미측정이다.

- 2026-11-26 A의 최신 본편 미술은 [독립 석벽 레이어](../assets/terrain/lower-route-a-wall-v1/README.md)다. `lower_route_a_art.py`의 `LIGHTS`, 시차 상수와 식생 배치로 조정한다. `python -m tools.preview_lower_route_a_wall`로 카메라·점프·유물 추적을 재현한다. 지형·장치 스냅샷과 관련 47개 테스트, SDL 779화면을 확인했다. 전체화면 장시간 수동 조작과 기기별 성능은 미측정이다.

- 2026-11-26 [하단 동선 v2 미술](../docs/map1-art-direction.md)을 본편에 적용했다. `lower_route_atmosphere.py`는 원경 시차와 틈빛을, `tools.bake_lower_route_art`는 기존 A·C 원화에서 지형과 장치를 남기는 이미지 작업을 담당한다. [SDL 6장](../docs/map1-lower-route-runtime.jpg). 전체화면 수동 조작 체감과 장치별 렌더 성능은 미측정이다.

- 2026-11-27 B1 방 미술 기준은 [room-art-v5](../assets/concepts/b1-hermit-crab/room-art-v5/README.md)다. `tools/b1_room_art.py`는 v4 원경·중경에 천장 광막, 중원경 계단과 반사광을 합성한다. `tools/b1_combat_terrain.py`는 [B1 전용 발판](../assets/concepts/b1-hermit-crab/platforms-v1/README.md) 네 개를 기존 착지 좌표에 맞춰 석판·레일과 그린다. 배우 윤곽광과 입자는 포효 테스트에서 검수했다.

- 2026-11-26 B1 포효 v4를 `tools.preview_b1_roar_game`에서 미리 본다. 게임 화면을 저장하려면 `--capture <WebP 경로>`를 붙인다. [실행과 캡처](../assets/concepts/b1-hermit-crab/roar-v4/README.md)

- 2026-11-26 첫 전투방의 깊이와 조명은 `CombatScenery`가 원경→중경 유적→지형·식생→전투→근접 전경 순으로 합성한다. `combat_room_lighting.py`에서 두 광막·표면 반사광·전경 산란광을, `combat_vegetation.py`에서 월드 좌표와 식생 색을 조정한다. `tools/preview_combat_atmosphere.py --projectiles --prefix combat-room --output-dir .cache/applied-combat-room`으로 바닥 전투·상단·수정탄·틈빛·붕괴 후 하강로를 재현한다. 바닥 전투와 상단, 붕괴 후 하강 화면은 SDL에서 확인했다.

- 2026-11-26 B1 포효 보스 단독 자산은 [roar-v4](../assets/concepts/b1-hermit-crab/roar-v4/README.md)가 최신이다. 셀 540 × 363, 바닥 기준점 (275, 329), 자세 19장과 가변 유지 시간 2초를 `boss-roar.json`에 기록했다. 0.72초 정점에 v1 효과를 맞춘 비교 시안을 확인했다.

- 2026-11-26 B1 본편 전투는 [페이즈·공격 판정 가안](../docs/b1-hermit-crab-combat-design.md)에서 이어간다. 도입 낙석과 은신 해제용 암석을 분리하고, 벽 근처 낙하 회피 폭·기본 베기 도달·은신 레일 실패 복구·바닥 복귀 대기·C 석등 재시작을 검증한다.

- 2026-11-26 B1 바위 충돌 이후의 포효 시안을 만들었다. `tools.render_b1_roar_pose`, `tools.render_b1_roar_effects`, `tools.render_b1_roar_preview`로 24fps 시트와 보스방 GIF를 재생성한다. C 전실에서 B1 입장·전투 상태 전환을 구현할 때 포효 레이어를 연결한다. 기획과 기준점은 [포효 자산 문서](../assets/concepts/b1-hermit-crab/roar-v1/README.md)에 있다.

- 2026-11-26 [하단 A–B 비석의 레이어 구도](../docs/lower-route-ab-depth.md)를 적용했다. 게임 이동과 렌더러로 두 고정 구도·양방향 카메라·아래층 착지를 검사했다. 전체화면 수동 키 조작은 미확인이다.

- 2026-11-26 하단 A–B 절벽의 몸체 알파와 보행선 `y=180`을 [접합부 문서](../docs/lower-route-ab-terrain-join.md)와 `tests/test_lower_route_a.py`에서 확인할 수 있다. SDL과 Direct3D 11에서 자동 이동과 카메라 비교를 실행했다. 전체화면 수동 조작은 미확인이다.

- 2026-11-25 A 첫 레일 위층에 유물 설치 발판, 아래층에 3초 시작 발판을 배치했다. `LowerRouteA.update_seal`은 일반 이동과 `E` 도착 뒤에 호출된다. `tests/test_lower_route_a.py`에서 실제 입력으로 퍼즐 개방과 연속 A→B 진행을 확인한다. 쌍날 파수꾼과 공명 골렘은 `docs/DESIGN_DISCUSSION.md`의 전투 후속 후보다.

- 2026-11-25 전투방 전용 배경·식생은 `CombatScenery.draw_background`와 `draw_floor_plants`에서 그린다. `tools/preview_combat_atmosphere.py --projectiles --prefix relic-grotto --output-dir .cache/relic-grotto`로 공벌레, 수정탄, 상단, 개방 큐, 하강 화면을 확인한다.

- 2026-11-25 전투방 클리어 뒤 `LowerCaves.exit_cue_time`이 정적과 틈새 빛을 진행하고 그 뒤 돌벽·덮개를 연다. `CombatScenery.draw_exit_seam`은 덮개 왼쪽 끝에 빛을 그린다. `tools/preview_combat_atmosphere.py`의 `-seam.png`로 상단 발판 시점에서 확인할 수 있다.

- 2026-11-25 첫 전투방 순서는 `lower_caves.py`의 `combat_phase`와 `update_combat_encounter`에서 관리한다. 문이 닫히는 동안 적이 표시되거나 피해를 주지 않는다. 공벌레 사망 연출은 골렘 단계에서도 계속 재생된다. `tests/test_combat_trigger.py`와 `tests/test_combat_clear.py`에서 순서를 확인한다.

- 2026-11-25 C 전실과 재도전 석등, B1 봉인문 미술을 추가했다. `lower_route_c.py`에서 위치를 관리한다.

- 2026-11-23 본편 A 구현. `LowerCaves`의 `route_a`가 전투방 하강 끝에서 낙하 속도를 이어받는다. `lower_route_a.py`의 이미지 좌표가 벽·레일 기준이며 미리보기도 같은 궤도를 사용한다. B는 왼쪽 출구에서 연결하면 된다. 전체 테스트는 `.\.venv\Scripts\python.exe -m unittest discover -s tests`.

- 2026-11-23 `docs/map1-lower-route-blockout-v3.md`가 최신 설계. 첫 구간 낙하→바닥 버튼→E 장착/X 타격→정차 E→연속 출구 바닥. 정차 발 높이는 출구보다 20 높고 절벽까지 160 여유. 기존 판정 기준 레일 샘플 505곳과 점프 우회 거리 검토. 실제 플레이에서는 도크 접근, 회수 손잡이, 벽점프 제한과 구간 전환을 확인한다.

- 2026-11-24 A와 B는 `lower_route_connection.py`의 수평 돌길로 이어진 한 월드다. 발판·레일 좌표는 `lower_route_b_layout.py`, 구간 동작은 `lower_route_b.py`에 있다. 현재 왼쪽 끝은 C 연결 통로까지이며 후속 방은 미구현이다.

- 2026-11-23 첫 맵 하단 동선용 이미지 시안6종은 `assets/structures/map1-lower-route/README.md`에서 확인. 범위는 전투방 아래 착지→하단 연습길→왼쪽 B1이며 맵2나 최종 성소가 아니다. 기존 이끼 통로와 같은 청록 돌/둥근 잎/유물 제단의 육각 홈. 납품은 잔해·벽점프 기둥·돌다리·가시·길잡이 석등·B1 아치, 내장 image_gen 개별 투명 PNG 및 프롬프트/manifest. 아직 실제 맵에 배치하거나 충돌/재도전 기능을 연결하지 않았다. 향후 구현 시 잎/뿌리/옅은 알파 경계는 장식으로 취급하고 실제 돌 상면·벽면·가시 높이에 맞춰 판정을 수동 설계. 석등에 회복/저장 기능을 추가하는 결정은 아님.

- 2026-11-23 전투방 판독 개선을 `combat_scenery.py`·`lower_caves.py`·`moss_art.py`에 적용. 참고 HK-GP05/HK-GP37/SS-HH-06. 실제 골렘 수정탄 프레임과 높은 시점은 `docs/combat-readability-{comparison.jpg,high.png,projectiles.png}`. 재생성 `tools/preview_combat_atmosphere.py --projectiles --prefix combat-readability`. 동일 카메라에서 지면 아래 SDL 렌더 픽셀 일치. 수동 플레이와 실기기별 프레임 성능은 미측정. 이미지 생성 참고 자료 활용은 AGENTS.md에 지속 지침으로 기록.

- 2026-11-23 두 게임 참고244장을 프로젝트 제작 데이터로 정리. 시작점 `docs/reference-production-guide.md`와 `docs/references/hollow-knight-silksong/index.html`. 이미지별 관찰·재질·전경/배경·빛·주요 적용 구역·P01~P20·B01~B20 연결, JSON/JSONL/CSV 및 검색 CLI. `project-targets.json`은 최신 두 맵의 실제 위치·구현 상태 대응이며 독립 성소 맵을 추가하지 않는다. 신규199장 PNG, 기존45장 원본 참조; 개발판3·상세2·효과2·상태변형4를 공간233장과 구별. 수집기는 이전 배치 보존, 신규 시각 관찰 없으면 빌드 실패. 재생성 build_database.py→build_analysis_plates.py→build_database.py, validate_database.py 실행. 브라우저 필터/비교 실제 클릭은 도구의 로컬 접근 정책으로 미검증; 우회하지 않았다. 이미지·파일/픽셀해시244·로컬링크518·구조·CLI·JS문법은 확인. 상세는 에이전트 작업로그 `worklog/codex/2026-11/20261123-hollow-knight-silksong-reference-database.md`.

- 2026-11-23 두 맵 재설계안을 `docs/INITIAL_DESIGN.md` v1.2 6절과 README에 기록. 확정은 2개 맵·맵2 유적/복합 퍼즐/몬스터/최종 보스까지이며 세부 방 배치·봉인2개·B1 재사용·사망 상태 유지 방식은 검토안. 구현 시 사용자 후속 피드백 반영 후 레일 재사용/발사 실패 복구/좁은 틈 귀환 끼임/사망 진행 플래그를 결정해야 한다. 이전 지도v2를 그대로 3맵으로 구현하지 않는다. 본 작업은 기획 문서만 수정, 게임·PPT·새 지도 이미지는 미변경. 기존 작업 트리의 코드·자산 변경 보존.

- 2026-11-23 유물 제단의 최신 비주얼은 `assets/concepts/relic-acquisition-shrine-lighting-v2.png`: 천장 틈→봉인석 파손 틈→유물로 청백색 빛이 내려오며 유물 후광/받침대 반사광을 강조. 내장 imagegen 편집 전체 장면, 디자인 시안만 전달했고 실제 게임 미적용. 프롬프트/JSON 동봉, 생성 파일 복사 해시·PNG 디코드·시각 검토/diff 확인. `tools/preview_relic_shrine.py`는 기존 조명 없는 v1 SDL 미리보기만 재생성한다.

- 2026-11-23 전투방 전용 미술 개선 완료. combat_scenery.py의 중경 폐아치/좌우 배경 명암/사선 광막/천장 고정 큰 뿌리, lower_caves.py의 전투방 분기만 연결. `docs/combat-atmosphere-{floor,combat,high,shaft}.png`, camera.gif, comparison.jpg. 기존32+신규4=36개 검증. 새 효과는 지면 아래를 차단하고 공유 색조/SDL 상태를 복원하므로 하강 공개 규칙과 다른 방을 보존한다. 재생성 `tools/preview_combat_atmosphere.py --animate`. 장시간 수동 조작·실기기별 성능은 미측정.

- 2026-11-23 유물 획득 구조물 디자인 완료(게임 미적용): `assets/concepts/relic-acquisition-shrine-v1*`의 파손 육각 봉인석/낮은 받침대. 유물은 PNG에 포함하지 않음. `tools/preview_relic_shrine.py`로 기본0.5/확대0.8 배율 SDL2장 생성·시각 검토. PNG/알파·원본 크롭 일치·컴파일/diff 확인. 배치·충돌 추가는 후속 요청 때 진행하며 디자인 승인으로 간주하지 않는다.

- 2026-11-23 공벌레 피격 실제 넉백 완료: `pillbug.py`의 속도400/시간0.12(24월드), 경직0.28 중만 이동. 자세별 실제 몸체·벽/발판/월드 제한, 새 타격 갱신·동일 베기 중복 금지, 순찰 복귀 튐 방지. `test_pillbug_knockback.py`5개와 공격반동의 실제 Player 연속공격 검사1개 추가. 관련39개·컴파일·diff 통과, SDL `docs/pillbug-hit-knockback.gif`/연락표 시각 확인. 장시간 수동 키 조작 밸런스는 미검증.

- 2026-11-23 녹색 거리 참고45장 조사·분석서·오프라인 갤러리 완료. `docs/references/hollow-knight-greenpath/index.html`을 로컬 브라우저로 열면 전부 저장된 이미지로 구성된다. `docs/hollow-knight-layer-lighting-study.md`에 전경/배경/검은 코어/암전과 조명 분류·주석8장. 실제 클릭 UI는 브라우저 도구의 로컬 접근 정책 때문에 미검증이며 이미지·주석·로컬 링크·JS문법은 확인. 후속 자산/조명/맵 제안은 승인된 구현으로 간주하지 않는다. 기존 기둥·천장·카메라 작업 보존.

- 2026-11-23 천장 덩굴 월드 고정 및 캐릭터 높이 카메라 추적 완료. 통로900/전투방 실제 천장, 화면 고정과 1.2화면 높이 임계점 전환 제거. 카메라의 천장 표시 제한도 제거. 회귀4/전투방9/클리어7/유물시작2=22개 통과, 컴파일·diff 통과, SDL4장/GIF 검토. `tests/test_canopy_tracking.py`가 월드 좌표 고정/화면 밖 천장/이전 임계점/캐릭터 높이를 검사한다. 별도 실제 캐릭터 좌표 순간이동이나 장시간 수동 조작은 미검증.

- 2026-11-23 유물 통로 기둥 완료: 사용자 할로우 나이트풍 재지정에 맞춘 `green-cavern-ground-pillar-v2` 전용 이미지, collision_rect로 기존140×242 정렬, 바닥보다 먼저 그려 밑동 접합. 관련27개 검사와 최종 SDL3장/기둥 위 착지·지지 확인. `docs/green-ground-pillar-{gallery,standing,closeup}.png`. memoc 래퍼는 npx 부재로 search/grep/work 실행 불가하여 관련 기록만 직접 갱신했다.

- 2026-11-23 후속 미술 수정: 문틀 끝에 따로 붙인 덩굴 호출1개 제거, 다른 모서리 장식은 유지. 바닥/천장 가장자리는 반드시 직선일 필요 없다는 요청에 따라 기존 PNG를 MossCaveArt.draw_surface의 정적 메시로 그려 작은 높낮이 추가(바닥 약0~10.5월드, 천장1.8배 반대 방향). 덮개 표면에도 같은 윤곽을 사용하며 닫힌 상태의 접합은 월드 위치에 맞춘다. 원래 충돌/이동 및 시작 동굴·착지방은 유지. 검은 바위 속 채움으로 메시 경계 틈 방지. 관련28개(22.288초)·최종 렌더4개(2.319초)·컴파일·diff 통과. docs/organic-terrain-{entry,combat,gallery}.png SDL 검토.

- 2026-11-23 벽 모서리 장식: 기존 벽3배/발판/충돌을 유지하고 `green-cavern-corner-ivy-v1` 투명 덩굴1종을 내장 imagegen으로 추가. moss_art.draw_corner의 anchor123/87·좌우/상하 반전으로 문틀 끝·천장/바닥 모서리·벽붙은 발판 접합·기둥 윗모서리를 가린다. 장식은 캐릭터 뒤에 렌더하며 하강 바닥 장식은 접근 조명에 따라 함께 나타난다. 시작 동굴/최초 착지방 미적용. 원본/PNG/JSON/정확 프롬프트 저장. 관련28개(22.205초)·컴파일·diff 통과. docs/green-corner-foliage-{combat,entry,gallery}.png 실제 SDL 검토.

- 2026-11-23 사용자 최종 범위/크기 수정: 시작 동굴과 처음 추락·착지방은 기존 그대로, 옆 이끼 통로부터 새 텍스처 적용. landing draw의 공통 바닥/포자 및 foreground canopy를 제거했고 원래 shaft 단독 렌더와 픽셀 일치 확인. 기존 벽 PNG 그대로 폭120→360·높이512→1536(3배), 그림자 노출 폭64→192로 배율에 맞춤. 방 벽은 긴 한 구간이라 내부 반복 경계 감소. 기둥은 실제 폭 안에서 확대 스킨 크롭, 봉쇄 벽은 같은 월드 좌표 부분을 잘라 닫힐 때 접합 일치. 발판/바닥/배경 이미지와 발판 배치·크기 유지. 새 플랫폼 초안은 사용자 크기만 조정 지시에 따라 적용/저장하지 않음. 전투28·시작/유물6개, 최종 입구5개 검사 및 컴파일·diff 통과. docs/green-wall-scale-preview.png, landing-original-preserved.png 검토.

- 2026-11-23 새 미술 방향: 사용자 녹색 거리 참고7장에 따라 시작 동굴은 기존 상태 유지(opening_cave.py diff 없음), 이후 이끼 통로/전투방/하강에 푸른 원경·검은 지형 속·작은 둥근 돌/이끼 테두리·뿌리 전경을 적용. 내장 imagegen `green-cavern-{background,floor,wall,platform,canopy}-v1` PNG/원본/JSON/프롬프트5종. `moss_art.py`의 MossCaveArt가 배경 시차0.16·전경1.04·포자·지형 스킨을 담당, lower_caves.py에서 사용. 첫 동굴 임시 수정은 모두 복원, 문양/붕괴도 기존 유지. 충돌/등장/덮개112/접근 조명 그대로. 전체165개 테스트(69.970초) 통과. docs/environment-art-direction.md에 자산/프롬프트/적용 화면, docs/references/green-cavern-style/에 사용자 참고 보관.

- 2026-11-23 자산 정리 완료 위치: `archive/unused-assets/2026-11-23/README.md` 및 `manifest.json`. 과거 경로는 보관 목록에서 찾는다. 재사용 시 PNG/JSON/프롬프트를 원래 경로로 함께 복원하고 새 작업 파일을 덮어쓰지 않는다. 보관 JSON은 원래 상대 참조를 유지한다. memoc 로컬 런타임이 없고 npx는 네트워크 오류로 실행 불가하여 메모리/작업 로그를 직접 갱신했다.

- 2026-11-23 덮개 그림자 보정: 고정 턱의 별도 사선 그림자를 제거하고, 고정 턱/덮개를 그린 뒤 전체 바닥에 같은0~-56 수직 암전을 적용한다. 바위 몸체 전체나 삼각형 접합면이 드러나지 않고 표면만 보인다. 통로는 마지막에 열린 범위 안으로만 다시 그려 기존 접근 조명을 유지한다. 실제 두께112·충돌·우측 이동은 동일. 새 자산 생성 없이 렌더 순서 수정. 관련28개 검사 통과. `docs/combat-shaft-v6-approach.gif` 및 닫힘/부분/개방/전체 방/착지 SDL 검토.

- 2026-11-23 덮개를 입구 봉쇄 바위의 가로 두께와 같은112로 확대(기존32). COMBAT_COVER_THICKNESS는 COMBAT_ENTRANCE_BARRIER 폭에서 직접 계산, 고정 턱 하단176. cover-v4와 깊은 슬롯 rim-v3를 내장 imagegen으로 새 제작해 돌 결을 늘이지 않고 맞췄다. rim 상/하단은 metadata upper/lower 경계를 각각 입구248/통로180에 환산, surface9/step354로 깊이112를 맞춘다. 우측 개방0.7초·지하960 착지·접근 조명 유지. 관련28개·컴파일·diff 통과. 실제 SDL `archive/unused-assets/2026-11-23/docs/combat-shaft-v5-approach.gif` 및 닫힘/부분/개방/착지 확인.

- 2026-11-23 최신 덮개/접합 수정: 덮개를18→32 두께의 `moss-combat-floor-cover-v3.png`로 교체. `moss-combat-shaft-rim-v2.png`는 바닥으로 넓게 이어지는 양옆 띠와 투명 경계/하단 페이드로 블록 이음새를 없앴다. source surface_y4/step_y56/center_x1078.5를 써 윗면0·받침-32·하단-96을 따로 맞춘다. 원본 알파 페이드 보존 크롭 후 전체 폭1006으로 겹쳐 그리고 실제 입구248/통로180·깊이960에 맞춘다. 상판만 우측 이동, 고정 턱 지지·접근 조명·좌우 벽 속 암전 유지. 관련28개·전체165개 테스트, 컴파일·diff 검사 통과. 실제 SDL `archive/unused-assets/2026-11-23/docs/combat-shaft-v4-approach.gif` 및 닫힘/부분/개방/착지 확인.

- 2026-11-23 덮개/입구 분리 및 접근 조명: 움직이는 상판은 `moss-combat-floor-cover-v2.png`(두께18), 고정 받침은 `moss-combat-shaft-rim-v1.png`(352×64)로 새로 제작. 입구220→턱 아래 통로180, 깊이960. 고정 턱의 충돌은 상판18 아래 양옆20 폭으로 유지하며 실제 중앙 낙하/착지 가능. 덮개 밑 기존 바닥 비침은 검게 제거하고 고정 암벽은 주변 어둠으로 연결. 덮개가 완전히 열린 뒤 플레이어 발 위치가 구멍 가장자리240 이내로 다가올 때만 shaft_visibility가 거리 smoothstep 목표로0.7초에 걸쳐 변한다. 높은 발판·멀리선 검게, 하강 중에는 밝게 유지. main의 update_effects(dt,player)에서 조명/먼지 갱신. 관련28개·전체165개 테스트 및 컴파일 통과. 최신 실제 SDL 미리보기 `archive/unused-assets/2026-11-23/docs/combat-shaft-v3-approach.gif`.

- 2026-11-23 하강 통로 재제작: `moss-combat-descent-shaft-v1`(한 장의 수직 암벽/원경)과 `moss-combat-floor-cover-v1`(바닥 재질의 한 장짜리 바위 덮개)를 내장 imagegen으로 제작. 덮개는0.7초 smoothstep으로 오른쪽 암벽 속에 들어가며 왼쪽부터 통로만 노출한다. 닫힐 때 지하는 검게 가리고, 방/통로 양옆 암벽 속도 검게 처리해 표면만 남긴다. 이미지 inner_left136/right589/floor_y2038을 폭300·깊이960 충돌에 환산. 열리는 중 남은 덮개만 충돌하고 비워진 왼쪽부터 낙하 가능. 블렌드·클리핑 상태 복원. 관련25개·전체162개 테스트, 컴파일 통과. `archive/unused-assets/2026-11-23/docs/combat-shaft-v2-opening.gif` 및 닫힘/절반/개방/착지 SDL 검토.

- 2026-11-22 전멸 후 아래 통로 재검증: 기존 구현으로 요청 충족해 게임 코드는 변경하지 않았다. 중앙 트리거·등장 완료 후 실제 베기 판정18회(골렘6+6/공벌레3+3)로4마리 HP0, 마지막 처치 후0.7초 개방 및 바닥-960 착지 확인. 관련22개 검사 통과. 실제 SDL `archive/unused-assets/2026-11-23/docs/combat-clear-passage-open.png`와 opening GIF 추가.

- 2026-11-22 돌벽 문틀 정렬: COMBAT_ENTRANCE_BARRIER를 `(COMBAT_LEFT_WALL-112,0,COMBAT_LEFT_WALL,COMBAT_DOOR_HEIGHT)`로 통일했다. 기존 방 안쪽20/위4 돌출을 없애 기존 벽의 안쪽 수직면·문틀 하단에 맞춘다. 이미지·충돌·먼지 방출 범위가 같은 경계를 사용. 봉쇄/개방·먼지·진동 유지. 실제 SDL `archive/unused-assets/2026-11-23/docs/combat-stone-wall-aligned.png` 및 최신 weight GIF/전체 방 화면 검토, 관련26개 검사 통과.

- 2026-11-22 돌벽 무게감 추가: `stone_wall_effects.py`가 이동 시작/종료 먼지와 이동량 기반 연속 먼지를 생성한다. 0.7~1.1초 확산·소멸, 이동 중 약한 진동/정지 순간 최대 가로2.08·세로3.2px의0.28초 감쇠 진동. main은 월드 렌더 동안만 카메라 좌표를 옮기고 HUD 전에 복원한다. 회복 중에도 효과를 갱신하며 방 전환/재시작 시 초기화. `docs/combat-stone-wall-weight.gif` 실제 SDL 미리보기. 효과4개·전투방22개 및 전체159개 테스트, 컴파일·diff 검사 통과.

- 2026-11-22 사용자 수정: 입구 철창을 청록색 암벽과 같은 돌벽 이미지 `assets/terrain/moss-combat-door-blocker-v1.png`로 교체. 중앙 조우 때 바닥에서0.55초 상승, 전멸 후0.55초 하강한다. 지면 위에 노출된 상단만 클리핑해 그리며 완전히 내려가면 충돌을 해제한다. 기존 즉시 봉쇄·유물 우회 차단·하강 덮개0.7초 개방·재입장/재시작 정책 유지. 내장 imagegen 원본/투명 PNG/프롬프트/JSON, SDL 미리보기 `archive/unused-assets/2026-11-23/docs/combat-stone-wall-motion.gif` 저장. 관련22개 검사 통과.

- 2026-11-22 사용자 최신 예외: 골렘은 피격 모션·경직이 없다. 비치명 명중은 HP/베기 중복 방지만 갱신하며 이동/공격/방향/충전 타이머를 유지한다. hurt_remaining/피격 색 변화/명중 시 충전 취소 제거. 공통5종에서 골렘은 피격을 뺀4종이다. 죽음v1은 붕괴16프레임1.28초→푸른 픽셀0.72초(총2초). 치명타만 phase=death로 이동·접촉·발사 중지. death_pixels.py를 공벌레와 공유하되 공벌레 효과/경직은 유지. 기존 HP65/주인공12/6타처치·반동·HP0 전멸 정책 유지. 내장 imagegen PNG/JSON/프롬프트/확대GIF/투명APNG와 docs/golem-death-in-game.gif 저장. 신규4개·기존 관련28개·전체150개 통과. 컴파일·diff·공유효과 회귀 및 실제6회X 처치 SDL 렌더 확인.

- 2026-11-22 사용자 수정: 공벌레 죽음의 조각은 푸른 픽셀이다. 최종 공의 알파 점유율로103개 셀을 추출해 JSON pixel_cells에 보관하고, draw_death가 파랑/하늘색4색 사각형으로 확산·소멸시킨다. 몸말기0.64초/분해0.72초 타이밍 유지. 새 이미지 생성 없이 게임 효과 색상을 수정했다. 관련17개 검사·확대/실제 베기 SDL 미리보기 검증. 최신 미리보기는 stone-pillbug-death-blue-v1-preview GIF/APNG 및 docs/pillbug-death-blue-in-game.gif.

- 2026-11-22 공벌레 죽음v1 구현. 마지막 명중 때 phase=death/death_time=0, 8프레임0.64초 몸 말기 후 최종 공 스프라이트를 월드8 크기의 텍스처 조각으로 나눠0.72초 상승·확산·개별 소멸(총1.36초). 돌/이끼 색 유지. 죽음 즉시 이동/공격/접촉/추가피격 중단, 뒤집힘은 세로 반전 유지·구르는 중은 공부터 시작. 갤러리/전투방 모두 연결. HP0 전멸 판정은 기존 유지. 내장 imagegen 몸말기 시트/JSON/프롬프트 및 전체 효과 GIF/투명 SDL APNG, archive/unused-assets/2026-11-23/docs/pillbug-death-in-game.gif 저장. 신규4개·관련21개·전체146개 통과. 컴파일·diff 및 SDL 정상/뒤집힘 처치 렌더 검증. 공벌레는 공통5종 완성, 골렘 피격/죽음은 전용 모션 필요.

- 2026-11-22 사용자 공통 제작 기준 확정: 몬스터마다 생성·움직임·피격·공격·죽음 5종 애니메이션을 갖춘다. README의 현황표와 규칙에 반영. 공벌레는 생성/이동/피격/공격 구현, 죽음 전용 미제작. 골렘은 생성/이동/공격 구현, 피격은 임시 색 변화·정지만 있어 전용 피격과 죽음 필요. 현재 죽음은 피격 표시 후 제거다. 이번 변경은 기준·현황 문서화이며 코드/자산 추가 제작은 하지 않았다.

- 2026-11-22 골렘 바닥 등장v1 제작·연결. 투명4×4/16프레임·1.92초, 주먹 지지→머리/어깨→등 수정→짧은 다리→기존 이동 자세. 중립 높이140, 본체 기준 접지점. `CrystalGolem.phase` active/emerge 및 begin_emergence로 조우 때2마리 호출, 등장 중 이동/방향/피격/접촉/발사 보류. 종료 후 기존 공격 대기를 유지하되 최소0.65초 확보. 방 왕복 진행 유지·중복 시작/부활/예약 발사 차단. 내장 imagegen의 `stone-crystal-golem-emerge-left-v1` PNG/JSON/프롬프트/GIF/APNG, docs/golem-emergence-in-game.gif 저장. 신규4개·관련31개·전체142개 통과. 컴파일·diff 및 실제 SDL 확대/네 마리 조우 렌더 검증.

- 2026-11-22 공벌레 바닥 등장v1 제작·전투방 연결. 투명4×4/16프레임·1.6초, 균열→머리·앞다리→등·뒷다리→기존 걷기. `Pillbug.begin_emergence`/emerge 상태에서 이동·공격·검 피격·접촉 피해 보류, 종료 후 crawl+공격대기0.65초. 중앙 조우 시작 때 전투방2마리만 호출하고 갤러리 공벌레는 기존 유지. 방 왕복 중 진행 시간 유지·죽은 적 부활 방지. `stone-pillbug-emerge-left-v1` PNG/JSON/프롬프트/GIF/APNG와 docs/pillbug-emergence-in-game.gif 저장. 내장 imagegen 사용, 접지점은 흩어진 돌을 제외한 본체 기준으로 맞췄다. 전체138개 검사 통과, 보정 후 관련4개 재검증 및 SDL 확대/게임 화면 확인. 골렘 등장v1도 별도로 구현했다.

- 2026-11-22 사용자 요청: 전투방 입장 즉시 적을 보이지 않고 주인공이 가로 중앙±80에 오면4마리가 한 번 등장한다. `encounter_started`가 생애주기를 제어하고 시작 전 `enemies=()`·적 렌더 생략으로 이동/공격/베기/접촉 피해를 막는다. 빈 적 목록이 전멸로 오인되지 않도록 개방 판정에도 시작 플래그를 요구한다. 시작 후 방 왕복·중앙 재통과는 적HP와 개방 상태를 유지, 새 인스턴스(R/사망)는 대기 상태로 돌아간다. 30/60/120fps 실제 달리기 진입·발생 전 숨김/피해 차단·중복 생성/전멸 후 재생성 방지 검사3개 추가. 전체134개·컴파일·diff 검사 통과. SDL 전후 화면 archive/unused-assets/2026-11-23/docs/combat-room-before-trigger.png 및 combat-room-after-trigger.png 검증.

- 2026-11-22 전투방 4마리·전멸 개방 구현. 위 좌우 골렘2(HP65)에 `combat_pillbugs` 바닥 좌우2(HP30) 추가, `enemies`에 합쳐 베기·접촉·기립 처리. 4마리 HP0일 때만 exit_progress가0.7초 동안 증가하고1에서 중앙 덮개 충돌을 제거한다. 중앙 폭300·바닥-960의 실제 하강 통로와 양옆 바닥 충돌을 분리, 카메라가 따라간다. `draw_combat_exit`는 지하 암전 다음 기존 돌 자산으로 덮개 후퇴·수직 통로를 그린다. 투사체 지면도 player.ground_y를 따른다. 같은 방 복귀는 개방 유지, 사망/R의 새 인스턴스는4마리·덮개 초기화. 현재 통로 하단 안전 착지까지만 연결하며 다음 B1 구역은 미구현이다. 신규 검사5개·관련26개·전체131개 통과. 컴파일·diff 및 SDL 배치/개방/하강 렌더 검증.

- 2026-11-22 오른쪽 골렘 떨림 수정: 큰 x좌표에서 실제 이동량을 빼서 비교하던 값이 20/60fps에 미세하게 작아져 매 프레임 방향을 뒤집었다. `CrystalGolem.update`는 좌표 차 비교를 없애고 지형이 요청 이동량을 실제로 잘랐거나 순찰 경계에 도달할 때만 반전한다. 신규 회귀 검사로 수정 전 실패/수정 후 20/30/60/120fps 양방향 순찰·경계 반전 통과. 투사체 v2는 표시 길이44→76, alpha>1 기준 여백 크롭, 밝은 청록/흰색 내부·짙은 남색 윤곽·외곽 발광. 내장 imagegen 원본/프롬프트/PNG/JSON 보존, `lower_caves.py`가 v2 로드. 피해10·충돌 반경8 유지. 전체126개·컴파일·diff 검사 통과. 새 SDL 미리보기 `docs/crystal-golem-attack-in-game-v2.gif`에서 떨림 제거·수정 가시성 확인.

- 2026-11-22 골렘 수정 원거리 공격 구현. 공격 v1은 별도 투명 16프레임·1.44초, 0.72초에 등에서 발사·이후 반동. `crystal_projectile.py`는 분리된 수정 PNG를 회전해 중력1000/정점여유160의 포물선으로 비행시킨다. 충전 시 표적 위치 고정·검 피격 시 충전 취소·재공격 대기2초. 피해10, 접촉과 공통 무적0.8초, 벽/발판/바닥 연속 충돌과 저FPS 관통 방지. 발사체는 골렘 처치 후에도 지속, 방 변경/R/사망 재시작 시 제거. 전체124개·컴파일·diff 검사 통과. SDL에서 비행·명중(HP100→90)·발사 타이밍 확인. 직접 조작 난이도는 미검증. 미리보기 `archive/unused-assets/2026-11-23/docs/crystal-golem-attack-in-game.gif`, 원본/JSON/프롬프트는 assets/sprites/enemies 및 projectiles에 보존.

- 2026-11-22 테스트용 `--after-relic`와 더블클릭용 `play-after-relic.cmd` 추가. 타이틀 Enter 후 이끼 통로 RELIC_X에서 첫 유물 소지·공벌레 처치 상태로 시작한다. `LowerCaves.start_after_relic`이 지형/배율/카메라/스폰을 맞춘다. 테스트 모드의 R은 같은 지점에서 체력·몬스터·설치 유물을 초기화하고 통로 사망도 유물을 유지해 체크포인트로 복귀한다. 전투방 사망은 기존 방 재시작을 유지한다. 기본 실행은 동굴 오프닝이다. 전체117개 검사·컴파일·CLI help 통과.

- 2026-11-22 `crystal_golem.py`에 HP65 골렘을 구현하고 combat 방에 두 마리 배치했다. 느린 순찰22, 베기당 1회 피해, 반동·피격·처치·접촉을 연결했다. `LowerCaves.enemies`와 `update_enemies`가 방별 공벌레/골렘을 선택하며 main도 이를 사용한다. 이동 v2 JSON(16프레임/1.28초, 키140)을 그대로 렌더한다. 기본 공격12로 5타 후 HP5/6타 처치, combat 사망 시 획득 유물 유지·적HP 초기화 검증. 전체113개 테스트·SDL 실제 게임 화면 확인 통과. 수정 발사는 적용됐으며 4마리 전투·전멸 개방도 구현했다.

- 2026-11-22 최신 combat 발판: 좌우는 벽에 붙여 y278~368(폭280), 중앙 y478~568(폭560), 모두 두께90. 최대 지면점프 후 옆면 접촉·달리기 입력 벽점프로 좌우에 올라가고, 양쪽→중앙은 달리기 최대점프로 도달한다. 30/60/120fps 양방향 검증. 골렘 각1마리는 측면 발판 y368에서 몸 전체가 지지되는 범위로 순찰한다. 이전 지면 골렘 배치는 대체됐다. 전투방/골렘 검사15개·전체115개 및 SDL 렌더 확인 통과. `docs/combat-room-current-layout.png` 갱신.

- 2026-11-22 몸 접촉 피해(10, 0.8초 무적)와 본편 사망·현재 방 재시작을 연결했다. `Health.check_contact`는 살아 있는 적의 모든 자세·구르기 정지 접점을 판정하며 비치명 피격은 이동을 차단하지 않는다. 공벌레는 뒤집힘 1.25초 → 역자세 기립 0.52초 → 재공격 대기 0.65초로 반복 행동한다. 회복 시 발판 밖으로 나가거나 원래 순찰 위치로 순간 이동하지 않는다. 전체 100개 테스트 및 좌우 기립 자세 SDL 렌더 검토 통과. 직접 조작감 평가는 미실시.

- 2026-11-22 일반 적 HP바 제거, 명중 시 주인공의 뒤쪽 반동 추가. `Player.recoil_from_hit`는 swing_id당 한 번, 360→0 속도/0.12초(21.6 월드 단위)이며 가로 입력보다 우선한다. 점프·중력·충돌 유지, 성공한 워프/복구 시 반동 해제. `tests/test_attack_recoil.py` 4개 포함 전체 92개 테스트 및 diff 검사 통과. 직접 플레이에 따른 강도 조정은 아직 하지 않았다.

- 2026-11-22 사용자가 수정 지도 v2의 전체 구조를 향후 제작 기준으로 승인했다. 다음 맵 작업은 이 배치·연결을 따르며 현재 본편 구현 끝(이끼 통로 첫 유물)부터 이어간다.

- 2026-11-22 지도 기준은 첫 구간 상세 원본을 우선한다. 수정 진행 지도 `docs/world-map-progress-2026-11-22-v2.png`는 문양 바로 앞 낙하 → 깨어나는 방 → 오른쪽 이끼 통로, 아래 왼쪽 B1 → 오른쪽 봉인문 → 중앙 허브 구조다. 중앙 허브 상단은 막혀 있고 시작 동굴과 분리된다. v1 지도와 전체 초안의 중앙 통로-시작 동굴 직접 연결은 기준으로 사용하지 않는다. 이끼 통로 이후는 예정이며 게임 코드는 변경하지 않았다.

- 2026-11-21 현재 ANIMATION_DATA는 맨손 조사 v3 JSON이다. v2에서 16개 자세 모두 고개와 시선을 살짝 위로 들어 문양을 올려다본다. PNG 1254×1254, 16프레임과 기존 타이밍 유지. JSON 프레임 영역/발 기준점 갱신, 관련 4개 테스트 및 SDL 확인.

- 2026-11-21 현재 맨손 조사 시트는 v2 16프레임이다. 걷기 8프레임·11fps, 손 뻗기 8프레임·총 1.18초. 메타데이터의 배율 140/276과 머리/발 기준점으로 정렬했다. 코드의 ANIMATION_DATA는 v2 JSON을 가리키며 v1은 보존했다. 연출 순서/이동 속도/입력 차단은 그대로다.

- 2026-11-21 `opening_cutscene.py`와 맨손 조사 8프레임을 추가했다. E 조사 후 0.55초 관찰 → 속도 90 자동 걷기 → 1.18초 손 뻗기 → touch 유지. 범위 420, 지면에서만 시작. 연출 중 Player.update를 건너뛰고 전용 시트를 그린다. R 리셋, Esc/F11 유지. 전체 82개 테스트 통과 및 SDL 발 정렬·맨손 접촉 확인. PNG·JSON·프롬프트 보관.

- 2026-11-20 현재 배경은 문양 벽 전체 구조 균열 v7이다. 문양 내부만이 아니라 위·아래·양옆의 돌 면 전체에 가지 균열이 있다. 경계 접합 보존, 동굴 테스트 4개 통과. 사용자 엔딩 설정은 처음 문양 벽을 부수고 탈출하는 것이다.

- 2026-11-20 현재 배경은 세부 균열 v6다. 내부 영역에만 가는 가지 균열을 더했으며 외곽 접합과 원본 문양의 밝은 선은 보존했다. 동굴 테스트 4개와 SDL 렌더 확인.

- 2026-11-20 현재 배경은 문양 내부 디테일 v5다. 외곽 접합과 문양 크기는 v4 그대로이고 안쪽 다각형 영역만 편집·합성했다. 작은 각인과 홈의 음영을 추가했다. 자산 변경 bbox (2064,372,2146,526), 외곽 픽셀 보존 확인, 동굴 테스트 4개 통과.

- 2026-11-20 현재 적용 배경은 문양 확대 v4다. 원본 벽 위 (2044,237,128,402)에 기존보다 약 1.5배 큰 문양을 합성했다. 원본 암벽·기존 밝기·카메라·충돌 유지. 문양 전체 렌더와 동굴 테스트 4개 확인.

- 2026-11-20 현재 배경은 `opening-cave-backdrop-rune-v3.png`이며 원본 벽에 기존 위치/크기의 문양만 합성했다. 별도 문양 이미지 로드/렌더는 제거했다. 기존 배율과 색상 배율 `(76,80,88)` 유지. 실제 SDL 입구·중앙 화면 전체, 끝 화면의 문양 바깥은 이전과 픽셀 동일함을 확인했다. 동굴 테스트 4개 통과.

- 2026-11-20 최신 동굴은 간격 440 → 740으로 점점 넓어진다. `ceiling_height_at`의 smoothstep과 40 단위 구간으로 충돌/그림/종유석을 맞춘다. 문양 벽은 새 굵은 도트 자산 `opening-cave-rune-wall-v1.png`, 앞 경계 약 x5764.29. 타이틀 원본은 유지한다. 동굴 테스트 4개와 SDL 세 위치 렌더 확인.

- 2026-11-20 회전 바닥 끝벽은 제거했다. 문양 벽이 바닥~천장을 채우며 맵 오른쪽에 붙고, 왼쪽 면 x5772.5가 이동 제한 경계다. 현재 문양 벽은 일반 혼합으로 그리며 배경에 가산 합성하지 않는다. 바닥 아래는 기존 깊이 음영 함수로 어둡게 처리한다. 동굴 4개 테스트와 세 위치 렌더 확인.

- 2026-11-20 천장을 더 낮춰 현재 높이는 y940(바닥과 간격 520)이다. 문양문 높이 480, 종유석 세로 비율 0.7. 동굴 4개 테스트와 세 위치 렌더 확인, 최대 점프 머리 높이는 y762.5다.

- 2026-11-20 천장 충돌 y1060은 수평이고, `draw_foreground`의 종유석 그림자가 천장 앞을 가린다. 새 PNG는 `opening-cave-stalactite-shadow-v1.png`. 캐릭터 이후/HUD 이전 장식층이며 충돌은 없다. 그림자 스트립 폭은 1260 월드 단위로 설정하고 반전 연결한다. 최근 동굴 4개 테스트와 SDL 렌더를 확인했다.

- 2026-11-20 일반 탐험 카메라 기본값은 0.5배로 변경했다. 동굴은 Camera.y=160으로 바닥을 화면 y130에 유지하고 모든 레이어에 같은 세로 변환을 적용한다. 넓은 1/3배는 장치 시험 맵에 유지한다. 사용자는 일반 탐험 근접, 유물 활용이 많은 구간/보스전에서만 넓은 시야를 원한다. 근접 렌더 세 위치와 78개 테스트를 확인했다.

- 2026-11-20 타이틀 Enter는 초기 동굴로 진입한다. `opening_cave.py`의 가까운 암벽 v2·자연 바닥 v1·기존 문양문, 폭 6000, y420 바닥과 낮은 천장/오른쪽 벽의 충돌을 사용한다. 캐릭터는 밝게, 맵만 어둡게 그린다. 기존 시험 맵은 `main.py --test-room`. 78개 테스트와 SDL 렌더를 확인했다.

- 2026-11-16 이 PC에 Python 3.10 기반 `.venv`를 구성했다. Pillow 버전 분기와 VS Code 기본 경로를 추가했다. IDE가 이전 인터프리터를 기억하면 `Python: Select Interpreter`로 `.venv\Scripts\python.exe`를 선택한다. memoc 명령은 Node/npx 부재로 실패해 메모리를 직접 갱신했다.

- 2026-11-16 레일 뒤 가시의 충돌 바닥을 18 월드 단위 낮추고 칼날형 식물 스프라이트를 연결했다. `main.TEST_FLOOR`는 충돌 지형이며, 바닥 그림은 `TEST_RECESSED_GROUND_TILE`에서 홈이 합성된 석재 타일을 쓴다.
- 2026-11-16 체력·가시·암전 중 안전 복귀와 낮은 통로를 촬영용 테스트룸에 연결했다. `R`은 플레이어·체력·유물·레일·석궁 상태를 즉시 초기화한다.
- `lighting.py`에서 맵 기본 밝기와 설치 유물의 푸른 조명을 합성한다. `E`로 설치하면 부유 위치에 후광과 주변 조명이 나타나며, 회수하면 기본 밝기로 돌아간다.
- `E` 지상·공중 설치와 귀환·회수, A안 12×12 부유 스프라이트를 구현했다. 55개 검사와 SDL 소프트웨어 렌더로 위치·2px 부유를 확인했다.
- 전체화면 캐릭터가 크다는 피드백으로 카메라를 0.5→1/3로 줄였다. 2880×1620 월드 시야(가로·세로 1.5배), 표시 크기 2/3. 물리·전체화면·F11은 유지했다. 검사 40개와 2560×1440 실제 렌더 확인.
- 벽 슬라이드 손 접점 정렬·발 클리핑과 벽 상단 지지 높이 조건을 추가했다. 기본 데스크톱 전체화면, F11로 1280×720 창 전환을 적용했다. 내부 화면·카메라 구도는 유지한다.
- 시험 맵의 세로벽·발판과 히트박스 기반 지형 충돌, 벽 슬라이드·벽점프를 연결했다. Ctrl+H는 캐릭터 빨간색·지형 청록색 경계를 표시한다.
- 기어가기 이미지를 승인한 다리 교차 수정 초안 v2 PNG·JSON으로 교체했다. 배율 140/466과 지면 기준점 405/404로 화면 높이를 맞췄으며 v1은 비교용으로 유지한다. 8프레임·8fps, 숙임 4프레임·0.15초, 걷기 300·달리기 525·숙인 이동 90 유지.

## Next Steps

- [x] 2026-11-23 지면 기둥을 할로우 나이트풍 돌·덩굴·이끼 전용 v2로 교체 완료.
- [x] 2026-11-23 화면 상단 덩굴을 맵 천장에 고정하고 카메라가 캐릭터 높이를 추적하도록 수정. 기존 임계점 렌더 급변 회귀 검사 통과.
- 실제 좌표 순간이동까지 발생하는지는 수동 재현 미확인. 재발 시 렌더 위치와 player.x/y를 구분해 확인한다.

- 기립 후 동선과 획득은 `lower_caves.py`가 처리한다. 이끼 통로와 시험 맵은 `main.py`의 `RelicTravel`을 공유한다.

- 현재 접촉 후 세 차례 진동·증광과 강진을 거쳐 바닥이 무너지고 수직 낙하한다. 이후 지하 맵과 각성 장면을 연결한다.

- 이전 단계의 오프닝은 손 접촉 시점부터 푸른 균열 발광·카메라 진동·16프레임 후퇴를 재생한다. 마지막 `braced` 상태를 후속 붕괴의 시작점으로 사용한다. 엔딩에서 문양 벽이 앞으로 넘어져 큰 구멍을 덮는다.

- 현재 통합 배경 v7는 문양 벽 전체에 금이 간 초기 상태다. 엔딩에서 이 벽을 파괴하고 탈출하는 기획이며 실제 파괴 제어·조건·연출은 후속 작업이다. 이전 버전은 보존한다.

- 문양 E 조사·맨손 접근·손 뻗기는 구현됐고 `SigilApproach.phase == "touch"`에서 유지한다. 다음은 접촉 후 강한 빛 → 동굴 흔들림 → 바닥 붕괴 → 수직 추락 → 지하 각성/튜토리얼이다. 바닥은 아직 온전하고 히든 엔딩도 미연결이다. 일반 조작은 기존 무기 있는 시트, 조사 연출은 맨손 시트를 쓴다.
- 동굴 크기·밝기·문양문 위치는 `opening_cave.py`의 상수와 텍스처 색상 배율로 조정한다. 현재 시각 검증은 SDL 소프트웨어 렌더이며 사용자 조작 체감은 후속 확인 대상이다.

- 11월 17일 촬영 순서는 동굴 타이틀 → 시작 레일 → 석궁으로 가시밭 횡단 → 벽점프·숙인 통과다. 각 장면을 다시 찍을 때는 `R`을 누른다.
- `main.py`의 `TEST_RAIL_PATH`는 직선과 90도 곡선을 조립한다. 파츠 하나가 `X` 공격 방향으로 경로를 따라 움직인다. `E` 장착 후 유물·조명이 따라가고 `E`로 현재 높이에 귀환한다.
- 테스트 통로의 배경 석벽은 가로 5장·세로 2장이다. 맵별로 배경 벽 이미지를 바꾼다. `TEST_WALL_COLUMNS`와 `TEST_WALL_ROWS`를 바꾸면 벽과 천장이 함께 조정된다. 레일은 벽 위에 별도로 배치할 수 있다.
- 레일 오른쪽 석궁은 `E`로 조작·취소, 방향키로 조준, `X`로 발사한다. 기본 조준 상태로 쏴 첫 석벽 앞에 착지할 때 `E`로 귀환한 뒤 벽 쪽 입력과 `Space`로 오른다.

## Blockers

_None yet._

## Do Not Touch Without Asking

_None yet._

## Verified

- 2026-11-16 게임 루프에 입력을 넣어 시작 레일 장착·베기·귀환 → 석궁 접근·기본 발사 → 가시밭 너머 귀환 → 벽점프 3회로 첫 벽 정상 도달까지 체력 100을 확인했다. 시작·조준·비행·벽 슬라이드 장면을 SDL 소프트웨어 렌더로 확인했다.

- 테스트룸 실제 프레임에서 가시 뿌리와 홈 양끝의 연결을 확인했다. 표면 합성 영역의 아래쪽 픽셀은 원본 바닥과 동일하다.
- SDL 렌더에서 식물 뿌리와 낮아진 바닥의 접점을 확인했다. 플레이어와 석궁 유물이 홈 안팎의 각 바닥 높이에 착지하는 자동 검사를 추가했다.
- 가시 피격 4회와 안전 복귀, R 및 자동 초기화, 양방향 숙인 통과를 검사했다. SDL에서 가시 및 체력바 상태별 렌더를 확인했다.
- 2026-11-06: 검사 40개·py_compile 통과. 양쪽 손 접점·상단 낙하·벽점프 유지·지지 확보 후 슬라이드, 기본 전체화면·F11·논리 화면·텍스처 유지·창 복귀 확인. 실제 Windows SDL에서 2560×1440 전체화면과 1280×720 창의 출력 크기 및 벽 접점·상단 그림을 확인했다.
- 2026-11-06: 검사 34개, py_compile 통과. 벽 양면 통과 방지, 상승 유지·하강 슬라이드, 입력 해제·이탈, 반대쪽 벽점프, 발판·천장·턱 낙하, 낮은 천장 일어서기 제한을 확인했다. 반복 벽점프로 첫 세로벽 정상까지 도달하는 시뮬레이션과 게임 렌더 세 장도 확인했다.
- 2026-11-06: unittest 22개 및 py_compile 통과. Ctrl 좌우·H 키다운·빠른 해제·정지 중 비반복, 자세별 영역·이동·점프·카메라 투영·표시 기본값 검사와 SDL 표시/숨김 픽셀 검사를 통과했다. 서기·숙임 테두리 렌더도 시각 확인했다.
- py_compile, pip check, git diff --check 통과.
- SDL 소프트웨어 렌더러에서 대기/걷기/달리기 전체 25프레임 × 좌우 2방향 렌더링 통과.
- 자동 검사: 속도 차이, 대기 복귀, 양쪽 Shift, 좌우 동시 입력, 포커스 해제, 화면 경계, 프레임률 독립 이동.
- 실제 데스크톱 게임 창에서 기본 캐릭터 표시 확인.
- 새 카메라의 중앙 추적, 맵 양 끝 제한, 1920 월드 단위 뷰, 약 70px 캐릭터 및 HUD 부재를 SDL 렌더 결과로 확인했다.
- `unittest discover -s tests -v` 6개 통과: 준비·상승·착지, 30/60/144fps 단계 순서·높이, 공중 재점프 방지, 공중 이동·카메라, 착지 후 이동 복귀, 양방향 렌더링.
- 승인한 생성 원본과 저장 PNG의 SHA256 일치 확인. 실제 게임 렌더의 준비·정점·착지 자세를 시각 확인했다.
- 숙이기 적용 후 13개 검사 통과: 30/60/144fps 정방향·유지·역방향, 중간 반전, Shift와 속도 우선순위, 점프 상호작용, S/↓·포커스, 양방향 렌더링. 숙인 자세와 일어선 렌더 시각 확인.
- 빠른 숙이기 변경 후 14개 검사 통과. 숙이기·일어서기 각각 0.15초 완료와 4프레임 정·역순 재생을 확인했으며 이동 전후 원본 두 파일의 SHA256이 일치했다.
- 기어가기 적용 후 18개 검사 통과. 이동 시작·정지·좌우 반전·일어서기·맵 끝에서 대기 복귀·8프레임 반복 및 좌우 렌더링을 확인했다. 원본 PNG 복사 해시 일치와 게임 렌더 자세도 확인했다.
- v2 교체 후에도 18개 검사 통과. 승인 생성 원본과 복사 해시 일치 및 새 이미지의 게임 렌더 표시 확인.

## Not Verified

- 장시간 실제 키 조작 체감과 노트북·다른 모니터 실행.

## Resume Notes

- `.\.venv\Scripts\python.exe main.py`로 전체화면 실행. A/D·방향키 이동, Shift 달리기, Space 점프, S/↓ 숙이기 유지, F11 창/전체화면 전환, Esc 종료.
- 벽에 닿은 공중에서 벽 쪽 방향 유지 시 하강 슬라이드, Space로 벽 반대쪽 위로 도약한다. 같은 벽에 재접촉하면 반복 가능하다. TEST_TERRAIN은 main.py, 물리 초깃값은 player.py의 WALL_* 상수에 있다.
- 이미지 PNG는 보존했다. 왼쪽은 임시 반전이므로 정글도 손까지 보존하는 전용 에셋은 별도 준비한다.
- 카메라 배율은 `main.py`의 `CAMERA_ZOOM`, 시험 맵 너비는 `WORLD_WIDTH`에서 조정한다. 실행 중인 이전 창은 재실행해야 변경이 반영된다.
- `player.py`의 점프는 속도 900, 중력 2000이다. 즉시 도약하며, 착지 직전 입력은 0.10초 보관한다. 0.12초 착지 자세는 새 점프 입력으로 즉시 전환할 수 있다.
- 빠른 숙이기 정의는 `crouch-right-fast-v1.json`. 보관된 PNG의 1·3·5·8번째 영역을 읽으므로 보관 폴더도 실행 자산으로 함께 유지해야 한다.

## Suggested Reads

Search first, then open only files named above.
