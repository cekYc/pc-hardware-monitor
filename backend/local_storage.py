import sqlite3
import time
import threading
import os
from datetime import datetime
from collections import deque
from itertools import groupby

from backend.paths import data_dir

DB_PATH = os.path.join(data_dir(), "local_monitor_history.db")

PERSIST_EVERY = 5      # Her kaçıncı ölçüm diske yazılsın
PURGE_EVERY = 500      # Her kaç disk yazımında bir eski kayıtlar silinsin

class LocalStorage:
    """
    Ultra-lightweight local storage engine.
    Uses fast in-memory ring buffers (deque) for real-time charting to prevent disk wear/I-O bottleneck,
    and a small embedded SQLite database for persisting anomaly logs and hourly summaries.
    No servers required, self-cleaning, and zero configuration!
    """
    def __init__(self, max_memory_snapshots=300):
        self.lock = threading.Lock()
        self.memory_snapshots = deque(maxlen=max_memory_snapshots)
        self.anomaly_alerts = deque(maxlen=100)
        self.snapshot_count = 0
        self.persist_count = 0
        self.next_alert_id = 1
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(DB_PATH, timeout=5.0)

    def _init_db(self):
        try:
            with self.lock:
                conn = self._get_connection()
                cur = conn.cursor()
                # Table for anomalies
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS anomalies_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT,
                        severity TEXT,
                        title TEXT,
                        details TEXT,
                        recommendation TEXT
                    );
                """)
                # Table for periodic system metric averages
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS metric_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp REAL,
                        cpu_total REAL,
                        ram_percent REAL,
                        disk_read_mbs REAL,
                        disk_write_mbs REAL,
                        net_rx_kbs REAL,
                        net_tx_kbs REAL,
                        health_score INTEGER
                    );
                """)
                # Table for game sessions and thermal summary
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS game_sessions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        game_name TEXT,
                        duration_seconds INTEGER,
                        duration_formatted TEXT,
                        max_cpu_temp REAL,
                        max_gpu_temp REAL,
                        alerts_triggered INTEGER,
                        timestamp TEXT,
                        health_grade TEXT
                    );
                """)
                # Columns added after v5.0; older databases are upgraded in place
                self._add_missing_columns(cur, "metric_history", {
                    "gpu_percent": "REAL", "gpu_temp": "REAL", "cpu_temp": "REAL", "top_app": "TEXT", "top_app_cpu": "REAL",
                })
                self._add_missing_columns(cur, "game_sessions", {"max_ram_percent": "REAL"})

                # Index for fast timestamp queries and cleanup
                cur.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON metric_history(timestamp);")
                conn.commit()
                
                # Pre-load recent anomalies into memory queue
                cur.execute("SELECT id, timestamp, severity, title, details, recommendation FROM anomalies_log ORDER BY id DESC LIMIT 100;")
                rows = cur.fetchall()
                for r in reversed(rows):
                    self.anomaly_alerts.append({
                        'id': r[0],
                        'timestamp': r[1],
                        'severity': r[2],
                        'title': r[3],
                        'details': r[4],
                        'recommendation': r[5]
                    })
                if rows:
                    self.next_alert_id = rows[0][0] + 1
                conn.close()
                self.purge_old_data()
        except Exception as e:
            print(f"[LocalStorage] Init DB error: {e}")

    @staticmethod
    def _add_missing_columns(cur, table, columns):
        cur.execute(f"PRAGMA table_info({table});")
        existing = {row[1] for row in cur.fetchall()}
        for name, sql_type in columns.items():
            if name not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type};")

    @staticmethod
    def _to_point(snapshot, now_ts):
        """Grafiklerin kullandığı tek satırlık özet: o anki değerler ve o an en çok CPU kullanan uygulama."""
        cpu = snapshot.get('cpu', {})
        disk = snapshot.get('disk', {})
        net = snapshot.get('network', {})
        gpu = snapshot.get('gpu', {})
        procs = snapshot.get('processes', {}).get('top_list', [])
        busiest = max(procs, key=lambda p: p['cpu'], default=None)
        thermal = snapshot.get('thermal', {})
        cpu_temp = 0.0 if thermal.get('cpu_estimated') else thermal.get('cpu_temp_c', 0.0)
        return {
            't': round(now_ts, 2),
            'cpu': cpu.get('total_percent', 0.0),
            'ram': snapshot.get('memory', {}).get('percent', 0.0),
            'gpu': gpu.get('percent') if gpu.get('has_data') else None,
            'gpu_temp': (gpu.get('temperature') or None) if gpu.get('has_data') else None,
            'cpu_temp': cpu_temp or None,
            'disk_r': disk.get('read_mb_s', 0.0),
            'disk_w': disk.get('write_mb_s', 0.0),
            'rx': net.get('rx_kb_s', 0.0),
            'tx': net.get('tx_kb_s', 0.0),
            'top': busiest.get('label', busiest['name']) if busiest and busiest['cpu'] >= 1.0 else None,
            'top_cpu': busiest['cpu'] if busiest else None,
        }

    def add_snapshot(self, snapshot, health_score=100):
        """
        Adds real-time hardware snapshot into fast in-memory deque and periodically into SQLite.
        """
        p = self._to_point(snapshot, time.time())

        with self.lock:
            self.memory_snapshots.append(p)

            # Diski yormamak için yalnızca her 5. ölçüm kalıcı olarak yazılır
            self.snapshot_count += 1
            if self.snapshot_count % PERSIST_EVERY != 0:
                return
            try:
                conn = self._get_connection()
                conn.execute("""
                    INSERT INTO metric_history (timestamp, cpu_total, ram_percent, disk_read_mbs, disk_write_mbs,
                                                net_rx_kbs, net_tx_kbs, health_score, gpu_percent, gpu_temp, cpu_temp, top_app, top_app_cpu)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (p['t'], p['cpu'], p['ram'], p['disk_r'], p['disk_w'], p['rx'], p['tx'], health_score,
                      p['gpu'], p['gpu_temp'], p['cpu_temp'], p['top'], p['top_cpu']))
                conn.commit()
                conn.close()
                self.persist_count += 1
                if self.persist_count % PURGE_EVERY == 0:
                    self.purge_old_data()
            except Exception as e:
                print(f"[LocalStorage] Save metric error: {e}")

    def log_anomaly(self, severity, title, details, recommendation=""):
        """
        Logs detected anomaly (Critical, Warning, Info) into both SQLite and memory.
        """
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        alert_obj = {
            'timestamp': time_str,
            'severity': severity,  # 'CRITICAL', 'WARNING', 'INFO'
            'title': title,
            'details': details,
            'recommendation': recommendation
        }
        
        with self.lock:
            # Check duplicate alert within last few events to avoid flooding user
            if len(self.anomaly_alerts) > 0:
                last_alert = self.anomaly_alerts[-1]
                if last_alert['title'] == title and last_alert['severity'] == severity:
                    return # skip redundant immediate alert

            alert_obj['id'] = self.next_alert_id
            self.next_alert_id += 1
            self.anomaly_alerts.append(alert_obj)
            try:
                conn = self._get_connection()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO anomalies_log (timestamp, severity, title, details, recommendation)
                    VALUES (?, ?, ?, ?, ?)
                """, (time_str, severity, title, details, recommendation))
                conn.commit()
                conn.close()
            except Exception as e:
                print(f"[LocalStorage] Save anomaly error: {e}")

    def get_latest_metrics(self, count=60):
        with self.lock:
            return list(self.memory_snapshots)[-count:]

    def get_live_points(self, since=0.0, window_sec=300):
        """Son birkaç dakikanın ölçümleri; since verilirse yalnızca ondan sonrakiler."""
        start = max(since, time.time() - window_sec)
        with self.lock:
            return [p for p in self.memory_snapshots if p['t'] > start]

    def get_range_points(self, range_sec, max_points=240):
        """
        Diske yazılmış geçmişi eşit zaman dilimlerine böler. Her dilim ortalamayı,
        ayrıca CPU ve GPU için en yüksek değeri ve o andaki en yoğun uygulamayı taşır.
        """
        now = time.time()
        bucket_sec = range_sec / max_points
        conn = self._get_connection()
        try:
            rows = conn.execute("""
                SELECT timestamp, cpu_total, ram_percent, gpu_percent, gpu_temp, cpu_temp, disk_read_mbs, disk_write_mbs,
                       net_rx_kbs, net_tx_kbs, top_app, top_app_cpu
                FROM metric_history WHERE timestamp > ? ORDER BY timestamp;
            """, (now - range_sec,)).fetchall()
        finally:
            conn.close()

        def mean(values):
            values = [v for v in values if v is not None]
            return round(sum(values) / len(values), 2) if values else None

        def peak(values):
            return max((v for v in values if v is not None), default=None)

        points = []
        for _, group in groupby(rows, key=lambda r: int(r[0] // bucket_sec)):
            group = list(group)
            col = list(zip(*group))
            busiest = max(group, key=lambda r: r[1] or 0.0)
            points.append({
                't': round(sum(col[0]) / len(group), 2),
                'cpu': mean(col[1]), 'cpu_max': peak(col[1]),
                'ram': mean(col[2]),
                'gpu': mean(col[3]), 'gpu_max': peak(col[3]),
                'gpu_temp': peak(col[4]), 'cpu_temp': peak(col[5]),
                'disk_r': mean(col[6]), 'disk_w': mean(col[7]),
                'rx': mean(col[8]), 'tx': mean(col[9]),
                'top': busiest[10], 'top_cpu': busiest[11],
            })
        return points

    def get_recent_anomalies(self, count=20):
        with self.lock:
            return list(self.anomaly_alerts)[-count:]

    def clear_anomalies(self):
        with self.lock:
            self.anomaly_alerts.clear()
            conn = self._get_connection()
            conn.execute("DELETE FROM anomalies_log;")
            conn.commit()
            conn.close()

    def purge_old_data(self, hours=24):
        """
        Deletes database records older than specified hours to guarantee lightweight file size.
        """
        try:
            cutoff_ts = time.time() - (hours * 3600)
            conn = self._get_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM metric_history WHERE timestamp < ?;", (cutoff_ts,))
            # Keep max 500 anomaly logs in db
            cur.execute("DELETE FROM anomalies_log WHERE id NOT IN (SELECT id FROM anomalies_log ORDER BY id DESC LIMIT 500);")
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[LocalStorage] Purge error: {e}")

    def delete_anomalies_by_keyword(self, keyword="memory_eater"):
        """
        Removes simulated or test anomaly records from memory and database.
        """
        with self.lock:
            # Filter from memory
            self.anomaly_alerts = deque(
                [a for a in self.anomaly_alerts if keyword.lower() not in str(a).lower()],
                maxlen=self.anomaly_alerts.maxlen
            )
            try:
                conn = self._get_connection()
                cur = conn.cursor()
                cur.execute("DELETE FROM anomalies_log WHERE details LIKE ? OR title LIKE ?;", (f"%{keyword}%", f"%{keyword}%"))
                conn.commit()
                conn.close()
            except Exception as e:
                print(f"[LocalStorage] Delete anomaly error: {e}")

    def save_game_session(self, session_data):
        with self.lock:
            try:
                conn = self._get_connection()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO game_sessions (game_name, duration_seconds, duration_formatted, max_cpu_temp, max_gpu_temp, alerts_triggered, timestamp, health_grade, max_ram_percent)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    session_data.get("game_name"), session_data.get("duration_seconds"),
                    session_data.get("duration_formatted"), session_data.get("max_cpu_temp"),
                    session_data.get("max_gpu_temp"), session_data.get("alerts_triggered"),
                    session_data.get("timestamp"), session_data.get("health_grade"),
                    session_data.get("max_ram_percent")
                ))
                conn.commit()
                conn.close()
                print(f"[*] [Oyun Seyir Defteri] '{session_data.get('game_name')}' oyun özeti başarıyla kaydedildi!")
            except Exception as e:
                print(f"[LocalStorage] Oyun oturumu saklama hatası: {e}")

    def get_game_sessions(self, limit=30):
        """En yeniden eskiye doğru kayıtlı oyun oturumları."""
        columns = ("game_name", "duration_seconds", "max_cpu_temp", "max_gpu_temp", "max_ram_percent", "timestamp")
        conn = self._get_connection()
        try:
            rows = conn.execute(
                f"SELECT {', '.join(columns)} FROM game_sessions ORDER BY id DESC LIMIT ?;", (limit,)).fetchall()
        finally:
            conn.close()
        return [dict(zip(columns, row)) for row in rows]

    def get_latest_game_session(self):
        sessions = self.get_game_sessions(limit=1)
        return sessions[0] if sessions else None

# Singleton global instance
storage_engine = LocalStorage()

