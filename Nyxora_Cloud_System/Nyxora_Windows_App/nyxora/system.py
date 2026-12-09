"""System metrics and optional Windows sources. No keyboard hooks or window titles."""
import os
import platform
from pathlib import Path

class Metrics:
    def __init__(self):
        self.previous = None

    def sample(self):
        result={"cpu":None,"memory":None,"memory_used_gb":None,"memory_total_gb":None,
                "os":platform.system(),"cores":os.cpu_count(),"windows":os.name=="nt"}
        try:
            if os.name == 'nt':
                import ctypes
                from ctypes import wintypes
                class MEMORY(ctypes.Structure):
                    _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in ['total','available','totalpage','availpage','virtual','availvirtual','extended']]
                memory=MEMORY()
                memory.length=ctypes.sizeof(MEMORY)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
                    result.update(memory=memory.load,memory_total_gb=round(memory.total/2**30,1),memory_used_gb=round((memory.total-memory.available)/2**30,1))
                idle,kernel,user=wintypes.FILETIME(),wintypes.FILETIME(),wintypes.FILETIME()
                if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle),ctypes.byref(kernel),ctypes.byref(user)):
                    value=lambda x:(x.dwHighDateTime<<32)+x.dwLowDateTime
                    current=(value(idle),value(kernel)+value(user))
                else:
                    return result
            else:
                values=[int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:]]
                current=(values[3]+values[4],sum(values[:8]))
                mem={k:int(v.strip().split()[0]) for k,v in (x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines())}
                total=mem['MemTotal']; used=total-mem['MemAvailable']
                result.update(memory=round(100*used/total,1),memory_total_gb=round(total/2**20,1),memory_used_gb=round(used/2**20,1))
            if self.previous:
                idle_delta=current[0]-self.previous[0]; total_delta=current[1]-self.previous[1]
                if total_delta>0:
                    result['cpu']=round(max(0,min(100,100*(1-idle_delta/total_delta))),1)
            self.previous=current
        except (OSError,ValueError,KeyError,AttributeError):
            pass
        return result

def foreground_app():
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes
    user32=ctypes.WinDLL('user32',use_last_error=True)
    kernel32=ctypes.WinDLL('kernel32',use_last_error=True)
    user32.GetForegroundWindow.restype=wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    kernel32.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel32.OpenProcess.restype=wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes=[wintypes.HANDLE]
    pid=wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(),ctypes.byref(pid))
    handle=kernel32.OpenProcess(0x1000,False,pid.value)
    if not handle:
        return None
    try:
        size=wintypes.DWORD(32768); buf=ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)):
            return Path(buf.value).name
    finally:
        kernel32.CloseHandle(handle)
    return None

def clipboard_text():
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes
    user32=ctypes.WinDLL('user32',use_last_error=True)
    kernel32=ctypes.WinDLL('kernel32',use_last_error=True)
    user32.OpenClipboard.argtypes=[wintypes.HWND]
    user32.GetClipboardData.argtypes=[wintypes.UINT]
    user32.GetClipboardData.restype=wintypes.HANDLE
    kernel32.GlobalLock.argtypes=[wintypes.HGLOBAL]
    kernel32.GlobalLock.restype=ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes=[wintypes.HGLOBAL]
    kernel32.GlobalSize.argtypes=[wintypes.HGLOBAL]
    kernel32.GlobalSize.restype=ctypes.c_size_t
    if not user32.OpenClipboard(None):
        return None
    try:
        handle=user32.GetClipboardData(13)  # CF_UNICODETEXT only
        if not handle:
            return ''
        size=kernel32.GlobalSize(handle)
        if size>512002:
            return None
        ptr=kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            raw=ctypes.string_at(ptr,size)
            return raw.decode('utf-16-le',errors='replace').split('\x00',1)[0]
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def foreground_hwnd():
    """Handle of the window currently in the foreground, or 0. Windows only."""
    if os.name != 'nt':
        return 0
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        user32.GetForegroundWindow.restype = wintypes.HWND
        return int(user32.GetForegroundWindow() or 0)
    except Exception:
        return 0


def set_window_enabled(hwnd, enabled):
    """Freeze (enabled=False) or release (True) all input to a window via EnableWindow. Windows only."""
    if not hwnd or os.name != 'nt':
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        user32.IsWindow.argtypes = [wintypes.HWND]; user32.IsWindow.restype = wintypes.BOOL
        user32.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
        h = wintypes.HWND(int(hwnd))
        if not user32.IsWindow(h):
            return False
        user32.EnableWindow(h, bool(enabled))
        return True
    except Exception:
        return False
