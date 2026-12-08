"""The AI: makes the sign and changes it now and then."""

import sys
from panda3d.core import loadPrcFileData

loadPrcFileData('', 'window-type none\naudio-library-name null')

from direct.showbase.ShowBase import ShowBase
from hello.net import ServerRepository
from hello.DistributedWorldAI import DistributedWorldAI
from hello.DistributedSignAI import DistributedSignAI

MD_HOST = sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1'
MD_PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 7199
STATE_SERVER = 402000
WORLD_ID = 1000      # the parent of the sign; the UberDOG opens interests in it
SIGN_ZONE = 1


class SignAI(ServerRepository):
    def handleConnected(self):
        # The world is the parent of the sign. Parent 0 means "top of the tree".
        self.world = DistributedWorldAI(self)
        self.world.generateWithRequiredAndId(WORLD_ID, 0, 0)

        # Panda puts new objects under districtId unless told otherwise.
        self.districtId = WORLD_ID

        self.sign = DistributedSignAI(self)
        self.sign.setMessage('Welcome to the hello cluster')
        self.sign.generateWithRequired(SIGN_ZONE)
        print('AI: sign %d is up' % self.sign.doId, flush=True)

        self.count = 0
        taskMgr.doMethodLater(2.0, self.tick, 'sign-tick')

    def tick(self, task):
        self.count += 1
        self.sign.b_setMessage('This sign has changed %d times' % self.count)
        return task.again


base = ShowBase()
ai = SignAI(baseChannel=10000000, serverId=STATE_SERVER,
            dcFileNames=['hello.dc'], dcSuffix='AI')
ai.connect(MD_HOST, MD_PORT)
base.run()
