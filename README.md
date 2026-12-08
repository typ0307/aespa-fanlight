# aespa-fanlight

aespa 공식 응원봉 OFL01/OFL02의 BLE 연결과 RGB 색상 전송을 시험하는 Python 샘플입니다. 실행하면 주변 응원봉을 검색하고, 목록에서 제어할 기기를 선택합니다.

## 준비

- Python 3.11 이상
- macOS 또는 Bleak을 지원하는 BLE 환경
- uv
- 켜져 있고 BLE 광고 중인 aespa 응원봉

OFL01의 BLE 이름은 SME-aespa-OFL01, OFL02의 BLE 이름은 aespa_OFL_V2입니다.

## 설치 및 실행

프로젝트 폴더에서:

~~~sh
uv sync
uv run python aespa_fanlight.py
~~~

기본 동작은 주변 aespa 응원봉을 15초 검색하고 선택 목록을 표시한 뒤, 선택한 봉에 빨강을 한 번 보냅니다. 응원봉이 두 대 보이면 목록 번호를 입력해 원하는 기기를 고릅니다.

한 가지 색 지정:

~~~sh
uv run python aespa_fanlight.py --color FF00FF
~~~

RGB 팔레트 페이드:

~~~sh
uv run python aespa_fanlight.py --palette FF0000,00FF00,0000FF --transition-seconds 3 --interval-ms 400 --loops 2
~~~

- transition-seconds: 팔레트 색상 사이의 페이드 시간
- interval-ms: BLE RGB 프레임 전송 간격
- loops: 팔레트 반복 횟수. 0이면 Ctrl+C까지 반복
- scan-seconds: BLE 검색 시간. 기본 15초

## BLE 프로필

| 항목 | 값 |
|---|---|
| Fanlight service | 00010203-0405-0607-0809-0A0B0C0D1911 |
| Reply characteristic | 00010203-0405-0607-0809-0A0B0C0D2B19 |
| 쓰기 유형 | Write Without Response |

RGB 쓰기에는 Reply 특성을 사용합니다. Controller 특성은 읽기/알림 전용이고 RGB 쓰기 대상이 아닙니다. OTA 특성도 LED 제어에 사용하지 않습니다.

## RGB 프레임 형식

각 색상은 11바이트 프레임으로 보냅니다.

~~~text
01 01 0B 00 00 R G B 00 00 CS
~~~

- R, G, B는 각각 00–FF 범위의 8비트 채널 값입니다.
- CS = (0B + R + G + B) & FF
- 체크섬은 매 RGB 프레임마다 계산합니다.
- BLE characteristic write는 response=false로 호출합니다.

빨강 프레임 예:

~~~text
RGB:   FF 00 00
Frame: 01 01 0B 00 00 FF 00 00 00 00 0A
~~~

Python 예:

~~~python
from aespa_fanlight import make_packet

frame = make_packet((255, 0, 0))
print(frame.hex(" ").upper())
~~~

스크립트의 make_packet(rgb)는 RGB 튜플을 11바이트 Reply 프레임으로 인코딩합니다. 페이드 기능은 RGB 채널을 보간하고 매 프레임의 체크섬을 다시 계산합니다.
