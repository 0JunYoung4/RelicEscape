# 전투방 하강 후 오른쪽 봉인 통로

2026-11-30: 기존 다리 왼쪽의 동굴·석조 연결부를 독립된 짧은 통로로 분리했다.

**첫 전투방 완료 → 중앙 하강로 → 하단 A 착지대 오른쪽 → 짧은 봉인 통로 → 긴 창문 다리 → 맵 2 A 입구홀**

2026-12-01 사용자 요청에 따라 전투방에서 직접 오른쪽으로 열리던 출구를 제거했다. 전투 완료 후에도 오른쪽 벽의 그림과 충돌은 유지하고 중앙 바닥만 열린다. 맵 2로 가려면 중앙 하강로로 내려간 뒤 하단 A 착지대의 오른쪽 출구를 이용한다. 봉인 통로에서 왼쪽으로 돌아가면 하단 A로 복귀하며, 기존 저장에 남은 전투방 귀환값도 A로 보정한다. A/B/C/B1의 지형·진행 조건은 유지한다.

![완료 후에도 닫힌 전투방 오른쪽 벽](bridge-approach/combat-right-wall.png)

![중앙 하강로 아래의 A 착지대](bridge-approach/descent-landing.png)

봉인 통로는 폭 1,100 월드 단위의 별도 방이다. 왼쪽의 이끼 낀 지반이 오른쪽의 균열 있는 판석으로 바뀌고, 천장이 출구 쪽으로 완만하게 올라간다. 2026-12-01 사용자 요청에 따라 오른쪽 복도 이미지를 제거했다. 후속 의견을 반영해 출구 전체를 하얗게 채우던 광량을 줄이고 **오른쪽 위에서 왼쪽 아래로 비스듬히 들어오는 빛**과 보행면의 약한 반사광으로 바꿨다. 광원의 중심을 화면 밖에 두고 28도 기울어진 긴 빛줄기를 겹쳐 배경 무늬가 읽히도록 했다. 빛은 배경과 바닥에 나누어 그리며 가까운 천장과 장치·주인공의 실루엣을 덮지 않는다. 창문과 다리 아래의 반복 아치는 다음 긴 다리 구간에서 시작한다.

봉쇄 장치는 이 짧은 통로에만 존재한다. B1 격파 후 접근하면 광선 수축·응집·잔광을 1.8초 동안 보여 주고, **전체 해제 애니메이션이 끝난 갱신에서만 벽 판정과 유물 순간이동 제한을 함께 제거**한다. 재생 중에는 달리거나 점프해도 장벽 앞에 머문다. 완료 상태만 저장하므로 해제 도중 저장을 불러오면 장치 앞에서 연출을 다시 볼 수 있고, 완료 후 재방문하면 다시 재생하지 않는다. 연출 중 다른 방으로 돌아가면 재생 시간을 멈추고 통로 재진입 후 이어 간다.

