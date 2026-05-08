#!/usr/bin/env python3
import argparse
import json
import secrets
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import quote


BASE_DIR = Path("./")
USERS_FILE = BASE_DIR / "users.json"
LINKS_FILE = BASE_DIR / "generated_links.json"
COMPOSE_FILE = BASE_DIR / "docker-compose.yml"

REALITY_DIR = BASE_DIR / "xray-reality/config"
WS_DIR = BASE_DIR / "xray-ws/config"
XHTTP_DIR = BASE_DIR / "xray-xhttp/config"

REALITY_INBOUND = REALITY_DIR / "05_inbounds.json"
WS_INBOUND = WS_DIR / "05_inbounds.json"
XHTTP_INBOUND = XHTTP_DIR / "05_inbounds.json"


HELP_EPILOG = """
[기본 실행 예시]
  python3 manage_xray.py --init
    - 프로토콜 폴더/기본 config/docker-compose/users.json 샘플 생성

  python3 manage_xray.py --apply
    - users.json 내용을 기준으로 각 서비스 설정 반영
    - 링크 재생성
    - 컨테이너 재시작

  python3 manage_xray.py --apply --no-restart
    - 설정/링크만 갱신
    - 컨테이너 재시작 안 함

  python3 manage_xray.py --apply --rotate-reality
    - Reality/XHTTP privateKey, publicKey, shortId 재생성
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage_xray.py",
        description="Xray 사용자/키/링크 관리 스크립트",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--init", action="store_true", help="초기 폴더/config/docker-compose 생성")
    parser.add_argument("--apply", action="store_true", help="users.json을 반영하여 설정/링크를 갱신")
    parser.add_argument("--link", action="store_true", help="현재 users.json 기준 링크만 출력")
    parser.add_argument("--link-json", action="store_true", help="generated_links.json 파일 내용을 출력")
    parser.add_argument("--rotate-reality", action="store_true", help="Reality/XHTTP private/public key와 shortId 재생성")
    parser.add_argument("--no-restart", action="store_true", help="설정만 갱신하고 컨테이너는 재시작하지 않음")
    return parser


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def save_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def ensure_user_ids(users_cfg: dict) -> bool:
    changed = False
    users_cfg.setdefault("users", [])
    for user in users_cfg["users"]:
        if not user.get("id"):
            user["id"] = str(uuid.uuid4())
            changed = True
        if not user.get("email"):
            user["email"] = user["name"]
            changed = True
    return changed


def run_x25519() -> tuple[str, str]:
    cmd = ["docker", "run", "--rm", "ghcr.io/xtls/xray-core:26.2.6", "x25519"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)

    private_key = None
    public_key = None

    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()

        if line.startswith("Private key:"):
            private_key = line.split(":", 1)[1].strip()
        elif line.startswith("Public key:"):
            public_key = line.split(":", 1)[1].strip()
        elif line.startswith("PrivateKey:"):
            private_key = line.split(":", 1)[1].strip()
        elif line.startswith("PublicKey:"):
            public_key = line.split(":", 1)[1].strip()
        elif line.startswith("Password:"):
            # 최신 출력 형식에서 공개키 역할
            public_key = line.split(":", 1)[1].strip()

    if not private_key or not public_key:
        raise RuntimeError(
            "x25519 출력 파싱 실패:\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )

    return private_key, public_key

def make_short_id(num_bytes: int = 8) -> str:
    return secrets.token_hex(num_bytes)


def default_users_json() -> dict:
    return {
        "server": {
            "host": "vpn1.example.com",

            # Public ports exposed to clients
            "reality_port": 8443,
            "ws_port": 443,
            "xhttp_port": 8444,

            # Internal container listen ports
            "ws_listen_port": 10000,

            # TLS/Reality camouflage/default example values
            "reality_sni": "www.microsoft.com",

            # WebSocket is expected to be terminated by Caddy/HTTPS
            "ws_sni": "vpn1.example.com",
            "ws_host": "vpn1.example.com",
            "ws_path": "/ws",

            "xhttp_path": "/xhttp",
            "xhttp_mode": "auto"
        },
        "users": [
            {
                "name": "admin",
                "id": str(uuid.uuid4()),
                "email": "admin"
            },
            {
                "name": "user1",
                "id": str(uuid.uuid4()),
                "email": "user1"
            }
        ],
        "reality": {
            "public_key": "",
            "short_id": "",
            "private_key_last_set": ""
        }
    }


def build_common_config_files(config_dir: Path) -> None:
    files = {
        "00_log.json": {
            "log": {
                "loglevel": "warning",
                "access": "/dev/stdout",
                "error": "/dev/stderr"
            }
        },
        "01_dns.json": {},
        "02_policy.json": {},
        "03_routing.json": {
            "routing": {
                "domainStrategy": "AsIs",
                "rules": []
            }
        },
        "04_stats.json": {},
        "06_outbounds.json": {
            "outbounds": [
                {
                    "protocol": "freedom",
                    "settings": {
                        "domainStrategy": "UseIPv4"
                    }
                },
                {
                    "protocol": "blackhole",
                    "settings": {},
                    "tag": "blocked"
                }
            ]
        },
        "07_transport.json": {},
        "08_reverse.json": {},
        "09_api.json": {}
    }

    for filename, data in files.items():
        path = config_dir / filename
        if not path.exists():
            save_json(path, data)


def build_reality_inbound(server: dict, users: list[dict], private_key: str, short_id: str) -> dict:
    sni = server["reality_sni"]
    clients = [
        {
            "id": user["id"],
            "email": user["email"],
            "flow": "xtls-rprx-vision"
        }
        for user in users
    ]

    return {
        "inbounds": [
            {
                "listen": "0.0.0.0",
                "port": int(server["reality_port"]),
                "protocol": "vless",
                "settings": {
                    "clients": clients,
                    "decryption": "none"
                },
                "sniffing": {
                    "enabled": True,
                    "destOverride": ["http", "tls", "quic"]
                },
                "streamSettings": {
                    "network": "tcp",
                    "security": "reality",
                    "realitySettings": {
                        "show": False,
                        "dest": f"{sni}:443",
                        "xver": 0,
                        "serverNames": [sni],
                        "privateKey": private_key,
                        "shortIds": [short_id]
                    }
                }
            }
        ]
    }


def build_xhttp_inbound(server: dict, users: list[dict], private_key: str, short_id: str) -> dict:
    sni = server["reality_sni"]
    clients = [
        {
            "id": user["id"],
            "email": user["email"]
        }
        for user in users
    ]

    return {
        "inbounds": [
            {
                "listen": "0.0.0.0",
                "port": int(server["xhttp_port"]),
                "protocol": "vless",
                "settings": {
                    "clients": clients,
                    "decryption": "none"
                },
                "sniffing": {
                    "enabled": True,
                    "destOverride": ["http", "tls", "quic"]
                },
                "streamSettings": {
                    "network": "xhttp",
                    "security": "reality",
                    "realitySettings": {
                        "show": False,
                        "dest": f"{sni}:443",
                        "xver": 0,
                        "serverNames": [sni],
                        "privateKey": private_key,
                        "shortIds": [short_id]
                    },
                    "xhttpSettings": {
                        "mode": server["xhttp_mode"],
                        "path": server["xhttp_path"]
                    }
                }
            }
        ]
    }

def build_ws_inbound(server: dict, users: list[dict]) -> dict:
    clients = [
        {
            "id": user["id"],
            "level": 0,
            "email": user["email"]
        }
        for user in users
    ]

    return {
        "inbounds": [
            {
                "listen": "0.0.0.0",
                "port": int(server.get("ws_listen_port", 10000)),
                "protocol": "vless",
                "settings": {
                    "clients": clients,
                    "decryption": "none"
                },
                "streamSettings": {
                    "network": "ws",
                    "security": "none",
                    "wsSettings": {
                        "path": server["ws_path"]
                    }
                }
            }
        ]
    }


def write_protocol_configs(users_cfg: dict, private_key: str, short_id: str) -> None:
    server = users_cfg["server"]
    users = users_cfg["users"]

    build_common_config_files(REALITY_DIR)
    build_common_config_files(WS_DIR)
    build_common_config_files(XHTTP_DIR)

    save_json(REALITY_INBOUND, build_reality_inbound(server, users, private_key, short_id))
    save_json(WS_INBOUND, build_ws_inbound(server, users))
    save_json(XHTTP_INBOUND, build_xhttp_inbound(server, users, private_key, short_id))


def write_compose_file(users_cfg: dict) -> None:
    server = users_cfg["server"]
    ws_listen_port = int(server.get("ws_listen_port", 10000))

    compose = f"""
