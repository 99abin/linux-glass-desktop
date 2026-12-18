#!/usr/bin/python3
"""Build a machine-specific boot package; never modify the active bootloader."""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, tarfile, urllib.request
ROOT=Path(__file__).resolve().parents[1]
SHA256='b79ea44af91b93d17cd3fe80bdae6ed43770678a9a5ae192ccea803ebb657ee1'
URLS=['https://ftp.gnu.org/gnu/grub/grub-2.06.tar.xz','https://mirrors.kernel.org/gnu/grub/grub-2.06.tar.xz','http://archive.ubuntu.com/ubuntu/pool/main/g/grub2/grub2_2.06.orig.tar.xz']

def prepare(output, archive=None, config=Path('/boot/grub/grub.cfg')):
    if not Path('/sys/firmware/efi').is_dir():raise RuntimeError('This boot chooser targets x86_64 UEFI.')
    version=subprocess.check_output(['grub-mkimage','--version'],text=True)
    if not re.search(r'\b2\.06(?:\b|-)',version):raise RuntimeError('This module is validated for GRUB 2.06. Other versions need a port and UEFI testing first.')
    for command in ['gcc','objcopy','grub-script-check','sha256sum']:
        if not shutil.which(command):raise RuntimeError('Missing build tool: '+command)
    if not Path('/usr/lib/grub/x86_64-efi/config.h').is_file():raise RuntimeError('Install the GRUB x86_64 EFI module development headers (grub-efi-amd64-bin on Ubuntu).')
    if output.exists() and any(output.iterdir()):raise RuntimeError('Choose a new empty --output directory; an existing boot package will not be overwritten.')
    output.mkdir(parents=True,exist_ok=True)
    for name in ['install.sh','restore-template.sh','prepare_payload.py','verify_entries.py','build-module.sh','LICENSE-GPLv3.txt']:
        shutil.copy2(ROOT/'boot'/name,output/name)
    for name in ['src','assets']:shutil.copytree(ROOT/'boot'/name,output/name)
    (output/'vendor').mkdir()
    destination=output/'vendor/grub-2.06.tar.xz'
    if archive:shutil.copyfile(archive,destination)
    else:
        for url in URLS:
            try:
                with urllib.request.urlopen(url,timeout=30) as response, destination.open('wb') as target:shutil.copyfileobj(response,target)
                break
            except Exception as error:print('Source mirror unavailable:',url,':',error)
        else:raise RuntimeError('Could not download GRUB; provide the pinned tarball with --source-archive.')
    if hashlib.sha256(destination.read_bytes()).hexdigest()!=SHA256:raise RuntimeError('GRUB source checksum mismatch; nothing was installed.')
    with tarfile.open(destination) as tar:
        # The complete archive is pinned above, and member paths are also bounded.
        for member in tar.getmembers():
            if not (output/'vendor'/member.name).resolve().is_relative_to((output/'vendor').resolve()):raise RuntimeError('Unexpected archive path')
        tar.extractall(output/'vendor')
    subprocess.run(['bash',str(output/'build-module.sh')],check=True)
    subprocess.run(['/usr/bin/python3',str(output/'prepare_payload.py'),str(config)],check=True)
    subprocess.run(['grub-script-check',str(output/'menu.cfg')],check=True)
    names=['normal','video','bitmap','png','bitmap_scale']
    module_paths=[Path(parent)/(name+'.mod') for parent in ['/boot/grub/x86_64-efi','/usr/lib/grub/x86_64-efi'] for name in names]
    (output/'host-modules.sha256').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in module_paths))
    files=['install.sh','restore-template.sh','42_glass_menu','99-glass-menu.cfg','menu.cfg','entry-ids.json','verify_entries.py','host-modules.sha256','build/glass_menu.mod']+[f'assets/state{i}.png' for i in range(4)]
    (output/'SHA256SUMS').write_text(''.join(f'{hashlib.sha256((output/name).read_bytes()).hexdigest()}  {name}\n' for name in files))
    print('Prepared only; the active bootloader was not changed.')
    print('Install separately: sudo bash '+repr(str(output/'install.sh')))
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path(os.environ.get('XDG_STATE_HOME',Path.home()/'.local/state'))/'linux-glass-desktop/boot-package')
    parser.add_argument('--source-archive',type=Path)
    args=parser.parse_args()
    if os.geteuid()==0:raise SystemExit('Build as your normal user. Only the final installer needs sudo.')
    try:prepare(args.output.resolve(),args.source_archive)
    except Exception as error:raise SystemExit(str(error))
