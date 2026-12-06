# 미션 5. lin: 바디 도메인

**목표:** 스위치 → LIN → BCM → CAN → 계기판으로 이어지는 바디 도메인을 따라가고, LIN 프레임의 보호 ID(PID)를 직접 계산합니다.

## 0단계. 웹 도구

<http://localhost:8088/body.html>에서 비상등, 방향지시등, 전조등, 와이퍼를 조작합니다.

| 단계 | 무엇이 | 어디로 |
|---|---|---|
| 스위치 모듈(SWM) | LIN `0x10` SWM_STATUS | BCM |
| BCM (LIN 마스터) | LIN `0x11` LAMP_COMMAND | 램프 모듈 |
| 램프 모듈(LAMP) | LIN `0x12` LAMP_STATUS | BCM |
| BCM | CAN `0x400` BCM_400 (100 ms) | 계기판 |

- LIN은 **마스터만 말을 시작**합니다. BCM이 20 ms마다 헤더를 보내면 그 ID의 담당 노드 하나만 응답합니다. 그래서 중재가 없습니다.
- `LAMP` 노드 전원을 끄면(페이지의 노드 전원) 0x12 칸이 비고, 3번 연속 응답이 없으면 0x400의 `LIN_ERR_LAMP`가 1이 됩니다.

## 1단계. 터미널

```bash
candump vcan0,400:7FF       # 비상등을 켜고 끄며 바이트 변화 보기
```

LIN 프레임은 vcan0에 없습니다. LIN은 별도의 버스라서, BCM이 게이트웨이로서 결과만 CAN에 올립니다.

## 2단계. `lin_pid()` 채우기

LIN ID는 6비트(0x00~0x3F)이고, 위에 패리티 2비트를 붙인 것이 PID입니다.

```
P0 = ID0 ^ ID1 ^ ID2 ^ ID4          → bit 6
P1 = not (ID1 ^ ID3 ^ ID4 ^ ID5)    → bit 7
```

예: `0x10` → `0x50`, `0x11` → `0x11`, `0x12` → `0x92`. 바디 페이지의 PID 열과 비교해 보세요.

```bash
.venv/bin/python missions/m5_lin.py
.venv/bin/python test/check_m5_lin.py --live
```

## 3단계 (선택). `lin_checksum()`

LIN 2.x의 enhanced checksum입니다. PID와 데이터 바이트를 모두 더하는데, 0xFF를 넘을 때마다 0xFF를 빼고(올림 되돌리기), 마지막에 비트를 뒤집습니다.

## SIM

LIN의 물리 계층(단일선 12 V, 19.2 kbps, Break 필드의 전압 파형)은 흉내 내지 않습니다. 프레임 내용과 순서만 같습니다. 신호 정의도 수업용으로 만든 것입니다.