services:
  xray-reality:
    image: ghcr.io/xtls/xray-core:26.2.6
    container_name: xray-reality
    restart: always
    volumes:
      - ./xray-reality/config:/usr/local/etc/xray:ro
    ports:
      - "{server['reality_port']}:{server['reality_port']}"

  xray-ws:
    image: ghcr.io/xtls/xray-core:26.2.6
    container_name: xray-ws
    restart: always
    volumes:
      - ./xray-ws/config:/usr/local/etc/xray:ro
    expose:
      - "{ws_listen_port}"
    networks:
      - proxy

  xray-xhttp:
    image: ghcr.io/xtls/xray-core:26.2.6
    container_name: xray-xhttp
    restart: always
    volumes:
      - ./xray-xhttp/config:/usr/local/etc/xray:ro
    ports:
      - "{server['xhttp_port']}:{server['xhttp_port']}"

networks:
  proxy:
    external: true
"""
    save_text(COMPOSE_FILE, compose)


def build_links(users_cfg: dict, public_key: str, short_id: str) -> dict:
    server = users_cfg["server"]
    result = {}

    for user in users_cfg["users"]:
        name = user["name"]
        uid = user["id"]

        reality_link = (
            f"vless://{uid}@{server['host']}:{server['reality_port']}"
            f"?encryption=none"
            f"&flow=xtls-rprx-vision"
            f"&security=reality"
            f"&sni={quote(server['reality_sni'])}"
            f"&fp=chrome"
            f"&pbk={quote(public_key)}"
            f"&sid={quote(short_id)}"
            f"&type=tcp"
            f"#Reality://{name}@{server['host']}"
        )

        xhttp_link = (
            f"vless://{uid}@{server['host']}:{server['xhttp_port']}"
            f"?encryption=none"
            f"&security=reality"
            f"&sni={quote(server['reality_sni'])}"
            f"&fp=chrome"
            f"&pbk={quote(public_key)}"
            f"&sid={quote(short_id)}"
            f"&type=xhttp"
            f"&path={quote(server['xhttp_path'])}"
            f"&mode={quote(server['xhttp_mode'])}"
            f"#Xhttp://{name}@{server['host']}"
        )

        ws_link = (
            f"vless://{uid}@{server['host']}:{server['ws_port']}"
            f"?encryption=none"
            f"&security=tls"
            f"&sni={quote(server['ws_sni'])}"
            f"&type=ws"
            f"&host={quote(server['ws_host'])}"
            f"&path={quote(server['ws_path'])}"
            f"#WS://{name}@{server['host']}"
        )

        result[user["name"]] = {
            "email": user["email"],
            "id": uid,
            "reality": reality_link,
            "xhttp": xhttp_link,
            "ws": ws_link
        }

    return result


def restart_services() -> None:
    subprocess.run(
        ["docker", "restart", "xray-reality", "xray-ws", "xray-xhttp"],
        check=True
    )

def print_links(links: dict) -> None:
    print("\n========== GENERATED LINKS ==========\n")
    for name, data in links.items():
        print(f"[USER] {name}")
        print(f"email: {data['email']}")
        print(f"id:    {data['id']}\n")
        print("[Reality]")
        print(data["reality"])
        save_qr_image(data["reality"], BASE_DIR / "qr_images", name, "Reality")
        print()
        print("[XHTTP]")
        print(data["xhttp"])
        save_qr_image(data["xhttp"], BASE_DIR / "qr_images", name, "xhttp")
        print()
        print("[WS]")
        print(data["ws"])
        save_qr_image(data["ws"], BASE_DIR / "qr_images", name, "WS")
        print()
        print("-" * 72)
    print("\n========== END ==========\n")


def print_links_json_file(pretty: bool = True) -> None:
    if not LINKS_FILE.exists():
        raise RuntimeError(f"{LINKS_FILE} 파일이 없습니다. 먼저 --apply를 실행하세요.")

    data = load_json(LINKS_FILE)
    print(json.dumps(data, ensure_ascii=False, indent=2 if pretty else None))

def download_qr_image(qr_base_url: str, data: str, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    response = requests.get(
        qr_base_url,
        params={"data": data},
        timeout=30,
    )
    response.raise_for_status()
    output_path.write_bytes(response.content)

def save_qr_image(link: str, out_dir: Path, name: str, label: str) -> None:
    try:
        out_dir.mkdir(parents=True, exist_ok=True)

        payload = json.dumps({
            "type": "text",
            "text": link,
            "format": "jpg",
            "scale": 16,
            "border": 2,
            "error_correction": "H",
            "jpg_quality": 95,
        }).encode("utf-8")

        proc = subprocess.run(
            [
                "curl", "-s",
                "https://qr.anzam.kr/render",
                "-H", "Content-Type: application/json",
                "-d", "@-",
            ],
            input=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )

        img_bytes = proc.stdout

        # 에러 응답 체크
        if img_bytes.startswith(b"{") or img_bytes.startswith(b"<"):
            print(f"(QR 저장 실패: {name}-{label})")
            print(img_bytes.decode("utf-8", errors="replace"))
            return
        
        user_dir = out_dir / name
        user_dir.mkdir(exist_ok=True)
        file_path = user_dir / f"{name}-{label}.jpg"
        file_path.write_bytes(img_bytes)

        print(f"[QR 저장] {file_path}")

    except Exception as e:
        print(f"(QR 저장 실패: {name}-{label}) → {e}")

def init_layout() -> None:
    REALITY_DIR.mkdir(parents=True, exist_ok=True)
    XHTTP_DIR.mkdir(parents=True, exist_ok=True)
    WS_DIR.mkdir(parents=True, exist_ok=True)

    if not USERS_FILE.exists():
        save_json(USERS_FILE, default_users_json())

    users_cfg = load_json(USERS_FILE)
    ensure_user_ids(users_cfg)
    save_json(USERS_FILE, users_cfg)

    build_common_config_files(REALITY_DIR)
    build_common_config_files(XHTTP_DIR)
    build_common_config_files(WS_DIR)

    if not REALITY_INBOUND.exists():
        save_json(REALITY_INBOUND, {"inbounds": []})
    if not XHTTP_INBOUND.exists():
        save_json(XHTTP_INBOUND, {"inbounds": []})
    if not WS_INBOUND.exists():
        save_json(WS_INBOUND, {"inbounds": []})

    write_compose_file(users_cfg)


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if not args.init and not args.apply and not args.link and not args.link_json:
        parser.print_help()
        return 0

    if args.init:
        init_layout()
        print("초기 폴더/config/docker-compose/users.json 생성 완료")
        return 0

    if not USERS_FILE.exists():
        raise RuntimeError("users.json이 없습니다. 먼저 --init을 실행하세요.")

    users_cfg = load_json(USERS_FILE)
    changed = ensure_user_ids(users_cfg)

    reality_meta = users_cfg.setdefault("reality", {})
    current_private_key = reality_meta.get("private_key_last_set", "")
    current_public_key = reality_meta.get("public_key", "")
    current_short_id = reality_meta.get("short_id", "")

    if args.link and not args.apply:
        if not current_public_key or not current_short_id:
            raise RuntimeError("reality.public_key 또는 reality.short_id가 없습니다. 먼저 --apply를 실행하세요.")
        links = build_links(users_cfg, current_public_key, current_short_id)
        print_links(links)
        return 0

    if args.link_json and not args.apply:
        print_links_json_file(pretty=True)
        return 0

    if args.rotate_reality or not current_private_key or not current_public_key or not current_short_id:
        private_key, public_key = run_x25519()
        short_id = make_short_id()
    else:
        private_key = current_private_key
        public_key = current_public_key
        short_id = current_short_id

    reality_meta["public_key"] = public_key
    reality_meta["short_id"] = short_id
    reality_meta["private_key_last_set"] = private_key

    write_protocol_configs(users_cfg, private_key, short_id)
    write_compose_file(users_cfg)

    links = build_links(users_cfg, public_key, short_id)
    save_json(LINKS_FILE, links)
    save_json(USERS_FILE, users_cfg)

    if not args.no_restart:
        restart_services()

    print("완료:")
    print(f"- users.json 갱신: {USERS_FILE}")
    print(f"- generated_links.json 갱신: {LINKS_FILE}")
    print(f"- docker-compose.yml 갱신: {COMPOSE_FILE}")
    print(f"- Reality/XHTTP shortId: {short_id}")
    print(f"- Reality/XHTTP publicKey: {public_key}")
    print("- 05_inbounds.json은 users.json 기준으로 통째로 재생성했습니다.")
    if args.no_restart:
        print("- 컨테이너 재시작은 하지 않았습니다.")
    else:
        print("- xray-reality / xray-ws / xray-xhttp 재시작 완료")

    print_links(links)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())