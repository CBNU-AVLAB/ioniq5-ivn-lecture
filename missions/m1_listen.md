# 미션 1. listen: 버스에서 누가, 얼마나 자주 말하나

**목표:** 아무 조작도 하지 않을 때 버스에 흐르는 프레임을 보고, ID마다 몇 번씩 나오는지 셉니다.

## 0단계. 웹 도구

1. <http://localhost:8088> 클러스터를 엽니다. 위쪽에 ECU 연결 상태가 보입니다.
2. <http://localhost:8088/bus.html> 버스 모니터를 엽니다.
   - ID별 표에서 **ID, 이름, 측정 주기**를 확인합니다.
   - 0x104~0x106(조향), 0x204~0x206(제동), 0x314~0x315(가속)는 10 ms, 0x400(바디)은 100 ms입니다.

## 1단계. 터미널

```bash
candump vcan0                      # 전부 (Ctrl-C로 멈춤)
candump -td vcan0,104:7FF          # 0x104만, 앞 프레임과의 시간 차이(-td)
candump -td vcan0,400:7FF          # 0x400만
```

`-td` 열의 숫자가 약 0.010(10 ms)인지, 0x400은 약 0.100인지 봅니다.

## 2단계. `count_by_id()` 채우기

`missions/m1_listen.py`를 열고 `count_by_id(frames)`를 채웁니다.

- `frames`는 1초 동안 받은 프레임 목록입니다. 각 프레임 `f`의 `f.id`가 CAN ID입니다.
- `{ID: 개수}` 딕셔너리를 돌려주면 됩니다.

```bash
.venv/bin/python missions/m1_listen.py
.venv/bin/python test/check_m1_listen.py --live
```

1초에 0x104가 약 100개, 0x400이 약 10개면 맞습니다.

## 3단계 (선택). `period_ms()`

같은 ID의 평균 주기(ms)를 계산합니다. `f.t`는 받은 시각(초)입니다.
`(마지막 시각 - 처음 시각) / (개수 - 1)`이 평균 간격입니다.

## 생각해 보기

- 값이 바뀌지 않는데도 ECU가 10 ms마다 같은 프레임을 보내는 이유는? (힌트: 미션 4의 "고장 주입")
- 버스 모니터의 bus load(버스 부하)는 실제 비트 시간을 재서 얻은 값이 아닙니다. 프레임 길이로 계산한 `SIM` 값입니다.
