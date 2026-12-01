# 첫 유물 획득 안내와 일시정지

첫 유물의 획득 연출이 끝나 `has_relic`이 거짓에서 참으로 바뀌면 [검은 바탕의 실루엣 안내](../assets/ui/relic-tutorial-v2/README.md)를 화면 전체에 표시한다. 안내가 열리는 순간부터 닫히는 마지막 프레임까지 게임은 정지한다.

| 순서 | 기본 시간과 입력 |
| --- | --- |
| 페이드인 | 0.65초 동안 게임 화면에서 안내로 부드럽게 전환 |
| 읽기 대기 | 완전히 표시된 뒤 1.2초 동안 닫기 입력을 받지 않음 |
| 확인 가능 | 하단에 `X 계속` 표시. 새로 `X`를 누를 때까지 유지 |
| 페이드아웃 | `X`를 누른 순간부터 0.45초 동안 사라짐 |
| 플레이 재개 | 안내가 완전히 사라진 다음 프레임부터 조작 가능 |

대기 중 누른 `X`는 예약하지 않는다. 표시·닫힘 중의 이동·점프·공격·유물 조작·`R`은 게임에 전달하지 않으므로 닫기 키가 공격으로 이어지지 않는다. 창이 포커스를 잃으면 안내 시간도 정지한다. `Esc`로 타이틀 이동, 창 닫기와 `F11` 화면 전환은 유지한다.

## 정지와 저장

`main.py`가 게임 시계에 0초를 전달하고 플레이어·적·투사체·카메라·효과 갱신을 건너뛴다. `relic_tutorial.py`는 획득 직후의 배경과 HUD를 한 번 캡처해 두 페이드 아래에 복원한다. 실시간으로 그리던 먼지와 빛도 함께 정지하며, 마지막 닫힘 프레임에는 캡처 원본을 다시 표시한다.

일시정지 동안 자동 저장에 전달하는 플레이 시간은 0초다. 진행 정보의 저장은 계속되므로 유물을 획득한 프레임에 `has_relic`이 저장된다. 안내 중 종료하거나 이미 유물을 가진 저장을 불러오면 유물은 유지되고 안내는 다시 열리지 않는다. 개발용 `--after-relic`·`--combat` 시작에도 재표시하지 않는다. 새 게임에서 처음 획득하면 다시 표시한다.

## 조정

`data/gameplay.json`의 `relic_tutorial`에서 `fade_in_seconds`, `minimum_read_seconds`, `fade_out_seconds`를 조정한다. 모두 유한한 양수여야 한다. 이전 버전 1 설정에 해당 묶음이나 필드가 없으면 위 기본값을 사용한다. 수정 후에는 게임을 다시 실행한다.

이미지는 화면비를 유지해 맞추고 여백은 같은 불투명도의 검정으로 채운다. 논리 화면과 실제 창 크기가 다를 때도 실제 픽셀의 viewport를 캡처해 자르거나 늘어지는 문제를 방지한다. 안내 이미지와 `X 계속` 힌트는 처음 필요할 때 불러온다.

## 확인 화면과 재현

![X 입력이 가능한 안내](relic-tutorial/ready.png)

[페이드인](relic-tutorial/fade-in.png) · [읽기 대기](relic-tutorial/reading.png) · [페이드아웃](relic-tutorial/fade-out.png) · [닫힌 화면](relic-tutorial/resumed.png) · [전체 전환 WebP](relic-tutorial/acquisition.webp) · [프레임 검수 기록](relic-tutorial/verification.json)

실제 본편 루프에서 유물을 획득하고 안내를 열어 30fps·99프레임을 캡처했다. 정지된 89프레임의 게임 시각·위치·애니메이션이 동일하며, 안내가 열리기 시작한 화면과 닫힌 마지막 화면의 픽셀이 동일함을 확인했다.

```powershell
.\.venv\Scripts\python.exe tools/preview_relic_tutorial.py
.\.venv\Scripts\python.exe -m unittest tests.test_relic_tutorial tests.test_relic_tutorial_main tests.test_game_config tests.test_hit_stop tests.test_relic_start tests.test_save_main tests.test_autosave
```

SDL 검사는 창의 포커스 상실, 이른 `X`, 입력 폐기, 재개, 저장 후 로드와 1280×720/1280×800 실제 창·960×540 논리 화면·800×600 크기 변경도 포함한다. 전체화면에서 장시간 수동 플레이는 별도로 측정하지 않았다.

안내 상태·설정·SDL 렌더 검사 11개와 본편·히트스톱·유물 체크포인트·저장 회귀 검사 24개, 총 35개가 통과했다. 파이썬 컴파일과 변경 파일의 공백 검사도 확인했다.
