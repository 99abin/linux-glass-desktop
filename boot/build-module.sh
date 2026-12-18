#!/bin/bash
set -euo pipefail
base=$(cd -- "$(dirname -- "$0")" && pwd)
source_dir="$base/vendor/grub-2.06"
include_dir="$base/build/include"
mkdir -p "$include_dir/grub"
cp /usr/lib/grub/x86_64-efi/config.h "$include_dir/config.h"
ln -sfn "$source_dir/include/grub/x86_64/efi" "$include_dir/grub/machine"
# Source headers refer to cpu/machine too; use a build-local architecture copy.
mkdir -p "$include_dir/grub/cpu"
cp "$source_dir"/include/grub/x86_64/*.h "$include_dir/grub/cpu/"
ln -sfn "$source_dir/include/grub/x86_64/efi" "$include_dir/grub/cpu/machine"
compiler_include=$(/usr/bin/gcc -print-file-name=include)
/usr/bin/gcc -std=gnu99 -Os -m64 -fno-pie -fno-PIE -mcmodel=large -mno-red-zone \
  -mno-mmx -mno-sse -mno-sse2 -msoft-float -ffreestanding -fno-builtin \
  -fno-stack-protector -fno-asynchronous-unwind-tables -fno-unwind-tables \
  -fno-ident -Wall -Wextra -Werror -DGRUB_FILE='"glass_menu.c"' -DGRUB_MACHINE_EFI=1 -DGRUB_MACHINE=X86_64_EFI \
  -nostdinc -isystem "$compiler_include" -I"$include_dir" -I"$source_dir/include" \
  -c "$base/src/glass_menu.c" -o "$base/build/glass_menu.mod"
objcopy --set-section-flags .modname=readonly,contents \
        --set-section-flags .moddeps=readonly,contents "$base/build/glass_menu.mod"
