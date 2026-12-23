"""TRAE 规则与 durable memory 的双向同步契约。

公开仓库只保存可版本化的 ``trae/user_rules``；个人 durable memory 留在本机
忽略目录。若本机存在 ``trae/memory/``（或显式开启 ``TRAE_SYNC_LOCAL_MEMORY``），
同步器会继续处理用户画像和项目记忆。同步不碰 topics/session 历史；两侧都改过时
停止覆盖，交由人工合并或显式选择一侧。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional
import hashlib
import json
import os
import shutil
import subprocess
import tempfile


@dataclass(frozen=True)
class SyncEntry:
    """一组仓库副本与 TRAE 工作副本的映射。"""

    name: str
    repo_path: Path
    external_path: Path
    cloud_path: Optional[str] = None


@dataclass(frozen=True)
class SyncResult:
    name: str
    action: str
    detail: str = ""
    repo_path: str = ""
    external_path: str = ""


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def project_memory_key(root: Path) -> str:
    """按 TRAE 的规则生成项目记忆目录键：路径 slug + 路径 SHA-256 前 20 位。"""
    resolved = str(root.resolve())
    digest = hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:20]
    return "-" + resolved.strip("/").replace("/", "-") + "--p2-" + digest


def default_entries(root: Path, trae_home: Path, cloud: bool = True) -> List[SyncEntry]:
    key = project_memory_key(root)
    entries = [
        SyncEntry(
            "user_rules",
            root / "trae/user_rules/ai-development-defaults.md",
            trae_home / "user_rules/ai-development-defaults.md",
        ),
    ]
    memory_dir = root / "trae/memory"
    include_memory = os.environ.get("TRAE_SYNC_LOCAL_MEMORY") == "1" or any(
        (memory_dir / name).exists() for name in ("user_profile.md", "project_memory.md")
    )
    if include_memory:
        entries.extend([
            SyncEntry(
                "user_profile",
                memory_dir / "user_profile.md",
                trae_home / "memory/user_profile.md",
                "context://memory/user_profile.md" if cloud else None,
            ),
            SyncEntry(
                "project_memory",
                memory_dir / "project_memory.md",
                trae_home / "memory/projects" / key / "project_memory.md",
                f"context://memory/projects/{key}/project_memory.md" if cloud else None,
            ),
        ])
    return entries


def ctx_cli_available() -> bool:
    return shutil.which("ctx-cli") is not None


def _read_cloud(cloud_path: str) -> Optional[bytes]:
    try:
        result = subprocess.run(
            ["ctx-cli", "cat", cloud_path],
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None


def _write_cloud(cloud_path: str, data: bytes) -> bool:
    handle = tempfile.NamedTemporaryFile(delete=False)
    try:
        handle.write(data)
        handle.close()
        result = subprocess.run(
            ["ctx-cli", "write", cloud_path, "--file", handle.name],
            capture_output=True,
            check=False,
        )
        # 云端是跨会话的实际来源，写后立即回读，避免只在本机镜像“成功”。
        return result.returncode == 0 and _read_cloud(cloud_path) == data
    finally:
        try:
            os.unlink(handle.name)
        except OSError:
            pass


def _read_file(path: Path) -> Optional[bytes]:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _write_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _read_external(entry: SyncEntry, cloud: bool) -> Optional[bytes]:
    # 云端优先；读取失败或未启用时退回本机镜像。
    if cloud and entry.cloud_path:
        data = _read_cloud(entry.cloud_path)
        if data is not None:
            return data
    return _read_file(entry.external_path)


def _write_external(entry: SyncEntry, data: bytes, cloud: bool) -> None:
    if cloud and entry.cloud_path:
        if not _write_cloud(entry.cloud_path, data):
            raise OSError(f"云端记忆写入失败: {entry.cloud_path}")
    _write_file(entry.external_path, data)


def _result(entry: SyncEntry, action: str, detail: str) -> SyncResult:
    return SyncResult(
        name=entry.name,
        action=action,
        detail=detail,
        repo_path=str(entry.repo_path),
        external_path=entry.cloud_path or str(entry.external_path),
    )


def load_state(path: Path) -> Dict[str, Dict[str, str]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    state: Dict[str, Dict[str, str]] = {}
    for name, value in raw.items():
        if (
            isinstance(name, str)
            and isinstance(value, dict)
            and isinstance(value.get("repo_hash"), str)
            and isinstance(value.get("external_hash"), str)
        ):
            state[name] = {
                "repo_hash": value["repo_hash"],
                "external_hash": value["external_hash"],
            }
    return state


def save_state(path: Path, state: Dict[str, Dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def sync_entries(
    entries: Iterable[SyncEntry],
    state_path: Path,
    cloud: bool = True,
    prefer: Optional[str] = None,
) -> List[SyncResult]:
    """执行双向同步：单侧变化自动复制，双侧变化停止并报告冲突。"""
    if prefer not in (None, "repo", "trae"):
        raise ValueError("prefer 必须是 repo、trae 或 None")
    state = load_state(state_path)
    results: List[SyncResult] = []

    for entry in entries:
        repo_data = _read_file(entry.repo_path)
        external_data = _read_external(entry, cloud)

        if repo_data is None and external_data is None:
            results.append(_result(entry, "skipped", "仓库和 TRAE 两侧都不存在"))
            continue
        if repo_data is None:
            _write_file(entry.repo_path, external_data)
            digest = _hash(external_data)
            state[entry.name] = {"repo_hash": digest, "external_hash": digest}
            results.append(_result(entry, "pulled", "TRAE → 仓库"))
            continue
        if external_data is None:
            _write_external(entry, repo_data, cloud)
            digest = _hash(repo_data)
            state[entry.name] = {"repo_hash": digest, "external_hash": digest}
            results.append(_result(entry, "pushed", "仓库 → TRAE"))
            continue

        repo_hash = _hash(repo_data)
        external_hash = _hash(external_data)
        record = state.get(entry.name)

        if record is None:
            # 首次同步没有基线；内容相同直接建基线，否则必须显式选边。
            if repo_hash == external_hash:
                state[entry.name] = {"repo_hash": repo_hash, "external_hash": external_hash}
                results.append(_result(entry, "unchanged", "内容一致，已建立同步基线"))
            elif prefer == "repo":
                _write_external(entry, repo_data, cloud)
                state[entry.name] = {"repo_hash": repo_hash, "external_hash": repo_hash}
                results.append(_result(entry, "pushed", "无同步基线，按 --prefer repo 覆盖 TRAE"))
            elif prefer == "trae":
                _write_file(entry.repo_path, external_data)
                state[entry.name] = {"repo_hash": external_hash, "external_hash": external_hash}
                results.append(_result(entry, "pulled", "无同步基线，按 --prefer trae 覆盖仓库"))
            else:
                results.append(_result(entry, "conflict", "无同步基线且两侧不同，需手动合并或指定 --prefer"))
            continue

        repo_changed = repo_hash != record["repo_hash"]
        external_changed = external_hash != record["external_hash"]

        if repo_changed and external_changed:
            if repo_hash == external_hash:
                state[entry.name] = {"repo_hash": repo_hash, "external_hash": external_hash}
                results.append(_result(entry, "unchanged", "两侧已收敛到相同内容"))
            elif prefer == "repo":
                _write_external(entry, repo_data, cloud)
                state[entry.name] = {"repo_hash": repo_hash, "external_hash": repo_hash}
                results.append(_result(entry, "pushed", "两侧都改过，按 --prefer repo 覆盖 TRAE"))
            elif prefer == "trae":
                _write_file(entry.repo_path, external_data)
                state[entry.name] = {"repo_hash": external_hash, "external_hash": external_hash}
                results.append(_result(entry, "pulled", "两侧都改过，按 --prefer trae 覆盖仓库"))
            else:
                results.append(_result(entry, "conflict", "两侧都改过且内容不同，需手动合并或指定 --prefer"))
        elif repo_changed:
            _write_external(entry, repo_data, cloud)
            state[entry.name] = {"repo_hash": repo_hash, "external_hash": repo_hash}
            results.append(_result(entry, "pushed", "仓库 → TRAE"))
        elif external_changed:
            _write_file(entry.repo_path, external_data)
            state[entry.name] = {"repo_hash": external_hash, "external_hash": external_hash}
            results.append(_result(entry, "pulled", "TRAE → 仓库"))
        else:
            results.append(_result(entry, "unchanged", "无变化"))

    save_state(state_path, state)
    return results


def check_entries(entries: Iterable[SyncEntry], cloud: bool = True) -> List[SyncResult]:
    """只比较当前内容，不依赖历史状态；用于 make check 提前发现漂移。"""
    results: List[SyncResult] = []
    for entry in entries:
        repo_data = _read_file(entry.repo_path)
        external_data = _read_external(entry, cloud)
        if repo_data is None and external_data is None:
            results.append(_result(entry, "skipped", "两侧都不存在"))
        elif repo_data is None:
            results.append(_result(entry, "drift", "仓库缺少副本"))
        elif external_data is None:
            results.append(_result(entry, "drift", "TRAE 缺少对应文件"))
        elif _hash(repo_data) == _hash(external_data):
            results.append(_result(entry, "ok", "一致"))
        else:
            results.append(_result(entry, "drift", "内容不一致"))
    return results
