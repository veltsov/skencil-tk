# Sketch.Lib.util.ghostscript_command and the run_gs family (the GS
# environment variable support).


import shutil

import pytest

import testsupport


def test_default(monkeypatch):
    from Sketch.Lib.util import ghostscript_command
    monkeypatch.delenv('GS', raising=False)
    assert ghostscript_command() == 'gs'


def test_env_override(monkeypatch):
    from Sketch.Lib.util import ghostscript_command
    monkeypatch.setenv('GS', '/opt/gs/bin/skgs')
    assert ghostscript_command() == '/opt/gs/bin/skgs'


def test_env_override_path_with_spaces(monkeypatch):
    from Sketch.Lib.util import ghostscript_command
    monkeypatch.setenv('GS', '/opt/my gs/bin/skgs')
    assert ghostscript_command() == '/opt/my gs/bin/skgs'


def test_env_override_empty_means_unset(monkeypatch):
    from Sketch.Lib.util import ghostscript_command
    monkeypatch.setenv('GS', '')
    assert ghostscript_command() == 'gs'


def test_run_gs_output_version():
    # run_gs_output against the real interpreter, when one is available
    from Sketch.Lib.util import ghostscript_command, run_gs_output
    if shutil.which(ghostscript_command()) is None:
        pytest.skip('no ghostscript interpreter available')
    status, output = run_gs_output(['--version'])
    assert status == 0
    assert output.strip()


def _gs_command_or_skip():
    # gs_command is newer than the baseline build of --record
    from Sketch.Lib import util
    if not hasattr(util, 'gs_command'):
        pytest.skip('build without util.gs_command')
    return util


def test_gs_command_common_options(monkeypatch):
    util = _gs_command_or_skip()
    monkeypatch.setenv('GS', '/opt/gs/bin/skgs')
    assert util.gs_command(['-sDEVICE=png16m']) == \
        ['/opt/gs/bin/skgs'] + util.GS_OPTIONS + ['-sDEVICE=png16m']
    assert util.gs_command(['-v'], common=False) == ['/opt/gs/bin/skgs', '-v']
    assert '-dNOPLATFONTS' in util.GS_OPTIONS
    assert '-dAutoRotatePages=/None' in util.GS_OPTIONS
    # the tests rasterize with the same options
    assert testsupport.GS_OPTIONS == util.GS_OPTIONS


def test_run_gs_output_banner_without_common_options():
    # the version banner (latextext's pstoedit check) needs no -q
    util = _gs_command_or_skip()
    if shutil.which(util.ghostscript_command()) is None:
        pytest.skip('no ghostscript interpreter available')
    status, output = util.run_gs_output(['-v'], common=False)
    assert status == 0
    assert 'Ghostscript' in output


def test_run_gs_font_alias():
    # a disk font registered under a second name, as in Grace's EPS
    # output; fails with /invalidaccess in definefont on ghostscript
    # 10.08 unless platform fonts are disabled (GS_OPTIONS)
    util = _gs_command_or_skip()
    if shutil.which(util.ghostscript_command()) is None:
        pytest.skip('no ghostscript interpreter available')
    status, output = util.run_gs_output(
        ['-dNODISPLAY', '-c',
         '/Times-Roman findfont dup /FontName get findfont '
         '/SkTestAlias exch definefont pop (alias-ok) = quit'])
    assert status == 0, output
    assert 'alias-ok' in output
