# 미션 7. doip: 같은 진단, 이더넷으로

**목표:** 미션 6에서 CAN으로 보낸 UDS 요청을 이더넷(TCP)으로 보냅니다. UDS 바이트는 같고 운반 방식만 다릅니다.

## 0단계. CAN과 DoIP 비교 (웹 테스터)

<http://localhost:8088/tester.html>에서 `ADA_S`, 요청 `22 F1 90`을 두 번 보냅니다.

| Transport | 보이는 것 |
|---|---|
| CAN (ISO-TP) | 응답 20바이트가 First Frame + Flow Control + Consecutive Frame 여러 개로 나뉨 |
| DoIP (TCP) | 메시지 하나. 게이트웨이 확인(8002) 뒤에 응답(8001) |

**펌웨어 다운로드 경주:** 테스터의 **Firmware download**를 CAN과 DoIP로 한 번씩 실행해 걸린 시간을 비교합니다.

> vcan은 500 kbps 버스의 실제 속도를 재현하지 않습니다(`SIM`). 그래도 프레임 하나에 6~7바이트씩 나눠 보내고 Flow Control을 기다려야 하는 ISO-TP의 구조적 차이는 그대로 보입니다.

## DoIP 메시지 모양

```
02 FD | 80 01 | 00 00 00 07 | 0E 00 | 10 10 | 22 F1 90
버전   타입     길이(4바이트)   보내는이  받는이   UDS
```

- 주소는 CAN ID 대신 **논리 주소**: 테스터 `0x0E00`, 게이트웨이 `0x1000`, ADA_S `0x1010`, ADA_B `0x1020`, ADE_A `0x1030`
- 처음 연결하면 **라우팅 활성화**(타입 `0005`)로 "나는 테스터 0x0E00"이라고 알려야 합니다.
- DoIP의 숫자는 모두 **빅 엔디언**입니다. DBC 신호(미션 2, 3)와 반대입니다.

## 2단계. `doip_header()` 채우기

`02 FD` + 타입 2바이트 + 길이 4바이트(빅 엔디언) = 8바이트.

```bash
.venv/bin/python test/check_m7_doip.py --frames   # TCP로 나갈 바이트와 CAN 프레임 비교
.venv/bin/python missions/m7_doip.py              # 게이트웨이에 직접 접속해 VIN 읽기
.venv/bin/python test/check_m7_doip.py --live
```

## 3단계 (선택). `diag_message()`

진단 메시지 전체: 헤더 + 보내는이(2) + 받는이(2) + UDS. 길이는 주소 4바이트 + UDS 길이입니다.

## SIM

Automotive Ethernet의 물리 계층(100BASE-T1, 한 쌍의 선으로 양방향)은 없습니다. 같은 PC 안의 TCP 연결입니다. DoIP 메시지 형식과 순서는 ISO 13400-2와 같습니다.

CAN 쪽에서 진단 세션을 열어 둔 상태면 DoIP 요청은 `7F xx 21`(busy)로 거절됩니다. ECU는 하나이기 때문입니다.
