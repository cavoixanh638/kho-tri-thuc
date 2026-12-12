"""Start Windows acceptance workers in a disposable, capability-free AppContainer."""

from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt
import secrets
import subprocess


kernel = ct.WinDLL("kernel32", use_last_error=True)
security = ct.WinDLL("advapi32", use_last_error=True)
profile = ct.WinDLL("userenv", use_last_error=True)
Pointer = ct.c_void_p
Size = ct.c_size_t


class StartupInfo(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("reserved", wt.LPWSTR), ("desktop", wt.LPWSTR), ("title", wt.LPWSTR),
                ("x", wt.DWORD), ("y", wt.DWORD), ("width", wt.DWORD), ("height", wt.DWORD),
                ("columns", wt.DWORD), ("rows", wt.DWORD), ("fill", wt.DWORD), ("flags", wt.DWORD),
                ("show", wt.WORD), ("reserved_size", wt.WORD), ("reserved_data", Pointer),
                ("stdin", wt.HANDLE), ("stdout", wt.HANDLE), ("stderr", wt.HANDLE)]


class ExtendedStartupInfo(ct.Structure):
    _fields_ = [("info", StartupInfo), ("attributes", Pointer)]


class ProcessInfo(ct.Structure):
    _fields_ = [("process", wt.HANDLE), ("thread", wt.HANDLE), ("pid", wt.DWORD), ("tid", wt.DWORD)]


class SecurityCapabilities(ct.Structure):
    _fields_ = [("sid", Pointer), ("capabilities", Pointer), ("count", wt.DWORD), ("reserved", wt.DWORD)]


def winapi(library, name, result, *types):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = types
    return function


create_profile = winapi(profile, "CreateAppContainerProfile", ct.c_long,
                        wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, Pointer, wt.DWORD, ct.POINTER(Pointer))