천장과 바닥의 석재 고정부는 같은 크기로 서로 마주 보고, 그 뒤로 검푸른 광선이 24프레임을 1.20초마다 반복한다. B1 격파 후 광선이 거두어지면 석재 고정부만 남는다. [석재 고정부 v4와 검푸른 광선 v9 시안](../assets/concepts/map2-fortress-bridge-v1/README.md#검푸른-장벽-다리-배치-시안)

![짧은 봉인 통로](bridge-approach/bridge-approach-sealed.png)

![벽 판정이 유지되는 해제 중간](bridge-approach/bridge-release-mid.png)

![해제 완료 후 통과 가능한 상태](bridge-approach/bridge-release-end.png)

통로 오른쪽 끝을 걸어 나가면 긴 다리 구간으로 전환된다. 다리와 A 입구홀 사이는 기존처럼 연속 보행하며, 같은 크기의 창문·지하 원경·창과 보행면 사이 안개를 사용한다. 다리 첫 화면에도 같은 규격의 창문 한 칸을 추가해 창 후벽이 잘려 보이지 않게 했다.

![통로 이후의 긴 다리](bridge-approach/bridge-after-passage.png)

[실제 이동 미리보기](bridge-approach/bridge-approach-walk.webp)

## 배치와 확인

### 3차 발표용: 맵 2 진입 잠금

- 첫 보스를 격파하면 기존 봉인이 해제되고 긴 다리를 건널 수 있다. 다리 끝의 맵 2 입구홀 경계에서 이동이 멈추며, 점프나 유물 이동으로도 넘어갈 수 없다.
- 발표가 끝나면 `data/gameplay.json`의 `presentation.block_map2_entry`를 `false`로 바꾸고 게임을 다시 실행한다. 맵 2 데이터와 `--map2-blockout` 개발 실행은 그대로 유지하며, 기존 맵 2 저장을 삭제하거나 이전 맵으로 옮기지 않는다.

### 구간 데이터와 테스트

- `data/sections/bridge.json`의 `bridge-approach`가 통로 배치와 범위, 시작점, `return_spawn`, 고정 `camera: [x,y,zoom]`, `roof: [[x,y],…]`, `exit_lights`를 관리한다. 출구 조명은 `layer`, `center`, `radius`, `angle`, `color`, `opacity`로 조정한다. `angle`은 월드 좌표의 반시계 방향 각도(−180~180도)이며 누락 시 0도, 조명 배열 누락 시 빈 배열을 사용한다. 값 형식·카메라 배율·귀환 범위·천장 경계 순서와 조명의 양수 반경·유한 각도·RGB·불투명도를 검증한다.
- `bridge`의 시작점은 x=1,240, 플레이 왼쪽 끝은 x=1,100이다. A 입구홀과의 제작 경계 x=5,520 및 오른쪽 끝 x=7,180은 유지한다.
- 편집기의 읽기 전용 `bridge-seal`은 기존 파일과 초안 호환을 위해 `bridge` 소속을 유지한다. 본편 렌더링과 충돌에서는 봉인 통로에만 적용한다. 옮겨진 연결부 네 오브젝트를 수정하던 별도 초안은 소속을 `bridge-approach`로 갱신해야 한다.
- 전투방의 오른쪽 벽 유지·중앙 낙하·하단 A에서 통로 진입·다리 왕복·구형 저장 귀환과 렌더 클립 복원을 자동 검사한다. 실제 SDL 화면은 아래 도구로 전투방 완료→중앙 하강→A 착지→봉인 통로→다리→A 복귀를 재현한다. 전체화면 수동 플레이와 성능은 별도로 측정하지 않았다.
- 밝은 출구 수정과 해제 순서의 관련 검사 29개가 통과했다. 별도 조명 입력 검사에서 잘못된 값 8종을 거절했다. SDL 재현은 1/60초마다 실제 달리기 갱신으로 해제 완료 전 장벽 통과를 검사하며, 완료 전·시작·중간·완료·통과 화면과 96프레임 WebP를 저장한다. [상태·위치·검사 결과 JSON](bridge-approach/bridge-approach-verification.json)
- 사선광 조정 후 렌더 상태·해제 우선순위·구간 편집기 검사 11개가 통과했다. 각도 누락 기본값·유효값 4종과 잘못된 값 7종을 별도로 확인했다. SDL에서 봉인·해제 중·통과 화면을 검토하고 같은 이동 미리보기를 다시 생성했다. 장벽 해제 시간과 판정 로직은 변경하지 않았다.

```powershell
.\.venv\Scripts\python.exe tools/preview_bridge_approach.py
.\.venv\Scripts\python.exe -m unittest tests.test_b1_right_bridge tests.test_save_state tests.test_section_editor tests.test_bridge_approach_art
.\.venv\Scripts\python.exe -m unittest tests.test_b1_right_bridge tests.test_combat_clear tests.test_combat_gate tests.test_section_editor tests.test_combat_right_exit_art tests.test_combat_exit_art tests.test_combat_scenery
```
