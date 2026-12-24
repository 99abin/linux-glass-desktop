#!/usr/bin/python3
"""Install the DOCX conversion action into the current user's Files menus."""
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parent

def install():
    target=Path.home()/'.local/share/glass-docx-pdf'
    target.mkdir(parents=True,exist_ok=True)
    for name in ['app.py','conversion.py']:shutil.copy2(ROOT/name,target/name)
    extension=Path.home()/'.local/share/nautilus-python/extensions/glass-docx-pdf.py'
    extension.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'nautilus-docx-pdf.py',extension)
    print('Installed Convert → PDF for local DOCX files. Reload Files to activate it.')

if __name__=='__main__':install()
