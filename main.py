"""Sandbox entrypoint: copy PREDICTED.json to /output (no network, no secrets)."""
import os, shutil, sys
from pathlib import Path
def main():
    src=Path(os.environ.get("MAKEFUN_BOT_DIR","/bot"))/"PREDICTED.json"
    dst=Path(os.environ.get("MAKEFUN_OUTPUT_DIR","/output"))/"PREDICTED.json"
    dst.parent.mkdir(parents=True,exist_ok=True)
    try: shutil.copyfile(src,dst)
    except OSError as e:
        print(f"copy failed: {e}",file=sys.stderr); return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
