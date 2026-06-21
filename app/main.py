import sys
import os
import subprocess
import shlex

BUILTINS = ["echo", "exit", "type", "pwd", "cd"]


def find_executable(cmd):
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        full_path = os.path.join(directory, cmd)

        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path

    return None


def main():
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()

        try:
            command = input()
        except EOFError:
            break

        try:
            parts = shlex.split(command)
        except ValueError:
            continue

        if not parts:
            continue

        cmd = parts[0]

        if cmd == "exit":
            break

        elif cmd == "pwd":
            print(os.getcwd())

        elif cmd == "cd":
            directory = parts[1] if len(parts) > 1 else ""

            if directory == "~":
                os.chdir(os.environ["HOME"])
            elif os.path.isdir(directory):
                os.chdir(directory)
            else:
                print(f"cd: {directory}: No such file or directory")

        elif cmd == "echo":
            print(" ".join(parts[1:]))

        elif cmd == "type":
            if len(parts) < 2:
                continue

            target = parts[1]

            if target in BUILTINS:
                print(f"{target} is a shell builtin")
            else:
                executable = find_executable(target)

                if executable:
                    print(f"{target} is {executable}")
                else:
                    print(f"{target}: not found")

        else:
            executable = find_executable(cmd)

            if executable:
                process = subprocess.Popen(
                    [cmd] + parts[1:],
                    executable=executable
                )
                process.wait()
            else:
                print(f"{cmd}: command not found")


if __name__ == "__main__":
    main()