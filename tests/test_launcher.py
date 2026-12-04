"""`hf-studio start`: la UI caída detiene todo y el cierre limpia su grupo de procesos."""

import http.server
import os
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

from hf_studio import cli, launcher


def _ui(code: str) -> launcher.UI:
    """Una UI de mentira: python en vez de pnpm, con el mismo grupo o job que la de verdad."""
    ui = launcher.UI.__new__(launcher.UI)
    ui.stopping, ui.job = threading.Event(), None
    flags = {"start_new_session": True} if os.name != "nt" else {}
    ui.proc = subprocess.Popen([sys.executable, "-c", code], **flags)
    return ui


@pytest.mark.parametrize("exit_code", [0, 3])
def test_a_ui_that_exits_on_its_own_stops_the_api(monkeypatch, exit_code):
    raised = []
    monkeypatch.setattr(launcher.signal, "raise_signal", raised.append)
    crashed = threading.Event()
    _ui(f"raise SystemExit({exit_code})").watch(crashed)
    assert crashed.is_set() and raised == [signal.SIGINT]


def test_a_ui_we_stopped_is_not_a_crash(monkeypatch):
    monkeypatch.setattr(launcher.signal, "raise_signal", lambda s: pytest.fail("stopped the API"))
    ui = _ui("import time; time.sleep(30)")
    crashed = threading.Event()
    watcher = threading.Thread(target=ui.watch, args=(crashed,))
    watcher.start()
    ui.stop()
    watcher.join(10)
    assert not crashed.is_set()


@pytest.mark.skipif(os.name == "nt", reason="grupos de procesos POSIX")
def test_stop_cleans_the_group_even_if_the_parent_already_exited(tmp_path):
    pid_file = tmp_path / "child.pid"
    child = "import time; time.sleep(60)"
    ui = _ui(
        "import subprocess, sys;"
        f"p = subprocess.Popen([sys.executable, '-c', {child!r}]);"
        f"open({str(pid_file)!r}, 'w').write(str(p.pid))"
    )
    ui.proc.wait()
    pid = int(pid_file.read_text(encoding="utf-8"))
    ui.stop()  # el hijo vivía en el grupo: killpg lo cierra
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    pytest.fail("the UI child is still alive")


@pytest.mark.skipif(os.name != "nt", reason="Job Object de Windows")
def test_windows_job_closes_children_even_after_the_parent_exited(tmp_path, monkeypatch):
    """La UI real (creada suspendida y metida al job antes de correr) con python haciendo de pnpm."""
    pid_file = tmp_path / "child.pid"
    child = "import time; time.sleep(60)"
    script = tmp_path / "fake_pnpm.py"
    script.write_text(
        "import subprocess, sys\n"
        f"p = subprocess.Popen([sys.executable, '-c', {child!r}])\n"
        f"open({str(pid_file)!r}, 'w').write(str(p.pid))\n"
    )
    real_popen = subprocess.Popen
    monkeypatch.setattr(
        launcher.subprocess, "Popen", lambda cmd, **kw: real_popen([sys.executable, str(script)], **kw)
    )
    ui = launcher.UI("pnpm")
    assert ui.job is not None
    ui.proc.wait(20)  # el padre ya salió; el hijo sigue vivo dentro del job
    pid = pid_file.read_text(encoding="utf-8")
    ui.stop()
    time.sleep(1)
    alive = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, check=False)
    assert pid not in alive.stdout


def test_start_fails_cleanly_when_the_ui_cannot_start(monkeypatch, capsys):
    def broken(pnpm, port, api_url):
        raise OSError("could not resume the web UI process 42")

    monkeypatch.setattr(launcher, "UI", broken)
    monkeypatch.setattr(launcher, "is_studio_api", lambda port: False)
    monkeypatch.setattr(launcher, "running_ui", lambda: None)
    monkeypatch.setattr(launcher, "free_port", lambda port, taken=(): port)
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0}))
    assert launcher.start(api_only=False, setup_ok=lambda: 0) == 1
    assert "could not resume" in capsys.readouterr().err


def test_a_port_held_by_another_program_moves_to_the_next_free_one():
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert not launcher.port_free(port)
        moved = launcher.free_port(port)
        assert moved is not None and moved > port and launcher.port_free(moved)
        # La UI no toma el puerto que ya eligió la API.
        assert launcher.free_port(moved, taken=(moved,)) not in (None, moved)


def test_another_server_on_the_api_port_is_not_mistaken_for_hf_studio():
    class Other(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *args):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Other) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            assert not launcher.is_studio_api(server.server_address[1])
        finally:
            server.shutdown()


