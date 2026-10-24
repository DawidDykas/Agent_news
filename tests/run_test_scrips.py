import glob
import os
import subprocess
import sys


def run(path: str = "scrips_tests") -> None:
    """
    Runs all python files found in the given path as separate subprocesses.

    Args:
        path (str): The path to search for python files to run. Defaults to "scrips_tests".
    """
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.append(project_root)

    parent = os.path.join(path, "*.py")
    for file in glob.glob(parent):
        if file.endswith("__init__.py"):
            continue
        subprocess.run([sys.executable, file], check=True)


if __name__ == "__main__":
    path = "tests/scrips_tests"
    if os.path.exists(path):
        run(path)
    else:
        pass
