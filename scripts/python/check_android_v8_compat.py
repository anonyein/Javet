"""Reject Android V8 artifacts that cannot load on API 26."""

import re
import subprocess
import sys
from pathlib import Path


TARGETS = {
    'x86_64': ('X86-64', 'x86_64-linux-android'),
    'x86': ('80386', 'i686-linux-android'),
    'arm64-v8a': ('AArch64', 'aarch64-linux-android'),
    'armeabi-v7a': ('ARM', 'arm-linux-androideabi'),
}


def check(toolchain, library, abi='x86_64'):
    machine, triple = TARGETS[abi]
    readelf = toolchain / 'bin' / ('llvm-readelf.exe' if sys.platform == 'win32' else 'llvm-readelf')
    stubs = toolchain / 'sysroot/usr/lib' / triple / '26'

    def inspect(path, *options):
        return subprocess.check_output([str(readelf), '-W', *options, str(path)], text=True)

    errors = []
    header = inspect(library, '-h', '-l', '-d', '-r', '-x', '.note.android.ident')
    if not re.search(r'Machine:.*\b' + machine + r'\b', header, re.I):
        errors.append(f'Not a {abi} library')
    if f'Library soname: [{library.name}]' not in header:
        errors.append('Missing or mismatched SONAME')
    # Android note: namesz=8, descsz, type=1, "Android\0", little-endian API.
    note = re.search(r'416e6472\b.*\n\s*0x\w+\s+6f696400\s+([0-9a-f]{8})', header, re.I)
    api = int.from_bytes(bytes.fromhex(note[1]), 'little') if note else None
    if api != 26:
        errors.append(f'Expected API 26 in .note.android.ident, got {api}')
    if re.search(r'^\s*TLS\s+', header, re.M):
        errors.append('Found PT_TLS segment')
    relocations = set(re.findall(r'R_(?:X86_64|386|AARCH64|ARM)_(?:DTP|TPOFF|TLS|GOTTPOFF)\w*', header))
    if relocations:
        errors.append('Native TLS relocations: ' + ', '.join(sorted(relocations)))

    # Compare strong imports with the actual API 26 NDK link stubs, including symbol versions.
    exports = set()
    dependencies = re.findall(r'Shared library: \[([^\]]+)\]', header)
    if not dependencies:
        errors.append('Missing DT_NEEDED entries')
    for name in dependencies:
        stub = stubs / name
        if not stub.is_file() or stub.parent != stubs:
            errors.append(f'Not an API 26 system library: {name}')
            continue
        for line in inspect(stub, '--dyn-syms').splitlines():
            fields = line.split()
            if len(fields) >= 8 and fields[4] in ('GLOBAL', 'WEAK') and fields[6] != 'UND':
                exports.add(fields[7].replace('@@', '@'))
                exports.add(fields[7].split('@')[0])
    for line in inspect(library, '--dyn-syms').splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[6] == 'UND':
            symbol = fields[7]
            if symbol.split('@')[0] == '__tls_get_addr' or (fields[4] == 'GLOBAL' and symbol not in exports):
                errors.append(f'Unsupported import: {symbol}')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'{library.name}: {abi}, API 26, no native TLS, strong imports verified')


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
