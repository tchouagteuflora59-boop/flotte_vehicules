from flotv.network.probe import NetworkProbe


def test_simulated_modes():
    assert NetworkProbe("off").has_network() is False
    assert NetworkProbe("on").has_network() is True
    assert NetworkProbe("on").local_ip() == "127.0.0.1"
