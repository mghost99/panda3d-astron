"""A client: connects, logs in, and prints the sign as it changes."""

import sys
from panda3d.core import loadPrcFileData, URLSpec

loadPrcFileData('', 'window-type none\naudio-library-name null')

from direct.showbase.ShowBase import ShowBase
from direct.showbase.DirectObject import DirectObject
from hello.net import ClientRepository, GAME_VERSION, LOGIN_MANAGER_ID

HOST = sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1'
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 7198
NAME = sys.argv[3] if len(sys.argv) > 3 else 'mary'
STOP_AFTER = 3   # exit after this many sign changes


class Demo(DirectObject):
    def __init__(self):
        self.cr = ClientRepository(dcFileNames=['hello.dc'])
        taskMgr.setupTaskChain('net')   # the heartbeat runs on this chain
        self.changes = 0
        self.accept('CLIENT_HELLO_RESP', self.onHello)
        self.accept('CLIENT_EJECT', self.onEject)
        self.accept('loginResponse', self.onLogin)
        self.accept('signChanged', self.onSign)
        self.accept('LOST_CONNECTION', self.onLost)

        self.cr.connect([URLSpec('tcp://%s:%d' % (HOST, PORT))],
                        successCallback=self.onConnected,
                        failureCallback=self.onFailed)

    def onConnected(self):
        print('client: connected, saying hello', flush=True)
        self.cr.sendHello(GAME_VERSION)

    def onFailed(self, status, reason):
        print('client: could not connect:', status, reason, flush=True)
        sys.exit(2)

    def onHello(self):
        print('client: server said hello back', flush=True)
        self.cr.startHeartbeat()   # the server drops clients that go quiet
        # The login manager is always at the same id, so we can talk to it
        # right away, even though we are not logged in yet.
        self.login = self.cr.generateGlobalObject(LOGIN_MANAGER_ID, 'LoginManager')
        self.login.login(NAME)

    def onLogin(self, ok, message):
        print('client: login says', ok, repr(message), flush=True)

    def onSign(self, text):
        self.changes += 1
        print('client: sign says %r' % text, flush=True)
        if self.changes >= STOP_AFTER:
            print('client: done', flush=True)
            self.cr.disconnect()   # tidy goodbye
            sys.exit(0)

    def onEject(self, code, reason):
        print('client: kicked out (%d): %s' % (code, reason), flush=True)
        sys.exit(3)

    def onLost(self):
        print('client: connection lost', flush=True)
        sys.exit(4)


base = ShowBase()
Demo()
base.run()
