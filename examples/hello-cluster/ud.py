"""The UberDOG: runs the login service."""

import sys
from panda3d.core import loadPrcFileData

loadPrcFileData('', 'window-type none\naudio-library-name null')

from direct.showbase.ShowBase import ShowBase
from hello.net import ServerRepository, LOGIN_MANAGER_ID

MD_HOST = sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1'
MD_PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 7199
STATE_SERVER = 402000


class UberDog(ServerRepository):
    def handleConnected(self):
        # The login manager always lives at the same id.
        self.generateGlobalObject(LOGIN_MANAGER_ID, 'LoginManager')
        print('UD: login manager is up at', LOGIN_MANAGER_ID, flush=True)


base = ShowBase()
ud = UberDog(baseChannel=20000000, serverId=STATE_SERVER,
             dcFileNames=['hello.dc'], dcSuffix='UD')
ud.connect(MD_HOST, MD_PORT)
base.run()
