# 미션 안내

수업은 미션 단위로 진행합니다. 미션마다 안내문(`.md`)과 코드 파일(`.py`)이 한 쌍입니다.

| # | 미션 | 교시 | 코드로 채울 것 (2단계 / 3단계 선택) |
|---|---|---|---|
| 1 | [listen: 버스 듣기](m1_listen.md) | 1 | `count_by_id()` / `period_ms()` |
| 2 | [decode: 바이트 해석](m2_decode.md) | 1 | `steer_deg()` / `brake_mm()` |
| 3 | [speak: 프레임 보내기](m3_speak.md) | 2 | `steer_frame()` / `brake_frame()` |
| 4 | [hack: 찾기, 리플레이, 고장](m4_hack.md) | 2 | `changing_ids()` / `max_gap_ms()` |
| 5 | [lin: 바디 도메인](m5_lin.md) | 2 | `lin_pid()` / `lin_checksum()` |
| 6 | [uds: 정비소 시나리오](m6_uds.md) | 3 | `security_key()` / `steer_request()` |
| 7 | [doip: 이더넷 진단](m7_doip.md) | 4 | `doip_header()` / `diag_message()` |
| 8 | [CAN 드라이빙 챌린지](m8_drive.md) | 4 | `STEER_LOOP` / `drive()` 자유 |

## 단계

모든 미션은 같은 순서로 진행합니다. 코드를 몰라도 1단계까지는 끝까지 따라갈 수 있습니다.

| 단계 | 하는 일 |
|---|---|
| 0단계 | 웹 도구에서 클릭하며 눈으로 확인 |
| 1단계 | 터미널 한 줄 (`candump`, `cansend` 등) |
| 2단계 | 미션 파일의 함수 하나 채우기 (3~6줄) |
| 3단계 | 함수 하나 더 (선택, 빨리 끝난 사람용) |

## 준비 (터미널 2개)

```bash
# 터미널 1: vECU + 웹 도구 (계속 켜 둔다)
cd ~/ioniq5-ivn-lecture
./scripts/setup_vcan.sh        # WSL을 다시 켰다면
./scripts/run_vecu.sh          # Windows 브라우저에서 http://localhost:8088

# 터미널 2: 미션 작업
cd ~/ioniq5-ivn-lecture
code .                         # VS Code로 열기 (선택)
```

미션 8에서는 터미널을 하나 더 열어 `./scripts/run_track.sh`(트랙 서버, http://localhost:8090)를 실행합니다.

## 코드 실행과 셀프 체크

```bash
.venv/bin/python missions/m1_listen.py            # 내 코드 실행
.venv/bin/python test/check_m1_listen.py          # 셀프 체크 (오프라인)
.venv/bin/python test/check_m1_listen.py --live   # 실제 vECU로 확인
```

- 결과는 `OK` / `FAIL` / `WARN`으로 나옵니다. `FAIL` 아래의 `->` 줄이 힌트입니다.
- `--frames`를 붙이면 내 코드가 버스에 올릴 프레임을 `candump` 모양으로 보여 줍니다(보내는 미션만).
- 정답은 `solutions/`에 있습니다. **막히면 봐도 됩니다.** 다음 미션으로 넘어가는 것이 더 중요합니다.
- 내 코드가 문제인지 환경이 문제인지 모르겠으면 정답 파일로 같은 검사를 돌려 보세요.
  ```bash
  .venv/bin/python test/check_m1_listen.py --live --file solutions/m1_listen.py
  ```

## `SIM` 표시

vcan은 소프트웨어 버스입니다. 실제 버스에서만 일어나는 현상(중재, 에러 프레임, bus-off, 종단저항, 전압 파형 등)은 재현되지 않습니다.
안내문에서 `SIM`이 붙은 내용은 "실제와 다르게 흉내만 낸 것"이라는 뜻입니다.
