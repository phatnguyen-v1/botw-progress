import threading

import pytest

from botw_progress import server
from botw_progress.server import Lan, State, markers_editable, post_allowed


class RecordingState(State):
    """A State without its constructor (which reads the config and the built data) that records setup, not runs it."""

    def __init__(self, install, ready):
        self.install = install
        self.is_ready = ready
        self.started = []

    def ready(self):
        return self.is_ready

    def start_setup(self, folder):
        self.started.append(folder)
        return {'path': folder}


def test_rebuild_runs_setup_again_with_the_folder_already_set_up():
    state = RecordingState({'path': '/games/savagewind', 'game': True}, ready=True)

    state.rebuild()

    assert state.started == ['/games/savagewind']


@pytest.mark.parametrize(('install', 'ready'), [(None, False), ({'path': '/games/savagewind'}, False)])
def test_rebuild_before_setup_is_refused(install, ready):
    state = RecordingState(install, ready)

    with pytest.raises(ValueError, match='Set up the app first'):
        state.rebuild()
    assert state.started == []


ON = {'lan_markers': True}


def test_this_device_may_change_anything():
    assert post_allowed('/api/setup/rebuild', remote=False, cfg={})
    assert post_allowed('/api/markers', remote=False, cfg={})


def test_other_devices_change_nothing_by_default():
    assert not post_allowed('/api/markers', remote=True, cfg={})
    assert not markers_editable(remote=True, cfg={})


def test_the_switch_lets_other_devices_save_markers():
    assert post_allowed('/api/markers', remote=True, cfg=ON)
    assert markers_editable(remote=True, cfg=ON)


@pytest.mark.parametrize(
    'path',
    [
        '/api/setup/rebuild',
        '/api/setup/apply',
        '/api/game/start',
        '/api/teleport',
        '/api/lan',
        '/api/master-mode',
        '/api/quit',
    ],
)
def test_the_switch_opens_nothing_but_markers(path):
    assert not post_allowed(path, remote=True, cfg=ON)


def test_only_a_real_true_turns_it_on():
    assert not post_allowed('/api/markers', remote=True, cfg={'lan_markers': 'yes'})
    assert not markers_editable(remote=True, cfg={'lan_markers': 1})


class FakeServer:
    def __init__(self, address, _handler):
        self.ip = address[0]
        self.closed = threading.Event()

    def serve_forever(self):
        pass

    def shutdown(self):
        pass

    def server_close(self):
        self.closed.set()


@pytest.fixture
def lan(monkeypatch):
    """The phone view turned on at 10.64.0.5, with servers that open no port."""
    for name in ('srv', 'url', 'error'):
        monkeypatch.setattr(Lan, name, None)
    monkeypatch.setattr(server, 'Server', FakeServer)
    monkeypatch.setattr(server, 'lan_address', lambda _current=None: '10.64.0.5')
    Lan.start(RecordingState(None, ready=True))
    return Lan


@pytest.mark.parametrize('address', ['10.64.0.5', None])
def test_the_phone_view_stays_while_its_address_does_or_the_network_is_gone(lan, monkeypatch, address):
    before = lan.srv
    monkeypatch.setattr(server, 'lan_address', lambda _current=None: address)

    lan.follow_network(RecordingState(None, ready=True))

    assert lan.srv is before


def test_the_phone_view_moves_to_the_new_address(lan, monkeypatch):
    before = lan.srv
    monkeypatch.setattr(server, 'lan_address', lambda _current=None: '192.168.1.22')

    lan.follow_network(RecordingState(None, ready=True))

    assert lan.srv.ip == '192.168.1.22'
    assert '192.168.1.22' in lan.url
    assert before.closed.wait(5)


def test_a_phone_view_that_is_off_stays_off(lan):
    lan.stop()

    lan.follow_network(RecordingState(None, ready=True))

    assert lan.srv is None
