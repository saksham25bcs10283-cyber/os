import sys
import os

def main():
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()

        command = input()

        if command == "exit":
            break

        elif command.startswith("echo "):
            print(command[5:])

        elif command.startswith("type "):
            cmd = command[5:]

            if cmd in ["echo", "exit", "type"]:
                print(f"{cmd} is a shell builtin")

            else:
                found = False

                for directory in os.environ.get("PATH", "").split(os.pathsep):
                    full_path = os.path.join(directory, cmd)

                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        print(f"{cmd} is {full_path}")
                        found = True
                        break

                if not found:
                    print(f"{cmd}: not found")

        else:
            print(f"{command}: command not found")

if __name__ == "__main__":
    main()