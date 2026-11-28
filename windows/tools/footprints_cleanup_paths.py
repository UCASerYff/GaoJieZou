"""Read existing Windows files through no-reparse handles. This module has no deletion API."""

from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import uuid


FILE_ATTRIBUTE_DIRECTORY = 0x10
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
FILE_SHARE_READ_WRITE = 0x3  # Keep opened objects from being renamed during inspection.
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
INVALID_HANDLE = ctypes.c_void_p(-1).value


class FileInformation(ctypes.Structure):
    _fields_ = [("attributes", wintypes.DWORD), ("created", wintypes.FILETIME), ("accessed", wintypes.FILETIME),
                ("written", wintypes.FILETIME), ("volume", wintypes.DWORD), ("size_high", wintypes.DWORD),
                ("size_low", wintypes.DWORD), ("links", wintypes.DWORD), ("index_high", wintypes.DWORD),
                ("index_low", wintypes.DWORD)]


class StreamInformation(ctypes.Structure):
    _fields_ = [("size", ctypes.c_longlong), ("name", wintypes.WCHAR * 296)]


class FileIdInformation(ctypes.Structure):
    _fields_ = [("volume", ctypes.c_ulonglong), ("index", ctypes.c_ubyte * 16)]


def _api(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = arguments
    return function


def roaming_appdata() -> Path:
    # FOLDERID_RoamingAppData, resolved for the calling token rather than environment overrides.
    folder_id = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("3eb685db-65f9-4cf6-a03a-e3ef65729f3d").bytes_le)
    value = ctypes.c_void_p()
    known_folder = _api(ctypes.WinDLL("shell32"), "SHGetKnownFolderPath", ctypes.c_long,
                        ctypes.c_void_p, wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p))
    free = _api(ctypes.WinDLL("ole32"), "CoTaskMemFree", None, ctypes.c_void_p)
    try:
        if known_folder(ctypes.byref(folder_id), 0, None, ctypes.byref(value)) != 0 or not value:
            raise ValueError("known-folder-unavailable")
        return Path(ctypes.wstring_at(value))
    finally:
        if value:
            free(value)


@dataclass(frozen=True)
class Stamp:
    volume: int
    index: int
    attributes: int
    links: int
    size: int
    modified: int


@dataclass(frozen=True)
class Captured:
    stamp: Stamp
    sha256: str
    payload: bytes | None


