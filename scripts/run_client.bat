@echo off
rem Usage : scripts\run_client.bat 1  -> appareil "client1" sur le port 9001
set N=%1
if "%N%"=="" set N=1
set /a P=9000+%N%
cd /d "%~dp0.."
python main.py --device client%N% --port %P% --sim-network on
