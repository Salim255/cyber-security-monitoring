"""Collect numeric OS observations. Never inspect command lines or environments."""

import time, socket, platform
import psutil


class Collector:
    def __init__(self):
        self.previous = None
        self.seen_processes = set()
        self.warmed = False
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

    def collect(self):
        now = time.time()
        values = {}
        errors = []

        def measure(group, fn):
            try:
                values.update(fn())
            except (OSError, psutil.Error, NotImplementedError) as error:
                errors.append({"collector": group, "error": type(error).__name__})

        measure(
            "cpu",
            lambda: {
                "cpu_percent": psutil.cpu_percent(interval=None),
                "logical_cpus": psutil.cpu_count(),
                "physical_cpus": psutil.cpu_count(logical=False),
                "cpu_frequency": (
                    psutil.cpu_freq().current if psutil.cpu_freq() else None
                ),
            },
        )

        def memory():
            m = psutil.virtual_memory()
            return {
                "memory_percent": m.percent,
                "memory_total": m.total,
                "memory_available": m.available,
                "memory_used": m.used,
                "swap_used": psutil.swap_memory().used,
            }

        measure("memory", memory)

        def disk():
            import pathlib

            d = psutil.disk_usage(pathlib.Path.home().anchor)
            io = psutil.disk_io_counters()
            return {
                "disk_percent": d.percent,
                "disk_total": d.total,
                "disk_used": d.used,
                "disk_free": d.free,
                "disk_read_bytes": io.read_bytes if io else None,
                "disk_write_bytes": io.write_bytes if io else None,
            }

        measure("disk", disk)

        def network():
            n = psutil.net_io_counters()
            result = {
                "bytes_sent": n.bytes_sent,
                "bytes_received": n.bytes_recv,
                "packets_sent": n.packets_sent,
                "packets_received": n.packets_recv,
                "network_sent_bps": None,
                "network_received_bps": None,
            }
            if self.previous:
                before, sent, received = self.previous
                elapsed = time.monotonic() - before
                if elapsed > 0 and n.bytes_sent >= sent and n.bytes_recv >= received:
                    result.update(
                        network_sent_bps=(n.bytes_sent - sent) / elapsed,
                        network_received_bps=(n.bytes_recv - received) / elapsed,
                    )
            self.previous = (time.monotonic(), n.bytes_sent, n.bytes_recv)
            return result

        measure("network", network)
        measure(
            "system",
            lambda: {
                "boot_time": psutil.boot_time(),
                "uptime": now - psutil.boot_time(),
            },
        )
        observations = {
            "hostname": socket.gethostname()[:253],
            "operating_system": platform.system() + " " + platform.release(),
            "architecture": platform.machine(),
            "per_core": [],
            "processes": [],
            "interfaces": {},
            "errors": errors,
        }
        try:
            cores = psutil.cpu_percent(interval=None, percpu=True)
            if self.warmed:
                observations["per_core"] = cores[:1024]
        except (OSError, psutil.Error, NotImplementedError) as error:
            errors.append({"collector": "per_core", "error": type(error).__name__})
        try:
            observations["interfaces"] = {
                name[:100]: value.isup
                for name, value in list(psutil.net_if_stats().items())[:100]
            }
        except (OSError, psutil.Error, NotImplementedError) as error:
            errors.append({"collector": "interfaces", "error": type(error).__name__})
        try:
            seen = set()
            for process in psutil.process_iter(
                ["pid", "name", "memory_percent", "status"]
            ):
                if len(observations["processes"]) >= 100:
                    break
                try:
                    info = process.info
                    cpu = process.cpu_percent(None)
                    observations["processes"].append(
                        {
                            "pid": info["pid"],
                            "name": (info["name"] or "")[:256],
                            "cpu_percent": (
                                cpu if process.pid in self.seen_processes else None
                            ),
                            "memory_percent": info["memory_percent"],
                            "status": info["status"],
                        }
                    )
                    seen.add(process.pid)
                except (OSError, psutil.Error) as error:
                    (
                        errors.append(
                            {"collector": "process", "error": type(error).__name__}
                        )
                        if len(errors) < 20
                        else None
                    )
            self.seen_processes = seen
        except (OSError, psutil.Error, NotImplementedError) as error:
            errors.append({"collector": "processes", "error": type(error).__name__})
        if not self.warmed:
            values["cpu_percent"] = None
        self.warmed = True
        return {
            "timestamp": now,
            "values": values,
            "observations": observations,
        }, errors
