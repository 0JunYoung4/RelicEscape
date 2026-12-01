---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-01T10:46:04
updated: 2026-12-01T10:46:04
status: active
tags:
  - memoc
  - memoc/worklog
---
# B1 hermit crab boss music

actor: codex
actor_source: MEMOC_ACTOR
branch: main
status: done
created: 2026-12-01T10:46:04

## Summary

- B1 바위 소라개 전투곡을 116 BPM, 32마디, 66.21초 루프로 제작했다. 저현과 금관의 행진, 조용한 은신 구간, 연속 낙하를 표현하는 두 번의 북 타격을 배열했다.
- 악기와 타격음을 직접 합성하고 선율과 리듬을 새로 작곡했다. 분위기 참고곡은 Christopher Larkin의 [False Knight](https://christopherlarkin.bandcamp.com/track/false-knight)다.

## Changed Files

- `assets/audio/relicescape-b1-hermit-crab.ogg`

## Verification

- Ogg Vorbis를 디코딩하여 44.1 kHz 스테레오 2,919,724 프레임, 최대 피크 약 −0.92 dBFS, 루프 경계의 샘플 변화를 확인했다.
- 프로젝트 가상환경의 SDL_mixer에서 무한 반복 재생을 시작하고 끝에서 처음으로 돌아오는 위치를 확인했다.
## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/codex.md)