def test_start_moves_both_servers_when_their_ports_are_taken(monkeypatch, capsys):
    started = {}

    class FakeUI:
        def __init__(self, pnpm, port, api_url):
            started.update(ui_port=port, api_url=api_url)

        def watch(self, crashed):
            pass

        def stop(self):
            pass

    monkeypatch.setattr(launcher, "UI", FakeUI)
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setattr(launcher, "is_studio_api", lambda port: False)
    monkeypatch.setattr(launcher, "running_ui", lambda: None)
    monkeypatch.setattr(launcher, "free_port", lambda port, taken=(): port + 1)
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0}))
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: started.update(api_port=port))
    assert launcher.start(api_only=False, setup_ok=lambda: 0) == 0
    assert started == {"ui_port": 3001, "api_url": "http://127.0.0.1:8788", "api_port": 8788}
    out = capsys.readouterr().out
    assert "Port 3000 is used by another program" in out and "http://localhost:3001" in out


def test_an_api_only_start_does_not_launch_a_second_api(monkeypatch, capsys):
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setattr(launcher, "is_studio_api", lambda port: True)
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: pytest.fail("started a second API"))
    assert launcher.start(api_only=True, setup_ok=lambda: 0) == 0
    assert "already running" in capsys.readouterr().out


def test_a_running_api_is_reused_and_only_the_ui_starts(monkeypatch, capsys):
    started = {}

    class FakeUI:
        def __init__(self, pnpm, port, api_url):
            started.update(ui_port=port, api_url=api_url)

        def watch(self, crashed):
            pass

        def stop(self):
            started["stopped"] = True

    monkeypatch.setattr(launcher, "UI", FakeUI)
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setattr(launcher, "is_studio_api", lambda port: True)
    monkeypatch.setattr(launcher, "running_ui", lambda: None)
    monkeypatch.setattr(launcher, "free_port", lambda port, taken=(): port + 1)

    def ctrl_c(seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(launcher.time, "sleep", ctrl_c)
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0}))
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: pytest.fail("started a second API"))
    assert launcher.start(api_only=False, setup_ok=lambda: 0) == 0
    assert started == {"ui_port": 3001, "api_url": "http://127.0.0.1:8787", "stopped": True}
    assert "starting only the web UI" in capsys.readouterr().out


def test_a_running_ui_is_read_from_the_next_dev_lock(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.setup, "ROOT", tmp_path)
    assert launcher.running_ui() is None  # sin lock
    lock = tmp_path / "web" / ".next" / "dev" / "lock"
    lock.parent.mkdir(parents=True)
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        lock.write_text(f'{{"pid": 1, "port": {port}, "appUrl": "http://localhost:{port}"}}')
        assert launcher.running_ui() == f"http://localhost:{port}"
    assert launcher.running_ui() is None  # lock viejo: nadie escucha en ese puerto
    lock.write_text("not json")
    assert launcher.running_ui() is None


def test_nothing_starts_when_api_and_ui_are_already_running(monkeypatch, capsys):
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setattr(launcher, "is_studio_api", lambda port: True)
    monkeypatch.setattr(launcher, "running_ui", lambda: "http://localhost:3207")
    monkeypatch.setattr(launcher, "UI", lambda *a: pytest.fail("started a second UI"))
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0}))
    assert launcher.start(api_only=False, setup_ok=lambda: 0) == 0
    assert "already running: http://localhost:3207" in capsys.readouterr().out


def test_a_running_ui_without_api_starts_only_the_api(monkeypatch, capsys):
    ran = []
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setattr(launcher, "is_studio_api", lambda port: False)
    monkeypatch.setattr(launcher, "running_ui", lambda: "http://localhost:3207")
    monkeypatch.setattr(launcher, "free_port", lambda port, taken=(): port)
    monkeypatch.setattr(launcher, "UI", lambda *a: pytest.fail("started a second UI"))
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0}))
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: ran.append(port))
    assert launcher.start(api_only=False, setup_ok=lambda: 0) == 0
    assert ran == [8787] and "starting only the API" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "nt", reason="Job Object de Windows")
def test_a_ui_that_cannot_be_resumed_is_killed(monkeypatch):
    def fail(self, pid):
        raise OSError("could not resume")

    monkeypatch.setattr(launcher._WindowsJob, "resume", fail)
    real_popen = subprocess.Popen
    procs = []
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda cmd, **kw: (
            procs.append(real_popen([sys.executable, "-c", "import time; time.sleep(60)"], **kw)) or procs[-1]
        ),
    )
    with pytest.raises(OSError):
        launcher.UI("pnpm")
    assert procs[0].poll() is not None  # no quedó suspendido