delete_profile = winapi(profile, "DeleteAppContainerProfile", ct.c_long, wt.LPCWSTR)
format_sid = winapi(security, "ConvertSidToStringSidW", wt.BOOL, Pointer, ct.POINTER(wt.LPWSTR))
free_sid = winapi(security, "FreeSid", Pointer, Pointer)
local_free = winapi(kernel, "LocalFree", Pointer, Pointer)
close = winapi(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
initialize_attributes = winapi(kernel, "InitializeProcThreadAttributeList", wt.BOOL,
                               Pointer, wt.DWORD, wt.DWORD, ct.POINTER(Size))
update_attributes = winapi(kernel, "UpdateProcThreadAttribute", wt.BOOL, Pointer, wt.DWORD, Size, Pointer,
                           Size, Pointer, ct.POINTER(Size))
release_attributes = winapi(kernel, "DeleteProcThreadAttributeList", None, Pointer)
create_process = winapi(kernel, "CreateProcessW", wt.BOOL, wt.LPCWSTR, wt.LPWSTR, Pointer, Pointer, wt.BOOL,
                        wt.DWORD, Pointer, wt.LPCWSTR, ct.POINTER(ExtendedStartupInfo), ct.POINTER(ProcessInfo))
wait = winapi(kernel, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
terminate = winapi(kernel, "TerminateProcess", wt.BOOL, wt.HANDLE, wt.UINT)
exit_code = winapi(kernel, "GetExitCodeProcess", wt.BOOL, wt.HANDLE, ct.POINTER(wt.DWORD))
current_process = winapi(kernel, "GetCurrentProcess", wt.HANDLE)
open_token = winapi(security, "OpenProcessToken", wt.BOOL, wt.HANDLE, wt.DWORD, ct.POINTER(wt.HANDLE))
token_info = winapi(security, "GetTokenInformation", wt.BOOL, wt.HANDLE, ct.c_int, Pointer, wt.DWORD,
                    ct.POINTER(wt.DWORD))


PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES = 0x00020009
CREATE_NO_WINDOW = 0x08000000
EXTENDED_STARTUPINFO_PRESENT = 0x00080000
CREATE_UNICODE_ENVIRONMENT = 0x00000400
WAIT_TIMEOUT = 258
TOKEN_QUERY = 0x0008
TOKEN_IS_APPCONTAINER = 29
TOKEN_CAPABILITIES = 30


def check(result):
    if not result:
        raise ct.WinError(ct.get_last_error())


def assert_isolated():
    token = wt.HANDLE()
    check(open_token(current_process(), TOKEN_QUERY, ct.byref(token)))
    try:
        size = wt.DWORD()
        value = wt.DWORD()
        check(token_info(token, TOKEN_IS_APPCONTAINER, ct.byref(value), ct.sizeof(value), ct.byref(size)))
        if value.value != 1:
            raise RuntimeError("Expected a Windows AppContainer token")
        token_info(token, TOKEN_CAPABILITIES, None, 0, ct.byref(size))
        groups = ct.create_string_buffer(size.value)
        check(token_info(token, TOKEN_CAPABILITIES, groups, size.value, ct.byref(size)))
        if wt.DWORD.from_buffer(groups).value != 0:
            raise RuntimeError("The offline AppContainer token must have zero capabilities")
    finally:
        close(token)


@contextmanager
def private_profile(directory):
    name = "KTT.Offline." + secrets.token_hex(12)
    sid = Pointer()
    result = create_profile(name, name, "Disposable offline search acceptance", None, 0, ct.byref(sid))
    if result:
        raise RuntimeError(f"CreateAppContainerProfile failed with HRESULT 0x{result & 0xffffffff:08x}")
    try:
        label = wt.LPWSTR()
        check(format_sid(sid, ct.byref(label)))
        try:
            for args in (("/grant", "*" + label.value + ":(OI)(CI)M"), ("/setintegritylevel", "(OI)(CI)L")):
                subprocess.run(["icacls", str(directory), *args], check=True, stdin=subprocess.DEVNULL,
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        finally:
            local_free(label)
        yield sid
    finally:
        free_sid(sid)
        if (result := delete_profile(name)) != 0:
            raise RuntimeError(f"DeleteAppContainerProfile failed with HRESULT 0x{result & 0xffffffff:08x}")


class IsolatedProcess:
    def __init__(self, sid, program, args, cwd, env):
        length = Size()
        initialize_attributes(None, 1, 0, ct.byref(length))
        attributes = ct.create_string_buffer(length.value)
        check(initialize_attributes(attributes, 1, 0, ct.byref(length)))
        try:
            caps = SecurityCapabilities(sid, None, 0, 0)
            check(update_attributes(attributes, 0, PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES,
                                    ct.byref(caps), ct.sizeof(caps), None, None))
            startup = ExtendedStartupInfo()
            startup.info.size = ct.sizeof(startup)
            startup.attributes = ct.cast(attributes, Pointer)
            info = ProcessInfo()
            argv = ct.create_unicode_buffer(subprocess.list2cmdline([str(program), *map(str, args)]))
            environment = ct.create_unicode_buffer("\0".join(f"{key}={env[key]}" for key in sorted(env, key=str.upper)) + "\0")
            flags = CREATE_NO_WINDOW | EXTENDED_STARTUPINFO_PRESENT | CREATE_UNICODE_ENVIRONMENT
            check(create_process(str(program), argv, None, None, False, flags, environment, str(cwd),
                                 ct.byref(startup), ct.byref(info)))
            close(info.thread)
            self.handle = info.process
            self.pid = info.pid
        finally:
            release_attributes(attributes)

    def wait(self, seconds):
        result = wait(self.handle, int(seconds * 1000))
        if result == WAIT_TIMEOUT:
            return None
        if result != 0:
            raise ct.WinError(ct.get_last_error())
        code = wt.DWORD()
        check(exit_code(self.handle, ct.byref(code)))
        return code.value

    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            if self.wait(0) is None:
                check(terminate(self.handle, 1))
                self.wait(10)
        finally:
            close(self.handle)
