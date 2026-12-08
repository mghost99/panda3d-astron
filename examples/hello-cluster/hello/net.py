"""Small helpers the example servers and client share."""

from direct.distributed.AstronInternalRepository import AstronInternalRepository
from direct.distributed.AstronClientRepository import AstronClientRepository
from direct.distributed.MsgTypes import *
from direct.distributed.PyDatagram import PyDatagram
from panda3d.core import ConfigVariableString

# Astron's "your interest is open" note to a server. Panda has no name for it yet.
CLIENTAGENT_DONE_INTEREST_RESP = 1204

# Must match client_agent "version" in astrond.yml.
GAME_VERSION = 'hello-1'

# Must match the "uberdogs" entry in astrond.yml.
LOGIN_MANAGER_ID = 4665


class ServerRepository(AstronInternalRepository):
    """An AI or UberDOG connection to the message director.

    Panda's AstronInternalRepository hands object updates to your code only if
    you ask. Doing that here is a few lines: when a field update comes in for
    an object we own, call the matching method on it.
    """

    # Panda's object tables ask for this id. Servers have no "game" object, so 0.
    GameGlobalsId = 0

    def handleDatagram(self, di):
        if self.getMsgType() == STATESERVER_OBJECT_SET_FIELD:
            doId = di.getUint32()
            do = self.doId2do.get(doId)
            if do is not None:
                do.dclass.receiveUpdate(do, di)
            return
        if self.getMsgType() == CLIENTAGENT_DONE_INTEREST_RESP:
            # "The interest you asked for is open." Nice to know, nothing to do.
            return
        AstronInternalRepository.handleDatagram(self, di)


class ClientRepository(AstronClientRepository):
    """A game client connection to the client agent."""

    def __init__(self, *args, **kwargs):
        AstronClientRepository.__init__(self, *args, **kwargs)
        # Remember what the server last told us it would accept on a resume.
        self.resumeToken = 0
        self.connectionId = 0
        # Reply to a heartbeat, only sent when the server turns resuming on.
        self.message_handlers[CLIENT_HEARTBEAT] = self.handleHeartbeatReply

    def sendHello(self, version_string):
        """The hello this Astron expects.

        Stock Panda sends: msg type, DC hash, version.
        This server wants: msg type, resuming flag, connection id,
        [resume token], DC hash, version.
        """
        dg = PyDatagram()
        dg.add_uint16(CLIENT_HELLO)
        dg.add_bool(False)                     # not resuming a session
        dg.add_uint64(self.connectionId)       # any random number, 0 = "don't care"
        dg.add_uint32(self.get_dc_file().get_hash())
        dg.add_string(version_string)
        self.send(dg)

    def handleHeartbeatReply(self, di):
        self.resumeToken = di.get_uint64()
