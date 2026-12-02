"""Background QThread workers for pack generation and GitHub Releases auto-updating."""

import logging
import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from osu_pack_builder.application.generate_pack import generate_pack
from osu_pack_builder.infrastructure.pack_repository import PackRepository
from osu_pack_builder.infrastructure.updater import check_latest_release, download_release_asset

logger = logging.getLogger(__name__)


class GeneratePackWorker(QThread):
    """Background worker running generate_pack without freezing the Qt event loop."""

    paraphrase_requested = Signal(str, str, str, str)
    finished_ok = Signal(object, int)
    failed = Signal(str)

    def __init__(
        self,
        init_file: Path,
        repository: PackRepository,
        default_creator: str,
        title_words: int | None,
    ) -> None:
        super().__init__()
        self._init_file = init_file
        self._repository = repository
        self._default_creator = default_creator
        self._title_words = title_words
        self._reply_event = threading.Event()
        self._reply_value: str = ""

    def provide_paraphrase_reply(self, value: str) -> None:
        self._reply_value = value
        self._reply_event.set()

    def _ask_paraphrase(
        self,
        indice: str,
        clave_osu: str,
        version_original: str,
        prefix_base: str,
    ) -> str:
        self._reply_event.clear()
        self.paraphrase_requested.emit(indice, clave_osu, version_original, prefix_base)
        self._reply_event.wait()
        return self._reply_value

    def run(self) -> None:
        try:
            out_dir, count = generate_pack(
                self._init_file,
                repository=self._repository,
                callback_parafraseo=self._ask_paraphrase,
                default_creator=self._default_creator,
                title_words=self._title_words,
            )
            self.finished_ok.emit(out_dir, count)
        except Exception as exc:
            logger.exception("Error inesperado al generar el pack")
            self.failed.emit(str(exc))


class CheckUpdateWorker(QThread):
    """Background worker checking GitHub Releases for a newer version."""

    result_ready = Signal(object, bool, str)

    def __init__(self, interactive: bool = False) -> None:
        super().__init__()
        self._interactive = interactive

    def run(self) -> None:
        try:
            info = check_latest_release()
            self.result_ready.emit(info, self._interactive, "")
        except Exception as exc:
            logger.debug("No se pudo comprobar actualizaciones: %s", exc)
            self.result_ready.emit(None, self._interactive, str(exc))


class DownloadUpdateWorker(QThread):
    """Background worker downloading the new .exe release asset."""

    progress_changed = Signal(int, int)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, download_url: str, dest_path: Path) -> None:
        super().__init__()
        self._download_url = download_url
        self._dest_path = dest_path

    def run(self) -> None:
        try:
            out = download_release_asset(
                self._download_url,
                self._dest_path,
                on_progress=lambda d, t: self.progress_changed.emit(d, t),
            )
            self.finished_ok.emit(out)
        except Exception as exc:
            logger.exception("Error descargando actualización")
            self.failed.emit(str(exc))
