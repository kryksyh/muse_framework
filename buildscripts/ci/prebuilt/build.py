"""Build the Muse targets with Audacity's development CI configuration."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile


def build_framework(build):
    flags = [
        "-DCMAKE_BUILD_TYPE=RelWithDebInfo",
        "-DCMAKE_INSTALL_PREFIX=../build.install",
        "-DMUSE_COMPILE_USE_CCACHE=OFF",
        "-DMUSE_ENABLE_UNIT_TESTS=OFF",
        "-DMUSE_MODULE_DIAGNOSTICS_CRASHPAD_CLIENT=ON",
        f"-DCMAKE_PROJECT_audacity_INCLUDE={Path(__file__).with_name('Export.cmake').as_posix()}",
    ]
    if sys.platform == "linux":
        flags += ["-DAU4_BUILD_CONFIGURATION=app-portable", "-DMUSE_APP_INSTALL_SUFFIX=4portabledev",
                  "-DCMAKE_SKIP_RPATH=ON"]
    elif sys.platform == "darwin":
        flags.append("-DCMAKE_OSX_ARCHITECTURES=" + os.environ["OSX_ARCHITECTURES"])
    elif sys.platform == "win32":
        # Embed debug information in the objects so the libraries do not need external PDBs.
        os.environ["_CL_"] = "/Z7"

    subprocess.run(["cmake", "-S", ".", "-B", build, "-G", "Ninja", *flags], check=True)
    subprocess.run(["cmake", "--build", build, "--parallel", str(os.cpu_count()),
                    "--target", "muse/framework/all", "gcrashpad"], check=True)


def package(build, archive):
    # Keep the public headers, QML deployment inputs, tools and application-specific sources.
    files = subprocess.check_output(["git", "-C", "muse", "ls-files", "-z", "--",
                                     "framework", "buildscripts", "tools", "LICENSE.txt"])
    targets = (build / "MuseTargets.cmake").read_text(encoding="utf-8")
    with tarfile.open(archive, "w:gz", compresslevel=3) as out:
        for name in files.decode().split("\0"):
            if name:
                out.add(Path("muse") / name, arcname=name)

        # Exported object libraries include the static QML plugin and resource initializers.
        locations = re.findall(r'IMPORTED_(?:LOCATION|OBJECTS)_RELWITHDEBINFO "([^"]+)"', targets)
        if not locations:
            raise RuntimeError("No exported Muse binaries")
        for location in locations:
            for path in location.split(";"):
                binary = Path(path)
                relative = binary.relative_to(build).as_posix()
                out.add(binary, arcname="prebuilt/" + relative)
                targets = targets.replace(path, "${CMAKE_CURRENT_LIST_DIR}/" + relative)
        for path in build.glob("muse/framework/**/meta_types/*.json"):
            out.add(path, arcname="prebuilt/" + path.relative_to(build).as_posix())

        # Resolve the dependency headers in the consumer build directory.
        targets = targets.replace(build.as_posix() + "/_deps/", "${FETCHCONTENT_BASE_DIR}/")
        targets = targets.replace(build.as_posix(), "${CMAKE_CURRENT_LIST_DIR}")
        (build / "MuseImport.cmake").write_text(targets, encoding="utf-8")
        for name in ("MuseImport.cmake", "MuseAliases.cmake"):
            out.add(build / name, arcname="prebuilt/" + name)
    print(f"Packaged {len(locations)} binary targets in {archive}")


if __name__ == "__main__":
    directory = Path("build.release").resolve()
    build_framework(directory)
    package(directory, sys.argv[1])
