import logging
import os
import re
import signal
import subprocess
import time

logger = logging.getLogger(__name__)


def _pids_from_lsof(port: int) -> list[int]:
    result = subprocess.run(
        ["lsof", "-ti", f":{port}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return []
    return [int(pid) for pid in result.stdout.strip().split() if pid.isdigit()]


def _pids_from_fuser(port: int) -> list[int]:
    result = subprocess.run(
        ["fuser", f"{port}/tcp"],
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout + result.stderr).strip()
    if not output:
        return []
    return [int(match) for match in re.findall(r"\b(\d+)\b", output) if int(match) != port]


def _pids_from_ss(port: int) -> list[int]:
    result = subprocess.run(
        ["ss", "-lptn", f"sport = :{port}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return []
    return [int(match) for match in re.findall(r"pid=(\d+)", result.stdout)]


def find_pids_on_port(port: int) -> list[int]:
    for finder in (_pids_from_lsof, _pids_from_fuser, _pids_from_ss):
        try:
            pids = finder(port)
            if pids:
                return sorted(set(pids))
        except FileNotFoundError:
            continue
    return []


def kill_process_on_port(port: int) -> None:
    current_pid = os.getpid()
    pids = [pid for pid in find_pids_on_port(port) if pid != current_pid]
    if not pids:
        return

    logger.info("Stopping stale process(es) on port %d: %s", port, ", ".join(map(str, pids)))
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError:
            logger.warning("No permission to stop process %d on port %d", pid, port)

    time.sleep(0.3)

    for pid in find_pids_on_port(port):
        if pid == current_pid:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
            logger.info("Force-killed process %d on port %d", pid, port)
        except ProcessLookupError:
            pass
        except PermissionError:
            logger.warning("No permission to force-kill process %d on port %d", pid, port)