def _fake_checks(monkeypatch, results: dict[str, bool | None]):
    """`_check_provider` de mentira: {variable: valid}; las variables con valor se ponen en el entorno."""
    from hf_studio.providers.base import KeyCheck

    for name in ("HF_API_KEY", "HF_API_KEY_ID", "HF_API_KEY_SECRET", "APIMART_API_KEY", "KIE_API_KEY",
                 "ELEVENLABS_API_KEY"):  # fmt: skip
        monkeypatch.setenv(name, "")
    for name in results:
        monkeypatch.setenv(name, "some-key")

    async def check(cls, key=None):
        return KeyCheck(results.get(cls.env_var), message="checked")

    monkeypatch.setattr(cli, "_check_provider", check)
    cli.get_settings.cache_clear()


@pytest.mark.parametrize(
    ("results", "code"),
    [
        ({"HF_API_KEY": None}, 0),  # Higgsfield no responde: arranca igual
        ({"KIE_API_KEY": True}, 0),  # solo KIE: basta
        ({"APIMART_API_KEY": True, "HF_API_KEY": False}, 0),  # una rechazada, otra buena: arranca sin ella
        ({"ELEVENLABS_API_KEY": None}, 0),  # solo audio
        ({"HF_API_KEY": False}, 1),  # la única clave fue rechazada
        ({}, 1),  # ninguna clave
    ],
)
def test_setup_needs_one_working_key_from_any_provider(monkeypatch, tmp_path, results, code):
    from hf_studio import setup

    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setattr(setup, "ensure_env", lambda interactive, validate: True)
    _fake_checks(monkeypatch, results)
    done = []

    async def fake_session(fn):
        done.append(fn)

    monkeypatch.setattr(cli, "_with_session", fake_session)
    monkeypatch.chdir(tmp_path)
    try:
        assert cli._setup(interactive=False) == code
        assert done == ([setup.ensure_ui_key] if code == 0 else [])
    finally:
        cli.get_settings.cache_clear()


def test_a_rejected_saved_key_is_asked_again_in_a_terminal(monkeypatch, tmp_path):
    from hf_studio import setup
    from hf_studio.providers.base import KeyCheck

    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setattr(setup, "ENV", tmp_path / ".env")
    (tmp_path / ".env").write_text("KIE_API_KEY=wrong-key\n")
    for name in ("HF_API_KEY", "HF_API_KEY_ID", "HF_API_KEY_SECRET", "APIMART_API_KEY", "KIE_API_KEY",
                 "ELEVENLABS_API_KEY"):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(setup, "ensure_env", lambda interactive, validate: True)

    async def check(cls, key=None):
        current = key or setup.read_env(tmp_path / ".env").get(cls.env_var)
        return KeyCheck(current == "good-key")

    monkeypatch.setattr(cli, "_check_provider", check)
    monkeypatch.setattr(setup, "masked_input", lambda prompt: "good-key")

    async def fake_session(fn):
        return None

    monkeypatch.setattr(cli, "_with_session", fake_session)
    monkeypatch.chdir(tmp_path)
    cli.get_settings.cache_clear()
    try:
        assert cli._setup(interactive=True) == 0
    finally:
        cli.get_settings.cache_clear()
    assert setup.read_env(tmp_path / ".env")["KIE_API_KEY"] == "good-key"


def _fake_ffmpeg(folder, filters: str):
    """ffmpeg y ffprobe de mentira que responden `-filters` con el texto dado."""
    folder.mkdir(parents=True)
    for name in ("ffmpeg", "ffprobe"):
        exe = folder / name
        exe.write_text(f"#!/bin/sh\necho '{filters}'\n")
        exe.chmod(0o755)
    return folder


@pytest.mark.skipif(os.name == "nt", reason="ejecutables de shell")
def test_macos_puts_homebrew_ffmpeg_full_first_even_if_it_is_already_in_path(monkeypatch, tmp_path, capsys):
    plain = _fake_ffmpeg(tmp_path / "plain", " ..C volume  A->A")
    full = _fake_ffmpeg(tmp_path / "full", " ..C rubberband  A->A")
    monkeypatch.setattr(launcher.sys, "platform", "darwin")
    monkeypatch.setattr(launcher, "BREW_FFMPEG_FULL", (str(full),))
    monkeypatch.setenv("PATH", os.pathsep.join([str(plain), str(full), "/usr/bin", "/bin"]))
    launcher.check_ffmpeg()
    assert launcher.shutil.which("ffmpeg") == str(full / "ffmpeg")
    assert launcher.shutil.which("ffprobe") == str(full / "ffprobe")
    assert os.environ["PATH"].split(os.pathsep).count(str(full)) == 1
    assert capsys.readouterr().out == ""


