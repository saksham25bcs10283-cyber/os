import sys
import os
import subprocess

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

        command = input()

        if command == "exit":
            break

        elif command == "pwd":
            print(os.getcwd())

        elif command.startswith("cd "):
            directory = command[3:]

            if directory == "~":
                os.chdir(os.environ["HOME"])

            elif os.path.isdir(directory):
                os.chdir(directory)

            else:
                print(f"cd: {directory}: No such file or directory")

        elif command.startswith("echo "):
            print(command[5:])

        elif command.startswith("type "):
            cmd = command[5:]

            if cmd in BUILTINS:
                print(f"{cmd} is a shell builtin")
            else:
                executable = find_executable(cmd)

                if executable:
                    print(f"{cmd} is {executable}")
                else:
                    print(f"{cmd}: not found")

        else:
            parts = command.split()

            if not parts:
                continue

            cmd = parts[0]

            executable = find_executable(cmd)

            if executable:
                process = subprocess.Popen(
                    [cmd] + parts[1:],
                    executable=executable
                )
                process.wait()
            else:
                print(f"{command}: command not found")


if __name__ == "__main__":
    main()