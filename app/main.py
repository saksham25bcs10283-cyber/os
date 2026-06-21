import sys
import os
import subprocess
import shlex

BUILTINS = ["echo", "exit", "type", "pwd", "cd", "jobs"]

jobs_list = []


def next_job_id():
    if not jobs_list:
        return 1
    return max(job["id"] for job in jobs_list) + 1


def find_executable(cmd):
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        full_path = os.path.join(directory, cmd)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return None


def reap_jobs():
    global jobs_list

    total_jobs = len(jobs_list)
    completed_jobs = []

    for i, job in enumerate(jobs_list):
        if job["process"].poll() is not None:
            if i == total_jobs - 1:
                marker = "+"
            elif i == total_jobs - 2:
                marker = "-"
            else:
                marker = " "

            cmd_text = job["command"].rstrip().removesuffix("&").rstrip()
            print(f"[{job['id']}]{marker}  {'Done':<24}{cmd_text}")
            completed_jobs.append(job)

    for job in completed_jobs:
        jobs_list.remove(job)


def main():
    while True:
        reap_jobs()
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
        error_file = None
        append_output = False
        append_error = False

        if "2>>" in parts:
            idx = parts.index("2>>")
            error_file = parts[idx + 1]
            append_error = True
            parts = parts[:idx]
        elif ">>" in parts:
            idx = parts.index(">>")
            output_file = parts[idx + 1]
            append_output = True
            parts = parts[:idx]
        elif "1>>" in parts:
            idx = parts.index("1>>")
            output_file = parts[idx + 1]
            append_output = True
            parts = parts[:idx]
        elif ">" in parts:
            idx = parts.index(">")
            output_file = parts[idx + 1]
            parts = parts[:idx]
        elif "1>" in parts:
            idx = parts.index("1>")
            output_file = parts[idx + 1]
            parts = parts[:idx]
        elif "2>" in parts:
            idx = parts.index("2>")
            error_file = parts[idx + 1]
            parts = parts[:idx]

        if not parts:
            continue

        background = False
        if parts[-1] == "&":
            background = True
            parts = parts[:-1]
            if not parts:
                continue

        cmd = parts[0]

        if cmd == "exit":
            break

        elif cmd == "pwd":
            if error_file:
                mode = "a" if append_error else "w"
                open(error_file, mode).close()
            output = os.getcwd()
            if output_file:
                mode = "a" if append_output else "w"
                with open(output_file, mode) as f:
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

        elif cmd == "jobs":
            total_jobs = len(jobs_list)
            completed_jobs = []

            for i, job in enumerate(jobs_list):
                if i == total_jobs - 1:
                    marker = "+"
                elif i == total_jobs - 2:
                    marker = "-"
                else:
                    marker = " "

                if job["process"].poll() is not None:
                    cmd_text = job["command"].rstrip().removesuffix("&").rstrip()
                    print(f"[{job['id']}]{marker}  {'Done':<24}{cmd_text}")
                    completed_jobs.append(job)
                else:
                    print(f"[{job['id']}]{marker}  {'Running':<24}{job['command']}")

            for job in completed_jobs:
                jobs_list.remove(job)

        elif cmd == "echo":
            if error_file:
                mode = "a" if append_error else "w"
                open(error_file, mode).close()
            output = " ".join(parts[1:])
            if output_file:
                mode = "a" if append_output else "w"
                with open(output_file, mode) as f:
                    f.write(output + "\n")
            else:
                print(output)

        elif cmd == "type":
            if error_file:
                mode = "a" if append_error else "w"
                open(error_file, mode).close()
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
                stdout_target = None
                stderr_target = None
                try:
                    if output_file:
                        mode = "a" if append_output else "w"
                        stdout_target = open(output_file, mode)
                    if error_file:
                        mode = "a" if append_error else "w"
                        stderr_target = open(error_file, mode)

                    process = subprocess.Popen(
                        [cmd] + parts[1:],
                        executable=executable,
                        stdout=stdout_target,
                        stderr=stderr_target
                    )

                    if background:
                        new_id = next_job_id()
                        jobs_list.append({
                            "id": new_id,
                            "pid": process.pid,
                            "command": command,
                            "process": process
                        })
                        print(f"[{new_id}] {process.pid}")
                    else:
                        process.wait()
                finally:
                    if stdout_target:
                        stdout_target.close()
                    if stderr_target:
                        stderr_target.close()
            else:
                print(f"{cmd}: command not found")


if __name__ == "__main__":
    main()