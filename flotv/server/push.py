import socket


def notify(host: str, port: int, message: str) -> None:
    """Envoie une notification à un appareil (son adresse = host:port)."""
    try:
        with socket.create_connection((host, port), timeout=0.5) as c:
            c.sendall((message + "\n").encode())
    except OSError:
        pass
