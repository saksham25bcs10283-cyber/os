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


def parse_redirections(parts):
    """Strip redirection tokens out of a token list and return
    (remaining_parts, output_file, error_file, append_output, append_error)."""
    output_file = None
    error_file = None
    append_output = False
    append_error = False
    parts = list(parts)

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

    return parts, output_file, error_file, append_output, append_error


def execute_builtin(cmd_parts):
    """Run a builtin's logic, writing to whatever sys.stdout/sys.stderr
    currently point to. Meant to be called inside a forked child whose
    fds have already been redirected for its place in the pipeline."""
    cmd = cmd_parts[0]

    if cmd == "echo":
        print(" ".join(cmd_parts[1:]))

    elif cmd == "pwd":
        print(os.getcwd())

    elif cmd == "cd":
        directory = cmd_parts[1] if len(cmd_parts) > 1 else ""
        if directory == "~":
            os.chdir(os.environ["HOME"])
        elif os.path.isdir(directory):
            os.chdir(directory)
        else:
            print(f"cd: {directory}: No such file or directory", file=sys.stderr)

    elif cmd == "type":
        if len(cmd_parts) < 2:
            return
        target = cmd_parts[1]
        if target in BUILTINS:
            print(f"{target} is a shell builtin")
        else:
            executable = find_executable(target)
            if executable:
                print(f"{target} is {executable}")
            else:
                print(f"{target}: not found")

    elif cmd == "jobs":
        total_jobs = len(jobs_list)
        for i, job in enumerate(jobs_list):
            if i == total_jobs - 1:
                marker = "+"
            elif i == total_jobs - 2:
                marker = "-"
            else:
                marker = " "
            state = "Done" if job["process"].poll() is not None else "Running"
            print(f"[{job['id']}]{marker}  {state:<24}{job['command']}")

    elif cmd == "exit":
        pass  # exiting a single pipeline stage shouldn't kill the whole shell


def split_pipeline(parts):
    """Split a token list on bare '|' tokens into a list of segments."""
    segments = []
    current = []
    for token in parts:
        if token == "|":
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)
    return segments


def run_pipeline(segments):
    """Run a pipeline of two or more commands connected with pipes.
    Each segment may be an external command or a shell builtin; builtins
    are run in a forked child so their I/O can be wired into the pipe
    just like an external process."""
    n = len(segments)
    prev_read = None
    wait_handles = []  # list of subprocess.Popen objects or raw pids (int)
    opened_files = []

    for i, seg in enumerate(segments):
        cmd_parts, output_file, error_file, append_output, append_error = parse_redirections(seg)

        if not cmd_parts:
            # Empty segment (e.g. stray "|"); nothing to run here.
            continue

        cmd = cmd_parts[0]

        # Set up this segment's end of the pipe (if it's not the last command).
        if i < n - 1:
            read_fd, write_fd = os.pipe()
        else:
            read_fd, write_fd = None, None

        stdin_target = prev_read if prev_read is not None else None

        if write_fd is not None:
            stdout_target = write_fd
        elif output_file is not None:
            mode = "a" if append_output else "w"
            f = open(output_file, mode)
            opened_files.append(f)
            stdout_target = f
        else:
            stdout_target = None

        if error_file is not None:
            mode = "a" if append_error else "w"
            ef = open(error_file, mode)
            opened_files.append(ef)
            stderr_target = ef
        else:
            stderr_target = None

        if cmd in BUILTINS:
            pid = os.fork()
            if pid == 0:
                # Child: wire up this stage's fds, run the builtin, then exit.
                try:
                    if stdin_target is not None:
                        os.dup2(stdin_target, 0)
                    if stdout_target is not None:
                        fd = stdout_target if isinstance(stdout_target, int) else stdout_target.fileno()
                        os.dup2(fd, 1)
                    if stderr_target is not None:
                        fd = stderr_target if isinstance(stderr_target, int) else stderr_target.fileno()
                        os.dup2(fd, 2)

                    execute_builtin(cmd_parts)
                except Exception:
                    pass
                finally:
                    sys.stdout.flush()
                    sys.stderr.flush()
                    os._exit(0)
            else:
                wait_handles.append(pid)
        else:
            executable = find_executable(cmd)
            if executable:
                p = subprocess.Popen(
                    cmd_parts,
                    executable=executable,
                    stdin=stdin_target,
                    stdout=stdout_target,
                    stderr=stderr_target,
                )
                wait_handles.append(p)
            else:
                print(f"{cmd}: command not found", file=sys.stderr)

        # Parent no longer needs these ends once the child has them.
        if prev_read is not None:
            os.close(prev_read)
        if write_fd is not None:
            os.close(write_fd)

        prev_read = read_fd

    for handle in wait_handles:
        if isinstance(handle, int):
            os.waitpid(handle, 0)
        else:
            handle.wait()

    for f in opened_files:
        f.close()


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

        if not parts:
            continue

        background = False
        if parts[-1] == "&":
            background = True
            parts = parts[:-1]
            if not parts:
                continue

        # --- Pipeline path: two or more commands joined with "|" ---
        if "|" in parts:
            segments = split_pipeline(parts)
            run_pipeline(segments)
            continue

        # --- Single command path (builtins / redirections / background) ---
        parts, output_file, error_file, append_output, append_error = parse_redirections(parts)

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