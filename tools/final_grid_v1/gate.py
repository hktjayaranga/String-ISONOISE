"""External ownership handshake before exec; no subject or learner imports."""
import ctypes
import os
import signal
import sys

def main():
    expected = int(os.environ['FINAL_GRID_PARENT'])
    if ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError('Cannot install parent death guard')
    if os.getppid() != expected:
        raise RuntimeError('Supervisor died before guard installation')
    fd = int(os.environ.pop('FINAL_GRID_START_FD'))
    try:
        if os.read(fd, 1) != b'1':
            raise RuntimeError('No durable dispatch handshake')
    finally:
        os.close(fd)
    os.execvpe(sys.argv[1], sys.argv[1:], os.environ)

if __name__ == '__main__':
    main()
