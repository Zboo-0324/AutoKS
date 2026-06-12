# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for AutoKS

import sys
from pathlib import Path

block_cipher = None
root = Path(SPECPATH)

a = Analysis(
    [str(root / 'src' / 'main.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / 'config.ini'), '.'),
        (str(root / 'data'), 'data'),
    ],
    hiddenimports=[
        'PySide6', 'PySide6.QtWidgets', 'PySide6.QtCore', 'PySide6.QtGui',
        'qfluentwidgets', 'DrissionPage', 'loguru', 'PIL',
        'src.core.auth', 'src.core.browser', 'src.core.publisher',
        'src.core.scheduler', 'src.core.product', 'src.core.selectors',
        'src.gui.main_window', 'src.gui.pages.home_page',
        'src.gui.pages.account_page', 'src.gui.pages.publish_page',
        'src.gui.pages.product_page', 'src.gui.pages.settings_page',
        'src.gui.components.account_card',
        'src.utils.database', 'src.utils.logger', 'src.utils.security',
        'src.video.processor', 'src.video.watermark', 'src.video.subtitle',
        'src.video.editor', 'src.ai.generator', 'src.config',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='AutoKS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 无控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(root / 'resources' / 'icons' / 'icon.ico'),
)
