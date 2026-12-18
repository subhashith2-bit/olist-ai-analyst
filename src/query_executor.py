
import threading


def execute_with_timeout(con, sql, timeout_seconds=5):
    lock = threading.Lock()

    state = {
        "finished": False,
        "timed_out": False
    }

    def interrupt_query():
        with lock:
            if not state["finished"]:
                state["timed_out"] = True
                con.interrupt()

    timer = threading.Timer(
        timeout_seconds,
        interrupt_query
    )

    timer.start()

    try:
        result = con.execute(sql).fetchdf()

        with lock:
            state["finished"] = True

        if state["timed_out"]:
            raise TimeoutError(
                f"SQL query exceeded {timeout_seconds} seconds."
            )

        return result

    except Exception as exc:
        with lock:
            state["finished"] = True
            timed_out = state["timed_out"]

        if timed_out:
            raise TimeoutError(
                f"SQL query exceeded {timeout_seconds} seconds."
            ) from exc

        raise

    finally:
        timer.cancel()
        timer.join()
