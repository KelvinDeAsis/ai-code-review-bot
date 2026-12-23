import logging
import queue
import threading
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TransferJob:
    src_id: str
    dst_id: str
    amount_cents: int


class Ledger:
    def __init__(self, balances: dict[str, int]) -> None:
        self._balances = dict(balances)
        self._guard = threading.Lock()
        self._account_locks: dict[str, threading.Lock] = {}

    def _get_lock(self, account_id: str) -> threading.Lock:
        with self._guard:
            lock = self._account_locks.get(account_id)
            if lock is None:
                lock = threading.Lock()
                self._account_locks[account_id] = lock
            return lock

    def transfer(self, job: TransferJob) -> None:
        if job.amount_cents <= 0:
            raise ValueError("Transfer amount must be positive")
        if job.src_id not in self._balances or job.dst_id not in self._balances:
            raise ValueError("Unknown account")
        if job.src_id == job.dst_id:
            return
        first_id, second_id = sorted((job.src_id, job.dst_id))
        first_lock = self._get_lock(first_id)
        second_lock = self._get_lock(second_id)
        with first_lock:
            with second_lock:
                if self._balances[job.src_id] < job.amount_cents:
                    raise ValueError("Insufficient funds")
                self._balances[job.src_id] -= job.amount_cents
                self._balances[job.dst_id] += job.amount_cents


def run_worker(job_queue: "queue.Queue[TransferJob | None]", ledger: Ledger) -> None:
    while True:
        job = job_queue.get()
        if job is None:
            job_queue.task_done()
            break
        try:
            ledger.transfer(job)
        except Exception:
            logger.exception("Transfer failed for %s -> %s", job.src_id, job.dst_id)
        finally:
            job_queue.task_done()
