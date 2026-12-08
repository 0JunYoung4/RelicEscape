# RelicEscape 효과음 제작

요청을 받으면 기존 효과음과 라이선스를 먼저 확인한다. 임시 시안은 재현 가능한 JSON 레시피로 만들고, 필요한 효과음만 게임에 연결한다. 이 도구의 시안은 현재 게임 소리를 바꾸지 않는다.

## 도구 선택

| 도구 | 언제 쓰나 | 자동화 |
| --- | --- | --- |
| Python (프로젝트 기본) | 톤·노이즈 합성, WAV 샘플 레이어링, 버전별 시안 렌더링 | `sfx.cmd build`, 별도 설치 없음 |
| [FFmpeg](https://ffmpeg.org/download.html) | OGG/MP3/FLAC 등 가져오기, 구간 자르기, WAV 규격 맞추기 | PATH에 있으면 `sfx.cmd convert` |
| [Audacity](https://www.audacityteam.org/download/) | 청취, 손으로 트리밍, EQ·잔향·환경음 루프 편집 | 선택 사항, 자동화에는 필요 없음 |
| [jsfxr](https://sfxr.me/) | 레트로 UI·임시 효과음 생성과 WAV 내보내기 | 선택 사항, 브라우저에서 수동 사용 |

## 실행 (Windows PowerShell, 프로젝트 루트)

```powershell
.\sfx.cmd check
.\sfx.cmd build relic-recall
.\sfx.cmd build all
.\sfx.cmd convert ".\tmp\source.ogg" ".\tmp\source.wav" --trim-start 0.2 --duration 0.6
```

기본 출력은 `tmp/sfx`, 44.1 kHz·16비트 PCM·모노 WAV다. 다시 렌더링할 때는 `--force`가 있어야 덮어쓴다. 다른 플랫폼에서는 `python -m tools.sfx`로 같은 인자를 사용한다. FFmpeg 설치가 없어도 합성과 같은 규격의 WAV 믹싱은 된다. `check`는 PATH만 확인한다.

## 요청이 들어오면

1. 이벤트와 톤을 정한다. 기존 `assets/audio/`의 승인된 파일을 우선 확인한다. 설치/순간이동/복귀가 같은 유물의 동작처럼 들리되, 서로 구별되는 것이 우선이다.
2. [기본 레시피](../data/sfx-recipes.json)를 복제하거나 조정한다. `tone`은 주파수 시작/끝, `noise`는 스무딩, `wav`는 파일 경로를 받는다. `at`·`duration`·`attack`은 초 단위, `gain`은 선형 비율이다. `wav`의 경로는 레시피 파일 위치 기준이며, `source_url` 및 `license`를 기록한다. 이 기록은 라이선스 허용 여부를 자동 판정하지 않는다.
3. 먼저 시안을 렌더링하고 소리를 들어본다. 승인된 소리만 버전 이름으로 `assets/audio/`에 옮긴다. 공개 저장소에는 직접 만든 소리나 재배포가 허용된 음원만 넣고, 원본 URL·저작자·라이선스·가공 내역을 파일 옆에 기록한다.
4. 게임 연결을 요청받으면 로딩 때 한 번 읽고 실제 이벤트 발생 시 한 번 재생한다. 유물과 보스 소리를 OBS 녹화 스케일에서 확인한다. 연속 낙석은 겹쳐서 지나치게 커지지 않는지 확인한다.

## 재료 후보 (각 페이지의 CC0 표시 확인)

- 유물: [Pleasing Bell](https://opengameart.org/content/pleasing-bell-sound-effect), [Teleport Spell](https://opengameart.org/content/teleport-spell)
- 검과 포효: [RPG Sound Pack](https://opengameart.org/content/rpg-sound-pack)
- 낙석과 껍질: [75 Breaking / Falling / Hit SFX](https://opengameart.org/content/75-cc0-breaking-falling-hit-sfx)
- 배경: [Loopable Dungeon Ambience](https://opengameart.org/content/loopable-dungeon-ambience)

## 맵 2 상승 통로

- 바람: relicescape-map2-wind.wav. 8초 루프의 경계를 크로스페이드했다.
- 레이저: dpren의 [SciFi Gun - Mega Charge Cannon](https://freesound.org/people/dpren/sounds/440147/) (CC0 1.0). 공개 미리듣기에서 충전과 첫 발사만 잘라 모노 44.1 kHz WAV 두 개로 분리하고 잔향을 짧게 정리했다. 각각 경고 시작과 빔 발사에 맞춰 한 번 재생한다.
- 바람은 자체 합성했으며 기존 sfx.cmd 레시피로 재생성한다. 볼륨과 가청 거리는 [믹스 설정](../data/sfx-mix.json)에서 조절한다.

## 화면 진동

[1번 Rumble 1 (Freesound, _--Q--_, CC0 1.0)](https://freesound.org/people/_--Q--_/sounds/719865/)의 공개 미리듣기로 길이별 WAV를 만들었다. 오프닝의 문양 진동과 바닥 붕괴, B1의 조사 직후 진동·낙석·포효·격파 연출에만 재생한다. 일반 피격에는 추가하지 않는다. 오프닝 조사 연출은 시작할 때 배경 음악을 낮추고 연출을 벗어나면 원래 볼륨으로 돌아온다. 진동과 BGM의 밸런스는 data/sfx-mix.json에서 조절한다.
