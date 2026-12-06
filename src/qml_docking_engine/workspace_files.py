"""Bounded, read-only text-file access for the editor content surface."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Slot


class WorkspaceFileContentProvider(QObject):
    """Read UTF-8 files only from the selected workspace, with a size ceiling."""

    MAX_FILE_BYTES = 2 * 1024 * 1024

    def __init__(self, workspace_path: Optional[str] = None, parent=None) -> None:
        super().__init__(parent)
        self._root: Optional[Path] = None
        if workspace_path and str(workspace_path).strip():
            try:
                candidate = Path(str(workspace_path)).expanduser().resolve(strict=True)
                if candidate.is_dir():
                    self._root = candidate
            except (OSError, RuntimeError):
                pass

    @Slot(str, result=str)
    def readFile(self, file_path: str) -> str:
        result = {"text": "", "error": ""}
        if self._root is None:
            result["error"] = "Open a workspace to view local text files."
            return json.dumps(result)
        try:
            requested = Path(file_path)
            if requested.is_symlink():
                raise ValueError("Symbolic links are not opened in the text viewer.")
            path = requested.resolve(strict=True)
            try:
                path.relative_to(self._root)
            except ValueError:
                raise ValueError("The selected file is outside the workspace.") from None
            if not path.is_file():
                raise ValueError("The selected path is not a regular file.")
            if path.stat().st_size > self.MAX_FILE_BYTES:
                raise ValueError("The file is larger than the 2 MiB text-view limit.")
            content = path.read_bytes()
            if b"\0" in content:
                raise ValueError("Binary files are not displayed in the text viewer.")
            result["text"] = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            result["error"] = "The file is not valid UTF-8 text."
        except FileNotFoundError:
            result["error"] = "The file is no longer available."
        except PermissionError:
            result["error"] = "The file cannot be read."
        except (OSError, RuntimeError):
            result["error"] = "The file cannot be read."
        except ValueError as error:
            result["error"] = str(error)
        return json.dumps(result, ensure_ascii=False)
