# 주도주 알리미

개인용 안드로이드 주식 알림 앱. 지금은 연습 데이터로 동작한다.

- 앱: 릴리스 `stock-latest` 의 `stock-alert.apk`
- 사무실 PC: Node.js 설치 후 `server/start.bat` 실행. 화면의 접속키를 앱 설정에 넣는다. `stock-app` 폴더 전체가 필요하다.
- 밖에서 접속: PC와 휴대폰에 Tailscale을 설치하고, 앱의 PC 주소에 PC의 Tailscale 주소(`100.x.x.x:8787`)를 넣는다.
- 키움 연결: API 발급 후 `server/server.js` 에 추가한다. 앱키는 저장소에 올리지 않는다(이 저장소는 공개).
- 알림은 앱이 켜져 있는 동안 동작한다.
