"""The saved signature PIN, encrypted with a Secure Enclave key that only works after Touch ID.

The key cannot leave this Mac's Secure Enclave, and stops working if the enrolled fingerprints change. The file next to
the settings is useless without it.
"""
import base64
import ctypes
import json
import os
import sys
from ctypes import addressof, byref, c_char, c_char_p, c_int, c_long, c_uint32, c_ulong, c_void_p

from . import config

UTF8 = 0x08000100
PRIVATE_KEY_USAGE, CURRENT_FINGERPRINTS = 1 << 30, 1 << 3


def path():
    return config.PATH.with_name("pin.json")


def saved():
    return path().exists()


def forget():
    path().unlink(missing_ok=True)


class _Security:
    def __init__(self):
        self.sec = ctypes.CDLL("/System/Library/Frameworks/Security.framework/Security")
        self.cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        p = c_void_p
        for lib, name, result, *args in (
            (self.cf, "CFDictionaryCreateMutable", p, p, c_long, p, p),
            (self.cf, "CFDictionarySetValue", None, p, p, p),
            (self.cf, "CFDictionaryGetValue", p, p, p),
            (self.cf, "CFNumberCreate", p, p, c_long, p),
            (self.cf, "CFDataCreate", p, p, c_char_p, c_long),
            (self.cf, "CFDataGetLength", c_long, p),
            (self.cf, "CFDataGetBytePtr", p, p),
            (self.cf, "CFStringCreateWithCString", p, p, c_char_p, c_uint32),
            (self.sec, "SecAccessControlCreateWithFlags", p, p, p, c_ulong, p),
            (self.sec, "SecKeyCreateRandomKey", p, p, p),
            (self.sec, "SecKeyCreateWithData", p, p, p, p),
            (self.sec, "SecKeyCopyPublicKey", p, p),
            (self.sec, "SecKeyCopyAttributes", p, p),
            (self.sec, "SecKeyCreateEncryptedData", p, p, p, p, p),
            (self.sec, "SecKeyCreateDecryptedData", p, p, p, p, p),
        ):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, args
        self.algorithm = self.name("kSecKeyAlgorithmECIESEncryptionCofactorVariableIVX963SHA256AESGCM")

    def name(self, constant, lib=None):
        return c_void_p.in_dll(lib or self.sec, constant)

    def text(self, value):
        return self.cf.CFStringCreateWithCString(None, value.encode(), UTF8)

    def data(self, raw):
        return self.cf.CFDataCreate(None, raw, len(raw))

    def bytes(self, ref):
        return ctypes.string_at(self.cf.CFDataGetBytePtr(ref), self.cf.CFDataGetLength(ref))

    def dictionary(self, pairs):
        d = self.cf.CFDictionaryCreateMutable(
            None, 0, addressof(c_char.in_dll(self.cf, "kCFTypeDictionaryKeyCallBacks")),
            addressof(c_char.in_dll(self.cf, "kCFTypeDictionaryValueCallBacks")))
        for k, v in pairs:
            self.cf.CFDictionarySetValue(d, k, v)
        return d

    def new_key(self):
        """(key, its handle). The handle only means something to this Mac's Secure Enclave."""
        size = c_int(256)
        access = self.sec.SecAccessControlCreateWithFlags(
            None, self.name("kSecAttrAccessibleWhenUnlockedThisDeviceOnly"),
            PRIVATE_KEY_USAGE | CURRENT_FINGERPRINTS, None)
        private = self.dictionary([(self.name("kSecAttrIsPermanent"), self.name("kCFBooleanFalse", self.cf)),
                                   (self.name("kSecAttrAccessControl"), access)])
        key = self.sec.SecKeyCreateRandomKey(self.dictionary([
            (self.name("kSecAttrKeyType"), self.name("kSecAttrKeyTypeECSECPrimeRandom")),
            (self.name("kSecAttrKeySizeInBits"), self.cf.CFNumberCreate(None, 9, byref(size))),
            (self.name("kSecAttrTokenID"), self.name("kSecAttrTokenIDSecureEnclave")),
            (self.name("kSecPrivateKeyAttrs"), private)]), None)
        if not key:
            return None, None
        return key, self.bytes(self.cf.CFDictionaryGetValue(self.sec.SecKeyCopyAttributes(key), self.text("toid")))

    def encrypt(self, key, raw):
        sealed = self.sec.SecKeyCreateEncryptedData(
            self.sec.SecKeyCopyPublicKey(key), self.algorithm, self.data(raw), None)
        return self.bytes(sealed) if sealed else None

    def decrypt(self, handle, sealed, prompt):
        """Shows the Touch ID prompt."""
        key = self.sec.SecKeyCreateWithData(self.data(b""), self.dictionary([
            (self.name("kSecAttrKeyType"), self.name("kSecAttrKeyTypeECSECPrimeRandom")),
            (self.name("kSecAttrKeyClass"), self.name("kSecAttrKeyClassPrivate")),
            (self.name("kSecAttrTokenID"), self.name("kSecAttrTokenIDSecureEnclave")),
            (self.name("kSecUseOperationPrompt"), self.text(prompt)),
            (self.text("toid"), self.data(handle))]), None)
        opened = key and self.sec.SecKeyCreateDecryptedData(key, self.algorithm, self.data(sealed), None)
        return self.bytes(opened) if opened else None


def save(pin):
    """False when this Mac has no usable Touch ID; then nothing is written."""
    if sys.platform != "darwin":
        return False
    security = _Security()
    key, handle = security.new_key()
    sealed = key and security.encrypt(key, pin.encode())
    if not sealed:
        return False
    path().parent.mkdir(parents=True, exist_ok=True)
    forget()
    with os.fdopen(os.open(path(), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump({"key": base64.b64encode(handle).decode(), "pin": base64.b64encode(sealed).decode()}, f)
    return True


def unlock(prompt):
    """The PIN after Touch ID, or None if it was cancelled or can no longer be opened."""
    try:
        data = {k: base64.b64decode(v) for k, v in json.loads(path().read_text()).items()}
        raw = _Security().decrypt(data["key"], data["pin"], prompt)
    except (OSError, ValueError, KeyError):
        return None
    return raw.decode() if raw else None
