"""Merge export snapshots without dropping distinct tracks or overlapping ranges."""
from collections import Counter


def merge_exports(existing_tracks, existing_plugins, exports):
    tracks, by_name, seen = [], {}, {}
    plugins = list(existing_plugins)
    plugin_counts = Counter(plugins)
    duplicates = 0
    sources = [(existing_tracks, [])] + list(exports)
    for source_tracks, source_plugins in sources:
        for track in source_tracks:
            name = track["track_name"].strip()
            if name not in by_name:
                by_name[name] = {"track_name": name, "clips": []}
                tracks.append(by_name[name])
                seen[name] = set()
            for clip in track["clips"]:
                key = (clip["start"], clip["end"])
                if key in seen[name]:
                    duplicates += 1
                    continue
                seen[name].add(key)
                by_name[name]["clips"].append(dict(clip))
        # Keep a single export's repeated format rows, but do not accumulate
        # the same listing again when another export uses the same plug-ins.
        incoming = Counter()
        for name in source_plugins:
            incoming[name] += 1
            if incoming[name] > plugin_counts[name]:
                plugins.append(name)
        plugin_counts |= incoming
    for track in tracks:
        track["clips"].sort(key=lambda clip: (clip["start"], clip["end"]))
    return tracks, plugins, duplicates
