from django.urls import path
from .views import async_cpu_view, async_cpu_view_to_thread, async_io_view, async_blocking_io_to_thread

urlpatterns = [
	path("async-normal/", async_cpu_view, name="async-normal"),
	path("async-to-thread/", async_cpu_view_to_thread, name="async-to-thread"),
	path("async-io/", async_io_view, name="async-io"),
	path("async-io-to-thread/", async_blocking_io_to_thread, name="async-io-to-thread"),
]


