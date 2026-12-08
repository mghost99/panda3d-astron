from direct.distributed.DistributedObjectGlobalUD import DistributedObjectGlobalUD

# These come from the cluster config (see astrond.yml).
CLIENT_STATE_ESTABLISHED = 2
WORLD_ID = 1000
SIGN_ZONE = 1


class LoginManagerUD(DistributedObjectGlobalUD):
    """Lets a client in. This is where you would check a password or a token."""

    def login(self, name):
        # The sender of the message is the client's own channel.
        client = self.air.getMsgSender()

        if not name:
            self.sendUpdateToChannel(client, 'loginResponse', [0, 'Please pick a name.'])
            return

        self.notify.info('%s logged in on channel %d' % (name, client))

        # Answer first, then let them in.
        self.sendUpdateToChannel(client, 'loginResponse', [1, 'Welcome, %s!' % name])

        # Move the client agent from ANONYMOUS to ESTABLISHED...
        self.air.setClientState(client, CLIENT_STATE_ESTABLISHED)

        # ...and open an interest for them, so the sign shows up.
        self.air.clientAddInterest(client, 1, WORLD_ID, SIGN_ZONE)
