from direct.distributed.DistributedObjectGlobal import DistributedObjectGlobal


class LoginManager(DistributedObjectGlobal):
    """Client side of the login service."""

    def login(self, name):
        self.sendUpdate('login', [name])

    def loginResponse(self, ok, message):
        # Tell whoever is waiting. The example client listens for this.
        messenger.send('loginResponse', [ok, message])
