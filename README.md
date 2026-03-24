# Xray Reality + XHTTP 자동 구성 스크립트

이 프로젝트는 **Xray (Reality + XHTTP)** 서버를
Docker 기반으로 **자동 구성 / 사용자 관리 / 링크 생성**까지 한 번에 처리하는 스크립트입니다.

---

## ✨ 특징

* 🔐 Reality + XHTTP 자동 설정
* 👤 사용자(UUID) 자동 생성 및 관리
* 🔄 config.json 자동 생성 (부분 수정 ❌ → 전체 재생성)
* 📦 Docker Compose 자동 생성
* 🚀 컨테이너 자동 실행 (`docker compose up -d`)
* 🔗 VLESS 링크 자동 생성
* 🧹 개인정보 최소화 (email = 식별자 문자열)

---

## 📁 프로젝트 구조

```
.
├── manage_xray.py
├── users.json
├── docker-compose.yml
├── generated_links.json
├── qr_images/
├── xray-reality/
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

## ⚙️ 요구사항

* Docker
* Docker Compose (plugin)

설치 확인:

```
docker --version
docker compose version
```

---

## 🚀 빠른 시작

### 1️⃣ 스크립트 실행 (초기화)

```
python3 manage_xray.py --init
```

생성되는 것:

* users.json
* docker-compose.yml
* config 디렉토리 구조

---

### 2️⃣ users.json 수정

```json
{
  "server": {
    "host": "vpn1.example.com",
    "reality_port": 443,
    "xhttp_port": 444,
    "reality_sni": "www.microsoft.com",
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
  ]
}
```

---

### 3️⃣ 적용 + 키 생성 + 실행

```
python3 manage_xray.py --apply --rotate-reality
```

자동으로 수행:

* x25519 키 생성
* shortId 생성
* config 생성
* docker-compose.yml 생성
* 컨테이너 실행
* 링크 생성

---

## 🔄 이후 업데이트

### 사용자 추가 후 반영

```
python3 manage_xray.py --apply
```

---

### 키 재생성 (IP 변경 / 차단 대응)

```
python3 manage_xray.py --apply --rotate-reality
```

---

### 컨테이너 재시작 없이 설정만 반영

```
python3 manage_xray.py --apply --no-restart
```

---

## 🔗 링크 확인

### 콘솔 출력

```
python3 manage_xray.py --link
```

---

### JSON 출력

```
python3 manage_xray.py --link-json
```

---

## 🧠 주요 설계 포인트

### ✔ config는 항상 "재생성"

기존 방식:

```
부분 수정 → 설정 꼬임 발생
```

현재 방식:

```
users.json → config 완전 재생성
```

---

### ✔ email은 개인정보 아님

```
"email": "iphone-main"
```

* 실제 이메일 ❌
* 단순 식별자 ✔

---

### ✔ SNI (중요)

추천:

```
www.microsoft.com
www.cloudflare.com
www.apple.com
```

---

### ✔ multi-node 구성 추천

```
vpn1.example.com
vpn2.example.com
```

→ GFW 대응

---

## 🔐 보안 주의

* `.env`, `generated_links.json` → git ignore 권장
* privateKey / shortId 외부 노출 금지
* SSH password login 비활성화 권장

---

## 🛠 트러블슈팅

### ❌ 접속 안됨

```
nc -zv 도메인 443
```

---

### ❌ Docker 권한 오류

```
sudo usermod -aG docker $USER
```

---

### ❌ config 확인

```
cat xray-reality/config/05_inbounds.json
cat xray-xhttp/config/05_inbounds.json
```

---

## 🧹 정리

불필요 파일 제거:

```
find . -name "*.bak" -delete
```

---

## 🎯 목표

이 프로젝트는 다음을 목표로 합니다:

* 1개의 Python 파일로 전체 구성
* 완전 자동화된 Xray 서버 배포
* 최소한의 설정으로 운영 가능

---

## 📌 한 줄 요약

👉 `python manage_xray.py --apply --rotate-reality` 한 번이면 끝
