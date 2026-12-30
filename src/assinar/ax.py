"""The few macOS Accessibility calls needed to operate the official app, through ctypes."""
import ctypes
import ctypes.util
import time
from ctypes import byref, c_bool, c_double, c_int32, c_long, c_uint16, c_uint32, c_void_p

UTF8 = 0x08000100
TAB, RETURN = 48, 36
_libs = None


def _load():
    global _libs
    if _libs is None:
        ax = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        for lib, name, result, *args in (
            (ax, "AXIsProcessTrusted", c_bool),
            (ax, "AXUIElementCreateApplication", c_void_p, c_int32),
            (ax, "AXUIElementCopyAttributeValue", c_int32, c_void_p, c_void_p, c_void_p),
            (ax, "AXUIElementSetAttributeValue", c_int32, c_void_p, c_void_p, c_void_p),
            (ax, "AXUIElementPerformAction", c_int32, c_void_p, c_void_p),
            (ax, "AXUIElementSetMessagingTimeout", c_int32, c_void_p, ctypes.c_float),
            (ax, "CGEventCreateKeyboardEvent", c_void_p, c_void_p, c_uint16, c_bool),
            (ax, "CGEventPostToPid", None, c_int32, c_void_p),
            (cf, "CFStringCreateWithBytes", c_void_p, c_void_p, ctypes.c_char_p, c_long, c_uint32, c_bool),
            (cf, "CFStringGetCString", c_bool, c_void_p, ctypes.c_char_p, c_long, c_uint32),
            (cf, "CFStringGetLength", c_long, c_void_p),
            (cf, "CFGetTypeID", ctypes.c_ulong, c_void_p),
            (cf, "CFStringGetTypeID", ctypes.c_ulong),
            (cf, "CFArrayGetTypeID", ctypes.c_ulong),
            (cf, "CFBooleanGetTypeID", ctypes.c_ulong),
            (cf, "CFNumberGetTypeID", ctypes.c_ulong),
            (cf, "CFNumberGetValue", c_bool, c_void_p, c_long, c_void_p),
            (cf, "CFBooleanGetValue", c_bool, c_void_p),
            (cf, "CFArrayGetCount", c_long, c_void_p),
            (cf, "CFArrayGetValueAtIndex", c_void_p, c_void_p, c_long),
            (cf, "CFRetain", c_void_p, c_void_p),
            (cf, "CFRelease", None, c_void_p),
        ):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, args
        _libs = ax, cf
    return _libs


def trusted():
    """Whether macOS lets the terminal running this operate other apps."""
    return _load()[0].AXIsProcessTrusted()


def type_key(pid, code):
    """Send one key to one process, never to whatever happens to be in front."""
    ax, cf = _load()
    for down in (True, False):
        event = ax.CGEventCreateKeyboardEvent(None, code, down)
        ax.CGEventPostToPid(pid, event)
        cf.CFRelease(event)
        time.sleep(0.03)


class Element:
    """One accessibility element. Owns a reference and drops it when collected."""

    def __init__(self, ref):
        self.ref = ref

    def __del__(self):
        if self.ref and _libs:
            _libs[1].CFRelease(self.ref)

    @classmethod
    def application(cls, pid, timeout=5):
        ax, _ = _load()
        element = cls(ax.AXUIElementCreateApplication(pid))
        ax.AXUIElementSetMessagingTimeout(element.ref, timeout)
        return element

    def get(self, attribute):
        ax, cf = _load()
        key, value = _string(attribute), c_void_p()
        error = ax.AXUIElementCopyAttributeValue(self.ref, key, byref(value))
        cf.CFRelease(key)
        return None if error or not value.value else _python(value.value)

    def set(self, attribute, value):
        ax, cf = _load()
        key = _string(attribute)
        if isinstance(value, bool):
            error = ax.AXUIElementSetAttributeValue(
                self.ref, key, c_void_p.in_dll(cf, "kCFBooleanTrue" if value else "kCFBooleanFalse"))
        else:
            text = _string(value)
            error = ax.AXUIElementSetAttributeValue(self.ref, key, text)
            cf.CFRelease(text)
        cf.CFRelease(key)
        return error == 0

    def press(self):
        ax, cf = _load()
        action = _string("AXPress")
        error = ax.AXUIElementPerformAction(self.ref, action)
        cf.CFRelease(action)
        return error == 0

    def walk(self, limit=500):
        """Every element below this one, depth first."""
        pending, seen = list(reversed(self.get("AXChildren") or [])), 0
        while pending and seen < limit:
            element = pending.pop()
            seen += 1
            yield element
            pending += reversed(element.get("AXChildren") or [])


def _string(text):
    raw = text.encode()
    return _load()[1].CFStringCreateWithBytes(None, raw, len(raw), UTF8, False)


def _python(ref):
    """Convert an owned CF value; consumes the reference."""
    _, cf = _load()
    kind = cf.CFGetTypeID(ref)
    if kind == cf.CFStringGetTypeID():
        buffer = ctypes.create_string_buffer(cf.CFStringGetLength(ref) * 4 + 1)
        cf.CFStringGetCString(ref, buffer, len(buffer), UTF8)
        result = buffer.value.decode(errors="replace")
    elif kind == cf.CFBooleanGetTypeID():
        result = cf.CFBooleanGetValue(ref)
    elif kind == cf.CFNumberGetTypeID():
        number = c_double()
        cf.CFNumberGetValue(ref, 13, byref(number))  # kCFNumberDoubleType
        result = number.value
    elif kind == cf.CFArrayGetTypeID():
        result = [Element(cf.CFRetain(cf.CFArrayGetValueAtIndex(ref, i))) for i in range(cf.CFArrayGetCount(ref))]
    else:
        return Element(ref)
    cf.CFRelease(ref)
    return result
