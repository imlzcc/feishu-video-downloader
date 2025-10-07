@echo off
chcp 65001 >nul
echo 飞书视频下载器 - 安装脚本
echo ================================
echo.

echo 正在检查 Python 环境...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 Python，请先安装 Python 3.7 或更高版本
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [OK] Python 环境检查通过
echo.

echo 正在安装依赖包...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] 依赖包安装失败
    pause
    exit /b 1
)

echo [OK] 依赖包安装完成
echo.

echo 正在运行测试...
python test_app.py
if %errorlevel% neq 0 (
    echo [WARNING] 测试未完全通过，但程序可能仍可正常运行
) else (
    echo [OK] 所有测试通过
)

echo.
echo 安装完成！
echo 运行 run.bat 启动程序
echo.
pause
