"""DOCX-only Convert → PDF submenu for Nautilus 3/4."""
from pathlib import Path
import subprocess
from gi.repository import GObject, Gio, Nautilus


class GlassDocxPdf(GObject.GObject,Nautilus.MenuProvider):
    def get_file_items(self,*args):
        files=args[-1]
        if len(files)!=1 or files[0].is_directory():return []
        path=Gio.File.new_for_uri(files[0].get_uri()).get_path()
        if not path or Path(path).suffix.lower()!='.docx':return []
        item=Nautilus.MenuItem(name='GlassDocxPdf::convert',label='Convert',
                              tip='Convert this document',icon='document-save-as-symbolic')
        submenu=Nautilus.Menu()
        pdf=Nautilus.MenuItem(name='GlassDocxPdf::pdf',label='PDF',
                             tip='Create a PDF beside this DOCX, leaving the original unchanged',
                             icon='application-pdf-symbolic')
        pdf.connect('activate',self.activate,path)
        submenu.append_item(pdf);item.set_submenu(submenu)
        return [item]

    def activate(self,item,path):
        app=Path.home()/'.local/share/glass-docx-pdf/app.py'
        subprocess.Popen(['/usr/bin/python3',str(app),'--source',path],
                         start_new_session=True,close_fds=True)
