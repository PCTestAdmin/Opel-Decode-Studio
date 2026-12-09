"""Password-protected IPC evidence archives (not executable ECU backups).

AES-256-GCM authenticates encrypted contents; scrypt derives a key from the
password. Fixed v1 KDF parameters prevent untrusted archives requesting excessive
resources. No extraction to disk, no ECU operations, no automatic restore.
"""
import base64
import binascii
import hashlib
import os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from . import audit_vault as vault

MAGIC=b"ODS-EVIDENCE-V1\x00"
SALT_LEN=16
NONCE_LEN=12
HEADER_LEN=len(MAGIC)+SALT_LEN+NONCE_LEN
MAX_ATTACHMENT=2*1024*1024
MAX_CLEAR=18*1024*1024
MAX_ENCRYPTED=HEADER_LEN+MAX_CLEAR+16
ROLES=("original_export","after_export")

def _password(password):
    if not isinstance(password,str) or not 12<=len(password)<=256:
        raise ValueError("Password must contain 12–256 characters")
    return password.encode("utf-8")

def _key(password,salt):
    return Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(_password(password))

def _sha(data):
    return hashlib.sha256(data).hexdigest()

def _b64(data):
    return base64.b64encode(data).decode("ascii")

def _decode(value,limit):
    if not isinstance(value,str) or len(value)>4*((limit+2)//3):
        raise ValueError("Invalid archive entry size")
    try:
        data=base64.b64decode(value,validate=True)
    except (ValueError,binascii.Error) as e:
        raise ValueError("Invalid archive entry encoding") from e
    if not 1<=len(data)<=limit:
        raise ValueError("Invalid archive entry length")
    return data

def _entry(data,limit):
    if not isinstance(data,bytes) or not 1<=len(data)<=limit:
        raise ValueError("Invalid archive entry length")
    return {"size":len(data),"sha256":_sha(data),"base64":_b64(data)}

def _read_entry(entry,limit):
    if not isinstance(entry,dict) or set(entry)!={"size","sha256","base64"}:
        raise ValueError("Invalid archive entry")
    data=_decode(entry["base64"],limit)
    if type(entry["size"]) is not int or entry["size"]!=len(data) or entry["sha256"]!=_sha(data):
        raise ValueError("Archive entry integrity mismatch")
    return data

def seal(audit_bytes,password,attachments=None):
    """Encrypt a verified audit export plus optional opaque original export files."""
    _password(password)
    events=vault.import_case(audit_bytes)
    state=vault.verify_events(events)
    if attachments is None:
        attachments={}
    if not isinstance(attachments,dict) or set(attachments)-set(ROLES):
        raise ValueError("Only original and after export roles are allowed")
    body={"schema":"ods-evidence-v1","case_id":state["case_id"],
          "head_sha256":state["head_sha256"],"audit":_entry(audit_bytes,vault.MAX_EXPORT),
          "attachments":{role:_entry(data,MAX_ATTACHMENT) for role,data in attachments.items()}}
    clear=vault.canonical(body).encode("utf-8")
    if len(clear)>MAX_CLEAR:
        raise ValueError("Archive payload too large")
    salt=os.urandom(SALT_LEN)
    nonce=os.urandom(NONCE_LEN)
    header=MAGIC+salt+nonce
    return header+AESGCM(_key(password,salt)).encrypt(nonce,clear,header)

def open_archive(blob,password):
    """Authenticate and inspect in memory. Return bytes unchanged, never auto-import."""
    if not isinstance(blob,bytes) or not HEADER_LEN+16<len(blob)<=MAX_ENCRYPTED or not blob.startswith(MAGIC):
        raise ValueError("Invalid or oversized evidence archive")
    header=blob[:HEADER_LEN]
    salt=header[len(MAGIC):len(MAGIC)+SALT_LEN]
    nonce=header[-NONCE_LEN:]
    try:
        clear=AESGCM(_key(password,salt)).decrypt(nonce,blob[HEADER_LEN:],header)
    except InvalidTag as e:
        raise ValueError("Wrong password or damaged archive") from e
    obj=vault.parse_json(clear)
    if not isinstance(obj,dict) or set(obj)!={"schema","case_id","head_sha256","audit","attachments"} or obj["schema"]!="ods-evidence-v1":
        raise ValueError("Invalid archive schema")
    audit_bytes=_read_entry(obj["audit"],vault.MAX_EXPORT)
    events=vault.import_case(audit_bytes)
    state=vault.verify_events(events)
    if state["case_id"]!=obj["case_id"] or state["head_sha256"]!=obj["head_sha256"]:
        raise ValueError("Archive case or head mismatch")
    entries=obj["attachments"]
    if not isinstance(entries,dict) or set(entries)-set(ROLES):
        raise ValueError("Invalid attachment roles")
    attachments={role:_read_entry(entry,MAX_ATTACHMENT) for role,entry in entries.items()}
    return {"case_id":state["case_id"],"head_sha256":state["head_sha256"],
            "event_count":state["event_count"],"audit_bytes":audit_bytes,
            "attachments":attachments,
            "manifest":[{"role":role,"size":len(data),"sha256":_sha(data)}
                        for role,data in [("audit",audit_bytes),*attachments.items()]],
            "write_enabled":False}
