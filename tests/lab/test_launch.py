import socket

from aura_proto.lab.launch import find_port


def test_launcher_finds_free_loopback_port_without_disturbing_existing_service():
    with socket.socket() as opened:
        opened.bind(("127.0.0.1", 0))
        current = opened.getsockname()[1]
        port = find_port(current)
        assert port != current and 1024 <= port <= 65535
        with socket.socket() as another:
            another.bind(("127.0.0.1", port))
