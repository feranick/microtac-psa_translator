"""Build the standalone Windows x64 FLEX link pilot from this checkout with NSIS 3."""
import hashlib
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from build_installer import BUILD, HERE, ROOT, find_makensis, run, stage_python, version

VERSION = version()
SERIALLOOM = "SerialLoom_0.5.1_x64-setup.exe"
GUIDE = "START HERE.txt"


def fetch(name, url, digest):
    """Verify cached files too. Only cache complete, verified downloads."""
    path = BUILD / "cache" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"SHA-256 mismatch for {name}. Check the source and {path}.")
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp.write(data)
        Path(temp.name).replace(path)
    return path


def stage(folder):
    python = fetch("python-3.14.10-embed-amd64.zip",
                   "https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip",
                   "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159")
    pyserial = fetch("pyserial-3.5.tar.gz",
                     "https://files.pythonhosted.org/packages/1e/7d/"
                     "ae3f0a63f41e4d2f6cb66a5b57197850f919f59e558159a4dd3a818f5082/pyserial-3.5.tar.gz",
                     "3c77e014170dfffbd816e6ffc205e9842efb10be9f58ec16d3e8675b4925cddb")
    setup = fetch(SERIALLOOM, f"https://github.com/RahulP5/SerialLoom/releases/download/v0.5.1/{SERIALLOOM}",
                  "76f883fb7ecca472963ded976856577bb8af2581db5ce02ac6087e8f3c1aab80")
    license_file = fetch("SerialLoom-LICENSE.txt", "https://raw.githubusercontent.com/RahulP5/SerialLoom/v0.5.1/LICENSE",
                         "62d5183ca1c583e22f609a31c3cb4df726cda73393dd13a8e485f099ce441445")
    runtime = folder / "runtime"
    stage_python(python, runtime)
    # The pure-Python sdist includes the BSD license missing from the 3.5 wheel.
    with tarfile.open(pyserial) as archive:
        archive.extractall(folder, filter="data")
    source = folder / "pyserial-3.5"
    shutil.copytree(source / "serial", runtime / "Lib" / "site-packages" / "serial")
    shutil.copyfile(source / "LICENSE.txt", runtime / "pySerial-LICENSE.txt")
    shutil.rmtree(source)
    shutil.copy2(setup, folder)
    shutil.copy2(license_file, folder)
    shutil.copy2(ROOT / "psa_translator" / "flex_link.py", folder)
    shutil.copyfile(HERE / "flex_link_guide.txt", folder / GUIDE)


def main():
    compiler = find_makensis(None)
    if not compiler:
        raise SystemExit("Install NSIS 3 to build the FLEX link pilot.")
    BUILD.mkdir(parents=True, exist_ok=True)
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    name = f"PSA-FLEX-Link-{VERSION}-x64"
    with tempfile.TemporaryDirectory(dir=BUILD) as work:
        folder = Path(work) / "stage"
        stage(folder)
        exe = Path(work) / f"{name}-setup.exe"
        run([compiler, "-V2", "-WX", f"-DVERSION={VERSION}", f"-DSTAGE={folder}",
             f"-DSERIALLOOM={SERIALLOOM}", f"-DOUTFILE={exe}", HERE / "flex_link.nsi"])
        checksum = hashlib.sha256(exe.read_bytes()).hexdigest()
        package = Path(work) / f"{name}.zip"
        with zipfile.ZipFile(package, "w") as bundle:
            bundle.write(exe, exe.name)
            bundle.write(folder / GUIDE, GUIDE)
            bundle.writestr("SHA256.txt", f"{checksum}  {exe.name}\n")
        exe.replace(dist / exe.name)
        package.replace(dist / package.name)
        print(f"{dist / package.name}\n{checksum}  {exe.name}")


if __name__ == "__main__":
    main()
