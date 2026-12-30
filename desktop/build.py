"""Build a native desktop archive on the current operating system."""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
subprocess.run([
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
    "--name", "MicSignalChecker", "--collect-all", "sounddevice",
    "--collect-all", "_sounddevice_data",
    *(["--osx-bundle-identifier", "io.github.yogesh0333.micsignalchecker"] if sys.platform == "darwin" else []),
    "app.py"
], check=True)
out = root / "packages"
out.mkdir(exist_ok=True)
name = f"mic-signal-checker-{platform.system().lower()}-{platform.machine().lower()}"
if sys.platform == "darwin":
    import plistlib
    app = root / "dist" / "MicSignalChecker.app"
    plist = app / "Contents" / "Info.plist"
    with plist.open("rb") as f:
        info = plistlib.load(f)
    info["NSMicrophoneUsageDescription"] = "Mic Signal Checker uses your microphone to show local audio levels and record samples."
    with plist.open("wb") as f:
        plistlib.dump(info, f)
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app), str(out / (name + ".zip"))], check=True)
elif sys.platform == "win32":
    shutil.make_archive(str(out / name), "zip", root / "dist", "MicSignalChecker")
else:
    raise SystemExit("Packaging is supported on macOS and Windows.")
