#!/usr/bin/env python3

# experiment signal_wakeup_fd
#
# Expected output:
# epoll_create1(EPOLL_CLOEXEC)            = 5
# epoll_ctl(5, EPOLL_CTL_ADD, 3, {events=EPOLLIN, data=0x000000000003}) = 0
# epoll_wait(5ps, 0x7f972c59c770, 1, -1)    = -1 EINTR (Interrupted system call)
# --- SIGTERM {si_signo=SIGTERM, si_code=SI_USER, si_pid=6569, si_uid=1000} ---
# write(4, "\17", 1)                      = 1
# rt_sigreturn({mask=[]})                 = -1 EINTR (Interrupted system call)
# epoll_wait(5, [{events=EPOLLIN, data=0x7f9700000003}], 1, -1) = 1
# read(3, "\17", 1)                       = 1
# getpid()                                = 9683
# write(2, "WARNING:root:Received signal: 15"..., 33) = 33
# read(3, 0x7f972b98e1e0, 1)              = -1 EAGAIN (Resource temporarily unavailable)
# epoll_wait(5...

import errno
import logging
import os
import selectors
import sys
import signal


class Main:
    def run(self, args: list[str]) -> int:
        sigpipe = os.pipe()
        os.set_blocking(sigpipe[0], False)
        os.set_blocking(sigpipe[1], False)
        old_signal_fd = signal.set_wakeup_fd(sigpipe[1])
        signal.signal(signal.SIGINT, lambda signo, frame: None)
        signal.signal(signal.SIGTERM, lambda signo, frame: None)
        signal.signal(signal.SIGHUP, lambda signo, frame: None)

        select = selectors.DefaultSelector()
        select.register(sigpipe[0], selectors.EVENT_READ, self.process_signals)

        try:
            while True:
                events = select.select(None)
                for key, mask in events:
                    callback = key.data
                    callback(key.fileobj, mask)
        finally:
            select.close()
            signal.set_wakeup_fd(old_signal_fd)
            os.close(sigpipe[1])
            os.close(sigpipe[0])

        return 0

    def process_signals(self, fd, mask: int) -> None:
        while True:
            try:
                signo = int(os.read(fd, 1)[0])
                logging.warning("Received signal: " + str(signo))
                if signo == signal.SIGINT:
                    sys.exit(128 + signal.SIGINT)
            except OSError as e:
                if e.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                    break
                raise


sys.exit(Main().run(sys.argv))