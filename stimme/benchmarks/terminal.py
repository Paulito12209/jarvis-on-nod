"""From stimme/: PYTHONPATH=. python benchmarks/terminal.py"""
import os
import pty
import statistics
import threading
import timeit

from jarvis_stimme.terminal import StatusLine


def measure(out, repeat):
    bar = StatusLine(out)
    bar.enabled = True
    bar.fields.update(name="Jarvis", modell="gemma4:12b", mikro="Mikro an")

    def update():
        for i in range(10_000):
            bar.set(zustand="denkt" if (i // repeat) % 2 else "bereit")

    return statistics.median(timeit.repeat(update, number=1, repeat=7)) * 1000


def consume(fd):
    try:
        while os.read(fd, 65536):
            pass
    except OSError:
        pass  # Linux returns EIO when the slave closes.
    finally:
        os.close(fd)


def run(stream):
    for count in (1, 25):
        print(f"10.000 Updates, Wechsel alle {count}: {measure(stream, count):.2f} ms")


if __name__ == "__main__":
    print("Ohne Terminal (os.devnull)")
    with open(os.devnull, "w") as stream:
        run(stream)
    print("Pseudoterminal")
    master, slave = pty.openpty()
    worker = threading.Thread(target=consume, args=(master,))
    worker.start()
    with os.fdopen(slave, "w") as stream:
        run(stream)
    worker.join()
