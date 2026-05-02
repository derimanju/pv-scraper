# src/gui/account_manager.py
import os
import yaml


def load_accounts() -> list[dict]:
    """accounts.yaml에서 계정 목록 반환. 비밀번호 미포함."""
    with open("config/accounts.yaml") as f:
        data = yaml.safe_load(f) or {}
    return [
        {"id": a["id"], "username": a["username"]}
        for a in (data.get("accounts") or [])
    ]


def add_account(account_id: str, username: str, password: str) -> None:
    """accounts.yaml에 계정 추가, .env에 비밀번호 저장."""
    with open("config/accounts.yaml") as f:
        data = yaml.safe_load(f) or {"accounts": []}

    accounts = data.get("accounts") or []
    for a in accounts:
        if a["id"] == account_id:
            raise ValueError(f"Account '{account_id}' already exists")

    accounts.append({"id": account_id, "username": username})
    data["accounts"] = accounts
    with open("config/accounts.yaml", "w") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    _write_env_key(f"{account_id.upper()}_PASSWORD", password)


def delete_account(account_id: str) -> None:
    """accounts.yaml과 .env에서 계정 제거."""
    with open("config/accounts.yaml") as f:
        data = yaml.safe_load(f) or {"accounts": []}

    existing = data.get("accounts") or []
    data["accounts"] = [a for a in existing if a["id"] != account_id]
    with open("config/accounts.yaml", "w") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    _write_env_key(f"{account_id.upper()}_PASSWORD", None)


def _write_env_key(key: str, value: str | None) -> None:
    """key=value 를 .env에 추가/수정/삭제. value=None이면 삭제."""
    env_path = ".env"
    lines: list[str] = []
    if os.path.exists(env_path):
        with open(env_path) as f:
            lines = f.readlines()

    prefix = f"{key}="
    new_lines = [line for line in lines if not line.startswith(prefix)]
    if value is not None:
        new_lines.append(f"{key}={value}\n")

    if new_lines or os.path.exists(env_path):
        with open(env_path, "w") as f:
            f.writelines(new_lines)
