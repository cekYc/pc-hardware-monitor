import sys

import psutil


def thread_counts():
    """
    Süreç başına iş parçacığı sayısı: {pid: sayı}

    psutil.Process.num_threads() Windows'ta her süreç için bütün sistemin süreç tablosunu
    yeniden okur; maliyet süreç sayısının karesiyle büyür. Toolhelp anlık görüntüsü aynı
    bilgiyi tek seferde verir.
    """
    if sys.platform != "win32":
        return {p.pid: p.info["num_threads"] or 0 for p in psutil.process_iter(["num_threads"])}
    return _toolhelp_thread_counts()


def _toolhelp_thread_counts():
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    TH32CS_SNAPPROCESS = 0x00000002
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    for name in ("Process32FirstW", "Process32NextW"):
        getattr(kernel32, name).argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        getattr(kernel32, name).restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        counts = {}
        found = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while found:
            counts[entry.th32ProcessID] = entry.cntThreads
            found = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        return counts
    finally:
        kernel32.CloseHandle(snapshot)
