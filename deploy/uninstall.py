import sys
sys.dont_write_bytecode = True
from deploy import entry, main


if __name__ == "__main__":
    raise SystemExit(main(lambda: entry("uninstall")))
