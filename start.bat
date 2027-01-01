@echo off
cd /d "%~dp0"
echo 数据看板: http://127.0.0.1:8765/
echo 手机同一 Wi-Fi 访问: 启动后看下方提示的局域网地址（http://192.168.x.x:8765/）
echo 按 Ctrl+C 结束服务
python backend\app.py 8765
pause
