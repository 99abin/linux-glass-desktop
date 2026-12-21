from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import backend

class ValidationTests(unittest.TestCase):
    def test_music_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp); music=home/'Music'; music.mkdir()
            nested=music/'A playlist'/'Disc 1'; nested.mkdir(parents=True)
            sibling=home/'Music-backup'; sibling.mkdir()
            (music/'outside').symlink_to(sibling,target_is_directory=True)
            self.assertEqual(backend.music_folder(nested,home),nested)
            for path in [sibling,home,music/'outside']:
                with self.assertRaises(ValueError):backend.music_folder(path,home)

    def test_urls(self):
        for url in ['https://www.youtube.com/watch?v=123','https://youtu.be/123','https://www.youtube.com/playlist?list=abc']:
            self.assertEqual(backend.youtube_url(url),url)
        for url in ['file:///etc/passwd','https://youtube.com.evil.org/watch?v=a','https://user@youtube.com/watch?v=a','--exec touch bad','https://www.youtube.com/']:
            with self.assertRaises(ValueError):backend.youtube_url(url)

    def test_argument_boundaries(self):
        args=backend.command(Path('/tmp/A folder'), 'https://www.youtube.com/watch?v=123&list=abc')
        self.assertEqual(args[-2],'--')
        self.assertIn('--ignore-config',args)
        self.assertIn('--no-overwrites',args)
        self.assertEqual(args[args.index('--paths')+1],'/tmp/A folder')

class ConversionTests(unittest.TestCase):
    def test_real_download_conversion_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); web=base/'web';web.mkdir(); music=base/'Music';music.mkdir()
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=1',str(web/'tone.wav')],check=True)
            class Quiet(SimpleHTTPRequestHandler):
                def log_message(self,*args):pass
            http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(web)))
            threading.Thread(target=http.serve_forever,daemon=True).start()
            original=backend.command
            def local_command(folder,url):
                args=original(folder,url)
                args[-1]=f'http://127.0.0.1:{http.server_port}/tone.wav'
                return args
            try:
                for _ in range(2):
                    with patch.object(backend,'music_folder',return_value=music),patch.object(backend,'command',side_effect=local_command):
                        events=[]
                        backend.Download(music,'https://youtu.be/test').run(lambda name,data:events.append((name,data)))
                    self.assertEqual(events[-1][0],'complete',events)
                    self.assertEqual(events[-1][1]['count'],1)
                    self.assertTrue(any(name=='GLASS_POST' for name,data in events))
                    if _ == 0:
                        self.assertTrue(any(name=='GLASS_START' and data['title'] for name,data in events))
                files=list(music.glob('*.mp3'));self.assertEqual(len(files),1)
                codec=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=codec_name','-of','default=nw=1:nk=1',str(files[0])],text=True)
                self.assertEqual(codec.strip(),'mp3')
            finally:http.shutdown();http.server_close()

    def test_real_playlist_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);web=base/'web';web.mkdir();music=base/'Music';music.mkdir()
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=1',str(web/'one.wav')],check=True)
            (web/'two.wav').write_bytes((web/'one.wav').read_bytes())
            (web/'index.html').write_text('<html><title>Test playlist</title><video src="one.wav"></video><video src="two.wav"></video></html>')
            class Quiet(SimpleHTTPRequestHandler):
                def log_message(self,*args):pass
            http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(web)))
            threading.Thread(target=http.serve_forever,daemon=True).start()
            original=backend.command
            def local_command(folder,url):
                args=original(folder,url)
                args[-1]=f'http://127.0.0.1:{http.server_port}/index.html'
                return args
            try:
                with patch.object(backend,'music_folder',return_value=music),patch.object(backend,'command',side_effect=local_command):
                    events=[];job=backend.Download(music,'https://www.youtube.com/playlist?list=test')
                    job.run(lambda name,data:events.append((name,data)))
                    self.assertEqual(events[-1],('complete',{'count':2}),events)
                    starts=[data for name,data in events if name=='GLASS_START']
                    self.assertEqual([data['index'] for data in starts],[1,2])
                    self.assertEqual([data['count'] for data in starts],[2,2])
                    job=backend.Download(music,'https://www.youtube.com/playlist?list=test')
                    job.cancel();events=[]
                    job.run(lambda name,data:events.append((name,data)))
                    self.assertEqual(events[-1][0],'cancelled')
            finally:http.shutdown();http.server_close()

if __name__=='__main__':unittest.main()
