@echo off
echo ========================================
echo   AutoKS 打包脚本
echo ========================================
echo.

:: 检查 PyInstaller
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo [安装] PyInstaller...
    pip install -i https://pypi.tuna.tsinghua.edu.cn/simple PyInstaller
)

echo [打包] 开始打包...
python -m PyInstaller build.spec --clean --noconfirm

if errorlevel 1 (
    echo [错误] 打包失败！
    pause
    exit /b 1
)

echo.
echo [完成] 打包成功！
echo 输出目录: dist\AutoKS.exe
echo.
pause
