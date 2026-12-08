from direct.distributed.DistributedObject import DistributedObject


class DistributedSign(DistributedObject):
    """Client side of the sign."""

    def __init__(self, cr):
        DistributedObject.__init__(self, cr)
        self.text = ''

    def setMessage(self, text):
        self.text = text
        messenger.send('signChanged', [text])