class ReadScope:
    def __init__(self):
        if os.name != "nt":
            raise ValueError("windows-required")
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.open_handle = _api(kernel, "CreateFileW", wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD,
                                wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
        self.close_handle = _api(kernel, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
        self.info = _api(kernel, "GetFileInformationByHandle", wintypes.BOOL,
                         wintypes.HANDLE, ctypes.POINTER(FileInformation))
        self.extended_info = _api(kernel, "GetFileInformationByHandleEx", wintypes.BOOL,
                                  wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        self.first_stream = _api(kernel, "FindFirstStreamW", wintypes.HANDLE, wintypes.LPCWSTR,
                                 ctypes.c_int, ctypes.POINTER(StreamInformation), wintypes.DWORD)
        self.next_stream = _api(kernel, "FindNextStreamW", wintypes.BOOL,
                                wintypes.HANDLE, ctypes.POINTER(StreamInformation))
        self.close_search = _api(kernel, "FindClose", wintypes.BOOL, wintypes.HANDLE)
        self.handles = ExitStack()
        self.directories = {}
        self.files = {}

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        self.handles.close()

    @contextmanager
    def _open(self, path: Path, *, directory: bool):
        access = 0x80 if directory else 0x80000000  # FILE_READ_ATTRIBUTES / GENERIC_READ.
        flags = FILE_FLAG_OPEN_REPARSE_POINT | (FILE_FLAG_BACKUP_SEMANTICS if directory else 0)
        handle = self.open_handle("\\\\?\\" + str(path), access, FILE_SHARE_READ_WRITE, None, 3, flags, None)
        if handle == INVALID_HANDLE:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield handle
        finally:
            self.close_handle(handle)

    def _stamp(self, handle, *, directory: bool) -> Stamp:
        info = FileInformation()
        if not self.info(handle, ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if (info.attributes & FILE_ATTRIBUTE_REPARSE_POINT
                or bool(info.attributes & FILE_ATTRIBUTE_DIRECTORY) != directory or not directory and info.links != 1):
            raise ValueError("unsafe-filesystem-object")
        identity = FileIdInformation()
        if not self.extended_info(handle, 18, ctypes.byref(identity), ctypes.sizeof(identity)):  # FileIdInfo
            raise ctypes.WinError(ctypes.get_last_error())
        return Stamp(identity.volume, int.from_bytes(identity.index, "little"), info.attributes, info.links,
                     info.size_high << 32 | info.size_low, info.written.dwHighDateTime << 32 | info.written.dwLowDateTime)

    def pin(self, directory: Path) -> Stamp:
        if not directory.is_absolute() or len(directory.drive) != 2 or any(part == ".." for part in directory.parts):
            raise ValueError("unsafe-drive-path")
        for current in [*reversed(directory.parents), directory]:
            if current not in self.directories:
                handle = self.handles.enter_context(self._open(current, directory=True))
                self.directories[current] = handle, self._stamp(handle, directory=True)
        return self.directories[directory][1]

    def capture(self, path: Path, *, limit: int, load: bool = False) -> Captured:
        self.pin(path.parent)
        handle = self.handles.enter_context(self._open(path, directory=False))
        before = self._stamp(handle, directory=False)
        if before.size > limit or before.volume != self.directories[path.parent][1].volume:
            raise ValueError("unsupported-file-size-or-volume")
        with self._stream(handle) as stream:
            payload = stream.read(before.size + 1) if load else None
            digest = (hashlib.sha256(payload) if load else hashlib.file_digest(stream, "sha256")).hexdigest()
        if (load and len(payload) != before.size) or self._stamp(handle, directory=False) != before:
            raise ValueError("file-changed-during-capture")
        self.files[path] = handle, before, digest
        return Captured(before, digest, payload)

    def reject_named_streams(self, path: Path) -> None:
        information = StreamInformation()
        handle = self.first_stream("\\\\?\\" + str(path), 0, ctypes.byref(information), 0)
        if handle == INVALID_HANDLE:
            if ctypes.get_last_error() != 38:  # ERROR_HANDLE_EOF, expected if a directory has no streams.
                raise ctypes.WinError(ctypes.get_last_error())
            return
        try:
            while True:
                if information.name != "::$DATA":
                    raise ValueError("unexpected-ntfs-data-stream")
                if not self.next_stream(handle, ctypes.byref(information)):
                    if ctypes.get_last_error() != 38:
                        raise ctypes.WinError(ctypes.get_last_error())
                    return
        finally:
            self.close_search(handle)

    @contextmanager
    def _stream(self, handle):
        import msvcrt

        # Transfer ownership of a duplicate handle to the CRT, retaining the bound original.
        duplicate = self._duplicate(handle)
        try:
            descriptor = msvcrt.open_osfhandle(duplicate, os.O_RDONLY | os.O_BINARY)
        except OSError:
            self.close_handle(duplicate)
            raise
        with open(descriptor, "rb") as stream:
            stream.seek(0)
            yield stream

    @staticmethod
    def _duplicate(handle):
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        current_process = _api(kernel, "GetCurrentProcess", wintypes.HANDLE)()
        duplicate = _api(kernel, "DuplicateHandle", wintypes.BOOL, wintypes.HANDLE, wintypes.HANDLE,
                         wintypes.HANDLE, ctypes.POINTER(wintypes.HANDLE), wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        result = wintypes.HANDLE()
        if not duplicate(current_process, handle, current_process, ctypes.byref(result), 0, False, 2):
            raise ctypes.WinError(ctypes.get_last_error())
        return result.value

    def recheck(self, *directories: Path) -> None:
        for path in directories:
            handle, before = self.directories[path]
            if self._stamp(handle, directory=True) != before:
                raise ValueError("directory-changed-during-capture")
        for handle, before, digest in self.files.values():
            with self._stream(handle) as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if self._stamp(handle, directory=False) != before or actual != digest:
                raise ValueError("file-changed-during-capture")
