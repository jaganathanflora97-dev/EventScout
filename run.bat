@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
python confs.py >> log.txt 2>&1
python foss.py >> log.txt 2>&1