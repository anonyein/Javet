#!/usr/bin/env python3
"""GN cc_wrapper for Android targets. Leave host generators such as mksnapshot alone."""

import os
import re
import sys


def command(args):
    target = False
    result = []
    for index, arg in enumerate(args):
        if arg.startswith(('--target=', '-target=')) or (index and args[index - 1] in ('-target', '--target')):
            match = re.fullmatch(r'((?:--?target=)?(?:x86_64|i686|aarch64|arm(?:v7a?)?)(?:-unknown)?-linux-android(?:eabi)?)\d*', arg)
            if match:
                arg = match[1] + '26'
                target = True
        result.append(arg)
    if target:
        result = [arg for arg in result if arg not in ('-fno-emulated-tls', '-femulated-tls')
                  and not arg.startswith('-D__ANDROID_API__=')]
        result.append('-femulated-tls')
        if '-c' in args and any(arg.endswith('.cc') for arg in args):
            # Fail the build if a future GN toolchain stops using this wrapper.
            with open(os.environ['JAVET_CC_MARKER'], 'a') as marker:
                marker.write('android26\n')
    return result


if __name__ == '__main__':
    argv = command(sys.argv[1:])
    os.execvp(argv[0], argv)
