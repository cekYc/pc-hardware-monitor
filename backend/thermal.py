import threading

try:
    import pythoncom
    import wmi
except ImportError:
    pythoncom = None
    wmi = None

PLAUSIBLE_C = (15.0, 115.0)
MAX_FAILURES = 3


class WmiConnections(threading.local):
    """
    İş parçacığı başına WMI bağlantısı.

    COM nesneleri oluşturuldukları iş parçacığına bağlıdır: ana iş parçacığında açılan
    bağlantı ölçüm iş parçacığında kullanılırsa her sorgu hata verir.
    """

    def __init__(self):
        self.clients = {}
        if pythoncom:
            pythoncom.CoInitialize()

    def query(self, namespace, wmi_class):
        if namespace not in self.clients:
            self.clients[namespace] = wmi.WMI(namespace=namespace)
        return getattr(self.clients[namespace], wmi_class)()


connections = WmiConnections() if wmi else None


def _acpi_zones():
    """Kelvin'in onda biri: 3231 -> 50.0 °C"""
    return {z.InstanceName: float(z.CurrentTemperature) / 10.0 - 273.15
            for z in connections.query("root\\wmi", "MSAcpi_ThermalZoneTemperature") if z.CurrentTemperature}


def _counter_zones():
    zones = {}
    for z in connections.query("root\\cimv2", "Win32_PerfFormattedData_Counters_ThermalZoneInformation"):
        if z.HighPrecisionTemperature:
            zones[z.Name] = float(z.HighPrecisionTemperature) / 10.0 - 273.15
        elif z.Temperature:
            zones[z.Name] = float(z.Temperature) - 273.15
    return zones


class CpuTemperatureReader:
    """
    İşlemci sıcaklığını Windows'un ısı bölgelerinden okur; güvenilir değer yoksa None döner.

    Birçok masaüstü anakart gerçek bir sensör yerine hep aynı sayıyı bildirir (ör. 27,8 °C).
    Bu yüzden bir bölgeye ancak değeri en az bir kez değiştiğinde güvenilir.
    """

    def __init__(self, sources=None):
        if sources is None:
            sources = [_acpi_zones, _counter_zones] if connections else []
        self.failures = {source: 0 for source in sources}
        self.first_seen = {}
        self.trusted = set()

    def read(self):
        for source in list(self.failures):
            try:
                zones = source()
                if not zones:
                    raise LookupError("ısı bölgesi yok")
                self.failures[source] = 0
            except Exception as e:
                self._count_failure(source, e)
                continue

            values = []
            for name, celsius in zones.items():
                if not PLAUSIBLE_C[0] <= celsius <= PLAUSIBLE_C[1]:
                    continue
                key = (source, name)
                if celsius != self.first_seen.setdefault(key, celsius):
                    self.trusted.add(key)
                if key in self.trusted:
                    values.append(celsius)
            if values:
                return round(max(values), 1)
        return None

    def _count_failure(self, source, error):
        """Desteklenmeyen kaynağı sonsuza dek sorgulamamak için birkaç denemeden sonra bırakır."""
        self.failures[source] += 1
        if self.failures[source] >= MAX_FAILURES:
            del self.failures[source]
            print(f"[Thermal] {source.__name__} bu bilgisayarda kullanılamıyor: {error}")
