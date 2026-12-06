# 미션 3. speak: 프레임으로 핸들 돌리기

**목표:** 미션 2를 거꾸로 합니다. 각도로 프레임을 만들어 보내면 vECU의 핸들이 돌아갑니다.

## 0단계. 웹 도구

<http://localhost:8088/frame.html>에서 `ADA_S_101`(`target_pos`)을 고르고 슬라이더를 움직입니다.
아래에 `cansend` 문자열이 바뀌는 것을 보고 **보내기**를 누릅니다.

## 1단계. 터미널

```bash
cansend vcan0 100#E1F8FF        # 조향 서보 ON (SON=1). 이게 없으면 목표를 무시한다
cansend vcan0 101#18150000      # 목표 90 deg → 핸들이 왼쪽으로
cansend vcan0 101#00000000      # 가운데로
cansend vcan0 100#E0F8FF        # 서보 OFF (SON=0). 키보드 조작으로 돌려준다
```

- 다른 터미널에서 `candump vcan0,101:7FF,104:7FF`를 켜 두면, 명령(0x101)과 피드백(0x104)이 따라가는 것이 보입니다.
- 서보가 켜져 있는 동안은 클러스터의 키보드 조작이 핸들을 못 돌립니다. 자율주행 제어기가 잡고 있을 때 사람이 못 돌리는 것과 같습니다.

## 2단계. `steer_frame()` 채우기

각도(deg)를 받아 `"101#18150000"` 같은 문자열을 돌려줍니다.

1. `raw = round(deg * 60)` (스케일 1/60로 나누기)
2. `raw.to_bytes(4, "little", signed=True)` → 4바이트
3. `.hex().upper()`로 글자로, 앞에 `"101#"`

```bash
.venv/bin/python test/check_m3_speak.py --frames   # 내 프레임을 candump 모양으로
.venv/bin/python missions/m3_speak.py              # 실제로 보내기. 클러스터를 보세요
.venv/bin/python test/check_m3_speak.py --live
```

## 3단계 (선택). `brake_frame()`

0x201, 스케일 0.01 mm. 제동도 `cansend vcan0 200#E1F8FF`로 서보를 먼저 켜야 합니다.

## 미션 API `car.py`

수업 마지막의 드라이빙 챌린지에서는 이 일을 대신 해 주는 `lab/car.py`를 씁니다. 하는 일은 방금 직접 한 것과 같습니다.

```python
from lab import car
car.steer(90)
# [car] cansend vcan0 100#E1F8FF   ADA_S_100  SON=1
# [car] cansend vcan0 101#18150000 ADA_S_101  target_pos=90
```
