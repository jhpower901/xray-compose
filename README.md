# Xray Reality + WS + XHTTP 자동 구성 스크립트

이 프로젝트는 **Xray 기반 VLESS 서버**를 Docker Compose로 자동 구성하고,  
사용자 관리, 설정 파일 생성, 링크 생성, QR 이미지 저장까지 처리하는 관리 스크립트입니다.

지원 프로토콜:

- Reality TCP
- WebSocket over TLS, Caddy reverse proxy 사용
- XHTTP + Reality

---

## 주요 기능

- Reality / WS / XHTTP 설정 자동 생성
- 사용자별 UUID 자동 생성
- `users.json` 기준으로 Xray config 전체 재생성
- Docker Compose 파일 자동 생성
- VLESS 링크 자동 생성
- QR 이미지 자동 저장
- Reality/XHTTP 키 회전 지원
- 민감한 운영 파일을 Git에서 제외하기 쉬운 구조

---

## 프로젝트 구조

```text
.
├── manage_xray.py
├── README.md
├── .gitignore
├── users.json                 # 운영 설정, Git 제외 권장
├── docker-compose.yml          # 자동 생성, Git 제외 권장
├── generated_links.json        # 생성된 접속 링크, Git 제외 권장
├── qr_images/                  # QR 이미지, Git 제외 권장
├── xray-reality/
│   └── config/
│       ├── 00_log.json
│       ├── 01_dns.json
│       ├── ...
│       └── 05_inbounds.json
├── xray-ws/
│   └── config/
│       ├── 00_log.json
│       ├── ...
│       └── 05_inbounds.json
└── xray-xhttp/
    └── config/
        ├── 00_log.json
        ├── ...
        └── 05_inbounds.json
```

---

## 요구사항

- Docker
- Docker Compose plugin
- Python 3

확인:

```bash
docker --version
docker compose version
python3 --version
```

---

## 빠른 시작

### 1. 초기화

```bash
python3 manage_xray.py --init
```

생성되는 항목:

- `users.json`
- `docker-compose.yml`
- `xray-reality/config/`
- `xray-ws/config/`
- `xray-xhttp/config/`

---

## users.json 설정

초기 생성된 `users.json`을 운영 환경에 맞게 수정합니다.

예시:

```json
{
  "server": {
    "host": "vpn1.example.com",

    "reality_port": 8443,
    "ws_port": 443,
    "ws_listen_port": 10000,
    "xhttp_port": 8444,

    "reality_sni": "www.microsoft.com",

    "ws_sni": "vpn1.example.com",
    "ws_host": "vpn1.example.com",
    "ws_path": "/ws",

    "xhttp_path": "/xhttp",
    "xhttp_mode": "auto"
  },
  "users": [
    {
      "name": "iphone-main"
    },
    {
      "name": "ipad-main"
    }
  ],
  "reality": {
    "public_key": "",
    "short_id": "",
    "private_key_last_set": ""
  }
}
```

---

## 포트 구조

### Reality

```text
Client → server:reality_port → xray-reality
```

예:

```text
Client → vpn1.example.com:8443 → xray-reality
```

---

### WS

WS는 외부 포트를 직접 열지 않고, Caddy가 HTTPS를 받아 내부 `xray-ws`로 전달하는 구조를 권장합니다.

```text
Client → vpn1.example.com:443 /ws → Caddy → xray-ws:10000
```

따라서 `users.json`에서 포트 의미는 다음과 같습니다.

```json
"ws_port": 443,
"ws_listen_port": 10000
```

- `ws_port`: 클라이언트가 접속하는 외부 포트
- `ws_listen_port`: `xray-ws` 컨테이너가 내부에서 듣는 포트

---

### XHTTP

```text
Client → server:xhttp_port → xray-xhttp
```

예:

```text
Client → vpn1.example.com:8444 → xray-xhttp
```

---

## Caddy 설정 예시

WS를 Caddy 뒤에 숨겨서 사용할 경우 Caddyfile에 다음 블록을 추가합니다.

```caddy
vpn1.example.com {
  handle /ws* {
    reverse_proxy xray-ws:10000 {
      header_up Host {host}
      header_up X-Real-IP {remote_host}
    }
  }

  handle {
    respond "OK" 200
  }
}
```

실제 운영 시에는 `/ws` 대신 원하는 경로를 사용할 수 있습니다.  
단, 아래 세 값은 반드시 일치해야 합니다.

```text
users.json의 ws_path
xray-ws/config/05_inbounds.json의 wsSettings.path
Caddyfile의 handle 경로
```

예:

```text
/ws
/ws*
```

---

## 최초 적용

키를 새로 만들고 설정을 생성합니다.

```bash
python3 manage_xray.py --apply --rotate-reality
```

자동 수행 항목:

- x25519 private/public key 생성
- shortId 생성
- `users.json`에 누락된 UUID 자동 추가
- Reality config 생성
- WS config 생성
- XHTTP config 생성
- `docker-compose.yml` 생성
- 컨테이너 재시작
- VLESS 링크 생성
- QR 이미지 저장

---

## 일반 업데이트

사용자를 추가하거나 설정을 바꾼 뒤:

