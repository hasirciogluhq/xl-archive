"""Both directions between test/interop and the system's tar and unzip and Python's tarfile and zipfile.

usage: interop.py PROGRAM DIR
"""
import io
import os
import random
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile

WINDOWS = os.name == "nt"
# The DOS time of ZIP has no zone. The package takes it as UTC, so the other tools are run in UTC.
os.environ["TZ"] = "UTC"
if hasattr(time, "tzset"):
    time.tzset()
program, work = sys.argv[1], os.path.abspath(sys.argv[2])
checks = 0
counter = 0


def fail(message):
    print("Error: " + message)
    sys.exit(1)


def fresh(name):
    global counter
    counter += 1
    return os.path.join(work, "%d-%s" % (counter, name))


def run(*arguments):
    return subprocess.run([program, *arguments], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def ours(*arguments):
    done = run(*arguments)
    if done.returncode != 0:
        fail("%s gave %d: %s" % (arguments, done.returncode, done.stdout[-500:]))


def files():
    """The content of the tree every archive holds."""
    rng = random.Random(7)
    tree = {
        "a.txt": b"text " * 20000,
        "empty": b"",
        "dir/noise": bytes(rng.getrandbits(8) for _ in range(150000)),
        "dir/sub/one": b"1",
        "dir/sub/" + "n" * 120: b"long name",
        "p" * 90 + "/" + "q" * 90 + "/deep": b"prefix or pax",
        "\u00fcn\u00ef\u00e7ode/\u00f8": b"utf-8",
        "block": b"b" * 512,
    }
    if WINDOWS:
        # Stay under the old limit of a path length.
        del tree["p" * 90 + "/" + "q" * 90 + "/deep"]
    return tree


TREE = files()


def write_tree(root):
    for name, data in TREE.items():
        path = os.path.join(root, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as out:
            out.write(data)
    os.makedirs(os.path.join(root, "bare"), exist_ok=True)
    if not WINDOWS:
        os.chmod(os.path.join(root, "a.txt"), 0o755)
        os.symlink("sub/one", os.path.join(root, "dir", "link"))
    os.utime(os.path.join(root, "a.txt"), (1500000000, 1500000000))


def check_tree(root, what, modes=True):
    global checks
    for name, data in TREE.items():
        path = os.path.join(root, *name.split("/"))
        if not os.path.isfile(path):
            fail("%s: %s is missing" % (what, name))
        with open(path, "rb") as got:
            if got.read() != data:
                fail("%s: %s differs" % (what, name))
    if not os.path.isdir(os.path.join(root, "bare")):
        fail("%s: the empty directory is missing" % what)
    if not WINDOWS and modes:
        link = os.path.join(root, "dir", "link")
        if not os.path.islink(link) or os.readlink(link) != "sub/one":
            fail("%s: the symbolic link is wrong" % what)
        status = os.stat(os.path.join(root, "a.txt"))
        if status.st_mode & 0o777 != 0o755:
            fail("%s: the mode is %o" % (what, status.st_mode & 0o777))
        if abs(status.st_mtime - 1500000000) > 1:
            fail("%s: the time is %d" % (what, status.st_mtime))
    checks += 1


class Unseekable(io.RawIOBase):
    """Makes zipfile write data descriptors."""

    def __init__(self):
        self.data = bytearray()

    def writable(self):
        return True

    def write(self, chunk):
        self.data += chunk
        return len(chunk)


def fill_zip(archive, source, method, big):
    for folder, folders, names in os.walk(source):
        folders.sort()
        for name in sorted(folders + names):
            path = os.path.join(folder, name)
            inside = os.path.relpath(path, source).replace(os.sep, "/")
            info = zipfile.ZipInfo.from_file(path, inside)
            if os.path.islink(path):
                info = zipfile.ZipInfo(inside)
                info.create_system = 3
                info.external_attr = 0o120777 << 16
                archive.writestr(info, os.readlink(path))
            elif info.is_dir():
                archive.writestr(info, b"")
            else:
                info.compress_type = method
                with open(path, "rb") as data, archive.open(info, "w", force_zip64=big) as out:
                    shutil.copyfileobj(data, out)


def from_python(source):
    made = []
    for label, form, mode in [("ustar", tarfile.USTAR_FORMAT, "w"), ("gnu", tarfile.GNU_FORMAT, "w:gz"),
                              ("pax", tarfile.PAX_FORMAT, "w:gz")]:
        path = fresh("python-%s.tar" % label)
        # ustar holds no name of more than 100 bytes without a place to split it.
        skip = "n" * 120 if label == "ustar" else None
        with tarfile.open(path, mode, format=form) as archive:
            for name in sorted(os.listdir(source)):
                archive.add(os.path.join(source, name), name,
                            filter=lambda entry: None if skip and entry.name.endswith(skip) else entry)
        made.append((label, path, skip))
    for label, method, big in [("stored", zipfile.ZIP_STORED, False), ("deflate", zipfile.ZIP_DEFLATED, False),
                               ("zip64", zipfile.ZIP_DEFLATED, True)]:
        path = fresh("python-%s.zip" % label)
        with zipfile.ZipFile(path, "w") as archive:
            fill_zip(archive, source, method, big)
        made.append((label, path, None))
    stream = Unseekable()
    with zipfile.ZipFile(stream, "w") as archive:
        fill_zip(archive, source, zipfile.ZIP_DEFLATED, False)
    path = fresh("python-descriptors.zip")
    with open(path, "wb") as out:
        out.write(stream.data)
    made.append(("descriptors", path, None))
    return made


def system_tar():
    if WINDOWS:
        # bsdtar, which reads ZIP too; the GNU tar of Git takes `C:` for a host.
        return os.path.join(os.environ["SystemRoot"], "System32", "tar.exe")
    return "tar"


def system_extract(archive, dest, is_zip):
    os.makedirs(dest)
    if is_zip and not WINDOWS:
        # -X restores owners and, with it, the modes as stored.
        command = ["unzip", "-q", "-X", archive, "-d", dest]
    else:
        command = [system_tar(), "-xpf", archive, "-C", dest]
    environment = dict(os.environ, LC_ALL="C.UTF-8") if not WINDOWS else None
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=environment)
    if done.returncode != 0:
        fail("%s: %s" % (command, done.stdout[-500:]))


def system_create(source, path, form):
    options = {"tar": ["-cf"], "tgz": ["-czf"], "gnu": ["--format=gnu", "-czf"]}[form]
    done = subprocess.run([system_tar(), *options, path, "-C", source, *sorted(os.listdir(source))],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env=dict(os.environ, COPYFILE_DISABLE="1"))
    if done.returncode != 0:
        fail("system tar: %s" % done.stdout[-500:])


def main():
    global checks
    os.makedirs(work, exist_ok=True)
    source = fresh("source")
    write_tree(source)

    for label, archive, skipped in from_python(source):
        for command in ["extract", "memory"]:
            dest = fresh(label)
            ours(command, archive, dest)
            kept = TREE.pop("dir/sub/" + skipped) if skipped else None
            check_tree(dest, "python %s, %s" % (label, command))
            if skipped:
                TREE["dir/sub/" + skipped] = kept

    for form in ["tar", "tgz"]:
        path = fresh("system." + form)
        system_create(source, path, form)
        dest = fresh("system-" + form)
        ours("extract", path, dest)
        check_tree(dest, "system tar " + form)
    if not WINDOWS and shutil.which("zip"):
        path = fresh("system.zip")
        subprocess.run(["zip", "-q", "-r", "-y", path, "."], cwd=source, check=True)
        dest = fresh("system-zip")
        ours("extract", path, dest)
        check_tree(dest, "system zip")

    for command in ["create", "stream"]:
        for form in ["tar", "tgz", "zip"]:
            path = fresh("%s.%s" % (command, form))
            ours(command, form, source, path)
            dest = fresh("python-reads")
            if form == "zip":
                with zipfile.ZipFile(path) as archive:
                    if archive.testzip() is not None:
                        fail("zipfile finds a bad entry in " + path)
                    for name, data in TREE.items():
                        if archive.read(name) != data:
                            fail("zipfile reads %s differently" % name)
                checks += 1
            else:
                with tarfile.open(path) as archive:
                    if hasattr(tarfile, "data_filter"):
                        archive.extractall(dest, filter="tar")
                    else:
                        archive.extractall(dest)
                check_tree(dest, "tarfile reads %s %s" % (command, form))
            dest = fresh("system-reads")
            system_extract(path, dest, form == "zip")
            # Windows tar does not promise modes; unzip and both tars do on the other systems.
            check_tree(dest, "system reads %s %s" % (command, form))
            dest = fresh("back")
            ours("extract", path, dest)
            check_tree(dest, "own %s %s" % (command, form))

    # Cut and damaged archives end with an error or succeed; nothing crashes.
    rng = random.Random(11)
    for form in ["tar", "tgz", "zip"]:
        path = fresh("whole." + form)
        ours("create", form, source, path)
        with open(path, "rb") as data:
            whole = data.read()
        for round_ in range(60):
            broken = bytearray(whole)
            cut = round_ % 2 == 0
            if cut:
                # A tar is complete at its first zero block: cut inside the data.
                broken = broken[:rng.randrange(1, len(whole) // 2)]
            else:
                for _ in range(1 + rng.randrange(4)):
                    broken[rng.randrange(len(broken))] ^= 1 << rng.randrange(8)
            damaged = fresh("damaged." + form)
            with open(damaged, "wb") as out:
                out.write(broken)
            for command in ["extract", "memory"]:
                done = run(command, damaged, fresh("damaged-out"))
                if done.returncode not in ([2] if cut else [0, 2]):
                    fail("%s of a damaged %s (round %d) gave %d: %s"
                         % (command, form, round_, done.returncode, done.stdout[-500:]))
                checks += 1

    # Sizes past 4 GiB, written as ZIP64. Only the optimized build: it is 4 GiB of work each way.
    if program.endswith("-O3.exe"):
        path = fresh("huge.zip")
        ours("huge", path)
        ours("verify", path)
        with zipfile.ZipFile(path) as archive:
            if archive.getinfo("huge").file_size != 4294967299 or archive.testzip() is not None:
                fail("zipfile does not read the file of more than 4 GiB")
        os.remove(path)
        checks += 1

    print("Tests %d interop checks passed" % checks)


main()
