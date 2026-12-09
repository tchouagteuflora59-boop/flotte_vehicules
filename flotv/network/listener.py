"""Écoute sur le port propre à l'appareil : reçoit les notifications du serveur."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QHostAddress, QTcpServer


class DeviceListener(QObject):
    message = Signal(str)

    def __init__(self, host: str, port: int, parent=None):
        super().__init__(parent)
        self.srv = QTcpServer(self)
        self.srv.newConnection.connect(self._new)
        self.ok = self.srv.listen(QHostAddress(host), port)

    def _new(self):
        while self.srv.hasPendingConnections():
            c = self.srv.nextPendingConnection()
            c.readyRead.connect(lambda c=c: self.message.emit(bytes(c.readAll()).decode().strip()))
            c.disconnected.connect(c.deleteLater)
