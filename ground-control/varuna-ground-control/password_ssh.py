"""One-use OpenSSH password bridge for the localhost base station.

The secret is never placed in an argv, environment variable, config, log or file.
The short-lived helper uses a private Unix socket (authenticated loopback TCP
when Unix sockets are unavailable). Host identity verification stays strict.
"""
import os
import secrets
import socket
import tempfile
import threading
from pathlib import Path

HELPER = r'''#!/usr/bin/env python3
import os,socket,sys
# Only supply the password on a password prompt, never a host-key, key
# passphrase, OTP or arbitrary keyboard-interactive challenge.
prompt=(sys.argv[1] if len(sys.argv)>1 else "").strip().lower()
if not prompt.endswith("password:"):
    sys.exit(1)
try:
    endpoint=os.environ["VARUNA_ASKPASS_ENDPOINT"]
    unix=endpoint.startswith("unix:")
    with socket.socket(socket.AF_UNIX if unix else socket.AF_INET,socket.SOCK_STREAM) as client:
        client.settimeout(5)
        client.connect(endpoint[5:] if unix else ("127.0.0.1",int(endpoint[4:])))
        client.sendall(os.environ["VARUNA_ASKPASS_CAPABILITY"].encode("ascii"))
        chunks=[];length=0
        while True:
            block=client.recv(1024)
            if not block:break
            length+=len(block)
            if length>1024:sys.exit(1)
            chunks.append(block)
        if not chunks:sys.exit(1)
        sys.stdout.buffer.write(b"".join(chunks)+b"\n")
except (OSError,KeyError):
    sys.exit(1)
'''

def validate_password(value):
    if not isinstance(value,str) or any(ch in value for ch in "\r\n\x00"):
        raise ValueError("Invalid SSH password format.")
    if len(value.encode("utf-8"))>1024:
        raise ValueError("SSH password is too long.")
    return value

class PasswordPrompt:
    """Supply one password prompt, then immediately discard the secret.

    The private socket and the password-free executable are removed at the
    end of the connection attempt, including errors/timeouts.
    """
    def __init__(self,password):
        self.secret=bytearray(validate_password(password).encode("utf-8"))
        if not self.secret:raise ValueError("Empty SSH password.")
        self.directory=None;self.listener=None;self.thread=None
        self.stop=threading.Event();self.supplied=threading.Event();self.lock=threading.Lock()
        self.capability=secrets.token_hex(32).encode("ascii")
    def wipe(self):
        with self.lock:
            for i in range(len(self.secret)):self.secret[i]=0
            self.secret.clear()
    def __enter__(self):
        try:
            self.directory=tempfile.TemporaryDirectory(prefix="varuna-ssh-")
            root=Path(self.directory.name)
            helper=root/"askpass"
            helper.write_text(HELPER);helper.chmod(0o700)
            path=root/"prompt.sock"
            try:
                self.listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
                self.listener.bind(str(path));path.chmod(0o600)
                endpoint="unix:"+str(path)
            except OSError:
                # Some local sandboxes disable AF_UNIX; an authenticated one-use
                # loopback listener preserves the same no-password-on-disk property.
                if self.listener:self.listener.close()
                self.listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
                self.listener.bind(("127.0.0.1",0))
                endpoint="tcp:"+str(self.listener.getsockname()[1])
            self.listener.listen(3);self.listener.settimeout(.2)
            self.thread=threading.Thread(target=self.serve,daemon=True)
            self.thread.start()
            return {**os.environ,"SSH_ASKPASS":str(helper),
                    "SSH_ASKPASS_REQUIRE":"force","DISPLAY":os.environ.get("DISPLAY") or ":0",
                    "VARUNA_ASKPASS_ENDPOINT":endpoint,
                    "VARUNA_ASKPASS_CAPABILITY":self.capability.decode("ascii")}
        except BaseException:
            self.__exit__(None,None,None)
            raise
    def serve(self):
        try:
            while not self.stop.is_set():
                try:client,_=self.listener.accept()
                except socket.timeout:continue
                except OSError:break
                with client:
                    client.settimeout(2)
                    try:
                        received=b""
                        while len(received)<len(self.capability):
                            block=client.recv(len(self.capability)-len(received))
                            if not block:break
                            received+=block
                        if not secrets.compare_digest(received,self.capability):continue
                        with self.lock:
                            if self.secret:
                                client.sendall(self.secret)
                                self.supplied.set()
                    except OSError:continue
                break
        finally:
            self.wipe()
            if self.listener:
                try:self.listener.close()
                except OSError:pass
    def __exit__(self,*_):
        self.stop.set()
        if self.listener:
            try:self.listener.close()
            except OSError:pass
        if self.thread and self.thread.is_alive():self.thread.join(3)
        self.wipe()
        if self.directory:self.directory.cleanup()

def ssh_auth_options(password):
    # Disable SSH config multiplexing to avoid silently reusing another session.
    common=["-o","StrictHostKeyChecking=yes","-o","ControlMaster=no","-o","ControlPath=none","-o","ControlPersist=no"]
    if password:
        return common+["-o","BatchMode=no","-o","NumberOfPasswordPrompts=1","-o","PubkeyAuthentication=no",
                       "-o","PasswordAuthentication=yes","-o","KbdInteractiveAuthentication=yes",
                       "-o","PreferredAuthentications=password,keyboard-interactive"]
    return common+["-o","BatchMode=yes"]
