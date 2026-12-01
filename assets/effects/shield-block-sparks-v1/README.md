# 방패 정면 방어 스파크 v1

방패에 검이 막히는 순간의 짧고 단단한 금속 접촉 효과다. 작은 상아색 섬광 뒤 오른쪽으로 금빛 파편 7개가 퍼지고, 무거운 작은 불티 3개가 떨어진다. 불구름·연기·폭발 고리는 넣지 않았다. 캐릭터·방패 원화와 분리된 투명 스프라이트다.

![시작부터 소멸까지](preview.webp)

## 런타임 규격

| 항목 | 값 |
| --- | --- |
| 실행 자산 | `shield-block-sparks.png` / `shield-block-sparks.json` |
| 시트 | 384×288 RGBA, 4열, 프레임 13개 |
| 한 프레임 | 96×72px |
| 접촉 기준점 | 프레임 좌상단 기준 `[18, 36]`px |
| 기본 방향 | 오른쪽. 왼쪽 방어는 그림과 기준점을 함께 좌우 반전한다. |
| 시간 | 원화 60fps·0.20초. 내보낸 프레임별 17ms, 총 221ms. 마지막은 완전 투명하다. |
| 권장 초기 크기 | 1texel=2월드 단위. 카메라 0.45에서 0.9화면px/texel. |
| 실제 픽셀 범위 | 모든 프레임 합집합 x10~61, y12~54. 오른쪽 최대 43texel, 접촉 양쪽 폭 약104월드. |

JSON은 Aseprite 호환 배열 형식이다. `frames[].frame`의 좌상단 `x,y,w,h`로 자르고, `frames[].duration`을 밀리초로 읽는다. `meta.pixelfx`에는 `pivot`, `fps`, `frameSize`, `frames`, `columns`, `loop:false`가 있다. PNG에 남은 투명 여백을 임의로 잘라 기준점을 바꾸지 않는다. 실제 게임의 채택 크기와 상태 연결은 런타임 설정을 우선한다.

## 제작과 재현

[patch-gg/pixelfx](https://github.com/patch-gg/pixelfx)의 `impacts/hit-spark`, `impacts/parry`, `impacts/shield-block`를 비교했다. `hit-spark`의 접촉→파편→소멸 시간 구성을 참고하되, 방패용 짧은 7갈래 실루엣과 낙하 불티는 [별도 원본 코드](shield-block-sparks.js)로 작성했다. 기본 방어 효과의 에너지 돔은 사용하지 않는다.

원본은 `Rng(seed=37)`로 결정적으로 그리며, 팔레트는 어두운 갈색 `#654223`에서 금색 `#f5c45e`, 밝은 상아색 `#fffdf0`까지 7색이다. `meta.options`의 `palette`, `seed`로 조정한다. 편집 후 생성·점검·내보내기를 같은 순서로 실행한다.

```powershell
node assets/effects/shield-block-sparks-v1/render.mjs
.\.venv\Scripts\python.exe assets/effects/shield-block-sparks-v1/preview.py
```

첫 명령은 `.cache/pixelfx`의 독립 체크아웃을 재사용한다. 다른 체크아웃은 마지막 인자로 경로를 전달한다. 이 폴더의 원본을 체크아웃에 복사하고 `tools/check.mjs`와 `tools/render.mjs --sheet --all --zoom 4 --no-actor`를 실행한다. 저장소의 게임 코드는 수정하지 않는다. `contact.png`는 확대 연락표이며 런타임 자산이 아니다.

확인: pixelfx 검사 1개 통과·실패 0·경고 0, 연락표와 221ms 재생 시안, 완전 투명 마지막 프레임, 시트 크기·기준점·알파를 확인했다. 게임에서의 발생 위치·반전·중복 방지는 런타임 통합 검수 대상이다.

## 출처와 재배포

렌더러는 pixelfx 0.3.1, 체크아웃 `5294518ce7c72e48b6100a744596e0acf57f2826`, MIT License다. 배포 시 [원본 MIT 고지](LICENSE.pixelfx.txt)와 [상위 NOTICE](NOTICE.pixelfx.md)를 함께 유지한다. 상위 폰트 파일·배경·캐릭터는 게임용 투명 시트에 포함하지 않았다. 원화 코드의 직접적인 상위 효과 복사는 없으며 pixelfx의 `Rng`, `fit`, Painter API와 렌더러를 사용했다.
