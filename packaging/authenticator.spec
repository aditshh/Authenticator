# Build with packaging/build.ps1. Produces dist/Authenticator.exe.
from pathlib import Path

package = Path(SPECPATH).parent / "src" / "authenticator"

analysis = Analysis(
    [str(package / "__main__.py")],
    pathex=[str(package.parent)],
    datas=[(str(package / "icon.ico"), "authenticator")],
    excludes=["tkinter", "numpy", "PIL"],
)
EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="Authenticator",
    icon=str(package / "icon.ico"),
    console=False,
    upx=False,
)
