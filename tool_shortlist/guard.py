"""Resource guard for runs on a small laptop: abort if free RAM drops below a floor or this process grows past a
ceiling, and remember the peak so RESULTS.md can report it. Checked at start and every few requests, not once."""
import os

import psutil

MIN_FREE_GB = float(os.environ.get("TOOL_SHORTLIST_MIN_FREE_GB", "1.0"))
MAX_RSS_MB = float(os.environ.get("TOOL_SHORTLIST_MAX_RSS_MB", "400"))


class ResourceError(RuntimeError):
    pass


class Guard:
    def __init__(self, min_free_gb: float = MIN_FREE_GB, max_rss_mb: float = MAX_RSS_MB):
        self.min_free_gb, self.max_rss_mb = min_free_gb, max_rss_mb
        self.proc = psutil.Process()
        self.peak_rss_mb = 0.0
        self.min_seen_free_gb = float("inf")
        self.check("start")

    def check(self, where: str = "") -> None:
        free = psutil.virtual_memory().available / 2**30
        info = self.proc.memory_info()
        rss = max(info.rss, getattr(info, "peak_wset", 0)) / 2**20  # peak_wset: Windows' own high-water mark
        self.peak_rss_mb = max(self.peak_rss_mb, rss)
        self.min_seen_free_gb = min(self.min_seen_free_gb, free)
        if free < self.min_free_gb:
            raise ResourceError(f"{where}: free RAM {free:.2f} GB < {self.min_free_gb} GB floor; stopped")
        if rss > self.max_rss_mb:
            raise ResourceError(f"{where}: process RSS {rss:.0f} MB > {self.max_rss_mb:.0f} MB ceiling; stopped")

    def summary(self) -> dict:
        return {"peak_rss_mb": round(self.peak_rss_mb, 1), "min_free_gb": round(self.min_seen_free_gb, 2),
                "floor_gb": self.min_free_gb, "ceiling_mb": self.max_rss_mb}
