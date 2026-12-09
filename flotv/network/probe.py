"""Détection du réseau local, avec un mode simulé pour tester sur une seule machine."""
import os
import socket


class NetworkProbe:
    """mode : 'off' = simule l'absence de réseau, 'on' = simule un réseau (boucle locale), 'auto' = vraie détection."""

    def __init__(self, mode: str | None = None):
        self.mode = (mode or os.getenv("FLOTV_SIM_NETWORK", "auto")).lower()

    def local_ip(self) -> str | None:
        if self.mode == "on":
            return "127.0.0.1"
        try:  # aucun paquet envoyé : on lit juste l'adresse de l'interface choisie par l'OS
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("10.255.255.255", 1))
                ip = s.getsockname()[0]
            return None if ip.startswith("127.") else ip
        except OSError:
            return None

    def has_network(self) -> bool:
        return self.mode != "off" and self.local_ip() is not None
