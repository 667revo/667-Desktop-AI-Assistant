"""Sistem Kontrol modülü.

Bilgisayar üzerinde işlem yapma yetenekleri:
- Uygulama açma/kapatma
- Dosya/klasör işlemleri (oluştur, sil, taşı, listele, oku)
- Sistem komutu çalıştırma (güvenlik ayarlarına tabi)
- Pencere kontrolü (küçült/büyüt/kapat)
- Web sitesi açma

Güvenlik:
- allow_system_commands / allow_file_operations bayraklarına uyar.
- command_whitelist_only=True ise yalnızca allowed_commands çalıştırılır.
- Yıkıcı işlemler (silme) için confirm callback istenebilir.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Dict, List, Optional

from .logger import get_logger

log = get_logger("control")

IS_WINDOWS = platform.system() == "Windows"


class SystemController:
    """Sistem üzerinde güvenli işlem yürütücüsü."""

    def __init__(self, security: Optional[Dict] = None):
        sec = security or {}
        self.allow_system_commands: bool = sec.get("allow_system_commands", True)
        self.allow_file_operations: bool = sec.get("allow_file_operations", True)
        self.confirm_destructive: bool = sec.get("confirm_destructive_actions", True)
        self.whitelist_only: bool = sec.get("command_whitelist_only", False)
        self.allowed_commands: List[str] = [
            c.lower() for c in sec.get("allowed_commands", [])
        ]

    # ------------------------------------------------------------------ #
    # Uygulama açma / kapatma
    # ------------------------------------------------------------------ #
    def open_application(self, app: str) -> str:
        """Uygulama açar. Windows'ta 'start', diğerinde doğrudan çalıştırır."""
        if not self.allow_system_commands:
            return "Sistem komutları devre dışı efendim."
        app_clean = app.strip()
        if self.whitelist_only and not self._is_allowed(app_clean):
            return f"'{app_clean}' izin listesinde değil efendim."
        try:
            if IS_WINDOWS:
                # shell=True ile 'start' kullanmak .exe ve UWP uygulamalarını açar
                subprocess.Popen(f'start "" "{app_clean}"', shell=True)
            else:
                subprocess.Popen([app_clean])
            log.info("Uygulama açıldı: %s", app_clean)
            return f"{app_clean} açılıyor efendim."
        except Exception as exc:
            log.error("Uygulama açılamadı: %s", exc)
            return f"{app_clean} açılamadı: {exc}"

    def close_application(self, process_name: str) -> str:
        """Verilen süreç adına sahip uygulamayı kapatır."""
        if not self.allow_system_commands:
            return "Sistem komutları devre dışı efendim."
        name = process_name.strip()
        if not name.lower().endswith(".exe") and IS_WINDOWS:
            name += ".exe"
        try:
            if IS_WINDOWS:
                subprocess.run(
                    ["taskkill", "/F", "/IM", name],
                    capture_output=True, text=True, check=False,
                )
            else:
                subprocess.run(["pkill", "-f", process_name], check=False)
            log.info("Uygulama kapatıldı: %s", name)
            return f"{process_name} kapatıldı efendim."
        except Exception as exc:
            log.error("Uygulama kapatılamadı: %s", exc)
            return f"{process_name} kapatılamadı: {exc}"

    # ------------------------------------------------------------------ #
    # Sistem komutu
    # ------------------------------------------------------------------ #
    def run_command(self, command: str, timeout: int = 30) -> str:
        """Kabuk komutu çalıştırır ve çıktısını döndürür."""
        if not self.allow_system_commands:
            return "Sistem komutları devre dışı efendim."
        base_cmd = command.strip().split()[0].lower() if command.strip() else ""
        if self.whitelist_only and not self._is_allowed(base_cmd):
            return f"'{base_cmd}' komutu izin listesinde değil efendim."
        try:
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=timeout
            )
            out = (result.stdout or "") + (result.stderr or "")
            log.info("Komut çalıştırıldı: %s", command)
            return out.strip()[:4000] or "(çıktı yok)"
        except subprocess.TimeoutExpired:
            return "Komut zaman aşımına uğradı efendim."
        except Exception as exc:
            log.error("Komut çalıştırılamadı: %s", exc)
            return f"Komut hatası: {exc}"

    # ------------------------------------------------------------------ #
    # Dosya / klasör işlemleri
    # ------------------------------------------------------------------ #
    def list_directory(self, path: str = ".") -> str:
        if not self.allow_file_operations:
            return "Dosya işlemleri devre dışı efendim."
        try:
            p = Path(os.path.expanduser(path))
            if not p.exists():
                return f"Yol bulunamadı: {path}"
            items = []
            for entry in sorted(p.iterdir()):
                tag = "[KLASÖR]" if entry.is_dir() else "[DOSYA] "
                items.append(f"{tag} {entry.name}")
            return "\n".join(items[:200]) or "(boş klasör)"
        except Exception as exc:
            return f"Listeleme hatası: {exc}"

    def read_file(self, path: str, max_chars: int = 4000) -> str:
        if not self.allow_file_operations:
            return "Dosya işlemleri devre dışı efendim."
        try:
            p = Path(os.path.expanduser(path))
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                return fh.read(max_chars)
        except Exception as exc:
            return f"Dosya okunamadı: {exc}"

    def write_file(self, path: str, content: str, append: bool = False) -> str:
        if not self.allow_file_operations:
            return "Dosya işlemleri devre dışı efendim."
        try:
            p = Path(os.path.expanduser(path))
            p.parent.mkdir(parents=True, exist_ok=True)
            mode = "a" if append else "w"
            with open(p, mode, encoding="utf-8") as fh:
                fh.write(content)
            log.info("Dosya yazıldı: %s", p)
            return f"Dosya kaydedildi: {p}"
        except Exception as exc:
            return f"Dosya yazılamadı: {exc}"

    def create_folder(self, path: str) -> str:
        if not self.allow_file_operations:
            return "Dosya işlemleri devre dışı efendim."
        try:
            p = Path(os.path.expanduser(path))
            p.mkdir(parents=True, exist_ok=True)
            return f"Klasör oluşturuldu: {p}"
        except Exception as exc:
            return f"Klasör oluşturulamadı: {exc}"

    def delete_path(self, path: str, confirmed: bool = False) -> str:
        """Dosya/klasör siler. Yıkıcı işlem -> onay gerektirebilir."""
        if not self.allow_file_operations:
            return "Dosya işlemleri devre dışı efendim."
        if self.confirm_destructive and not confirmed:
            return (
                f"DİKKAT: '{path}' silinecek. Onaylamak için işlemi "
                "confirmed=True ile tekrar isteyin efendim."
            )
        try:
            p = Path(os.path.expanduser(path))
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()
            else:
                return f"Yol bulunamadı: {path}"
            log.info("Silindi: %s", p)
            return f"Silindi: {p}"
        except Exception as exc:
            return f"Silinemedi: {exc}"

    def move_path(self, src: str, dst: str) -> str:
        if not self.allow_file_operations:
            return "Dosya işlemleri devre dışı efendim."
        try:
            s = Path(os.path.expanduser(src))
            d = Path(os.path.expanduser(dst))
            shutil.move(str(s), str(d))
            return f"Taşındı: {s} -> {d}"
        except Exception as exc:
            return f"Taşınamadı: {exc}"

    # ------------------------------------------------------------------ #
    # Web ve sistem güç işlemleri
    # ------------------------------------------------------------------ #
    def open_url(self, url: str) -> str:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        try:
            webbrowser.open(url)
            return f"Tarayıcıda açılıyor: {url}"
        except Exception as exc:
            return f"URL açılamadı: {exc}"

    def system_power(self, action: str, confirmed: bool = False) -> str:
        """action: shutdown | restart | lock | sleep"""
        if not self.allow_system_commands:
            return "Sistem komutları devre dışı efendim."
        action = action.lower()
        if action in ("shutdown", "restart") and self.confirm_destructive and not confirmed:
            return f"DİKKAT: '{action}' onay gerektirir efendim."
        try:
            if IS_WINDOWS:
                cmds = {
                    "shutdown": "shutdown /s /t 5",
                    "restart": "shutdown /r /t 5",
                    "lock": "rundll32.exe user32.dll,LockWorkStation",
                    "sleep": "rundll32.exe powrprof.dll,SetSuspendState 0,1,0",
                }
            else:
                cmds = {
                    "shutdown": "shutdown -h now",
                    "restart": "shutdown -r now",
                    "lock": "loginctl lock-session",
                    "sleep": "systemctl suspend",
                }
            cmd = cmds.get(action)
            if not cmd:
                return f"Bilinmeyen güç işlemi: {action}"
            subprocess.Popen(cmd, shell=True)
            return f"İşlem başlatıldı: {action}"
        except Exception as exc:
            return f"Güç işlemi başarısız: {exc}"

    # ------------------------------------------------------------------ #
    def _is_allowed(self, name: str) -> bool:
        base = Path(name).stem.lower()
        return base in self.allowed_commands or name.lower() in self.allowed_commands
