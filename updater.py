import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, Optional, Tuple

from version import APP_VERSION, GITHUB_REPO


def _parse_version(ver: str) -> Tuple[int, ...]:
    cleaned = re.sub(r"[^0-9.]", "", str(ver or "").strip())
    parts = [int(p) for p in cleaned.split(".") if p.isdigit()]
    return tuple(parts) if parts else (0,)


def is_newer_version(remote_tag: str, current_version: str = APP_VERSION) -> bool:
    return _parse_version(remote_tag) > _parse_version(current_version)


def _http_get_json(url: str, timeout: int = 12) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"AlRaabiMill-Updater/{APP_VERSION}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("استجابة غير متوقعة من GitHub API.")
        return data


def _extract_expected_sha256(release: Dict[str, Any], asset_name: str) -> Optional[str]:
    body = str(release.get("body") or "")
    # البحث عن بصمة 64 حرفاً hex مرتبطة باسم الملف أو في سطر SHA256
    pattern = rf"(?:{re.escape(asset_name)}|sha256)[^\n\r]*?([a-fA-F0-9]{{64}})"
    m = re.search(pattern, body, flags=re.IGNORECASE)
    if m:
        return m.group(1).lower()

    # البحث عن مرفق بصمة مرافق مثل app.zip.sha256
    for asset in release.get("assets") or []:
        aname = str(asset.get("name") or "")
        if aname in (f"{asset_name}.sha256", f"{asset_name}.sha256sum"):
            dl_url = str(asset.get("browser_download_url") or "")
            if dl_url:
                try:
                    req = urllib.request.Request(dl_url, headers={"User-Agent": f"AlRaabiMill-Updater/{APP_VERSION}"})
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        txt = resp.read().decode("utf-8", errors="ignore")
                        hm = re.search(r"\b([a-fA-F0-9]{64})\b", txt)
                        if hm:
                            return hm.group(1).lower()
                except Exception:
                    pass
    return None


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


class GitHubUpdater:
    """فاحص ومحمّل تحديثات التطبيق من GitHub Releases."""

    def __init__(self, repo: str = GITHUB_REPO, current_version: str = APP_VERSION) -> None:
        self.repo = (repo or "").strip()
        self.current_version = (current_version or "0.0.0").strip()

    def check_for_update(self) -> Dict[str, Any]:
        if not self.repo or "owner/" in self.repo.lower():
            raise ValueError("يرجى ضبط GITHUB_REPO في ملف version.py بصيغة المستخدم/المستودع.")

        url = f"https://api.github.com/repos/{self.repo}/releases/latest"
        try:
            release = _http_get_json(url)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"تعذر الوصول إلى GitHub Releases (HTTP {exc.code}).") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"تعذر الاتصال بالإنترنت لفحص التحديثات: {exc.reason}") from exc

        tag_name = str(release.get("tag_name") or "").strip()
        assets = release.get("assets") or []
        chosen_asset: Optional[Dict[str, Any]] = None
        for a in assets:
            name = str(a.get("name") or "").lower()
            if name.endswith((".zip", ".exe", ".msi")):
                chosen_asset = a
                break

        return {
            "current_version": self.current_version,
            "latest_version": tag_name,
            "has_update": is_newer_version(tag_name, self.current_version),
            "name": str(release.get("name") or tag_name),
            "notes": str(release.get("body") or ""),
            "html_url": str(release.get("html_url") or ""),
            "asset_name": str((chosen_asset or {}).get("name") or ""),
            "download_url": str((chosen_asset or {}).get("browser_download_url") or ""),
            "release": release,
        }

    def download_update(
        self,
        check_result: Dict[str, Any],
        dest_dir: Optional[str] = None,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> str:
        url = str(check_result.get("download_url") or "").strip()
        asset_name = str(check_result.get("asset_name") or "update_package.zip").strip()
        if not url:
            raise ValueError("لا يوجد ملف مرفق قابل للتحميل في هذا الإصدار.")

        target_dir = dest_dir or tempfile.mkdtemp(prefix="alraabi_update_")
        os.makedirs(target_dir, exist_ok=True)
        out_path = os.path.join(target_dir, asset_name)

        req = urllib.request.Request(url, headers={"User-Agent": f"AlRaabiMill-Updater/{self.current_version}"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(out_path, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if progress_cb:
                    progress_cb(downloaded, total)

        expected_hash = _extract_expected_sha256(check_result.get("release") or {}, asset_name)
        if expected_hash:
            actual_hash = compute_sha256(out_path)
            if actual_hash != expected_hash:
                try:
                    os.remove(out_path)
                except Exception:
                    pass
                raise ValueError("فشل التحقق من بصمة SHA-256 لملف التحديث؛ تم إلغاء التثبيت.")

        return out_path

    @staticmethod
    def launch_windows_zip_updater(zip_path: str, install_dir: str, exe_name: str = "main.py") -> str:
        """ينشئ سكربت .bat لفك ضغط التحديث بعد إغلاق التطبيق ثم إعادة تشغيله."""
        work_dir = os.path.dirname(os.path.abspath(zip_path))
        extract_dir = os.path.join(work_dir, "extracted")
        bat_path = os.path.join(work_dir, "apply_update.bat")
        pid = os.getpid()

        runner_cmd = (
            f'python "{os.path.join(install_dir, exe_name)}"'
            if exe_name.endswith(".py")
            else f'"{os.path.join(install_dir, exe_name)}"'
        )

        script = f"""@echo off
chcp 65001 >nul
taskkill /PID {pid} /F >nul 2>&1
timeout /t 2 /nobreak >nul
powershell -NoProfile -Command "Expand-Archive -Path '{zip_path}' -DestinationPath '{extract_dir}' -Force"
xcopy /E /Y /I "{extract_dir}\\*" "{install_dir}\\" >nul
start "" {runner_cmd}
exit
"""
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(script)

        subprocess.Popen(["cmd", "/c", bat_path], creationflags=subprocess.CREATE_NEW_CONSOLE)
        sys.exit(0)
