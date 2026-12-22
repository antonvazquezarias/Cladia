"""Check, before setup finishes, that the WSL Cladia uses is there and can start a Linux.

Exit codes (setup.bat): 0 ready, 2 WSL or a Windows component missing (or waiting for a
restart), 3 virtualization off in the PC's firmware, 1 anything else."""

import subprocess
import sys

from . import linux


def main():
    try:
        version = linux._checked(linux.wsl("--version", timeout=30), "Checking WSL version")
        linux.check_start()
    except linux.VirtualizationOffError as exc:
        print(exc)
        return 3
    except linux.WslPrerequisiteError as exc:
        print(exc)
        return 2
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        print(exc)
        return 1
    print(f"WSL ready: {linux.WSL}")
    print(linux._wsl_output(version))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
