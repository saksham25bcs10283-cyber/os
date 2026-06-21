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

        output_file = None

        if ">" in parts:
            idx = parts.index(">")
            output_file = parts[idx + 1]
            parts = parts[:idx]

        elif "1>" in parts:
            idx = parts.index("1>")
            output_file = parts[idx + 1]
            parts = parts[:idx]

        if not parts:
            continue

        cmd = parts[0]

        if cmd == "exit":
            break

        elif cmd == "pwd":
            output = os.getcwd()

            if output_file:
                with open(output_file, "w") as f:
                    f.write(output + "\n")
            else:
                print(output)

        elif cmd == "cd":
            directory = parts[1] if len(parts) > 1 else ""

            if directory == "~":
                os.chdir(os.environ["HOME"])
            elif os.path.isdir(directory):
                os.chdir(directory)
            else:
                print(f"cd: {directory}: No such file or directory")

        elif cmd == "echo":
            output = " ".join(parts[1:])

            if output_file:
                with open(output_file, "w") as f:
                    f.write(output + "\n")
            else:
                print(output)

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
                if output_file:
                    with open(output_file, "w") as f:
                        process = subprocess.Popen(
                            [cmd] + parts[1:],
                            executable=executable,
                            stdout=f
                        )
                        process.wait()
                else:
                    process = subprocess.Popen(
                        [cmd] + parts[1:],
                        executable=executable
                    )
                    process.wait()
            else:
                print(f"{cmd}: command not found")


if __name__ == "__main__":
    main()