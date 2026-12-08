from direct.distributed.DistributedObjectAI import DistributedObjectAI


class DistributedSignAI(DistributedObjectAI):
    """Server side of the sign. The AI owns it and is the only one who edits it."""

    def __init__(self, air):
        DistributedObjectAI.__init__(self, air)
        self.text = ''

    def setMessage(self, text):
        self.text = text

    def getMessage(self):
        return self.text

    def d_setMessage(self, text):
        self.sendUpdate('setMessage', [text])

    def b_setMessage(self, text):
        self.setMessage(text)
        self.d_setMessage(text)
