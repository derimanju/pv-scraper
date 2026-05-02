import os
import pytest
import yaml


@pytest.fixture
def tmp_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("ACC1_PASSWORD=pass1\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def tmp_accounts(tmp_path, monkeypatch):
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    accounts_file = cfg_dir / "accounts.yaml"
    accounts_file.write_text(
        "accounts:\n  - id: acc1\n    username: user1\n"
    )
    env_file = tmp_path / ".env"
    env_file.write_text("ACC1_PASSWORD=pass1\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_load_accounts(tmp_accounts):
    from src.gui.account_manager import load_accounts
    accounts = load_accounts()
    assert len(accounts) == 1
    assert accounts[0]["id"] == "acc1"
    assert accounts[0]["username"] == "user1"
    assert "password" not in accounts[0]


def test_add_account(tmp_accounts):
    from src.gui.account_manager import add_account, load_accounts
    add_account("acc2", "user2", "secret")
    accounts = load_accounts()
    assert len(accounts) == 2
    assert accounts[1]["id"] == "acc2"
    # password in .env
    env = (tmp_accounts / ".env").read_text()
    assert "ACC2_PASSWORD=secret" in env


def test_add_duplicate_raises(tmp_accounts):
    from src.gui.account_manager import add_account
    with pytest.raises(ValueError, match="already exists"):
        add_account("acc1", "user1", "pass")


def test_delete_account(tmp_accounts):
    from src.gui.account_manager import delete_account, load_accounts
    delete_account("acc1")
    accounts = load_accounts()
    assert len(accounts) == 0
    env = (tmp_accounts / ".env").read_text()
    assert "ACC1_PASSWORD" not in env
