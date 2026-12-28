"""Check the installed BFEE package without opening a Qt window."""

import os
import runpy
import shutil
import sys
import sysconfig
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import BFEE2
from BFEE2 import gui


def check_launcher(name, legacy):
    script = Path(sysconfig.get_path('scripts')) / name
    if not script.is_file() or not os.access(script, os.X_OK):
        raise AssertionError(f'Missing or non-executable launcher: {script}')
    # runpy ignores the shebang. Check the interpreter after conda relocation.
    if os.name == 'posix':
        header = script.read_bytes().partition(b'\n')[0]
        command = os.fsdecode(header[2:]).split()
        if (not header.startswith(b'#!') or header.endswith(b'\r') or not command
                or not os.path.isabs(command[0]) or not shutil.which(command[0])):
            raise AssertionError(f'Invalid launcher interpreter in {script}: {header!r}')
        if command[0] == '/usr/bin/env' and (len(command) != 2 or not shutil.which(command[1])):
            raise AssertionError(f'Unresolvable launcher interpreter in {script}: {header!r}')

    # Exercise the installed script and real main(), but not the Qt event loop.
    with ExitStack() as stack:
        window = stack.enter_context(patch.object(gui, 'mainUI'))
        if legacy:
            app = stack.enter_context(patch('PySide6.QtWidgets.QApplication'))
        else:
            from BFEE2 import launcher

            app = stack.enter_context(patch.object(launcher, 'QApplication'))
            main = stack.enter_context(patch.object(launcher, 'main', wraps=launcher.main))
        app.return_value.exec.return_value = 0
        try:
            runpy.run_path(str(script), run_name='__main__')
        except SystemExit as exc:
            if exc.code not in (None, 0):
                raise AssertionError(f'{name} exited with {exc.code}') from exc
        if not legacy:
            main.assert_called_once_with()
        window.assert_called_once_with()
        app.return_value.exec.assert_called_once_with()


def check_resources(legacy):
    root = Path(BFEE2.__file__).parent
    required = [
        'icon/icon.png', 'doc/Doc.pdf',
        'styles/candy_pop.qss', 'styles/forest_night.qss', 'styles/modern_dark.qss',
        'styles/modern_light.qss', 'styles/ocean_blue.qss',
        'templates_namd/fep.tcl', 'templates_namd/fep_lddm.tcl',
        'templates_namd/solvate.tcl', 'templates_namd/solvate_mem.tcl',
        'templates_namd/updateCenters.py',
        'templates_readme/Readme_Gromacs_Geometrical.txt',
        'templates_readme/Readme_NAMD_Alchemical.txt',
        'templates_readme/Readme_NAMD_Geometrical.txt',
        'templates_gromacs/find_min_max.awk',
        'templates_gromacs/001.readme.template',
        'templates_gromacs/007_min.mdp.template',
    ]
    if not legacy:
        required.append('templates_readme/Readme_Amber_Membrane_Gromacs.txt')
    for step in range(9):
        for kind in ('colvars', 'generate_tpr_sh', 'mdp'):
            required.append(f'templates_gromacs/{step:03d}.{kind}.template')
    for step in ('007_eq', '008_eq'):
        for kind in ('colvars', 'generate_tpr_sh'):
            required.append(f'templates_gromacs/{step}.{kind}.template')
    missing = [name for name in required if not (root / name).is_file() or not (root / name).stat().st_size]
    if missing:
        raise AssertionError(f'Missing or empty BFEE resources: {missing}')


if __name__ == '__main__':
    legacy = sys.argv[1] == 'legacy'
    check_resources(legacy)
    check_launcher('BFEE2Gui.py', legacy)
    if not legacy:
        check_launcher('BFEE3Gui.py', legacy)
        for command in ('bfee2', 'bfee3', 'bfee2gui', 'bfee3gui'):
            if os.name == 'posix':
                check_launcher(command, legacy)
            elif not (Path(sysconfig.get_path('scripts')) / f'{command}.exe').is_file():
                raise AssertionError(f'Missing command: {command}.exe')
