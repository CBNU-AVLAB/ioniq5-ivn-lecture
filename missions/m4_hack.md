# 미션 4. hack: ID 찾기, 리플레이, 고장 주입

**목표:** 사양서 없이 "어떤 ID가 핸들인가"를 찾아내고, 녹화한 명령을 다시 틀어 차를 움직입니다. 그리고 ECU가 말을 멈추면 무슨 일이 생기는지 봅니다.

## 1단계-A. ID 찾기 (`cansniffer`)

```bash
cansniffer -c vcan0
```

화면을 켜 둔 채 클러스터에서 핸들을 돌리면(`K` → ←/→) **바뀐 바이트가 색으로** 표시됩니다. 어느 ID가 핸들 각도인가요?

## 1단계-B. 녹화와 리플레이 (`candump -l`, `canplayer`)

```bash
# 터미널 A: 조향 명령만 녹화 (Ctrl-C로 멈춤)
candump -l vcan0,100:7FF,101:7FF

# 터미널 B: 미션 3의 정답 스크립트로 핸들을 돌린다
.venv/bin/python solutions/m3_speak.py

# 터미널 A를 멈추고, 녹화 파일(candump-날짜.log)을 다시 튼다
canplayer -I candump-*.log
```

스크립트를 다시 실행하지 않았는데 핸들이 똑같이 움직입니다. 녹화된 프레임을 그대로 다시 보냈을 뿐입니다.

> 이 vECU에는 메시지 인증이 없어서 리플레이가 통합니다. 최근 차량은 중요한 프레임에 인증 코드와 신선도 값(AUTOSAR SecOC)을 붙여 이런 재전송을 거부합니다.

## 1단계-C. 고장 주입

1. <http://localhost:8088/tester.html> 오른쪽의 **Fault injection**에서 `ADA_B` 전원을 끕니다.
2. `candump vcan0`에서 0x204~0x206이 사라지는 것, 클러스터에 통신 두절 경고가 뜨는 것을 확인합니다.
3. 다시 켜면 부팅 단계부터 돌아옵니다(0x206의 상태 값이 1→2→3으로 바뀜).

미션 1의 질문에 대한 답: 주기적으로 보내야 **받는 쪽이 "조용함 = 고장"을 알아챌 수 있습니다.**

## 2단계. `changing_ids()` 채우기

`cansniffer`가 하는 일을 코드로 합니다. ID마다 본 데이터를 `set`에 모으고, 값이 2개 이상인 ID만 돌려줍니다.

```bash
.venv/bin/python missions/m4_hack.py      # 3초 동안 핸들을 돌려 보세요
.venv/bin/python test/check_m4_hack.py --live
```

## 3단계 (선택). `max_gap_ms()`

한 ID의 프레임 사이 간격 중 가장 긴 값입니다. 평소에는 약 10 ms, ECU 전원을 끊었다 켜면 수백 ms 이상이 됩니다. 실제 ECU는 이 값이 일정 시간을 넘으면 "통신 두절" 고장 코드를 기록합니다.

## SIM

에러 프레임, bus-off, 종단저항 문제처럼 **전기적인 고장**은 vcan에서 재현되지 않습니다. 여기서의 고장은 "ECU가 말을 멈춘다"는 수준입니다.
