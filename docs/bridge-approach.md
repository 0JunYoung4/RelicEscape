# 전투방 오른쪽 봉인 통로

2026-11-30: 기존 다리 왼쪽의 동굴·석조 연결부를 독립된 짧은 통로로 분리했다.

**첫 전투방 완료 → 오른쪽 출구 → 짧은 봉인 통로 → 긴 창문 다리 → 맵 2 A 입구홀**

전투가 끝나고 중앙 바닥문 개방 연출이 완료되면 오른쪽 벽 아래에도 통로가 열린다. 기존 돌 출입구 처마를 반전해 재사용하며 바닥은 그대로 이어진다. 중앙 낙하로와 하단 A/B/C/B1 동선도 계속 이용할 수 있다. 하단 A의 기존 오른쪽 출구도 같은 봉인 통로로 들어오며, 통로에서 왼쪽으로 돌아가면 진입했던 전투방 또는 A구간으로 복귀한다.

![전투방 오른쪽 출구](bridge-approach/combat-right-exit.png)

봉인 통로는 폭 1,100 월드 단위의 별도 방이다. 왼쪽의 이끼 낀 지반이 오른쪽의 균열 있는 판석으로 바뀌고, 낮은 천장이 출구 쪽에서 내려오며 짧은 통로의 끝을 감싼다. 창문과 다리 아래의 반복 아치는 긴 다리 구간에서 시작한다. 봉쇄 장치는 이 짧은 통로에만 존재하며 B1 격파 전에는 이동·점프·유물 순간이동으로 통과할 수 없다. 해제 잔광은 B1 격파 후 접근할 때 한 번 재생한다.

천장과 바닥의 석재 고정부는 같은 크기로 서로 마주 보고, 그 뒤로 검푸른 광선이 24프레임을 1.20초마다 반복한다. B1 격파 후 광선이 거두어지면 석재 고정부만 남는다. [석재 고정부 v4와 검푸른 광선 v9 시안](../assets/concepts/map2-fortress-bridge-v1/README.md#검푸른-장벽-다리-배치-시안)

![짧은 봉인 통로](bridge-approach/bridge-approach-sealed.png)

통로 오른쪽 끝을 걸어 나가면 긴 다리 구간으로 전환된다. 다리와 A 입구홀 사이는 기존처럼 연속 보행하며, 같은 크기의 창문·지하 원경·창과 보행면 사이 안개를 사용한다. 다리 첫 화면에도 같은 규격의 창문 한 칸을 추가해 창 후벽이 잘려 보이지 않게 했다.

![통로 이후의 긴 다리](bridge-approach/bridge-after-passage.png)

[실제 이동 미리보기](bridge-approach/bridge-approach-walk.webp)

## 배치와 확인

- `data/sections/bridge.json`의 `bridge-approach`가 통로 배치와 범위, 시작점, `return_spawn`, 고정 `camera: [x,y,zoom]`, `roof: [[x,y],…]`를 관리한다. 선택 필드가 없는 파일에는 기본값을 사용하며 값 형식·카메라 배율·귀환 범위·천장 경계 순서를 검증한다.
- `bridge`의 시작점은 x=1,240, 플레이 왼쪽 끝은 x=1,100이다. A 입구홀과의 제작 경계 x=5,520 및 오른쪽 끝 x=7,180은 유지한다.
- 편집기의 읽기 전용 `bridge-seal`은 기존 파일과 초안 호환을 위해 `bridge` 소속을 유지한다. 본편 렌더링과 충돌에서는 봉인 통로에만 적용한다. 옮겨진 연결부 네 오브젝트를 수정하던 별도 초안은 소속을 `bridge-approach`로 갱신해야 한다.
- 관련 자동 검사 38개에서 전투 완료 후 출구·중앙 낙하·봉쇄·유물 도착 범위·B1 복귀·왕복·편집기·렌더 클립 복원을 확인했다. 실제 SDL 렌더로 전투방→통로→다리→통로→전투방 왕복과 이동 50프레임을 확인했다. 전체화면 수동 플레이는 별도로 측정하지 않았다.

```powershell
.\.venv\Scripts\python.exe tools/preview_bridge_approach.py
.\.venv\Scripts\python.exe -m unittest tests.test_b1_right_bridge tests.test_combat_clear tests.test_combat_gate tests.test_section_editor tests.test_combat_right_exit_art tests.test_combat_exit_art tests.test_combat_scenery
```
