import asyncio
import time
from typing import Dict
import os
import threading
from concurrent.futures import ThreadPoolExecutor
import pprint

from adrf.decorators import api_view
from rest_framework.response import Response
from rest_framework.request import Request

REQUEST_ID_COUNTER = 0
REQUEST_ID_LOCK = threading.Lock()
REQUEST_INFO: Dict[int, dict] = {}
REQUEST_INFO_LOCK = threading.Lock()
DEFAULT_EXECUTOR = ThreadPoolExecutor(max_workers=int(os.getenv("APP_TO_THREAD_WORKERS", "2")))

# 3
# 6

def _next_request_id() -> int:
	global REQUEST_ID_COUNTER
	with REQUEST_ID_LOCK:
		REQUEST_ID_COUNTER += 1
		return REQUEST_ID_COUNTER

def _log_where(prefix: str, request_id: int | None = None) -> None:
	"""
	Print the current process (worker) id and thread details for quick debugging.
	"""
	pid = os.getpid()
	thread_id = threading.get_ident()
	thread_name = threading.current_thread().name
	thread_list = [
		{
			"name": t.name,
			"alive": t.is_alive(),
			"daemon": t.daemon,
			"ident": t.ident,
		}
		for t in threading.enumerate()
	]
	info = {
		"prefix": prefix,
		"request_id": request_id,
		"pid": pid,
		"thread_name": thread_name,
		"thread_id": thread_id,
		"thread_count": len(thread_list),
		"threads": thread_list,
	}
	if request_id is not None:
		with REQUEST_INFO_LOCK:
			REQUEST_INFO[request_id] = info
	if request_id is not None and (request_id % 10) == 0:
		pprint.pprint(REQUEST_INFO)

def cpu_bound_work(iterations: int, request_id: int | None = None) -> Dict[str, int]:
	_log_where("cpu_bound_work", request_id)
	total = 0
	for i in range(iterations):
		total += (i * i) % 97
	return {"result": total}


@api_view(["GET"])
async def async_cpu_view(request: Request) -> Response:
	request_id = _next_request_id()
	_log_where("async_cpu_view", request_id)
	iterations = int(request.query_params.get("iterations", 5_000_000))
	start = time.perf_counter()
	# Intentionally compute CPU work directly on the event loop
	result = cpu_bound_work(iterations, request_id)
	elapsed = time.perf_counter() - start
	return Response({"request_id": request_id, "mode": "async-direct", "iterations": iterations, "elapsed_seconds": elapsed, **result})


@api_view(["GET"])
async def async_cpu_view_to_thread(request: Request) -> Response:
	request_id = _next_request_id()
	_log_where("async_cpu_view_to_thread", request_id)
	iterations = int(request.query_params.get("iterations", 5_000_000))
	start = time.perf_counter()
	# Offload CPU work to a worker thread so the event loop remains responsive
	loop = asyncio.get_running_loop()
	result = await loop.run_in_executor(DEFAULT_EXECUTOR, cpu_bound_work, iterations, request_id)
	elapsed = time.perf_counter() - start
	return Response({"request_id": request_id, "mode": "async-to-thread", "iterations": iterations, "elapsed_seconds": elapsed, **result})


@api_view(["GET"])
async def async_io_view(request: Request) -> Response:
	"""
	Emulate non-blocking I/O latency using asyncio.sleep.
	Query params:
	- duration_s: float sleep duration in seconds (default 0.2)
	"""
	request_id = _next_request_id()
	_log_where("async_io_view", request_id)
	try:
		duration_s = float(request.query_params.get("duration_s", 0.2))
	except ValueError:
		duration_s = 0.2
	if duration_s < 0:
		duration_s = 0.0
	start = time.perf_counter()
	await asyncio.sleep(duration_s)
	elapsed = time.perf_counter() - start
	return Response({"request_id": request_id, "mode": "async-io", "duration_s": duration_s, "elapsed_seconds": elapsed})


def _blocking_io_sleep_seconds(duration_s: float, request_id, counter) -> None:
	_log_where("_blocking_io_sleep_seconds", request_id)
	print("_blocking_io_sleep_seconds I am here inside _blocking_io_sleep_seconds", request_id, counter)
	time.sleep(max(0.0, duration_s))


@api_view(["GET"])
async def async_blocking_io_to_thread(request: Request) -> Response:
	"""
	Emulate blocking I/O by running time.sleep in a worker thread so the event loop stays responsive.
	Query params:
	- duration_s: float sleep duration in seconds (default 0.2)
	"""
	print("I am here!!")
	request_id = _next_request_id()
	_log_where("async_blocking_io_to_thread", request_id)
	try:
		duration_s = float(request.query_params.get("duration_s", 0.2))
	except ValueError:
		duration_s = 0.2
	if duration_s < 0:
		duration_s = 0.0
	start = time.perf_counter()
	tasks = [asyncio.to_thread(_blocking_io_sleep_seconds, duration_s, request_id, i) for i in range(0, 32)]
	await asyncio.gather(*tasks, return_exceptions=False)
	
	elapsed = time.perf_counter() - start
	print(f"Served request_id={request_id} in {duration_s}s")
	return Response({"request_id": request_id, "mode": "async-blocking-io-to-thread", "duration_s": duration_s, "elapsed_seconds": elapsed})
