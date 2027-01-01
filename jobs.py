"""Out-of-process inference, training and geometry. No writes in source projects."""

from core import *
import traceback


def execute(job, folder):
    if job["action"] not in ("train","evaluate","predict"):
        raise ValueError("未知任务")
    from research import handle

    return handle(job, folder)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    os.chdir(folder)
    try:
        print("启动独立任务进程…", flush=True)
        save(folder / "result.json", execute(load(folder / "request.json"), folder))
    except Exception as e:
        traceback.print_exc()
        save(folder / "error.json", dict(error=str(e)))
        sys.exit(1)
