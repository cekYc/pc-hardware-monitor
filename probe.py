"""Geçici: gerçek Windows'ta sıcaklık sorgusunu ve tarama süresini ölçer."""
import threading, time, statistics
import psutil, pythoncom, wmi

def say(title, text):
    print(f"::notice title={title}::{text}", flush=True)

def attempt(fn):
    try:
        return f"OK {fn()}"
    except Exception as e:
        return f"HATA {type(e).__name__}: {str(e)[:180]!r}"

main_cimv2 = wmi.WMI()
main_root = wmi.WMI(namespace="root\\wmi")
os_q = lambda c: c.Win32_OperatingSystem()[0].Caption
acpi = lambda c: [z.CurrentTemperature for z in c.MSAcpi_ThermalZoneTemperature()]
perf = lambda c: [(z.Name, z.Temperature, z.HighPrecisionTemperature) for z in c.Win32_PerfFormattedData_Counters_ThermalZoneInformation()]

out = {}
def old_way():
    out["os"] = attempt(lambda: os_q(main_cimv2)); out["acpi"] = attempt(lambda: acpi(main_root)); out["perf"] = attempt(lambda: perf(main_cimv2))
def new_way():
    pythoncom.CoInitialize()
    c = wmi.WMI(); r = wmi.WMI(namespace="root\\wmi")
    out["os"] = attempt(lambda: os_q(c)); out["acpi"] = attempt(lambda: acpi(r)); out["perf"] = attempt(lambda: perf(c))
def new_client_no_init():
    out["os"] = attempt(lambda: os_q(wmi.WMI()))

say("ana iş parçacığı", f"os={attempt(lambda: os_q(main_cimv2))} | acpi={attempt(lambda: acpi(main_root))} | perf={attempt(lambda: perf(main_cimv2))}")
for name, fn in (("eski yol: ana parçacığın nesnesi başka parçacıkta", old_way), ("CoInitialize olmadan yeni nesne", new_client_no_init), ("yeni yol: parçacıkta CoInitialize", new_way)):
    out.clear(); t = threading.Thread(target=fn); t.start(); t.join(); say(name, " | ".join(f"{k}={v}" for k, v in out.items()))

def ms(fn, n=5):
    fn(); r = []
    for _ in range(n):
        t = time.perf_counter(); fn(); r.append((time.perf_counter() - t) * 1000)
    return f"{statistics.median(r):.0f}"
count = len(psutil.pids())
sets = [["pid","name"],["cpu_percent"],["memory_info"],["num_threads"],["status"],["pid","name","cpu_percent","memory_info"],["pid","name","cpu_percent","memory_info","num_threads","status"]]
say("process_iter ms", f"{count} süreç: " + " | ".join(f"{'+'.join(s)}={ms(lambda: [p.info for p in psutil.process_iter(s)])}" for s in sets))
say("diğer ms", " | ".join(f"{k}={ms(f)}" for k, f in {
    "net_connections": lambda: psutil.net_connections(kind="tcp"),
    "disk_partitions": lambda: [psutil.disk_usage(p.mountpoint) for p in psutil.disk_partitions() if p.fstype],
    "children": lambda: psutil.Process().children(recursive=True),
    "wmi_acpi": lambda: attempt(lambda: acpi(main_root)), "wmi_perf": lambda: attempt(lambda: perf(main_cimv2)),
    "cpu_freq": psutil.cpu_freq, "battery": psutil.sensors_battery, "swap": psutil.swap_memory, "net_io": psutil.net_io_counters, "disk_io": psutil.disk_io_counters}.items()))