```bash
python3 manage_xray.py --apply
```

컨테이너 재시작 없이 설정 파일과 링크만 갱신하려면:

```bash
python3 manage_xray.py --apply --no-restart
```

---

## 링크 확인

콘솔에 링크 출력:

```bash
python3 manage_xray.py --link
```

JSON으로 출력:

```bash
python3 manage_xray.py --link-json
```

생성된 링크 파일:

```text
generated_links.json
```

QR 이미지 저장 위치:

```text
qr_images/
```

---

## 사용자 추가

`users.json`의 `users` 배열에 새 항목을 추가합니다.

```json
{
  "name": "android-main"
}
```

`id`를 생략하면 `manage_xray.py`가 자동으로 UUID를 생성합니다.

적용:

```bash
python3 manage_xray.py --apply
```

---

## Reality / XHTTP 키 재생성

Reality 또는 XHTTP 링크를 새로 발급해야 할 때:

```bash
python3 manage_xray.py --apply --rotate-reality
```

주의:

```text
Reality/XHTTP 키를 재생성하면 기존 Reality/XHTTP 링크는 무효화됩니다.
새로 생성된 링크를 클라이언트에 다시 등록해야 합니다.
```

WS는 같은 UUID를 유지하는 한 영향을 받지 않습니다.

---

## Docker Compose 구조

스크립트가 생성하는 Compose 구조는 다음과 같습니다.

```text
xray-reality
  - 외부 포트 publish

xray-ws
  - 외부 포트 publish 안 함
  - expose만 사용
  - Caddy와 같은 proxy network에 연결

xray-xhttp
  - 외부 포트 publish
```

`proxy` 네트워크가 없으면 먼저 생성합니다.

```bash
docker network create proxy
```

---

## 상태 확인

컨테이너 확인:

```bash
docker ps
```

로그 확인:

```bash
docker logs xray-reality --tail=100
docker logs xray-ws --tail=100
docker logs xray-xhttp --tail=100
```

Caddy에서 `xray-ws` 이름이 해석되는지 확인:

```bash
docker exec caddy sh -lc 'getent hosts xray-ws'
```

---

## 트러블슈팅

### WS 접속이 안 되는 경우

아래 세 값이 같은지 확인합니다.

```bash
cat users.json
jq '.inbounds[0].streamSettings.wsSettings' xray-ws/config/05_inbounds.json
cat /opt/caddy/Caddyfile
```

확인할 값:

```text
ws_path
wsSettings.path
Caddy handle 경로
```

예를 들어 `users.json`이:

```json
"ws_path": "/ws"
```

이면 Caddy는:

```caddy
handle /ws* {
  reverse_proxy xray-ws:10000
}
```

이어야 합니다.

---

### WS 링크 포트가 이상한 경우

Caddy 뒤에서 WS를 쓴다면 `ws_port`는 보통 `443`이어야 합니다.

```json
"ws_port": 443,
"ws_listen_port": 10000
```

잘못된 예:

```json
"ws_port": 10000
```

이렇게 하면 클라이언트가 외부에서 `10000`번 포트로 직접 접속하려고 하므로, Caddy 프록시 구조에서는 실패할 수 있습니다.

---

### Docker 네트워크 문제

`xray-ws`와 `caddy`가 같은 `proxy` 네트워크에 있어야 합니다.

```bash
docker network inspect proxy | grep -E 'caddy|xray-ws'
```

없으면:

```bash
docker network connect proxy xray-ws
docker restart caddy
```

---

### Reality/XHTTP 포트 확인

```bash
nc -zv vpn1.example.com 8443
nc -zv vpn1.example.com 8444
```

---

## Git 관리 권장

운영 중 생성되는 파일은 Git에 올리지 않는 것을 권장합니다.

추천 `.gitignore`:

```gitignore
# Ignore everything
*

# But keep directories traversable
!*/

# Keep Python scripts
!*.py

# Keep README files
!README
!README.*
!readme
!readme.*

# Keep gitignore itself
!.gitignore
```

Git에 포함 권장:

```text
manage_xray.py
README.md
.gitignore
```

Git에서 제외 권장:

```text
users.json
generated_links.json
docker-compose.yml
qr_images/
xray-reality/
xray-ws/
xray-xhttp/
```

---

## 보안 주의

절대 공개 저장소에 올리면 안 되는 값:

```text
private_key_last_set
public_key
short_id
generated_links.json
실제 users.json
QR 이미지
실제 도메인/경로
```

운영 서버에서는 다음도 권장합니다.

```text
SSH password login 비활성화
방화벽 설정
불필요한 포트 미개방
정기 백업
```

---

## 정리

이 프로젝트는 다음을 목표로 합니다.

```text
users.json 하나를 기준으로
Reality / WS / XHTTP 서버 설정을 재생성하고
링크와 QR까지 자동 생성한다.
```

기본 흐름:

```bash
python3 manage_xray.py --init
nano users.json
python3 manage_xray.py --apply --rotate-reality
python3 manage_xray.py --link
```

한 줄 요약:

```bash
python3 manage_xray.py --apply --rotate-reality
```
