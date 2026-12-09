"""Point d'entrée de flot_v.

Super Admin : python main.py --device superuser --sim-network off
Appareil N  : python main.py --device client1 --port 9001 --sim-network on
"""
import argparse
import sys
import time

from PySide6.QtWidgets import QApplication, QMessageBox

from flotv.config import DEFAULT_SERVER_PORT, DeviceSettings
from flotv.network.client import ApiClient, ApiError
from flotv.network.listener import DeviceListener
from flotv.network.probe import NetworkProbe
from flotv.ui import theme
from flotv.ui.dialogs import ClientSetup, LoginDialog, SuperAdminSetup
from flotv.ui.main_window import MainWindow


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="superuser", help="nom de l'appareil (un dossier de réglages par nom)")
    ap.add_argument("--port", type=int, default=0, help="port propre à cet appareil (simulation)")
    ap.add_argument("--server-port", type=int, default=DEFAULT_SERVER_PORT)
    ap.add_argument("--bind", default="127.0.0.1", help="adresse d'écoute du serveur (0.0.0.0 sur un vrai réseau)")
    ap.add_argument("--sim-network", choices=["on", "off", "auto"], default=None)
    return ap.parse_args()


def wait_for_server(api: ApiClient, seconds: int = 15) -> bool:
    for _ in range(seconds * 2):
        try:
            api.health()
            return True
        except ApiError:
            time.sleep(0.5)
    return False


def main() -> int:
    a = parse()
    app = QApplication(sys.argv)
    theme.apply(app)
    st = DeviceSettings.load(a.device, a.port)
    if not st.mode:  # premier lancement : le réseau décide du rôle de l'appareil
        if NetworkProbe(a.sim_network).has_network():
            st.server_port = a.server_port
            if not ClientSetup(st).exec():
                return 0
            st.mode = "client"
        else:
            st.server_port = a.server_port
            if not SuperAdminSetup(st).exec():
                return 0
            st.mode = "super_admin"
        st.save()

    server = None
    if st.mode == "super_admin":
        from flotv.server.runner import EmbeddedServer
        server = EmbeddedServer(a.bind, st.server_port)
        server.start()
        api = ApiClient("127.0.0.1", st.server_port)
    else:
        api = ApiClient(st.server_host, st.server_port)
    if not wait_for_server(api):
        QMessageBox.critical(None, "flot_v", f"Serveur injoignable ({api.base}).")
        return 1

    if st.device_port:  # cet appareil a sa propre adresse : il s'enregistre et écoute les notifications
        api.post("/devices/register", {"name": st.device, "host": st.device_host, "port": st.device_port})
        listener = DeviceListener(st.device_host, st.device_port)
    else:
        listener = None

    login = LoginDialog(api)
    if not login.exec():
        return 0
    win = MainWindow(api, login.user, st)
    if listener:
        listener.message.connect(win.notify)
    win.show()
    code = app.exec()
    if server:
        server.stop()
    return code


if __name__ == "__main__":
    sys.exit(main())
