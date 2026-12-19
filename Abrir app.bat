@echo off
cd /d "%~dp0"
echo Instalando/conferindo pacotes (so demora na primeira vez)...
python -m pip install -r requirements.txt --quiet --disable-pip-version-check
echo Abrindo o app no navegador...
python -m streamlit run app.py
pause