def test_warns_when_ffmpeg_has_no_rubberband(monkeypatch, capsys):
    monkeypatch.setattr(launcher.sys, "platform", "darwin")
    monkeypatch.setattr(launcher, "BREW_FFMPEG_FULL", ())
    monkeypatch.setattr(launcher.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": " ... volume A->A"})
    )
    launcher.check_ffmpeg()
    assert "brew install ffmpeg-full" in capsys.readouterr().out


def _cloud_env(monkeypatch, tmp_path, password="una-clave-larga-1"):
    server = tmp_path / "server.js"
    server.write_text("")
    monkeypatch.setattr(launcher, "STANDALONE_SERVER", server)
    monkeypatch.setattr(launcher.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(launcher, "check_ffmpeg", lambda: None)
    monkeypatch.setenv("STUDIO_PASSWORD", password)
    return server


@pytest.mark.parametrize("password", ["", "corta"])
def test_cloud_refuses_to_start_without_a_long_password(monkeypatch, tmp_path, capsys, password):
    _cloud_env(monkeypatch, tmp_path, password)
    prepared = []
    assert launcher.cloud(lambda: prepared.append(1)) == 1
    assert not prepared  # ni siquiera rota la clave de la UI
    assert "STUDIO_PASSWORD" in capsys.readouterr().err


def test_cloud_stops_when_the_key_check_fails(monkeypatch, tmp_path):
    _cloud_env(monkeypatch, tmp_path)
    started = []
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **k: started.append(a))
    assert launcher.cloud(lambda: None) == 1
    assert not started


def test_cloud_gives_the_ui_its_key_but_not_the_provider_keys(monkeypatch, tmp_path):
    server = _cloud_env(monkeypatch, tmp_path)
    for name in ("HF_API_KEY", "KIE_API_KEY", "ELEVENLABS_API_KEY", "HF_API_KEY_SECRET"):
        monkeypatch.setenv(name, "secreto")
    monkeypatch.setenv("PORT", "8080")
    seen = {}

    class FakeUI:
        def __init__(self, cmd, cwd, env):
            seen.update(cmd=cmd, cwd=cwd, env=env)

        def wait(self, timeout=None):
            return 0  # la UI "sale" enseguida: el vigilante detiene la API

        def poll(self):
            return 0

    monkeypatch.setattr(launcher.subprocess, "Popen", FakeUI)
    raised = []
    monkeypatch.setattr(launcher.signal, "raise_signal", raised.append)
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: time.sleep(0.2))
    assert launcher.cloud(lambda: "hfs_ui") == 1  # la UI cayó: es un fallo
    env = seen["env"]
    assert seen["cmd"][1] == str(server) and env["HF_STUDIO_TOKEN"] == "hfs_ui"
    assert env["HOSTNAME"] == "0.0.0.0" and env["PORT"] == "8080" and env["STUDIO_PASSWORD"]
    assert not any(k.endswith("_API_KEY") or k == "HF_API_KEY_SECRET" for k in env)
    assert raised == [signal.SIGINT]


@pytest.mark.skipif(os.name == "nt", reason="SIGTERM de POSIX")
def test_cloud_closes_the_ui_in_order_on_sigterm(monkeypatch, tmp_path):
    _cloud_env(monkeypatch, tmp_path)
    calls = []

    class FakeUI:
        def __init__(self, *a, **k):
            self.done = threading.Event()

        def wait(self, timeout=None):
            self.done.wait(timeout)
            return 0

        def poll(self):
            return 0 if self.done.is_set() else None

        def terminate(self):
            calls.append("terminate")
            self.done.set()

    monkeypatch.setattr(launcher.subprocess, "Popen", FakeUI)
    monkeypatch.setattr(
        launcher.signal, "raise_signal", lambda s: None
    )  # el vigilante de la UI no interviene
    import uvicorn

    # Como uvicorn: atiende SIGTERM y al salir lo vuelve a emitir con el manejador anterior.
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: os.kill(os.getpid(), signal.SIGTERM))
    before = signal.getsignal(signal.SIGTERM)
    assert launcher.cloud(lambda: "hfs_ui") == 0
    assert calls == ["terminate"]
    assert signal.getsignal(signal.SIGTERM) is before


@pytest.mark.parametrize(
    ("results", "ready"), [({"KIE_API_KEY": True}, True), ({"HF_API_KEY": False}, False)]
)
def test_cloud_starts_with_any_working_key(monkeypatch, tmp_path, results, ready):
    from hf_studio import setup

    _fake_checks(monkeypatch, results)
    monkeypatch.chdir(tmp_path)

    async def fake_session(fn):
        return "hfs_ui"

    monkeypatch.setattr(cli, "_with_session", fake_session)
    try:
        assert (cli._cloud_prepare() == "hfs_ui") is ready
    finally:
        cli.get_settings.cache_clear()
    assert setup.NO_KEYS  # el mensaje que ve quien no puso ninguna
